"""岗位字段归一化：薪资解析、方向归类、地点/公司名清洗、技能抽取。"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Iterable


def now_iso() -> str:
    """带时区的 ISO 时间（使用系统本地时区，当前环境为 Asia/Shanghai）。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    # 展示文本用 NFC：保留中文全角标点（，。、（））的原始可读性；仅在匹配/薪资解析时做 NFKC。
    s = unicodedata.normalize("NFC", str(value)).replace("\u3000", " ")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in s.split("\n")]
    return "\n".join(line for line in lines if line).strip()


def one_line(value: Any) -> str:
    return re.sub(r"\s+", " ", clean_text(value)).strip()


def normalize_list(value: Any, *, max_items: int = 40) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = re.split(r"[|,，、;；/\n]+", value)
    if not isinstance(value, (list, tuple, set)):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in value:
        s = one_line(item)
        if not s or len(s) > 40:
            continue
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
        if len(out) >= max_items:
            break
    return out


def normalize_company(name: Any) -> str:
    s = unicodedata.normalize("NFKC", str(name or "")).strip()
    s = s.replace("（", "(").replace("）", ")")
    s = re.sub(r"\s+", "", s)
    return s.lower()


def split_location(raw: Any) -> tuple[str, str]:
    """把求职舱的 '成都·武侯区' 拆成 (成都, 武侯区)，不做行政区划猜测。"""
    s = one_line(raw)
    if not s:
        return "", ""
    parts = re.split(r"[·•|/]|(?<=市)-|-(?=.)", s, maxsplit=1)
    city = parts[0].strip()
    district = parts[1].strip() if len(parts) > 1 else ""
    for suffix in ("市",):
        if city.endswith(suffix) and len(city) > 2:
            city = city[: -len(suffix)]
    return city, district


# ---------------- 薪资解析 ----------------

_SALARY_RANGE_RE = re.compile(
    r"(?<!\d)(\d+(?:\.\d+)?)\s*(k|千|万|元)?\s*(?:-|~|—|–|至|到)\s*(\d+(?:\.\d+)?)\s*(k|千|万|元)?",
    re.IGNORECASE,
)
_SALARY_SINGLE_RE = re.compile(r"(?<!\d)(\d+(?:\.\d+)?)\s*(k|千|万|元)?", re.IGNORECASE)


def _monthly_k(number: float, unit: str) -> float:
    if unit in ("k", "千"):
        return number
    if unit == "万":
        return number * 10.0
    if unit == "元":
        return number / 1000.0
    return number


def parse_salary(raw: Any) -> dict[str, Any]:
    """解析常见中文薪资文案。

    返回字段：status / min_k / max_k / mid_k / months / annual_k。
    - 只把明确可换算成月薪的文案计入统计；日薪、时薪、面议、无法解析均保留原文但不计入。
    - 月薪单位 K 为千元/月；mid_k = (min_k + max_k) / 2。
    - 有 N 薪时 annual_k = mid_k * N；年薪文案按 /12 折算月薪。
    """
    text = unicodedata.normalize("NFKC", str(raw or "")).strip()
    result: dict[str, Any] = {
        "status": "missing", "min_k": None, "max_k": None, "mid_k": None,
        "months": None, "annual_k": None,
    }
    if not text:
        return result
    if "面议" in text or "薪资面谈" in text:
        result["status"] = "negotiable"
        return result
    if re.search(r"(?:/|每)\s*(?:天|日|小时|时|周)\b", text) or re.search(r"元\s*[/每]?\s*(?:天|日|小时|时)", text):
        result["status"] = "daily_hourly"
        return result

    compact = text.replace(",", "").replace("，", "").replace(" ", "")
    months_match = re.search(r"[·•]?(\d{1,2})薪", compact)
    months: int | None = None
    if months_match:
        m = int(months_match.group(1))
        if 1 <= m <= 24:
            months = m
    annual = bool(re.search(r"年薪|年包|/\s*年|每年", compact))
    main = re.sub(r"年薪|年包", "", compact)
    main = re.sub(r"[·•]?\d{1,2}薪", "", main)
    main = re.sub(r"/(?:月|年)", "", main)

    rm = _SALARY_RANGE_RE.search(main)
    if rm:
        n1, u1, n2, u2 = rm.group(1), rm.group(2), rm.group(3), rm.group(4)
        default_unit = u2 or u1 or ("万" if "万" in main else "元" if "元" in main else "k")
        low = float(n1)
        high = float(n2)
        low_k = _monthly_k(low, (u1 or default_unit).lower())
        high_k = _monthly_k(high, (u2 or default_unit).lower())
    else:
        sm = _SALARY_SINGLE_RE.search(main)
        if not sm:
            result["status"] = "unparsed"
            return result
        low = high = float(sm.group(1))
        unit = (sm.group(2) or ("万" if "万" in main else "元" if "元" in main else "k")).lower()
        low_k = high_k = _monthly_k(low, unit)

    if annual:
        low_k /= 12.0
        high_k /= 12.0
        months = months or 12
    if high_k < low_k:
        low_k, high_k = high_k, low_k
    mid_k = round((low_k + high_k) / 2.0, 2)
    low_k = round(low_k, 2)
    high_k = round(high_k, 2)
    if low_k <= 0.2 or high_k <= 0 or high_k > 1000 or mid_k <= 0.2:
        result["status"] = "unparsed"
        return result
    result.update({
        "status": "ok",
        "min_k": low_k,
        "max_k": high_k,
        "mid_k": mid_k,
        "months": months,
        "annual_k": round(mid_k * months, 2) if months else None,
    })
    return result


