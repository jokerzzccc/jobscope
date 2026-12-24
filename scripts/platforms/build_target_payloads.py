"""把多平台列表原始数据筛成 Java / AI 全栈两个可导入 JobScope 的岗位数组。

只做列表级筛选（不补 JD）：
- 猎聘/脉脉/领英：匿名/猎头遮挡雇主的岗位保留在岗位样本中，公司列统一记为“匿名/猎头岗位（平台）”；不计入公司榜与官网核验；
- Java：标题包含独立词 Java；
- AI：标题同时具备 AI/大模型/Agent 等信号 + 研发/工程/应用等开发信号，排除产品/销售/设计/纯算法等噪声；
- 已有的 BOSS「软件开发·成都」真实样本中，标题符合条件的岗位也并入（不重抓 BOSS）。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from job_scope.db import Store  # noqa: E402
from job_scope.normalize import ANONYMOUS_COMPANY_PREFIX  # noqa: E402

PLAT_DIR = ROOT / "data" / "imports" / "platforms"
PLATFORM_LABELS = {"liepin": "猎聘", "maimai": "脉脉", "linkedin": "领英"}
JAVA_RE = re.compile(r"(?<![a-z])java(?![a-z])", re.I)
AI_SIGNAL_RE = re.compile(
    r"(?<![a-z])ai(?![a-z])|人工智能|artificial\s+intelligence|大模型|agent|智能体|llm|aigc|rag|"
    r"生成式|机器学习|深度学习|pytorch|tensorflow|多模态|推理引擎|智能应用",
    re.I,
)
AI_DEV_RE = re.compile(
    r"开发|研发|工程师|engineer|developer|全栈|full[-\s]?stack|应用|application|backend|后端|"
    r"frontend|前端|平台|platform|架构|architect|software|软件|程序|实习|intern|算法工程|"
    r"智能体|agent|运维|测试",
    re.I,
)
AI_EXCLUDE_RE = re.compile(
    r"产品经理|产品总监|产品专家|产品运营|产品管理|产品与用户|运营|市场|销售|售前|解决方案|"
    r"设计师|设计|原画|策划|导演|动画|视频|剪辑|标注|客服|客户成功|客户服务|商务|渠道|招聘|猎头|"
    r"顾问|fde|训练师|训练平台|数据科学家|data\s+scientist|项目经理|管理培训|管培生|商务总监|"
    r"商务合伙人|投资|财务|法务|客户经理|检验|验证工程师|验证专家|设计工程师|硬件|电气|结构|"
    r"封装|射频|模拟ic|物理设计|芯片设计|soc设计|soc架构|ic设计|layout|dft|fpga|工艺|质量|采购|"
    r"供应链|解决方案专家|解决方案经理|产品实习|内容运营|社区运营|用户运营|增长运营|"
    r"manager|product|sales|marketing|designer|recruiter|consultant|"
    # 进一步收紧到“AI 应用/全栈开发”：去掉偏底层硬件、推理基础设施、纯算法研究与数据平台岗位
    r"存储|gpu|npu|算子|编译器|推理引擎|高性能|高速接口|多模态|预训练|数据算法|ai算法|算法工程师|算法专家|"
    r"算法研究员|科研|研究|research|scientist|训练平台|数据平台|数据基础设施|数据工程|数据架构|"
    r"芯片|硬件|嵌入式|sdk|soc|ic设计|fpga|功耗|封装|射频|模拟|dft|验证|验证工程师",
    re.I,
)


def is_ai_dev_title(title: str) -> bool:
    t = (title or "").strip()
    if not t:
        return False
    if AI_EXCLUDE_RE.search(t):
        return False
    if not AI_SIGNAL_RE.search(t):
        return False
    return bool(AI_DEV_RE.search(t))


def is_java_title(title: str) -> bool:
    return bool(JAVA_RE.search(title or ""))


JAVA_QUERY_HINTS = {"Java", "Java Developer", "Java Backend Engineer", "Java Full Stack"}
AI_QUERY_HINTS = {"AI Application Developer", "AI Agent Developer", "Generative AI Engineer", "AI Full Stack Engineer"}
_LINKEDIN_GENERIC_JAVA_RE = re.compile(
    r"software\s+(?:engineer|developer)|full[-\s]?stack|back[-\s]?end|application\s+developer|"
    r"consultant\s+developer|development\s+engineer",
    re.I,
)
_LINKEDIN_JAVA_EXCLUDE_RE = re.compile(
    r"\b(?:qa|quality|test(?:er|ing)?|data\s+engineer|data\s+engineering|php|python|kernel|bsp|"
    r"sailpoint|automation|android|ios|front[-\s]?end|flutter|devops|sre|sales|product)\b|测试",
    re.I,
)


def is_linkedin_java_relevant(j: dict[str, Any]) -> bool:
    """领英按英文 Java 岗位名检索；标题没写 Java 的通名开发岗位（Software Engineer/Full Stack 等）作为相关命中保留。

    仍排除测试/数据工程/PHP/Python/内核/前端等明显不是本次 Java 后端/全栈目标的标题。
    """
    title = j.get("title") or ""
    if is_java_title(title):
        return True
    if not (set(j.get("searchKeywords") or []) & JAVA_QUERY_HINTS):
        return False
    return bool(_LINKEDIN_GENERIC_JAVA_RE.search(title)) and not bool(_LINKEDIN_JAVA_EXCLUDE_RE.search(title))


def is_linkedin_ai_relevant(j: dict[str, Any]) -> bool:
    title = j.get("title") or ""
    if is_ai_dev_title(title):
        return True
    if not (set(j.get("searchKeywords") or []) & AI_QUERY_HINTS):
        return False
    # 英文 AI 全栈检索也会命中少量不带 AI 字样的 Full Stack Engineer；作为相关命中保留，不算核心。
    return bool(re.search(r"full[-\s]?stack", title, re.I)) and not bool(AI_EXCLUDE_RE.search(title))


def _valid(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [j for j in raw if isinstance(j, dict) and j.get("title") and j.get("company")]


def _prepare(j: dict[str, Any]) -> dict[str, Any]:
    """匿名/猎头遮挡雇主的岗位保留下来，但公司列用统一的占位名，不冒充具体雇主。"""
    jj = dict(j)
    if jj.get("companyAnonymous"):
        jj["maskedCompany"] = jj.get("company") or ""
        jj["company"] = f"{ANONYMOUS_COMPANY_PREFIX}（{PLATFORM_LABELS.get(jj.get('source'), '其他平台')}）"
    jj["targetTrack"] = ""
    return jj


def _source_breakdown(jobs: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter(j.get("source") or "other" for j in jobs))


def _old_boss_payloads(store: Store) -> list[dict[str, Any]]:
    """从已导入的 BOSS 真实样本（软件开发·成都）转出兼容 payload；不改旧项目。"""
    project = None
    for p in store.list_projects():
        if not p.get("is_demo") and "真实样本" in p.get("name", "") and "软件开发" in p.get("keyword", ""):
            project = p
            break
    if not project:
        return []
    out: list[dict[str, Any]] = []
    for j in store.iter_jobs(project["id"]):
        out.append({
            "source": "boss", "externalId": j.get("external_id") or "", "title": j["title"], "company": j["company"],
            "salary": j.get("salary_raw") or "", "location": j.get("location") or "", "experience": j.get("experience") or "未注明",
            "degree": j.get("degree") or "未注明", "companyScale": j.get("company_scale") or "未注明",
            "companyStage": j.get("company_stage") or "未注明", "industry": j.get("industry") or "未注明",
            "skills": j.get("skills") or [], "welfare": j.get("welfare") or [], "description": j.get("description") or "",
            "sourceUrl": j.get("source_url") or "", "firstSeen": j.get("source_first_seen") or "", "lastSeen": j.get("source_last_seen") or "",
            "isNew": bool(j.get("source_is_new")), "companyAnonymous": False, "detailLevel": "detail" if j.get("description") else "list",
        })
    return out


def main() -> int:
    store = Store()
    try:
        boss = _old_boss_payloads(store)
    finally:
        store.close()
    liepin = _valid(json.loads((PLAT_DIR / "liepin_raw.json").read_text(encoding="utf-8")))
    maimai = _valid(json.loads((PLAT_DIR / "maimai_raw.json").read_text(encoding="utf-8")))
    linkedin = _valid(json.loads((PLAT_DIR / "linkedin_raw.json").read_text(encoding="utf-8")))
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    meta: dict[str, Any] = {"generated_at": now, "projects": {}, "rules": {
        "java": "标题含独立词 Java；英文/数字按词边界不区分大小写。",
        "ai": "标题同时含 AI/大模型/Agent/智能体/LLM 等信号和开发/工程/应用/全栈等词；排除产品、销售、设计、纯算法、芯片硬件等；",
        "scope": "仅列表级字段；不含 JD 文本；猎聘/脉脉匿名或某公司岗位以“匿名/猎头岗位（平台）”占位保留，计入岗位统计但不计入公司榜与官网核验。",
    }}
    out: dict[str, Any] = {}
    for key, title_pred in [("java", is_java_title), ("ai", is_ai_dev_title)]:
        pool: list[dict[str, Any]] = []
        for platform_name, items in [("liepin", liepin), ("maimai", maimai), ("linkedin", linkedin)]:
            for j in items:
                if platform_name == "linkedin":
                    keep = is_linkedin_java_relevant(j) if key == "java" else is_linkedin_ai_relevant(j)
                else:
                    keep = title_pred(j.get("title") or "")
                if keep:
                    jj = _prepare(j)
                    jj["targetTrack"] = key
                    pool.append(jj)
        for j in boss:
            if title_pred(j.get("title") or ""):
                jj = dict(j)
                jj["targetTrack"] = key
                pool.append(jj)
        # 同平台同外部 ID 去重；跨平台不强行合并（可能同一岗位多渠道发布）
        seen: set[tuple[str, str]] = set()
        deduped: list[dict[str, Any]] = []
        for j in pool:
            k = (j.get("source") or "other", str(j.get("externalId") or j.get("sourceUrl") or j.get("title")))
            if k in seen:
                continue
            seen.add(k)
            deduped.append(j)
        # 按来源 + 标题排序，便于检查
        order = {"boss": 0, "liepin": 1, "maimai": 2, "linkedin": 3}
        deduped.sort(key=lambda j: (order.get(j.get("source") or "other", 9), j.get("title") or "", j.get("company") or ""))
        out[key] = deduped
        meta["projects"][key] = {
            "count": len(deduped), "by_source": _source_breakdown(deduped),
            "anonymous_count": sum(1 for j in deduped if j.get("companyAnonymous")),
            "named_count": sum(1 for j in deduped if not j.get("companyAnonymous")),
            "pool_by_source": {"liepin": len(liepin), "maimai": len(maimai), "linkedin": len(linkedin), "boss": len(boss)},
            "sample_titles": [j["title"] for j in deduped[:15]],
        }
        (PLAT_DIR / f"{key}_payload.json").write_text(json.dumps(deduped, ensure_ascii=False, indent=2), encoding="utf-8")
    (PLAT_DIR / "target_payload_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2)[:5000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
