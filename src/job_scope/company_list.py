"""招聘企业名单：按企业规模排序，标注企业性质与依据。

名单直接来自当前项目已导入的岗位样本；“企业性质”来自 ownership.py 的公开依据表，
查不到的公司保留“待核实”。外部公开线索（例如用户点名希望看到的友邦）单独存放，
不混入样本统计。
"""
from __future__ import annotations

import csv
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .analysis import salary_stats
from .config import get_paths
from .db import Store
from .normalize import now_iso
from .ownership import (
    EXTERNAL_LEADS, GROUP_ORDER, is_foreign_related, ownership_for,
    ownership_source_text,
)
from .normalize import is_anonymous_company
from .report import STATUS_LABELS, _safe_cell, _style_header

SIZE_BUCKET_ORDER = {
    "10000人以上": 10000,
    "1000-9999人": 1000,
    "500-999人": 500,
    "100-499人": 100,
    "20-99人": 20,
    "0-20人": 0,
}

MAIN_HEADERS = [
    "序号", "企业名称", "性质大类", "企业性质", "企业规模（BOSS）", "规模排序值",
    "行业", "融资阶段", "样本岗位数", "样本岗位", "Java相关岗位（样本）",
    "AI/大模型信号岗位（样本）", "月薪中位（n）", "官网核验状态", "性质依据", "依据链接", "置信度",
]
MAIN_WIDTHS = [6, 34, 14, 28, 16, 11, 24, 16, 11, 58, 17, 20, 17, 22, 78, 66, 30]
MAIN_KEYS = [
    "seq", "company", "ownership_group_label", "ownership_label", "size", "size_rank",
    "industry", "stage", "job_count", "titles_text", "java_jobs", "ai_jobs",
    "salary_text", "official_label", "ownership_basis", "ownership_links", "ownership_confidence",
]

_JAVA_RE = re.compile(r"(?<![a-z])java(?![a-z])", re.I)
_AI_RE = re.compile(
    r"(?<![a-z])ai(?![a-z])|人工智能|大模型|生成式|aigc|llm|rag|(?<![a-z])agent(?![a-z])|"
    r"机器学习|深度学习|pytorch|tensorflow|多模态|智能体",
    re.I,
)


def _size_rank(scale: Any) -> int:
    text = str(scale or "").strip().replace(",", "")
    if text in SIZE_BUCKET_ORDER:
        return SIZE_BUCKET_ORDER[text]
    m = re.search(r"(\d+)", text)
    return int(m.group(1)) if m else -1


def _first_nonempty(values: list[Any], default: str = "未注明") -> str:
    for v in values:
        s = str(v or "").strip()
        if s and s != "未注明":
            return s
    return default