def salary_band(mid_k: float | None) -> str:
    if mid_k is None:
        return "未知"
    if mid_k < 15:
        return "15K以下"
    if mid_k < 25:
        return "15–25K"
    if mid_k < 35:
        return "25–35K"
    if mid_k < 50:
        return "35–50K"
    return "50K以上"


SALARY_BANDS = ["15K以下", "15–25K", "25–35K", "35–50K", "50K以上"]
ROLE_ORDER = [
    "后端/服务端", "前端/客户端", "全栈", "测试/质量", "AI/算法", "数据开发",
    "嵌入式/系统", "运维/安全", "软件开发（通用）", "其他研发/技术", "非研发/其他",
]

_NON_DEV_TERMS = (
    "销售", "商务", "市场", "运营", "采购", "关务", "供应链", "计划工程师",
    "人力资源", "人事", "行政", "会计", "法务", "客服", "视觉设计", "平面设计",
    "美术", "产品经理", "项目经理", "项目管理", "品质", "工艺", "硬件", "结构工程师",
    "光学", "镀膜", "散热", "声学", "射频", "天线", "材料", "化工", "机械", "电气",
    "电子工程师", "文案", "编辑", "翻译", "教师", "讲师", "招聘", "投资",
    "风控", "整机", "PQE", "IE工程师", "生产", "制造", "质量工程", "质量管理", "绘图",
)

_ROLE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("AI/算法", ("算法", "机器学习", "深度学习", "大模型", "llm", "推荐系统", "推荐算法", "nlp",
                "自然语言", "计算机视觉", "视觉算法", "语音算法", "多模态", "模型训练", "模型推理",
                "ai工程师", "ai开发", "ai应用", "agent开发", "人工智能", "推理加速", "感知算法")),
    ("嵌入式/系统", ("嵌入式", "驱动开发", "驱动工程师", "固件", "单片机", "stm32", "linux内核",
                   "操作系统", "bsp", "底层开发", "音视频开发", "内核开发", "系统软件")),
    ("测试/质量", ("测试开发", "软件测试", "自动化测试", "测试工程师", "功能测试", "性能测试",
                   "接口测试", "游戏测试", "app测试", "sdet", "qa工程师", "质量保证", "测试专家")),
    ("数据开发", ("数据开发", "数据工程", "数据平台", "大数据开发", "大数据工程师", "数仓",
                "数据仓库", "数据架构", "etl", "数据科学", "数据分析", "数据研发", "数据治理")),
    ("运维/安全", ("运维", "sre", "devops", "云原生", "网络安全", "信息安全", "安全工程师",
                 "安全研发", "系统管理员", "网络工程师", "dba", "数据库管理员", "k8s", "kubernetes")),
    ("前端/客户端", ("前端", "web开发", "h5开发", "react", "vue", "angular", "小程序", "客户端",
                   "android", "ios", "鸿蒙", "harmonyos", "flutter", "uni-app", "移动端开发",
                   "游戏客户端", "桌面端开发")),
    ("全栈", ("全栈",)),
    ("后端/服务端", ("后端", "服务端", "java开发", "java工程师", "php开发", "python开发", "golang",
                   "go开发", "go工程师", "c++开发", "c#开发", ".net开发", "node.js", "node开发",
                   "spring", "微服务", "分布式系统", "后台开发", "架构师", "系统架构", "中间件",
                   "基础架构", "平台研发", "基础设施研发", "服务端研发", "后端研发")),
]


