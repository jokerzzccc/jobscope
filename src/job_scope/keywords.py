"""岗位关键词拆解与中英文搜索词规划（离线、词典驱动）。

输入一个岗位关键词（中文、英文或混合），输出：
- 拆出的关键词（tokens）；
- 命中的岗位方向（matched concepts）；
- 建议在猎聘/脉脉/BOSS 使用的中文搜索词、在领英使用的英文搜索词；
- 标题层建议保留 / 排除的信号。

这是确定性的“词典 + 规则”规划，不是大模型翻译：词典未覆盖时只返回原词并明确提示。
生成的搜索词仅用于公开招聘检索；不包含登录绕过、验证码或频率限制绕过。
"""
from __future__ import annotations

import re
from typing import Any

# ---------------------------------------------------------------------------
# 词库：每个方向包含中英文别名、拆词、中文平台搜索词、领英英文搜索词与过滤信号
# ---------------------------------------------------------------------------
CONCEPTS: tuple[dict[str, Any], ...] = (
    {
        "key": "java", "label": "Java 开发", "role_family": "后端/全栈",
        "aliases": ["java", "java开发", "java开发工程师", "java工程师", "java后端", "java全栈", "java全栈工程师",
                    "java developer", "java engineer", "java backend", "java backend engineer", "java full stack"],
        "tokens": ["Java"],
        "cn_queries": ["Java", "Java开发", "Java后端", "Java全栈"],
        "en_queries": ["Java", "Java Developer", "Java Backend Engineer", "Java Full Stack"],
        "include": ["Java"], "exclude": ["JavaScript"],
        "suggested_keyword": "Java",
        "note": "Java 按独立词边界匹配，不会把 JavaScript 算作 Java；领英建议用英文岗位名。",
    },
    {
        "key": "backend", "label": "后端 / 服务端开发", "role_family": "后端/服务端",
        "aliases": ["后端", "后端开发", "后端开发工程师", "后端工程师", "后端研发", "服务端", "服务端开发",
                    "服务端工程师", "服务端研发", "backend", "backend engineer", "backend developer",
                    "back end", "back end developer", "server side engineer", "server side developer"],
        "tokens": ["后端"],
        "cn_queries": ["后端开发", "后端工程师", "服务端开发", "Java后端", "Python后端", "Go后端"],
        "en_queries": ["Backend Engineer", "Backend Developer", "Software Engineer Backend", "Server Side Developer"],
        "include": ["后端", "服务端", "Backend"],
        "exclude": ["前端", "Frontend"],
        "suggested_keyword": "后端",
        "note": "后端是宽泛方向，建议再叠加一门主语言（如 Java / Go / Python）以缩小噪声。",
    },
    {
        "key": "fullstack", "label": "全栈开发", "role_family": "全栈",
        "aliases": ["全栈", "全栈开发", "全栈开发工程师", "全栈工程师", "full stack", "fullstack", "full-stack",
                    "full stack engineer", "full stack developer", "full stack software engineer"],
        "tokens": ["全栈"],
        "cn_queries": ["全栈开发", "全栈工程师", "Java全栈", "Web全栈"],
        "en_queries": ["Full Stack Developer", "Full Stack Engineer", "Full Stack Software Engineer"],
        "include": ["全栈", "Full Stack"], "exclude": ["只前端", "只后端"],
        "suggested_keyword": "全栈",
        "note": "全栈岗位标题差异较大，建议同时看“Java 全栈 / AI 全栈 / Web 全栈”等组合词。",
    },
    {
        "key": "ai-fullstack", "label": "AI 全栈 / 应用开发", "role_family": "AI 应用/全栈",
        "aliases": ["ai全栈", "ai全栈工程师", "ai全栈开发", "ai全栈开发工程师", "ai应用开发", "ai应用工程师",
                    "ai应用开发工程师", "ai开发工程师", "ai开发", "ai工程师", "ai engineer", "ai full stack",
                    "ai full stack engineer", "ai application developer", "ai developer"],
        "tokens": ["AI", "全栈/应用开发"],
        "cn_queries": ["AI全栈", "AI应用开发", "AI工程师", "AI开发工程师", "AI全栈工程师"],
        "en_queries": ["AI Application Developer", "AI Agent Developer", "Generative AI Engineer", "AI Full Stack Engineer"],
        "include": ["AI", "人工智能", "大模型", "LLM", "Agent"],
        "exclude": ["产品经理", "销售", "运营", "纯算法研究", "芯片设计", "数据标注"],
        "suggested_keyword": "AI",
        "note": "AI 岗位噪声较多：建议标题同时含 AI/大模型/Agent 等信号与开发/工程/应用/全栈信号，再排除纯算法、产品、销售、芯片。",
    },
    {
        "key": "ai-agent", "label": "AI Agent / 大模型应用", "role_family": "AI 应用/Agent",
        "aliases": ["ai agent", "agent开发", "agent工程师", "agent开发工程师", "智能体", "智能体开发", "智能体开发工程师",
                    "大模型应用", "大模型应用开发", "大模型应用开发工程师", "大模型开发", "大模型开发工程师",
                    "llm应用", "llm开发", "rag", "大模型应用工程师", "ai agent developer", "llm application engineer",
                    "generative ai engineer", "rag engineer"],
        "tokens": ["AI", "Agent/大模型"],
        "cn_queries": ["AI Agent", "智能体开发", "大模型应用", "LLM应用", "RAG", "大模型开发"],
        "en_queries": ["AI Agent Developer", "LLM Application Engineer", "Generative AI Engineer", "AI Application Developer", "RAG Engineer"],
        "include": ["Agent", "智能体", "大模型", "LLM", "RAG", "Generative AI"],
        "exclude": ["销售", "产品经理", "纯学术研究"],
        "suggested_keyword": "AI",
        "note": "Agent / 大模型应用常以中英混写出现；建议中英文各搜一轮，并在 JD 里核对是否真正做应用开发。",
    },
    {
        "key": "algorithm", "label": "算法 / 机器学习 / 计算机视觉", "role_family": "AI/算法",
        "aliases": ["算法", "算法工程师", "算法开发", "算法开发工程师", "机器学习", "机器学习工程师", "深度学习",
                    "深度学习工程师", "推荐算法", "推荐算法工程师", "大模型算法", "大模型算法工程师", "nlp", "nlp工程师",
                    "nlp engineer", "计算机视觉", "计算机视觉工程师", "计算机视觉算法", "cv算法", "machine learning",
                    "machine learning engineer", "deep learning", "algorithm engineer", "ml engineer",
                    "computer vision", "computer vision engineer", "recommendation algorithm engineer"],
        "tokens": ["算法/机器学习"],
        "cn_queries": ["算法工程师", "机器学习工程师", "深度学习工程师", "推荐算法工程师", "大模型算法工程师", "NLP工程师", "计算机视觉工程师"],
        "en_queries": ["Machine Learning Engineer", "Algorithm Engineer", "Deep Learning Engineer", "Recommendation Algorithm Engineer",
                       "NLP Engineer", "Computer Vision Engineer"],
        "include": ["算法", "机器学习", "深度学习", "NLP", "CV", "大模型"], "exclude": [],
        "suggested_keyword": "算法",
        "note": "目标若是 AI 全栈/应用开发，算法岗会形成噪声；建议改用“AI应用开发 / AI全栈”等关键词。",
    },
    {
        "key": "data", "label": "数据 / 数据分析 / 数据工程", "role_family": "数据",
        "aliases": ["数据", "数据分析", "数据分析师", "数据开发", "数据开发工程师", "数据工程", "数据工程师", "数据科学",
                    "数据科学家", "data analyst", "data analysis", "data engineer", "data scientist", "data science",
                    "analytics engineer", "bi工程师", "business intelligence"],
        "tokens": ["数据"],
        "cn_queries": ["数据分析", "数据开发", "数据工程师", "数据科学", "BI工程师"],
        "en_queries": ["Data Analyst", "Data Engineer", "Data Scientist", "Analytics Engineer", "BI Engineer"],
        "include": ["数据", "Data", "BI", "Analytics"], "exclude": [],
        "suggested_keyword": "数据",
        "note": "数据分析、数据开发、数据科学是不同方向，建议结合目标岗位再缩小。",
    },
    {
        "key": "frontend", "label": "前端 / Web 开发", "role_family": "前端/客户端",
        "aliases": ["前端", "前端开发", "前端开发工程师", "前端工程师", "web前端", "web前端开发", "frontend",
                    "front end", "frontend engineer", "frontend developer", "web developer", "react开发", "vue开发"],
        "tokens": ["前端"],
        "cn_queries": ["前端开发", "前端工程师", "Web前端", "React开发", "Vue开发"],
        "en_queries": ["Frontend Developer", "Frontend Engineer", "Web Developer", "React Developer", "Vue Developer"],
        "include": ["前端", "Frontend", "React", "Vue", "Web"],
        "exclude": ["后端", "Backend"],
        "suggested_keyword": "前端",
        "note": "领英英文检索可补充 React / Vue / Web Developer 等说法。",
    },
    {
        "key": "test", "label": "测试 / 测试开发 / QA", "role_family": "测试/质量",
        "aliases": ["测试", "软件测试", "测试工程师", "测试开发", "测试开发工程师", "自动化测试", "自动化测试工程师",
                    "qa", "qe", "sdet", "test engineer", "software test engineer", "automation test engineer",
                    "quality engineer", "qa engineer"],
        "tokens": ["测试/质量"],
        "cn_queries": ["测试工程师", "软件测试", "测试开发", "自动化测试"],
        "en_queries": ["QA Engineer", "Software Test Engineer", "Automation Test Engineer", "SDET", "Quality Engineer"],
        "include": ["测试", "QA", "SDET", "Quality", "自动化"],
        "exclude": [],
        "suggested_keyword": "测试",
        "note": "测试开发 / 自动化测试通常薪资与要求高于手工测试，建议分开看。",
    },
    {
        "key": "devops", "label": "运维 / DevOps / SRE", "role_family": "运维/平台",
        "aliases": ["运维", "运维工程师", "运维开发", "devops", "devops engineer", "sre", "站点可靠性工程师",
                    "云原生", "云原生工程师", "平台工程", "平台工程师", "site reliability engineer", "cloud engineer",
                    "platform engineer"],
        "tokens": ["运维/DevOps"],
        "cn_queries": ["运维工程师", "DevOps", "SRE", "云原生工程师", "平台工程师", "运维开发"],
        "en_queries": ["DevOps Engineer", "Site Reliability Engineer", "Cloud Engineer", "Platform Engineer"],
        "include": ["运维", "DevOps", "SRE", "云原生", "平台工程"],
        "exclude": [],
        "suggested_keyword": "运维",
        "note": "DevOps / SRE / 平台工程在中文平台常分开命名；建议同时检索。",
    },
    {
        "key": "embedded", "label": "嵌入式 / 驱动 / 底层", "role_family": "嵌入式/底层",
        "aliases": ["嵌入式", "嵌入式开发", "嵌入式工程师", "嵌入式软件工程师", "驱动开发", "驱动工程师", "bsp",
                    "单片机", "单片机开发", "embedded", "embedded engineer", "embedded software engineer",
                    "firmware engineer", "driver developer", "bsp engineer"],
        "tokens": ["嵌入式/底层"],
        "cn_queries": ["嵌入式开发", "嵌入式软件工程师", "驱动开发", "BSP开发", "单片机开发"],
        "en_queries": ["Embedded Software Engineer", "Embedded Engineer", "Firmware Engineer", "BSP Engineer", "Driver Developer"],
        "include": ["嵌入式", "驱动", "BSP", "单片机", "固件", "Embedded", "Firmware"],
        "exclude": [],
        "suggested_keyword": "嵌入式",
        "note": "嵌入式方向差异大（MCU、Linux 驱动、BSP、固件），建议叠加具体技术栈。",
    },
    {
        "key": "product", "label": "产品经理", "role_family": "产品",
        "aliases": ["产品经理", "产品助理", "产品专员", "b端产品经理", "b端产品", "product manager", "product owner",
                    "associate product manager"],
        "tokens": ["产品经理"],
        "cn_queries": ["产品经理", "产品专员", "B端产品经理"],
        "en_queries": ["Product Manager", "Product Owner", "Associate Product Manager"],
        "include": ["产品经理", "Product Manager", "Product"], "exclude": [],
        "suggested_keyword": "产品经理",
        "note": "产品岗与研发岗的技能、薪资口径不同，建议作为单独项目分析。",
    },
    {
        "key": "software", "label": "通用软件开发", "role_family": "软件开发",
        "aliases": ["软件开发", "软件工程师", "软件开发工程师", "程序开发", "程序员", "software developer",
                    "software engineer", "software development engineer", "programmer"],
        "tokens": ["软件开发"],
        "cn_queries": ["软件开发", "软件开发工程师", "Java开发", "Python开发", "后端开发"],
        "en_queries": ["Software Engineer", "Software Developer", "Software Development Engineer"],
        "include": ["软件", "Software", "开发", "Engineer", "Developer"],
        "exclude": ["销售", "实施顾问", "产品经理"],
        "suggested_keyword": "软件开发",
        "note": "这是通用兜底方向，噪声较大；建议再叠加语言或细分方向（如 Java、AI 全栈）。",
    },
)

