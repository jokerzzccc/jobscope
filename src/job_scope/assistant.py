"""AI 求职调研助手：把一句自然语言需求规划成多平台检索与调研计划。

默认使用本地确定性规划（词典 + 规则，不联网、不需要 API Key）。
若用户显式配置 OpenAI 兼容模型，则只把用户输入的检索需求发送给该模型用于增强规划；
不发送数据库、Cookie、简历或任何本地采集数据。密钥只从环境变量读取，不写入日志/数据库。
"""
from __future__ import annotations

import copy
import json
import os
import re
import urllib.request
from typing import Any

from .keywords import expand_keyword

CITY_ALIASES: tuple[tuple[str, str], ...] = (
    ("成都", "成都"), ("chengdu", "成都"), ("北京", "北京"), ("beijing", "北京"), ("上海", "上海"),
    ("shanghai", "上海"), ("深圳", "深圳"), ("shenzhen", "深圳"), ("广州", "广州"), ("guangzhou", "广州"),
    ("杭州", "杭州"), ("hangzhou", "杭州"), ("南京", "南京"), ("nanjing", "南京"), ("武汉", "武汉"),
    ("wuhan", "武汉"), ("苏州", "苏州"), ("suzhou", "苏州"), ("西安", "西安"), ("重庆", "重庆"),
    ("厦门", "厦门"), ("青岛", "青岛"), ("天津", "天津"), ("长沙", "长沙"), ("合肥", "合肥"),
    ("香港", "香港"), ("hong kong", "香港"), ("新加坡", "新加坡"), ("singapore", "新加坡"),
)

PREFERENCE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("外企优先", ("外企", "外资", "foreign", "mnc")),
    ("官网直招优先", ("官网", "直招", "官方招聘", "career site", "official career")),
    ("远程可选", ("远程", "remote", "居家")),
    ("实习/校招", ("实习", "校招", "应届", "intern", "graduate", "new grad")),
)


def _find_city(text: str) -> str | None:
    low = text.lower()
    for alias, city in CITY_ALIASES:
        if re.search(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", low) if alias.isascii() else alias in low:
            return city
    return None


def _find_salary_floor_k(text: str) -> float | int | None:
    # 20K以上 / 20k+ / 20-30K / 月薪 2 万以上
    m = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*[kK千]\s*(?:以上|及以上|\+|起|[-~至到]\s*\d)", text)
    if m:
        v = float(m.group(1))
        return int(v) if v.is_integer() else v
    m = re.search(r"(?:月薪|月收入|薪资)\s*(\d+(?:\.\d+)?)\s*万", text)
    if m:
        v = float(m.group(1)) * 10
        return int(v) if v.is_integer() else v
    return None


def _local_summary(raw: str, city: str | None, salary: float | int | None,
                   preferences: list[str], expanded: dict[str, Any]) -> str:
    parts = []
    if city:
        parts.append(f"目标城市：{city}")
    if expanded.get("matched_labels"):
        parts.append("识别方向：" + "、".join(expanded["matched_labels"]))
    parts.append("拆词：" + " / ".join(expanded["tokens"][:10]))
    if salary is not None:
        parts.append(f"薪资下限：{salary}K")
    if preferences:
        parts.append("偏好：" + "、".join(preferences))
    return "已把你的描述整理成检索计划。" + "；".join(parts) + "。"


def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(text[start:end + 1])
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def _llm_enhance(raw: str, baseline: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """可选 OpenAI-compatible Chat Completions 增强；未配置或失败时返回原结果。"""
    base_url = str(os.environ.get("JOB_SCOPE_LLM_BASE_URL") or "").strip()
    api_key = str(os.environ.get("JOB_SCOPE_LLM_API_KEY") or "").strip()
    model = str(os.environ.get("JOB_SCOPE_LLM_MODEL") or "").strip()
    if not (base_url and api_key and model):
        return baseline, None
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"
    system = (
        "你是 JobScope（岗位调研台）的 AI 求职调研规划助手。根据用户的岗位需求，输出严格 JSON，不要 Markdown。"
        "只做岗位检索规划，不承诺投递或面试，不编造薪资/公司数据。"
        "JSON 字段：summary(中文一句话)；city(字符串或null)；salary_floor_k(数字或null)；"
        "keywords(拆出的关键词数组)；cn_queries(猎聘/脉脉/BOSS 中文搜索词数组)；en_queries(领英英文搜索词数组)；"
        "exclude_signals(标题噪声词数组)；notes(备注数组)。每个数组最多 12 项，每项最多 40 字。"
    )
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": raw},
        ],
    }
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:  # noqa: S310 - 用户显式配置的模型地址
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        extra = _extract_json_object(str(content or ""))
        if not extra:
            return baseline, "LLM 返回格式无法解析，已回退本地规划器。"
    except Exception as exc:  # noqa: BLE001 - 可选增强失败不能阻断本地工具
        return baseline, f"LLM 增强暂不可用（{type(exc).__name__}），已回退本地规划器。"

    merged = copy.deepcopy(baseline)

    def _str_list(v: Any, max_items: int = 12) -> list[str]:
        if not isinstance(v, list):
            return []
        out: list[str] = []
        seen: set[str] = set()
        for x in v:
            s = str(x or "").strip()[:80]
            if s and s.casefold() not in seen:
                seen.add(s.casefold())
                out.append(s)
            if len(out) >= max_items:
                break
        return out

    if isinstance(extra.get("summary"), str) and extra["summary"].strip():
        merged["summary"] = extra["summary"].strip()[:400]
    if not merged.get("city") and isinstance(extra.get("city"), str) and extra["city"].strip():
        merged["city"] = extra["city"].strip()[:30]
    if merged.get("salary_floor_k") is None and isinstance(extra.get("salary_floor_k"), (int, float)):
        merged["salary_floor_k"] = extra["salary_floor_k"]
    keywords = _str_list(extra.get("keywords"))
    cn = _str_list(extra.get("cn_queries"))
    en = _str_list(extra.get("en_queries"))
    exclusions = _str_list(extra.get("exclude_signals"), 8)
    notes = _str_list(extra.get("notes"), 6)
    merged["tokens"] = list(dict.fromkeys(merged.get("tokens", []) + keywords))
    for item in cn:
        if item.casefold() not in {x.casefold() for x in merged["queries"]["cn"]}:
            merged["queries"]["cn"].append(item)
    for item in en:
        if item.casefold() not in {x.casefold() for x in merged["queries"]["en"]}:
            merged["queries"]["en"].append(item)
    merged["queries"]["cn"] = merged["queries"]["cn"][:16]
    merged["queries"]["en"] = merged["queries"]["en"][:16]
    for p in merged.get("platforms", []):
        p["queries"] = merged["queries"]["cn"] if p.get("language") == "zh" else merged["queries"]["en"]
    merged["exclude_signals"] = list(dict.fromkeys(merged.get("exclude_signals", []) + exclusions))
    merged["notes"] = merged.get("notes", []) + notes
    merged["provider"] = "llm"
    merged["provider_label"] = "LLM 增强（OpenAI 兼容接口）"
    return merged, None