def classify_role(title: Any, description: Any = "") -> str:
    """把岗位标题归到细分方向。规则透明、可调整；描述仅在标题无信号时作补充。"""
    raw_title = one_line(title)
    t = raw_title.lower().replace(" ", "")
    if not t:
        return "非研发/其他"
    if any(term.lower() in t for term in _NON_DEV_TERMS):
        # 例如“软件产品经理”仍是产品岗，不当作研发；但“研发项目经理”暂归非研发。
        return "非研发/其他"
    java_token = re.search(r"(?<![a-z])java(?![a-z])", t, flags=re.I)
    for label, terms in _ROLE_RULES:
        if any(term.lower() in t for term in terms) or (label == "后端/服务端" and java_token):
            return label
    if re.search(
        r"(?<![a-z])(ai|llm|agent|aigc|rag)(?![a-z])|artificialintelligence|人工智能|大模型|智能体|"
        r"机器学习|深度学习|生成式|多模态",
        raw_title.lower(), flags=re.I,
    ):
        return "AI/算法"
    if "软件开发" in t or "软件研发" in t or "软件工程师" in t:
        return "软件开发（通用）"
    if any(term in t for term in ("开发工程师", "研发工程师", "开发实习生", "研发实习生", "程序员",
                                  "研发专家", "技术专家", "软件开发", "技术研发", "研发人员")):
        return "其他研发/技术"
    raw_lower = raw_title.lower()
    if re.search(r"(?<![a-z])(engineer|developer|software|programmer|intern)(?![a-z])", raw_lower):
        if re.search(r"(?<![a-z])(ai|llm|agent|aigc)(?![a-z])|artificial intelligence|machine learning", raw_lower):
            return "AI/算法"
        return "其他研发/技术"
    # 标题没有明确方向时，用描述里的强信号做谨慎补充（仅针对研发类词）。
    d = one_line(description).lower()
    for label, terms in _ROLE_RULES[:4]:
        if any(term.lower() in d for term in terms):
            return label
    if any(term in d for term in ("软件开发", "软件研发", "后端开发", "前端开发", "代码开发", "编程")) and any(
        term in t for term in ("工程师", "研发", "技术", "开发", "专家")
    ):
        return "其他研发/技术"
    return "非研发/其他"


def hit_type(title: Any, keyword: Any = "软件开发") -> str:
    """标题包含项目目标关键词（默认“软件开发”）记为核心命中，其余导入岗位为相关命中。

    对英文/数字词做词边界判断，避免把 JavaScript 当成 Java、把 BAI 当成 AI；
    中文关键词按子串匹配。“AI”等大写词统一忽略大小写。
    """
    text = one_line(title)
    kw = one_line(keyword) or "软件开发"
    pattern = re.escape(kw)
    if kw[0].isascii() and kw[0].isalnum():
        pattern = r"(?<![a-z0-9])" + pattern
    if kw[-1].isascii() and kw[-1].isalnum():
        pattern = pattern + r"(?![a-z0-9])"
    return "core" if re.search(pattern, text, flags=re.I) else "related"


def normalize_degree(value: Any) -> str:
    """把各平台的学历写法收敛到可筛选的档位（保留原意的最低学历）。"""
    s = one_line(value)
    if not s:
        return "未注明"
    if s in ("不限", "学历不限", "无要求", "无学历要求"):
        return "学历不限"
    for label in ("博士", "硕士", "本科", "大专", "中专", "高中"):
        if label in s:
            return label
    return s


ANONYMOUS_COMPANY_PREFIX = "匿名/猎头岗位"


def is_anonymous_company(name: Any) -> bool:
    """招聘平台/猎头未披露最终雇主的岗位使用统一占位公司名，不视为真实招聘公司。"""
    return one_line(name).startswith(ANONYMOUS_COMPANY_PREFIX)


SKILL_TERMS = [
    "Java", "Spring Boot", "Spring Cloud", "Spring", "MyBatis", "MySQL", "Oracle", "SQL Server",
    "PostgreSQL", "Redis", "MongoDB", "Kafka", "RabbitMQ", "Elasticsearch", "Linux", "Docker",
    "Kubernetes", "K8s", "微服务", "分布式", "高并发", "多线程", "JVM", "Python", "Go", "Golang",
    "C++", "C#", ".NET", "C语言", "JavaScript", "TypeScript", "Node.js", "Vue", "React", "Angular",
    "HTML", "CSS", "小程序", "Flutter", "Android", "iOS", "鸿蒙", "Swift", "Kotlin", "Uni-app",
    "PHP", "Rust", "Linux内核", "驱动开发", "嵌入式", "STM32", "RTOS", "ARM", "DSP", "FPGA",
    "人工智能", "机器学习", "深度学习", "大模型", "LLM", "NLP", "计算机视觉", "PyTorch", "TensorFlow",
    "RAG", "LangChain", "Agent", "多模态", "数据分析", "数据开发", "大数据", "Spark", "Flink",
    "Hadoop", "Hive", "数仓", "ETL", "BI", "Tableau", "Power BI", "测试开发", "自动化测试",
    "性能测试", "接口测试", "Selenium", "JMeter", "Appium", "DevOps", "CI/CD", "Jenkins", "Git",
    "云原生", "AWS", "阿里云", "腾讯云", "网络安全", "信息安全", "Nginx", "TCP/IP", "HTTP",
]


def extract_skills(existing: Any, title: Any, description: Any) -> list[str]:
    skills = normalize_list(existing)
    if skills:
        return skills
    text = f"{one_line(title)}\n{clean_text(description)}"
    lower = text.lower()
    found: list[str] = []
    for term in SKILL_TERMS:
        if term.lower() in lower:
            found.append(term)
    return found[:20]


def to_iso_dateish(value: Any) -> str:
    """保留来源时间字符串；能解析 ISO 的规范化为带时区格式，否则原样返回。"""
    s = one_line(value)
    if not s:
        return ""
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat(timespec="seconds")
    except Exception:
        return s


def safe_json_list(raw_json: Any) -> list[str]:
    import json
    try:
        v = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
        return normalize_list(v)
    except Exception:
        return []