# 资历/招聘类型等修饰词：不单独决定搜索方向，但会拆成 token 提醒用户
QUALIFIER_TOKENS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("实习", ("实习", "intern", "internship")),
    ("校招", ("校招", "校园招聘", "graduate", "new grad")),
    ("应届", ("应届", "应届生", "entry level")),
    ("高级", ("高级", "senior", "sr.")),
    ("资深", ("资深", "lead", "experienced")),
    ("专家", ("专家", "expert", "principal", "staff")),
    ("架构师", ("架构师", "architect")),
)

MAX_QUERIES_PER_LANGUAGE = 12

# 已命中更具体方向时，不再叠加过宽的同义方向（避免 Java后端 → Go后端，AI全栈 → Web全栈 这类噪声）
SUBSUMES: dict[str, set[str]] = {
    "java": {"backend"},
    "ai-fullstack": {"fullstack"},
}


def _is_ascii_alias(alias: str) -> bool:
    return all(ord(ch) < 128 for ch in alias)


def _alias_pattern(alias: str) -> re.Pattern[str]:
    """英文/数字别名按词边界匹配，内部空格/连字符宽松；中文别名由调用方做子串匹配。"""
    low = alias.lower().strip()
    parts = [re.escape(p) for p in re.split(r"[\s-]+", low) if p]
    body = r"[\s-]*".join(parts)
    return re.compile(rf"(?<![a-z0-9]){body}(?![a-z0-9])")