def _uniq_keep_order(values: list[Any]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for v in values:
        s = str(v or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _job_signal(job: dict[str, Any]) -> tuple[bool, bool]:
    text = "\n".join([
        str(job.get("title") or ""),
        " ".join(str(x) for x in (job.get("skills") or [])),
        str(job.get("description") or ""),
    ])
    return bool(_JAVA_RE.search(text)), bool(_AI_RE.search(text))


def _ownership_group_label(group: str) -> str:
    if group in ("foreign", "jv", "hmt"):
        return "外企/合资"
    if group == "domestic":
        return "国内企业"
    return "待核实"


def build_company_list_rows(store: Store, project_id: str) -> list[dict[str, Any]]:
    jobs = store.iter_jobs(project_id)
    sources = {s["company_norm"]: s for s in store.list_official_sources(project_id)}
    by_company: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for j in jobs:
        if is_anonymous_company(j.get("company")):
            continue
        by_company[j["company_norm"]].append(j)
    rows: list[dict[str, Any]] = []
    for norm, group in by_company.items():
        # iter_jobs 按来源最近可见时间降序；第一条作为展示名，保持同名归并结果稳定。
        company = _first_nonempty([j.get("company") for j in group], default=norm)
        ownership = ownership_for(company)
        scales = Counter(str(j.get("company_scale") or "未注明") for j in group)
        size = scales.most_common(1)[0][0] if scales else "未注明"
        industries = _uniq_keep_order([j.get("industry") for j in group])
        stages = _uniq_keep_order([j.get("company_stage") for j in group])
        titles = _uniq_keep_order([j.get("title") for j in group])
        java_jobs = sum(1 for j in group if _job_signal(j)[0])
        ai_jobs = sum(1 for j in group if _job_signal(j)[1])
        sal = salary_stats(group)
        src = sources.get(norm)
        official_label = STATUS_LABELS.get((src or {}).get("status") or "unregistered", "未登记官方入口")
        rows.append({
            "company": company,
            "company_norm": norm,
            "ownership_key": ownership.get("key", ""),
            "ownership_group": ownership.get("group", "unknown"),
            "ownership_group_label": _ownership_group_label(ownership.get("group", "unknown")),
            "ownership_label": ownership.get("label") or "待核实",
            "ownership_basis": ownership.get("basis") or "",
            "ownership_links": ownership_source_text(ownership),
            "ownership_confidence": ownership.get("confidence") or "",
            "size": size,
            "size_rank": _size_rank(size),
            "industry": " / ".join(industries) or "未注明",
            "stage": " / ".join(stages) or "未注明",
            "job_count": len(group),
            "titles": titles,
            "titles_text": "；".join(titles),
            "java_jobs": java_jobs,
            "ai_jobs": ai_jobs,
            "salary_text": (f"{sal['median_k']}K（n={sal['n']}）" if sal["median_k"] is not None else "—"),
            "official_status": (src or {}).get("status") or "unregistered",
            "official_label": official_label,
            "careers_url": (src or {}).get("careers_url") or "",
        })
    rows.sort(key=lambda r: (
        -r["size_rank"],
        GROUP_ORDER.get(r["ownership_group"], 2),
        -r["job_count"],
        r["company"],
    ))
    for i, r in enumerate(rows, 1):
        r["seq"] = i
    return rows


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    group_counts = Counter(r["ownership_group"] for r in rows)
    return {
        "companies": len(rows),
        "jobs": sum(r["job_count"] for r in rows),
        "foreign": group_counts.get("foreign", 0),
        "jv": group_counts.get("jv", 0),
        "hmt": group_counts.get("hmt", 0),
        "foreign_related": sum(1 for r in rows if r["ownership_group"] in ("foreign", "jv", "hmt")),
        "domestic": group_counts.get("domestic", 0),
        "unknown": group_counts.get("unknown", 0),
        "external_leads": len(EXTERNAL_LEADS),
    }


def _fmt_rank_value(v: int) -> str:
    if v is None or v < 0:
        return "—"
    return f"{v}+" if v >= 10000 else str(v)


def _write_table_sheet(ws, title: str, subtitle: str, rows: list[dict[str, Any]], *, empty_text: str = "本组暂无企业。") -> None:
    ws["A1"] = title
    ws["A1"].font = Font(size=16, bold=True, color="0D5C55")
    ws["A2"] = subtitle
    ws["A2"].font = Font(size=10, color="5B6B67")
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(MAIN_HEADERS))
    ws.row_dimensions[2].height = 34
    for ci, h in enumerate(MAIN_HEADERS, 1):
        ws.cell(row=4, column=ci, value=h)
    _style_header(ws, 4, len(MAIN_HEADERS))
    if not rows:
        ws.cell(row=5, column=1, value=empty_text)
        return
    r = 5
    for row in rows:
        for ci, key in enumerate(MAIN_KEYS, 1):
            val = row.get(key)
            if key == "size_rank":
                val = _fmt_rank_value(int(val))
            cell = ws.cell(row=r, column=ci, value=_safe_cell(val))
            if isinstance(val, str) and (len(val) > 25 or "\n" in val):
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            if ci == 1:
                cell.alignment = Alignment(horizontal="center", vertical="top")
        r += 1
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(MAIN_HEADERS))}{r - 1}"
    for i, w in enumerate(MAIN_WIDTHS, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build_company_list_workbook(project: dict[str, Any], rows: list[dict[str, Any]], generated_at: str, sample_note: str) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "全部企业"
    summary = _summary(rows)
    subtitle = (
        f"生成时间：{generated_at}　｜　样本：{sample_note}　｜　"
        f"排序：企业规模档降序 → 外企/合资优先 → 样本岗位数降序 → 企业名称。"
        "规模来自 BOSS 企业页（企业自报），不是工商登记人数；“+”表示人数下限。"
    )
    _write_table_sheet(ws, f"{project['name']} · 招聘企业名单（按企业规模排序）", subtitle, rows)

    ws_foreign = wb.create_sheet("外企与合资")
    _write_table_sheet(
        ws_foreign, "外企 / 中外合资相关企业（按企业规模排序）",
        "共 {} 家：外企 {} 家、中外合资 {} 家。企业性质按公开依据表人工/资料核实；查不到的主体不会强行归类。".format(
            summary["foreign_related"], summary["foreign"], summary["jv"]),
        [r for r in rows if r["ownership_group"] in ("foreign", "jv", "hmt")],
        empty_text="当前样本没有已核实的外企/合资企业。",
    )
    ws_domestic = wb.create_sheet("国内企业")
    _write_table_sheet(
        ws_domestic, "国内企业（按企业规模排序）",
        "共 {} 家。含官网/公开信息可核实或第三方企业信息摘要可支持的国内企业；“AI/大模型信号”只是描述/技能标签关键词命中，不等于岗位一定是 AI 全栈。".format(summary["domestic"]),
        [r for r in rows if r["ownership_group"] == "domestic"],
    )
    ws_unknown = wb.create_sheet("待核实")
    _write_table_sheet(
        ws_unknown, "企业性质待核实（按企业规模排序）",
        "共 {} 家。没有可靠公开依据确认其企业性质，因此保留待核实，不按名称猜测。".format(summary["unknown"]),
        [r for r in rows if r["ownership_group"] == "unknown"],
        empty_text="当前样本没有待核实企业。",
    )

    # 外部线索独立成表，不混入样本统计。
    ws_leads = wb.create_sheet("补充线索")
    ws_leads["A1"] = "补充外企线索（不属于本次 BOSS 样本，未计入上方企业数与岗位数）"
    ws_leads["A1"].font = Font(size=14, bold=True, color="0D5C55")
    ws_leads["A2"] = "单独满足“友邦之类的外企”查看需求；来自第三方公开岗位聚合页，当前在招状态与企业规模需到官方渠道复核。"
    ws_leads["A2"].font = Font(size=10, color="5B6B67")
    lead_headers = ["企业", "性质", "企业规模", "岗位线索", "地点/要求", "来源", "来源更新时间", "说明"]
    for ci, h in enumerate(lead_headers, 1):
        ws_leads.cell(row=4, column=ci, value=h)
    _style_header(ws_leads, 4, len(lead_headers))
    for ri, lead in enumerate(EXTERNAL_LEADS, 5):
        job = (lead.get("jobs") or [{}])[0]
        values = [
            lead["company"], lead["ownership_label"], lead["size"],
            job.get("title", "") + (" / " + job.get("salary", "") if job.get("salary") else ""),
            " · ".join(x for x in [job.get("location"), job.get("experience"), job.get("degree")] if x),
            f"{lead['source_name']}\n{lead['source_url']}",
            lead.get("source_updated", ""),
            lead.get("caveat", ""),
        ]
        for ci, v in enumerate(values, 1):
            cell = ws_leads.cell(row=ri, column=ci, value=_safe_cell(v))
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws_leads.row_dimensions[ri].height = 66
    for i, w in enumerate([26, 24, 22, 30, 26, 50, 30, 72], 1):
        ws_leads.column_dimensions[get_column_letter(i)].width = w

    # 口径与来源
    ws_notes = wb.create_sheet("口径与来源")
    ws_notes["A1"] = "口径、排序规则与性质依据"
    ws_notes["A1"].font = Font(size=15, bold=True, color="0D5C55")
    notes = [
        ("数据来源", "BOSS 直聘岗位，经求职舱导出 JSON 后导入 JobScope；本轮真实样本仅 1 页（15 条岗位、14 家公司），不代表成都全量招聘市场。"),
        ("名单口径", "仅统计当前样本中出现的招聘公司；同一原始公司名算一家。来源截断的「万宝盛华企业管理...」与「万宝盛华」分别列出，不猜测合并。"),
        ("排序口径", "按 BOSS 企业规模档的人数下限降序（10000+ → 1000–9999 → 500–999 → 100–499 → 20–99 → 0–20 → 未注明）；同规模档先外资/合资、再样本岗位数降序、再企业名称。"),
        ("企业规模", "来自 BOSS 企业页快照（企业自行填写），不等于工商登记参保人数。标记“+”为人数下限；0–20 人表示规模档下限。"),
        ("性质口径", "“外企/合资”大类包含外企、中外合资与港澳台企业；“企业性质”列给出细分。所有结论只按可核实的公开依据或第三方工商摘要；查不到即“待核实”，不按名字猜。"),
        ("Java/AI 信号", "Java 相关岗位：岗位标题/技能/描述包含独立词 java；AI/大模型信号：命中 ai、人工智能、大模型、生成式、AIGC、LLM、RAG、Agent、机器学习、深度学习、PyTorch、TensorFlow、多模态、智能体等关键词。只是筛选辅助，不等于已确认岗位是 Java 开发或 AI 全栈。"),
        ("补充线索", "「补充线索」表中的友邦人寿不属于本次 BOSS 样本，未混入样本统计；来源为第三方岗位聚合页且更新时间较早，需复核。"),
        ("样本限制", "仅 1 页真实 BOSS 样本；包含外包/OD/中小公司；本次样本中已核实的“外企/合资”仅少数几家，不能用来代表成都外企全景。若需更完整名单，需继续扩页、改用 Java / AI 全栈关键词并接入其它平台。"),
    ]
    r = 3
    for k, v in notes:
        ws_notes.cell(row=r, column=1, value=k).font = Font(bold=True)
        ws_notes.cell(row=r, column=2, value=v).alignment = Alignment(wrap_text=True, vertical="top")
        ws_notes.row_dimensions[r].height = 48 if len(v) < 90 else 64
        r += 1
    r += 1
    ws_notes.cell(row=r, column=1, value="各企业性质依据与来源").font = Font(bold=True, size=12)
    r += 1
    for ci, h in enumerate(["企业", "性质", "性质依据", "依据链接"], 1):
        ws_notes.cell(row=r, column=ci, value=h)
    _style_header(ws_notes, r, 4)
    r += 1
    for row in rows:
        vals = [row["company"], row["ownership_label"], row["ownership_basis"], row["ownership_links"] or "—"]
        for ci, v in enumerate(vals, 1):
            cell = ws_notes.cell(row=r, column=ci, value=_safe_cell(v))
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws_notes.row_dimensions[r].height = 50
        r += 1
    ws_notes.column_dimensions["A"].width = 26
    ws_notes.column_dimensions["B"].width = 26
    ws_notes.column_dimensions["C"].width = 86
    ws_notes.column_dimensions["D"].width = 72
    return wb


def _main_table_rows(rows: list[dict[str, Any]]) -> list[list[Any]]:
    out = []
    for row in rows:
        out.append([
            row["seq"], row["company"], row["ownership_group_label"], row["ownership_label"],
            row["size"], _fmt_rank_value(row["size_rank"]), row["job_count"], row["industry"],
            row["titles_text"], row["java_jobs"], row["ai_jobs"], row["salary_text"],
            row["ownership_basis"], row["ownership_links"] or "—",
        ])
    return out


def build_company_list_markdown(project: dict[str, Any], rows: list[dict[str, Any]],
                                generated_at: str, summary: dict[str, Any], sample_note: str) -> str:
    def cell(v: Any) -> str:
        return str("" if v is None else v).replace("|", "\\|").replace("\n", " ").strip()

    def table(headers: list[str], body: list[list[Any]]) -> list[str]:
        out = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        out += ["| " + " | ".join(cell(v) for v in r) + " |" for r in body]
        return out

    lines: list[str] = []
    lines.append(f"# {project['city']} · {project['keyword']}相关招聘企业名单（按企业规模排序）")
    lines.append("")
    lines.append(f"> 生成时间：{generated_at}　｜　数据源：{sample_note}")
    lines.append(">")
    lines.append("> **范围提醒：这是当前已导入的 BOSS 真实样本（1 页，15 条岗位）中出现的 14 家招聘企业，不是成都全量企业榜，也不能代表各公司的总招聘规模。**")
    lines.append("")
    lines.append("## 一、名单摘要")
    lines.append("")
    lines.append(f"- 样本企业 **{summary['companies']}** 家：外企/合资 **{summary['foreign_related']}** 家（外企 {summary['foreign']}、中外合资 {summary['jv']}），国内企业 **{summary['domestic']}** 家，待核实 **{summary['unknown']}** 家。")
    lines.append(f"- 排序：企业规模档降序 → 同档内先外企/合资、再样本岗位数降序、再企业名称。企业规模来自 BOSS 企业页自报，不是工商登记人数。")
    lines.append("- “Java/AI 信号”只按岗位标题、技能标签与描述中的关键词命中，用于辅助筛选，不能当作岗位方向已确认。")
    lines.append("- “补充线索”中的友邦不属于本次样本，单独列出，不计入以上统计。")
    lines.append("")
    lines.append("## 二、完整名单（按企业规模排序）")
    lines.append("")
    lines += table(
        ["序号", "企业名称", "性质大类", "企业性质", "企业规模（BOSS）", "样本岗位数", "行业", "样本岗位"],
        [[r["seq"], r["company"], r["ownership_group_label"], r["ownership_label"], r["size"], r["job_count"], r["industry"], r["titles_text"]] for r in rows],
    )
    lines.append("")
    lines.append("## 三、外企 / 中外合资背景企业")
    lines.append("")
    f_rows = [r for r in rows if r["ownership_group"] in ("foreign", "jv", "hmt")]
    if not f_rows:
        lines.append("当前样本没有已核实的外企/合资企业。")
    for r in f_rows:
        lines.append(f"### {r['company']}（{r['ownership_label']}）")
        lines.append("")
        lines.append(f"- 规模（BOSS）：{r['size']}；行业：{r['industry']}；样本岗位：{r['titles_text']}（{r['job_count']} 条）")
        lines.append(f"- Java 信号岗位：{r['java_jobs']}；AI/大模型信号岗位：{r['ai_jobs']}")
        lines.append(f"- 性质依据：{r['ownership_basis']}（{r['ownership_confidence']}）")
        if r["ownership_links"]:
            lines.append("- 来源：" + "；".join(f"[{u}]({u})" for u in r["ownership_links"].split(" ; ") if u))
        lines.append("")
    lines.append("## 四、国内企业")
    lines.append("")
    d_rows = [r for r in rows if r["ownership_group"] == "domestic"]
    lines.append("、".join(f"{r['company']}（{r['size']}）" for r in d_rows) + "。" if d_rows else "无。")
    lines.append("")
    lines.append("## 五、待核实")
    lines.append("")
    u_rows = [r for r in rows if r["ownership_group"] == "unknown"]
    if not u_rows:
        lines.append("当前样本没有待核实企业。")
    for r in u_rows:
        lines.append(f"- **{r['company']}**（{r['size']}，{r['industry']}）：{r['ownership_basis']}")
    lines.append("")
    lines.append("## 六、补充线索：友邦（不属于本次 BOSS 样本）")
    lines.append("")
    for lead in EXTERNAL_LEADS:
        job = (lead.get("jobs") or [{}])[0]
        lines.append(f"- **{lead['company']}**（{lead['ownership_label']}，规模：{lead['size']}）")
        lines.append(f"  - 公开岗位线索：{job.get('title', '—')}，{job.get('salary', '—')}，{job.get('location', '—')}，{job.get('experience', '—')}，{job.get('degree', '—')}；方向：{lead.get('target_related', '—')}")
        lines.append(f"  - 来源：{lead.get('source_name', '')}（{lead.get('source_updated', '')}）[{lead.get('source_url', '')}]({lead.get('source_url', '')})")
        lines.append(f"  - 注意：{lead.get('caveat', '')}")
    lines.append("")
    lines.append("## 七、口径与限制")
    lines.append("")
    lines.append("- **不是全量名单**：本轮真实样本只抓了求职舱 1 页，15 条岗位/14 家公司；要继续扩大名单，需要继续扩页、改用 Java / AI 全栈关键词，并接入其它平台。")
    lines.append("- **公司名截断**：「万宝盛华企业管理...」按来源原文单独统计，未与「万宝盛华」合并；两者性质均按万宝盛华品牌依据标注，但完整工商主体需复核。")
    lines.append("- **外企认定**：友邦等按公开资料属外资/外资集团；万宝盛华按外资人力资源集团归入“外企（美资背景）”，其境内招聘主体与股权以营业执照为准；外企德科按官网声明为中外合资，单列不并入外企或国内。")
    lines.append("- **待核实**：零界汽车公开搜索出现同名个体户，无法确认招聘主体性质，保留待核实。其他未出现的未登记企业不在这份名单里。")
    lines.append("- **官网数据**：本次真实样本的 BOSS 企业以中小/外包/OD 公司为主；官网自动读取仅命中华为（已确认入口待适配），不代表这些公司没有官网招聘。")
    lines.append("- 数据来源：`data/imports/软件开发_成都_20261221.json`（本人登录 BOSS、求职舱导出）。官网/工商/公开报道来源见 Excel「口径与来源」表与企业性质依据链接。")
    lines.append("")
    return "\n".join(lines)


def _file_info(path: Path, output_dir: Path) -> dict[str, Any]:
    rel = path.relative_to(output_dir).as_posix()
    return {
        "name": path.name,
        "relative_path": rel,
        "bytes": path.stat().st_size,
        "download_url": f"/api/download?path={rel}",
    }


def generate_company_list(store: Store, project_id: str) -> dict[str, Any]:
    paths = get_paths()
    lists_dir = paths.output_dir / "lists"
    lists_dir.mkdir(parents=True, exist_ok=True)
    project = store.get_project(project_id)
    if not project:
        raise KeyError("项目不存在")
    rows = build_company_list_rows(store, project_id)
    summary = _summary(rows)
    generated_at = now_iso()
    safe = re.sub(r'[\\/:*?"<>|\s]+', "_", f"{project['keyword']}_{project['city']}").strip("_") or "岗位调研"
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    base = f"招聘企业名单_{safe}_{stamp}_{uuid.uuid4().hex[:4]}"
    sample_note = (
        f"BOSS 直聘（求职舱导出）；项目：{project['name']}；样本 {len(store.iter_jobs(project_id))} 条岗位、"
        f"{summary['companies']} 家公司；仅 1 页真实 BOSS 样本（2026-12-21），非成都全量。"
    )
    xlsx_path = lists_dir / f"{base}.xlsx"
    csv_path = lists_dir / f"{base}.csv"
    md_path = lists_dir / f"{base}.md"

    wb = build_company_list_workbook(project, rows, generated_at, sample_note)
    wb.save(xlsx_path)

    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(MAIN_HEADERS)
        for row in rows:
            w.writerow([_safe_cell(v) for v in [row[k] for k in MAIN_KEYS]])

    md_path.write_text(
        build_company_list_markdown(project, rows, generated_at, summary, sample_note),
        encoding="utf-8-sig",
    )

    return {
        "generated_at": generated_at,
        "project_id": project_id,
        "files": {
            "excel": _file_info(xlsx_path, paths.output_dir),
            "csv": _file_info(csv_path, paths.output_dir),
            "markdown": _file_info(md_path, paths.output_dir),
        },
        "summary": summary,
    }
