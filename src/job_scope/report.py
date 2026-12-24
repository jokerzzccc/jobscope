"""调研报告与数据导出：Markdown / Excel / CSV / JSON。"""
from __future__ import annotations

import csv
import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .analysis import (
    build_companies, build_official_payload, build_overview, source_label, source_summary,
)
from .config import get_paths
from .db import Store
from .normalize import now_iso

STATUS_LABELS = {
    "readable": "已读取 · 有匹配",
    "no_match": "可读取 · 暂无匹配",
    "entry_found": "已确认入口 · 待适配",
    "pending": "已登记 · 待读取",
    "error": "读取失败",
    "unregistered": "未登记官方入口",
}
HIT_LABELS = {"core": "核心命中", "related": "相关命中"}
SALARY_STATUS_LABELS = {
    "ok": "可解析", "missing": "未提供", "negotiable": "面议",
    "daily_hourly": "日薪/时薪（不计月薪）", "unparsed": "无法可靠解析",
}
_ILLEGAL_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")


def _md_cell(value: Any) -> str:
    s = "" if value is None else str(value)
    return s.replace("|", "\\|").replace("\n", " ").strip()


def _md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    out = ["| " + " | ".join(_md_cell(h) for h in headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        out.append("| " + " | ".join(_md_cell(c) for c in row) + " |")
    return out


def _safe_cell(value: Any) -> Any:
    """避免外部文本被表格软件当作公式执行。"""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def _brief(text: Any, limit: int = 500) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s if len(s) <= limit else s[: limit - 1] + "…"


def _filename_base(keyword: str, city: str) -> str:
    safe = re.sub(r'[\\/:*?"<>|\s]+', "_", f"{keyword}_{city}").strip("_") or "岗位调研"
    ts = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    return f"{safe}_{ts}_{uuid.uuid4().hex[:4]}"


def _job_table_rows(jobs: list[dict[str, Any]]) -> list[list[Any]]:
    rows = []
    for i, j in enumerate(jobs, 1):
        rows.append([
            i, j["title"], j["company"], HIT_LABELS.get(j.get("hit_type") or "", j.get("hit_type") or ""),
            j.get("role") or "", j.get("salary_raw") or "", j.get("salary_min_k"), j.get("salary_max_k"),
            j.get("salary_mid_k"), j.get("salary_months"), j.get("salary_annual_k"),
            j.get("experience") or "", j.get("degree") or "", j.get("city") or "", j.get("location") or "",
            j.get("industry") or "", j.get("company_scale") or "", j.get("company_stage") or "",
            "、".join(j.get("skills") or []), "、".join(j.get("welfare") or []),
            j.get("source_first_seen") or "", j.get("source_last_seen") or "",
            j.get("source_url") or "", "示例数据" if j.get("is_demo") else source_label(j.get("source")),
            _brief(j.get("description"), 500),
        ])
    return rows


JOB_HEADERS = [
    "序号", "岗位标题", "公司", "命中类型", "细分方向", "月薪原文", "月薪下限K", "月薪上限K",
    "月薪中点K", "月薪月数", "年薪参考K", "经验", "学历", "城市", "地点", "行业", "公司规模",
    "公司阶段", "技能", "福利", "来源首次见", "来源最近见", "原文链接", "数据性质", "职位描述摘要",
]


def build_markdown(overview: dict[str, Any], companies: list[dict[str, Any]],
                   official: dict[str, Any], jobs: list[dict[str, Any]], generated_at: str) -> str:
    project = overview["project"]
    sample = overview["sample"]
    sal = overview["salary"]
    osrc = official["summary"]
    lines: list[str] = []
    lines.append(f"# {project['name']} · 岗位调研报告")
    lines.append("")
    lines.append(f"> 生成时间：{generated_at}　｜　岗位数据源：{source_summary(jobs)}　｜　官网数据：企业官方公开招聘渠道")
    lines.append("")
    demo = sample.get("demo_jobs", 0) > 0 or project.get("is_demo")
    if demo:
        lines.append("> **示例数据提示：当前项目包含示例/演示数据，仅用于展示产品功能，不代表真实招聘市场，请勿据此投递或做判断。**")
        lines.append("")
    lines.append("## 一、核心结论")
    lines.append("")
    if sample["jobs"] == 0:
        lines.append("- 当前项目暂无岗位样本，请先导入岗位 JSON（求职舱、猎聘、脉脉、领英等列表导出）。")
    else:
        lines.append(f"- 本次共纳入 **{sample['jobs']}** 条去重岗位样本，覆盖 **{sample['companies']}** 家招聘公司；其中核心命中（标题含“{project.get('keyword', '软件开发')}”）**{sample['core']}** 条，相关命中 **{sample['related']}** 条。")
        if sample.get("anonymous_jobs"):
            lines.append(f"- 其中 **{sample['anonymous_jobs']}** 条为匿名/猎头岗位（平台或猎头未披露最终雇主）：计入岗位数、薪资与技能统计，但不计入招聘公司数、公司榜与官网核验，因此只作岗位市场参考，不能归到具体公司名下。")
        if overview["roles"]:
            top_roles = "、".join(f"{r['label']}（{r['count']} 条，{r['percentage']}%）" for r in overview["roles"][:3])
            lines.append(f"- 样本量最多的细分方向：{top_roles}。")
        if sal["n"]:
            lines.append(f"- 可解析月薪样本 **{sal['n']}** 条（覆盖率 {sal['coverage']}%），月薪区间中点中位数 **{sal['median_k']}K**，P25–P75 约 **{sal['p25_k']}K–{sal['p75_k']}K**。薪资仅反映有明确薪资文案的样本。")
        else:
            lines.append("- 没有可可靠解析的月薪样本，本报告不计算薪资中位数。")
        if overview["experiences"]:
            e = overview["experiences"][:2]
            lines.append("- 经验要求以 " + "、".join(f"“{x['label']}”（{x['percentage']}%）" for x in e) + " 为主；学历要求以 " + "、".join(f"“{x['label']}”" for x in overview["degrees"][:2]) + " 为主。")
        if overview["skills"]:
            lines.append("- 样本中高频出现的技能：" + "、".join(f"{s['label']}（{s['count']}）" for s in overview["skills"][:5]) + "。")
        if companies:
            lines.append("- 样本岗位数最多公司：" + "、".join(f"{c['company']}（{c['job_count']} 条）" for c in companies[:3]) + "。")
        lines.append(f"- 官网核验：已读取 **{osrc['readable'] + osrc['no_match']}** 家；其中官网相关在招岗位匹配 **{osrc['matched_jobs_total']}** 个；另有 **{osrc['entry_found']}** 家已确认官方入口但自动读取待适配，**{osrc['unregistered']}** 家未登记入口。")
    lines.append("")
    lines.append("## 二、样本范围与口径")
    lines.append("")
    lines += _md_table(
        ["项目", "内容"],
        [
            ["项目名称", project["name"]], ["关键词", project["keyword"]], ["目标城市", project["city"]],
            ["岗位样本数", sample["jobs"]], ["招聘公司数", sample["companies"]],
            ["核心命中 / 相关命中", f"{sample['core']} / {sample['related']}"],
            ["岗位详情（JD）覆盖", f"{sample['detail_coverage']}%（{sample['detail_jobs']} / {sample['jobs']}）"],
            ["最近导入", f"{sample['last_import_at'] or '—'}（{sample['last_import_filename'] or '—'}）"],
            ["岗位数据来源", source_summary(jobs)],
        ],
    )
    lines.append("")
    lines.append("- **岗位数量**：只代表本次导入并去重后的样本，不代表任何单一平台或全市场岗位总量。")
    lines.append(f"- **核心/相关命中**：标题包含项目目标关键词“{project.get('keyword', '软件开发')}”的岗位记为核心命中；其余导入岗位记为相关命中，可分别筛选。")
    lines.append("- **细分方向**：按岗位标题规则归类（后端/服务端、前端/客户端、测试、算法、数据、嵌入式等）；归类是分析工具，不是平台官方分类。")
    lines.append("- **薪资**：只统计能可靠换算成月薪的文案；日薪/时薪/面议/无法解析的不参与中位数。")
    lines.append("- **官网岗位**：仅取官方公开页面/接口中位于目标城市且属于软件研发相关方向的在招岗位，与岗位样本分开列示，不直接相加。")
    lines.append("")
    lines.append("## 三、岗位数量与招聘结构")
    lines.append("")
    lines.append("### 3.1 细分方向分布")
    lines.append("")
    lines += _md_table(["细分方向", "岗位数", "占样本比例"], [[r["label"], r["count"], f"{r['percentage']}%"] for r in overview["roles"]] or [["暂无数据", "", ""]])
    lines.append("")
    lines.append("### 3.2 经验与学历要求")
    lines.append("")
    lines.append("**经验要求**")
    lines.append("")
    lines += _md_table(["经验要求", "岗位数", "占比"], [[r["label"], r["count"], f"{r['percentage']}%"] for r in overview["experiences"]] or [["暂无数据", "", ""]])
    lines.append("")
    lines.append("**学历要求**")
    lines.append("")
    lines += _md_table(["学历要求", "岗位数", "占比"], [[r["label"], r["count"], f"{r['percentage']}%"] for r in overview["degrees"]] or [["暂无数据", "", ""]])
    lines.append("")
    lines.append("### 3.3 薪资区间与高频技能")
    lines.append("")
    sd = overview["salary_distribution"]
    lines.append(f"可解析月薪样本 {sd['known']} 条；另有 {sd['unknown']} 条未提供、面议或无法可靠换算，未计入。")
    lines.append("")
    lines += _md_table(["月薪区间（按区间中点）", "岗位数", "占可解析样本"], [[b["label"], b["count"], f"{b['percentage']}%"] for b in sd["bands"]])
    lines.append("")
    if overview["skills"]:
        lines += _md_table(["高频技能", "提及岗位数", "占全部样本"], [[s["label"], s["count"], f"{s['percentage']}%"] for s in overview["skills"]])
    else:
        lines.append("导入岗位暂未包含可统计的技能标签。")
    lines.append("")
    lines.append("## 四、公司分析")
    lines.append("")
    if not companies:
        lines.append("暂无公司样本。")
    else:
        lines.append("### 4.1 招聘公司榜（按样本岗位数）")
        lines.append("")
        rows = []
        for c in companies[:15]:
            s = c["salary"]
            rows.append([
                c["rank"], c["company"], c["job_count"], c["core_count"],
                "、".join(f"{r['label']} {r['count']}" for r in c["top_roles"]),
                f"{s['median_k']}K（n={s['n']}）" if s["median_k"] is not None else "—",
                c["experience_top"], c["degree_top"],
                STATUS_LABELS.get(c["official_status"], c["official_status"]),
                c["official_matched_count"] if c["official_matched_count"] is not None else "—",
            ])
        lines += _md_table(["排名", "公司", "样本岗位数", "核心命中", "主要方向（岗位数）", "月薪中位（样本数）", "主要经验", "主要学历", "官网核验", "官网匹配岗位"], rows)
        if len(companies) > 15:
            lines.append("")
            lines.append(f"其余 {len(companies) - 15} 家公司见 Excel「公司分析」工作表与看板。")
        lines.append("")
        lines.append("### 4.2 重点公司观察（按样本岗位数前 5）")
        lines.append("")
        for c in companies[:5]:
            bits = [f"样本岗位 **{c['job_count']}** 条（核心命中 {c['core_count']}）"]
            if c["top_roles"]:
                bits.append("主要方向：" + "、".join(f"{r['label']}（{r['count']}）" for r in c["top_roles"]))
            s = c["salary"]
            bits.append(f"可解析月薪中位 {s['median_k']}K（n={s['n']}）" if s["median_k"] is not None else "暂无足够薪资样本")
            if c["top_skills"]:
                bits.append("高频技能：" + "、".join(f"{x['label']}（{x['count']}）" for x in c["top_skills"][:4]))
            bits.append(f"官网核验：{STATUS_LABELS.get(c['official_status'], c['official_status'])}" +
                        (f"，官网相关匹配 {c['official_matched_count']} 条" if c.get("official_matched_count") is not None else ""))
            if c.get("careers_url"):
                bits.append(f"[官方招聘入口]({c['careers_url']})")
            lines.append(f"- **{c['company']}**：" + "；".join(bits) + "。")
        lines.append("")
    lines.append("## 五、公司官网招聘核验")
    lines.append("")
    osrc = official["summary"]
    lines.append(f"官网核验覆盖 {osrc['total_companies']} 家公司：已读取 {osrc['readable'] + osrc['no_match']} 家（其中 {osrc['readable']} 家匹配到相关在招岗位），已登记待读取 {osrc['pending']} 家，已确认入口但自动读取待适配 {osrc['entry_found']} 家，读取失败 {osrc['error']} 家，未登记 {osrc['unregistered']} 家。")
    lines.append("")
    lines.append("> 官网岗位与岗位样本是不同渠道；官网没有读到不代表不招，岗位样本有也不代表官网同步展示。下表不把官网数量与岗位样本数相加。")
    lines.append("")
    if official["sources"]:
        rows = []
        for s in official["sources"]:
            rows.append([
                s.get("company_name") or "",
                STATUS_LABELS.get(s.get("status") or "", s.get("status") or ""),
                s.get("reported_total") if s.get("reported_total") is not None else "—",
                s.get("city_count") if s.get("city_count") is not None else "—",
                s.get("matched_count") if s.get("matched_count") is not None else "—",
                s.get("last_checked_at") or "—",
                f"[入口]({s.get('careers_url')})" if s.get("careers_url") else "—",
            ])
        lines += _md_table(["公司", "官网状态", "官网检索/在招总数", f"{project['city']}岗位数", "相关匹配数", "最近核验", "官方入口"], rows)
        lines.append("")
        detailed = [s for s in official["sources"] if s.get("official_jobs_matched")]
        if detailed:
            lines.append("### 5.1 官网核验匹配的公开在招岗位")
            lines.append("")
            for s in detailed:
                lines.append(f"#### {s.get('company_name')}（{len(s.get('official_jobs_matched') or [])} 条）")
                lines.append("")
                if s.get("query_note"):
                    lines.append(f"> 检索口径：{s['query_note']}")
                    lines.append("")
                jrows = []
                for j in s.get("official_jobs_matched") or []:
                    meta = " / ".join(x for x in [j.get("department"), j.get("job_category"), j.get("employment_type"), j.get("published_at")] if x)
                    jrows.append([f"[{j.get('title') or '—'}]({j.get('source_url') or ''})", j.get("location") or "—", meta or "—", j.get("match_reason") or ""])
                lines += _md_table(["官网岗位", "地点", "部门/类别/类型/发布时间", "匹配依据"], jrows)
                lines.append("")
        no_data = [s for s in official["sources"] if s.get("status") == "entry_found"]
        if no_data:
            lines.append("### 5.2 已确认官方入口、但首版未自动读取的公司")
            lines.append("")
            for s in no_data:
                lines.append(f"- **{s.get('company_name')}**：[官方招聘入口]({s.get('careers_url')})。{s.get('status_detail') or ''}")
            lines.append("")
    else:
        lines.append("暂无官网来源记录。")
        lines.append("")
    lines.append("## 六、建议与下一步（仅基于本次样本）")
    lines.append("")
    if demo:
        lines.append("- 当前包含示例数据，以下建议只用于演示报告结构，**不能用于真实求职决策**。")
    if companies:
        lines.append("- **优先研究岗位量较多的公司**：" + "、".join(c["company"] for c in companies[:3]) + "。岗位数只表示样本内公开招聘条目多，不等于更容易录用或真实 HC。")
    if overview["roles"]:
        lines.append("- **优先核对方向匹配度**：" + "、".join(r["label"] for r in overview["roles"][:3]) + " 是样本量较大的方向；如果准备转行，建议对照具体 JD 的经验门槛，而不是只看岗位数。")
    if overview["skills"]:
        lines.append("- **准备可验证的技能证据**：" + "、".join(s["label"] for s in overview["skills"][:6]) + " 在样本中反复出现。投递前用具体项目或作品证明，不要只写关键词。")
    readable = [s for s in official["sources"] if s.get("status") == "readable"]
    if readable:
        lines.append("- **官网直投入口**：" + "、".join(f"{s['company_name']}（{len(s.get('official_jobs_matched') or [])} 条匹配）" for s in readable) + " 已在官网公开渠道核验到相关在招岗位，可优先核对并直接投递。")
    elif osrc["entry_found"]:
        lines.append("- **官网入口仍值得人工核对**：首版未自动读取已确认入口的公司；可打开官方招聘入口查看最新岗位。")
    lines.append("- **投递前核对**：岗位可能随时下架或更新；请打开原始链接确认地点、经验、学历、薪资和招聘状态，再决定是否投递。")
    lines.append("")
    lines.append("## 七、数据限制与声明")
    lines.append("")
    for w in overview.get("warnings", []):
        lines.append(f"- {w['text']}")
    lines.append("- 岗位来源导出/列表通常不包含完整搜索关键词/城市元数据；本报告以项目设定的关键词与城市解读导入样本，若实际范围不同，请以各平台原始搜索条件为准核对。")
    lines.append("- 细分方向与官网岗位相关性由确定性规则判断，可能存在误归类；请以原始岗位标题、JD 与招聘方信息为准。")
    lines.append("- 本报告由本地工具生成，仅用于个人求职调研辅助，不构成录用、薪资或市场总量的承诺。")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("岗位调研台 JobScope · 本地生成 · 数据来源与口径随报告保存")
    lines.append("")
    return "\n".join(lines)


def _style_header(ws, row: int, ncols: int) -> None:
    fill = PatternFill("solid", fgColor="0D5C55")
    font = Font(color="FFFFFF", bold=True, size=11)
    for col in range(1, ncols + 1):
        cell = ws.cell(row=row, column=col)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 26


def _write_table(ws, start_row: int, headers: list[str], rows: list[list[Any]], *, widths: list[int] | None = None) -> int:
    for ci, h in enumerate(headers, 1):
        ws.cell(row=start_row, column=ci, value=h)
    _style_header(ws, start_row, len(headers))
    r = start_row + 1
    for row in rows:
        for ci, value in enumerate(row, 1):
            cell = ws.cell(row=r, column=ci, value=_safe_cell(value))
            if ci <= len(headers) and headers[ci - 1] in ("原文链接",):
                if value:
                    cell.hyperlink = str(value)
                    cell.style = "Hyperlink"
            if isinstance(value, str) and len(value) > 50:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        r += 1
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
    return r


def _sheet_title(name: str) -> str:
    s = _ILLEGAL_SHEET_CHARS.sub("_", name).strip() or "Sheet"
    return s[:31]


def build_workbook(overview: dict[str, Any], companies: list[dict[str, Any]],
                   official: dict[str, Any], jobs: list[dict[str, Any]], generated_at: str) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "总览"
    project = overview["project"]
    sample = overview["sample"]
    sal = overview["salary"]
    osrc = official["summary"]
    ws["A1"] = f"{project['name']} · 岗位调研总览"
    ws["A1"].font = Font(size=16, bold=True, color="0D5C55")
    ws.merge_cells("A1:D1")
    ws["A3"] = "生成时间"; ws["B3"] = generated_at
    ws["A4"] = "岗位数据来源"; ws["B4"] = source_summary(jobs)
    ws["A5"] = "官网数据来源"; ws["B5"] = "企业官方公开招聘页面 / 公开接口"
    r = 7
    ws.cell(row=r, column=1, value="核心指标").font = Font(bold=True, size=12)
    r += 1
    kpis = [
        ["去重岗位样本", sample["jobs"], "仅代表本次导入样本，不代表全市场"],
        ["招聘公司数", sample["companies"], "按归一化公司名归并"],
        [f"核心命中（标题含{project.get('keyword', '软件开发')}）", sample["core"], f"相关命中 {sample['related']} 条"],
        ["月薪中点中位数（K）", sal["median_k"] if sal["median_k"] is not None else "—", f"有效样本 n={sal['n']}，覆盖率 {sal['coverage']}%"],
        ["岗位详情覆盖率", f"{sample['detail_coverage']}%", f"{sample['detail_jobs']} / {sample['jobs']} 条含 JD 文本"],
        ["官网已读取公司", osrc["readable"] + osrc["no_match"], f"其中 {osrc['readable']} 家匹配到相关在招岗位"],
        ["官网相关匹配岗位", osrc["matched_jobs_total"], "仅计目标城市与软件研发相关方向，不混入岗位样本"], 
        ["官网入口已确认待适配", osrc["entry_found"], "只登记入口，不生成官网岗位数"],
        ["官网入口未登记", osrc["unregistered"], "建议人工访问公司官网核对"],
    ]
    r = _write_table(ws, r, ["指标", "数值", "口径 / 备注"], kpis, widths=[30, 18, 78])
    r += 1
    ws.cell(row=r, column=1, value="细分方向分布").font = Font(bold=True, size=12); r += 1
    r = _write_table(ws, r, ["细分方向", "岗位数", "占比"], [[x["label"], x["count"], f"{x['percentage']}%"] for x in overview["roles"]], widths=[30, 18, 78])
    r += 1
    ws.cell(row=r, column=1, value="经验要求").font = Font(bold=True, size=12); r += 1
    r = _write_table(ws, r, ["经验要求", "岗位数", "占比"], [[x["label"], x["count"], f"{x['percentage']}%"] for x in overview["experiences"]], widths=[30, 18, 78])
    r += 1
    ws.cell(row=r, column=1, value="学历要求").font = Font(bold=True, size=12); r += 1
    r = _write_table(ws, r, ["学历要求", "岗位数", "占比"], [[x["label"], x["count"], f"{x['percentage']}%"] for x in overview["degrees"]], widths=[30, 18, 78])
    r += 1
    ws.cell(row=r, column=1, value="薪资区间分布（按可解析样本）").font = Font(bold=True, size=12); r += 1
    r = _write_table(ws, r, ["月薪区间", "岗位数", "占可解析样本"],
                     [[x["label"], x["count"], f"{x['percentage']}%"] for x in overview["salary_distribution"]["bands"]], widths=[30, 18, 78])
    r += 1
    ws.cell(row=r, column=1, value="高频技能").font = Font(bold=True, size=12); r += 1
    r = _write_table(ws, r, ["技能", "提及岗位数", "占全部样本"], [[x["label"], x["count"], f"{x['percentage']}%"] for x in overview["skills"]], widths=[30, 18, 78])
    ws.column_dimensions["C"].width = 78

    # 公司分析
    ws2 = wb.create_sheet("公司分析")
    rows = []
    for c in companies:
        s = c["salary"]
        rows.append([
            c["rank"], c["company"], c["job_count"], c["core_count"], c["related_count"],
            "、".join(f"{r['label']} {r['count']}" for r in c["top_roles"]),
            s["median_k"], s["n"], c["experience_top"], c["degree_top"],
            "、".join(x["label"] for x in c["top_skills"]), "、".join(c["industries"]),
            "、".join(c["company_scales"]), STATUS_LABELS.get(c["official_status"], c["official_status"]),
            c["official_matched_count"], c["official_city_count"], c["official_reported_total"],
            c.get("careers_url") or "", c.get("official_last_checked_at") or "",
        ])
    headers2 = ["排名", "公司", "样本岗位数", "核心命中", "相关命中", "主要方向（岗位数）", "月薪中位K", "薪资样本数",
                "主要经验要求", "主要学历要求", "高频技能", "行业标签", "公司规模标签", "官网核验状态",
                "官网相关匹配岗位数", "官网目标城市岗位数", "官网检索/在招总数", "官方招聘入口", "最近核验时间"]
    _write_table(ws2, 1, headers2, rows, widths=[7, 28, 12, 10, 10, 36, 12, 12, 16, 14, 34, 24, 18, 24, 16, 16, 18, 52, 24])
    ws2.freeze_panes = "A2"
    ws2.auto_filter.ref = f"A1:{get_column_letter(len(headers2))}{len(rows) + 1}"
    for row in ws2.iter_rows(min_row=2, min_col=18, max_col=18):
        for cell in row:
            if cell.value:
                cell.hyperlink = str(cell.value)
                cell.style = "Hyperlink"

    # 岗位样本
    ws3 = wb.create_sheet("岗位样本")
    job_rows = _job_table_rows(jobs)
    _write_table(ws3, 1, JOB_HEADERS, job_rows,
                 widths=[6, 32, 28, 11, 18, 18, 10, 10, 10, 10, 12, 12, 12, 10, 24, 18, 16, 14, 30, 30, 22, 22, 44, 18, 70])
    ws3.freeze_panes = "C2"
    ws3.auto_filter.ref = f"A1:{get_column_letter(len(JOB_HEADERS))}{len(job_rows) + 1}"
    for row in ws3.iter_rows(min_row=2, min_col=23, max_col=23):
        for cell in row:
            if cell.value:
                cell.hyperlink = str(cell.value)
                cell.style = "Hyperlink"

    # 官网核验
    ws4 = wb.create_sheet("官网核验")
    headers4 = ["公司", "状态", "状态说明", "官方站点", "官方招聘入口", "适配器", "官网检索/在招总数",
                "目标城市岗位数", "相关匹配岗位数", "最近核验时间", "查询口径", "错误信息"]
    rows4 = []
    for s in official["sources"]:
        rows4.append([
            s.get("company_name") or "", STATUS_LABELS.get(s.get("status") or "", s.get("status") or ""),
            s.get("status_detail") or "", s.get("official_site") or "", s.get("careers_url") or "",
            s.get("adapter") or "", s.get("reported_total"), s.get("city_count"), s.get("matched_count"),
            s.get("last_checked_at") or "", s.get("query_note") or "", s.get("error") or "",
        ])
    _write_table(ws4, 1, headers4, rows4, widths=[28, 24, 60, 30, 56, 12, 18, 16, 16, 24, 56, 30])
    ws4.freeze_panes = "A2"
    ws4.auto_filter.ref = f"A1:L{len(rows4) + 1}"
    for row in ws4.iter_rows(min_row=2, min_col=4, max_col=5):
        for cell in row:
            if cell.value:
                cell.hyperlink = str(cell.value)
                cell.style = "Hyperlink"

    # 官网岗位（目标城市内）
    ws5 = wb.create_sheet("官网岗位")
    headers5 = ["公司归一化名", "官网岗位标题", "地点", "部门", "类别", "经验", "学历", "雇佣类型",
                "发布时间", "是否相关匹配", "匹配依据", "原文链接"]
    rows5 = []
    for j in official.get("all_official_jobs", []):
        rows5.append([
            j.get("company_norm") or "", j.get("title") or "", j.get("location") or "",
            j.get("department") or "", j.get("job_category") or "", j.get("experience") or "",
            j.get("education") or "", j.get("employment_type") or "", j.get("published_at") or "",
            "是" if j.get("matched") else "否", j.get("match_reason") or "", j.get("source_url") or "",
        ])
    _write_table(ws5, 1, headers5, rows5, widths=[28, 40, 22, 22, 22, 14, 12, 12, 24, 12, 34, 56])
    ws5.freeze_panes = "A2"
    ws5.auto_filter.ref = f"A1:L{len(rows5) + 1}"
    for row in ws5.iter_rows(min_row=2, min_col=12, max_col=12):
        for cell in row:
            if cell.value:
                cell.hyperlink = str(cell.value)
                cell.style = "Hyperlink"

    # 口径说明
    ws6 = wb.create_sheet("口径说明")
    ws6["A1"] = "数据口径与限制"; ws6["A1"].font = Font(size=15, bold=True, color="0D5C55")
    lines = []
    for k, v in (overview.get("rules") or {}).items():
        lines.append(f"{k}: {v}")
    lines.extend(official.get("notes") or [])
    lines.extend(w.get("text", "") for w in overview.get("warnings", []))
    lines.append("多平台导出/列表通常不包含完整搜索关键词与城市元数据；项目关键词/城市由导入时指定，各平台字段完整度也不同。")
    lines.append("外部文本来自招聘平台与官网公开页面；分类与薪资解析是规则判断，可能存在误差。")
    for i, line in enumerate(lines, 3):
        ws6.cell(row=i, column=1, value=_safe_cell(line)).alignment = Alignment(wrap_text=True, vertical="top")
    ws6.column_dimensions["A"].width = 140
    return wb


def generate_reports(store: Store, project_id: str) -> dict[str, Any]:
    paths = get_paths()
    paths.reports_dir.mkdir(parents=True, exist_ok=True)
    paths.tables_dir.mkdir(parents=True, exist_ok=True)
    project = store.get_project(project_id)
    if not project:
        raise KeyError("项目不存在")
    overview = build_overview(store, project_id)
    companies_payload = build_companies(store, project_id)
    official = build_official_payload(store, project_id)
    official["all_official_jobs"] = store.list_official_jobs(project_id, matched_only=False)
    jobs = store.iter_jobs(project_id)
    generated_at = now_iso()
    base = _filename_base(project["keyword"], project["city"])
    md_name = f"岗位调研报告_{base}.md"
    xlsx_name = f"岗位调研明细_{base}.xlsx"
    csv_name = f"岗位明细_{base}.csv"
    json_name = f"岗位调研数据_{base}.json"
    md_path = paths.reports_dir / md_name
    xlsx_path = paths.tables_dir / xlsx_name
    csv_path = paths.tables_dir / csv_name
    json_path = paths.tables_dir / json_name

    md_path.write_text(build_markdown(overview, companies_payload["items"], official, jobs, generated_at), encoding="utf-8-sig")

    wb = build_workbook(overview, companies_payload["items"], official, jobs, generated_at)
    wb.save(xlsx_path)

    csv_headers = ["序号", "岗位标题", "公司", "命中类型", "细分方向", "月薪原文", "月薪下限K", "月薪上限K",
                   "月薪中点K", "经验", "学历", "城市", "地点", "行业", "公司规模", "公司阶段", "技能", "福利",
                   "来源首次见", "来源最近见", "原文链接", "数据性质", "职位描述摘要"]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(csv_headers)
        for row in _job_table_rows(jobs):
            w.writerow([_safe_cell(v) for v in [
                row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], row[8],
                row[11], row[12], row[13], row[14], row[15], row[16], row[17], row[18], row[19],
                row[20], row[21], row[22], row[23], row[24],
            ]])

    payload = {
        "meta": {
            "generated_at": generated_at, "project": project,
            "data_source": f"{overview['sample'].get('source', '岗位导入')}；公司官网公开招聘页面/接口",
            "notes": overview.get("warnings", []),
        },
        "overview": overview,
        "companies": companies_payload["items"],
        "official": official,
        "jobs": jobs,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _file_info(path: Path) -> dict[str, Any]:
        rel = path.relative_to(paths.output_dir).as_posix()
        return {"name": path.name, "relative_path": rel, "bytes": path.stat().st_size,
                "download_url": f"/api/download?path={rel}"}

    return {
        "generated_at": generated_at,
        "project_id": project_id,
        "files": {
            "markdown": _file_info(md_path),
            "excel": _file_info(xlsx_path),
            "csv": _file_info(csv_path),
            "json": _file_info(json_path),
        },
        "summary": {
            "jobs": overview["sample"]["jobs"],
            "companies": overview["sample"]["companies"],
            "official_matched_jobs": official["summary"]["matched_jobs_total"],
        },
    }