def _match_alias(alias: str, raw: str, compact: str) -> bool:
    low = raw.lower()
    if _is_ascii_alias(alias):
        return bool(_alias_pattern(alias).search(low))
    # 中文或中英混合别名：去空白后做子串匹配，避免被输入中的空格拆开
    return alias.lower().replace(" ", "") in compact


def _dedupe(items: list[str], *, limit: int | None = None) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        text = str(item or "").strip()
        key = text.casefold()
        if not text or key in seen:
            continue
        seen.add(key)
        out.append(text)
        if limit and len(out) >= limit:
            break
    return out


def _fallback_tokens(raw: str) -> list[str]:
    """词典完全未命中时的轻量拆分：英文按词，中文按常见后缀切段。"""
    tokens: list[str] = []
    for word in re.findall(r"[A-Za-z][A-Za-z0-9+#.]*|[\u4e00-\u9fff]+", raw):
        if re.fullmatch(r"[\u4e00-\u9fff]+", word):
            suffix = ""
            for s in ("工程师", "开发工程师", "开发", "经理", "专家", "实习", "架构师"):
                if word.endswith(s) and len(word) > len(s):
                    suffix = s
                    tokens.append(word[: -len(s)])
                    tokens.append(s)
                    break
            if not suffix:
                tokens.append(word)
        else:
            tokens.append(word)
    return tokens