def plan_search(query: str) -> dict[str, Any]:
    """把自然语言岗位需求规划成：意图 + 拆词 + 平台中英文搜索词 + 执行步骤。"""
    raw = re.sub(r"\s+", " ", str(query or "")).strip()
    if not raw:
        raise ValueError("请输入你的岗位需求，例如：帮我在成都找 20K 以上的 AI 全栈岗位，外企优先")
    if len(raw) > 300:
        raise ValueError("描述过长（最多 300 个字符）；请精简为城市、方向、薪资和偏好")
    expanded = expand_keyword(raw)
    # 助手输入通常是整句自然语言：若已命中词库，平台搜索词里去掉整句原文，只保留拆出的岗位词组
    if expanded.get("coverage") == "dictionary":
        for lang in ("cn", "en"):
            cleaned = [q for q in expanded["queries"][lang] if q.strip().casefold() != raw.casefold()]
            if cleaned:
                expanded["queries"][lang] = cleaned
        for p in expanded.get("platforms", []):
            p["queries"] = expanded["queries"]["cn"] if p.get("language") == "zh" else expanded["queries"]["en"]
    # 对较长自然语言，避免把整句当作一个关键词；优先用命中的词库方向生成查询
    city = _find_city(raw)
    salary = _find_salary_floor_k(raw)
    preferences = [label for label, aliases in PREFERENCE_RULES if any(a in raw.lower() for a in aliases)]
    summary = _local_summary(raw, city, salary, preferences, expanded)
    baseline: dict[str, Any] = {
        "query": raw,
        "intent": {"city": city, "salary_floor_k": salary, "preferences": preferences,
                   "seniority": [t for t in expanded["tokens"] if t in {"实习", "校招", "应届", "高级", "资深", "专家", "架构师"}]},
        "tokens": expanded["tokens"],
        "matched": expanded["matched"],
        "matched_labels": expanded["matched_labels"],
        "role_families": expanded["role_families"],
        "coverage": expanded["coverage"],
        "coverage_label": expanded["coverage_label"],
        "suggested_keyword": expanded["suggested_keyword"],
        "queries": expanded["queries"],
        "platforms": expanded["platforms"],
        "include_signals": expanded["include_signals"],
        "exclude_signals": expanded["exclude_signals"],
        "notes": expanded["notes"],
        "summary": summary,
        "provider": "local-rules",
        "provider_label": "本地规划器（离线词典/规则）",
        "ai_enhanced": False,
    }
    baseline, llm_note = _llm_enhance(raw, baseline)
    if baseline.get("provider") == "llm":
        baseline["ai_enhanced"] = True
    if llm_note:
        baseline["notes"] = list(baseline.get("notes", [])) + [llm_note]
    baseline["steps"] = [
        {"step": 1, "title": "确认拆词与方向", "detail": "拆词：" + " / ".join(baseline["tokens"]) +
         "；建议项目核心关键词：" + str(baseline.get("suggested_keyword") or "")},
        {"step": 2, "title": "到各平台检索", "detail": "猎聘/脉脉/BOSS 用中文搜索词；领英用英文搜索词。只使用公开页面或你本人授权的登录会话。"},
        {"step": 3, "title": "导入并筛选样本", "detail": "把合法采集的岗位 JSON 导入 JobScope；按城市/方向/关键词/薪资查看画像。"
         + (f"可重点看 {city}。" if city else "") + (f"薪资下限 {salary}K 可在样本中对照筛选。" if salary is not None else "")},
        {"step": 4, "title": "分析并产出", "detail": "查看看板的总览、岗位样本、公司分析、官网核验，再生成 Markdown/Excel/CSV/JSON 报告。"},
    ]
    return baseline