def expand_keyword(raw_keyword: str) -> dict[str, Any]:
    """把用户输入的岗位关键词规划成可直接使用的多平台搜索词。空输入抛 ValueError。"""
    raw = re.sub(r"\s+", " ", str(raw_keyword or "")).strip()
    if not raw:
        raise ValueError("请输入岗位关键词（例如：Java、AI全栈、AI Agent、Backend）")
    if len(raw) > 80:
        raise ValueError("岗位关键词过长（最多 80 个字符）")
    compact = raw.lower().replace(" ", "")
    matched: list[dict[str, Any]] = []
    for concept in CONCEPTS:
        hits = [a for a in concept["aliases"] if _match_alias(a, raw, compact)]
        if not hits:
            continue
        longest = max(hits, key=len)
        matched.append({**concept, "matched_alias": longest, "_match_len": len(longest)})
    # 更具体的短语（匹配更长）排在前面，决定 suggested_keyword 与查询词优先级
    matched.sort(key=lambda c: (-c["_match_len"], -len(c["label"])))
    specific: list[dict[str, Any]] = []
    for concept in matched:
        if any(concept["key"] in SUBSUMES.get(p["key"], set()) for p in specific):
            continue
        specific.append(concept)
    matched = specific[:3]
    for c in matched:
        c.pop("_match_len", None)

    tokens: list[str] = []
    for concept in matched:
        tokens.extend(concept["tokens"])
    low = raw.lower()
    for token, aliases in QUALIFIER_TOKENS:
        if any(_match_alias(a, raw, compact) or (not _is_ascii_alias(a) and a in low) for a in aliases):
            tokens.append(token)
    if not matched:
        tokens.extend(_fallback_tokens(raw))
    tokens = _dedupe(tokens)
    if not tokens:
        tokens = [raw]

    cn_queries: list[str] = []
    en_queries: list[str] = []
    include: list[str] = []
    exclude: list[str] = []
    notes: list[str] = []
    for concept in matched:
        cn_queries.extend(concept["cn_queries"])
        en_queries.extend(concept["en_queries"])
        include.extend(concept["include"])
        exclude.extend(concept["exclude"])
        if concept["note"] not in notes:
            notes.append(concept["note"])
    if matched:
        coverage = "dictionary"
        # 保留用户原始写法，确保至少能按原词检索
        cn_queries = _dedupe([raw] + cn_queries, limit=MAX_QUERIES_PER_LANGUAGE)
        en_queries = _dedupe([raw] + en_queries, limit=MAX_QUERIES_PER_LANGUAGE)
        suggested = str(matched[0]["suggested_keyword"])
    else:
        coverage = "fallback"
        cn_queries = _dedupe([raw])
        en_queries = _dedupe([raw])
        suggested = raw
        notes.append("词典尚未覆盖这个关键词：当前只按原词搜索，未自动翻译或扩展。可在关键词后补具体技术栈/岗位类型再试，或提交词库贡献。")
    notes.append("搜索词为离线词典规则生成，只覆盖常见岗位命名；实际结果以各平台公开页面为准。请遵守平台规则，不绕过登录、验证码或频率限制。")
    include = _dedupe(include)
    exclude = _dedupe(exclude)
    labels = [c["label"] for c in matched]
    role_families = _dedupe([c["role_family"] for c in matched])
    platforms = [
        {"key": "boss", "label": "BOSS 直聘", "language": "zh", "queries": cn_queries,
         "note": "可通过本产品的通用 JSON 导入使用 BOSS 岗位数据（如第三方求职舱导出）；本产品不内置 BOSS 登录/直连采集。"},
        {"key": "liepin", "label": "猎聘", "language": "zh", "queries": cn_queries, "note": "中文关键词优先；猎聘匿名/猎头岗位较多，详情受平台策略限制时保留列表级。"},
        {"key": "maimai", "label": "脉脉", "language": "zh", "queries": cn_queries, "note": "脉脉列表匿名比例较高，建议标题筛选并保留原始来源。"},
        {"key": "linkedin", "label": "领英", "language": "en", "queries": en_queries, "note": "领英建议用英文岗位名；中文岗位也可用原词，但英文命中外企更充分。"},
    ]
    return {
        "input": raw,
        "tokens": tokens,
        "matched": [
            {"key": c["key"], "label": c["label"], "role_family": c["role_family"],
             "matched_alias": c["matched_alias"], "tokens": c["tokens"], "note": c["note"]}
            for c in matched
        ],
        "matched_labels": labels,
        "role_families": role_families,
        "coverage": coverage,
        "coverage_label": "词典命中" if matched else "仅原词兜底",
        "suggested_keyword": suggested,
        "queries": {"cn": cn_queries, "en": en_queries},
        "platforms": platforms,
        "include_signals": include,
        "exclude_signals": exclude,
        "notes": notes,
    }
