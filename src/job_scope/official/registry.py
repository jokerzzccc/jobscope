"""已登记的官方招聘入口。

只登记能够核实是官方域名 / 官方招聘系统的入口。没有适配器的入口只展示链接与
「入口已确认，自动读取待适配」，绝不生成岗位数量。
"""
from __future__ import annotations

from typing import Any

from ..normalize import normalize_company


def _entry(key: str, company: str, aliases: list[str], official_site: str, careers_url: str,
           *, adapter: str | None = None, adapter_config: dict[str, Any] | None = None,
           verification: str = "official", query_note: str = "") -> dict[str, Any]:
    return {
        "key": key,
        "company": company,
        "aliases": aliases,
        "official_site": official_site,
        "careers_url": careers_url,
        "adapter": adapter,
        "adapter_config": adapter_config or {},
        "verification": verification,
        "query_note": query_note,
    }


OFFICIAL_REGISTRY: list[dict[str, Any]] = [
    _entry(
        "tencent", "腾讯", ["腾讯", "腾讯科技", "腾讯云", "腾讯计算机系统", "腾讯数码", "Tencent"],
        "https://www.tencent.com/", "https://careers.tencent.com/",
        adapter="tencent",
        adapter_config={
            "api_url": "https://careers.tencent.com/tencentcareer/api/post/Query",
            "max_pages": 3,
            "board_label": "腾讯招聘（社会招聘公开检索）",
        },
        verification="official",
        query_note="腾讯招聘官方公开接口按项目关键词检索；全国结果中筛出项目城市岗位。",
    ),
    _entry(
        "xgimi", "极米科技", ["极米科技", "极米科技股份有限公司", "成都极米科技股份有限公司", "极米"],
        "https://www.xgimi.com/", "https://app.mokahr.com/social-recruitment/xgimi/166563",
        adapter="moka",
        adapter_config={
            "org_id": "xgimi", "site_id": "166563",
            "portal_url": "https://app.mokahr.com/social-recruitment/xgimi/166563",
            "board_label": "极米科技社会招聘（Moka 官方招聘系统）",
        },
        verification="official_ats",
        query_note="极米科技官方社会招聘门户（Moka）全部在招岗位，按项目关键词与城市在本地筛选。",
    ),
    _entry(
        "bytedance", "字节跳动", ["字节跳动", "北京字节跳动", "字节跳动科技", "抖音", "今日头条"],
        "https://www.bytedance.com/", "https://jobs.bytedance.com/experienced/",
        verification="official",
        query_note="官网社招入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "meituan", "美团", ["美团", "北京三快", "三快在线", "三快科技", "美团科技"],
        "https://www.meituan.com/", "https://zhaopin.meituan.com/web/position",
        verification="official",
        query_note="官网社招入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "netease", "网易", ["网易", "网易游戏", "网易（杭州）网络有限公司", "网易(杭州)网络有限公司", "网易雷火", "网易互娱"],
        "https://game.163.com/", "https://hr.game.163.com/recruit.html",
        verification="official",
        query_note="网易游戏官网社招入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "baidu", "百度", ["百度", "百度在线", "百度时代", "百度网讯", "百度科技"],
        "https://www.baidu.com/", "https://talent.baidu.com/jobs/social-list",
        verification="official",
        query_note="官网社招入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "huawei", "华为", ["华为", "华为技术", "华为软件", "华为终端", "海思"],
        "https://www.huawei.com/cn/", "https://career.huawei.com/cn/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "xiaomi", "小米", ["小米", "小米科技", "小米通讯", "北京小米移动软件"],
        "https://www.mi.com/", "https://hr.xiaomi.com/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "oppo", "OPPO", ["OPPO", "欧珀", "OPPO广东移动通信", "OPPO广东移动通信有限公司"],
        "https://www.oppo.com/cn/", "https://careers.oppo.com/cn/social",
        verification="official",
        query_note="官网社招入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "kuaishou", "快手", ["快手", "快手科技", "北京快手", "北京达佳互联"],
        "https://www.kuaishou.com/", "https://zhaopin.kuaishou.cn/recruit/e/#/official/social/",
        verification="official",
        query_note="官网社招入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "jd", "京东", ["京东", "京东集团", "北京京东世纪", "京东科技", "京东零售"],
        "https://www.jd.com/", "https://zhaopin.jd.com/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "ant", "蚂蚁集团", ["蚂蚁集团", "蚂蚁科技集团", "蚂蚁科技", "支付宝（杭州）", "支付宝(杭州)"],
        "https://www.antgroup.com/", "https://talent.antgroup.com/off-campus",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "changhong", "长虹", ["长虹", "四川长虹", "长虹电器", "长虹美菱"],
        "https://www.changhong.com/", "https://zhaopin.changhong.com/",
        verification="official",
        query_note="官方招聘域名已确认；首版未适配自动读取。",
    ),
    # ── 多平台（领英为主）样本中出现的外企/合资/大公司官方招聘入口 ──
    _entry(
        "td-synnex", "TD SYNNEX", ["TD SYNNEX"],
        "https://www.tdsynnex.com/", "https://careers.tdsynnex.com/us/en",
        verification="official",
        query_note="官网招聘入口已确认（含成都岗位）；首版未适配自动读取。",
    ),
    _entry(
        "qualcomm", "Qualcomm 高通", ["Qualcomm", "高通"],
        "https://www.qualcomm.com/", "https://careers.qualcomm.com/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "razer", "Razer 雷蛇", ["Razer", "雷蛇"],
        "https://www.razer.com/", "https://careers.razer.com/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "epam", "EPAM Systems", ["EPAM Systems", "EPAM"],
        "https://www.epam.com/", "https://careers.epam.com/",
        verification="official",
        query_note="官网招聘入口已确认（官网可见成都岗位）；首版未适配自动读取。",
    ),
    _entry(
        "dxc", "DXC Technology", ["DXC Technology", "DXC"],
        "https://dxc.com/", "https://careers.dxc.com/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "synopsys", "Synopsys 新思科技", ["Synopsys", "新思科技"],
        "https://www.synopsys.com/", "https://careers.synopsys.com/",
        verification="official",
        query_note="官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "ericsson", "Ericsson 爱立信", ["Ericsson", "爱立信"],
        "https://www.ericsson.com/", "https://jobs.ericsson.com/",
        verification="official",
        query_note="官网招聘入口已确认（含成都岗位）；首版未适配自动读取。",
    ),
    _entry(
        "harman", "HARMAN 哈曼", ["HARMAN", "哈曼"],
        "https://www.harman.com/", "https://jobsearch.oneharman.cn/zh_CN/careers",
        verification="official",
        query_note="哈曼中国官方招聘系统已确认；首版未适配自动读取。",
    ),
    _entry(
        "aia", "友邦保险 AIA", ["友邦科技", "友邦人寿", "友邦保险", "AIA"],
        "https://www.aia.com.cn/", "https://www.aia.com.cn/zh-cn/join-us/zhaopin",
        verification="official",
        query_note="友邦中国官网「加入我们」入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "ncs", "NCS 恩士迅", ["恩士迅", "NCS Group"],
        "https://www.ncs.com.cn/zh-cn", "https://www.ncs.co/careers/",
        verification="official",
        query_note="NCS 官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "mps", "Monolithic Power Systems", ["Monolithic Power Systems", "芯源系统"],
        "https://www.monolithicpower.cn/", "https://www.monolithicpower.com/en/careers.html",
        verification="official",
        query_note="MPS 官网招聘页已确认；首版未适配自动读取。",
    ),
    _entry(
        "kpmg-china", "毕马威中国 KPMG", ["毕马威", "KPMG"],
        "https://kpmg.com/cn/zh/home.html", "https://kpmg.com/cn/zh/careers.html",
        verification="official",
        query_note="毕马威中国官网「加入毕马威」入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "faw-volkswagen", "一汽-大众", ["一汽-大众", "一汽大众"],
        "https://www.faw-vw.com/", "https://faw-zhaopin.hotjob.cn/",
        verification="official",
        query_note="一汽-大众招聘官网已确认；首版未适配自动读取。",
    ),
    _entry(
        "casco", "卡斯柯信号", ["卡斯柯", "CASCO"],
        "https://casco.zhiye.com/", "https://casco.zhiye.com/social/jobs",
        verification="official",
        query_note="卡斯柯招聘官网（官方招聘系统）已确认；首版未适配自动读取。",
    ),
    _entry(
        "thoughtworks", "Thoughtworks 思特沃克", ["Thoughtworks", "思特沃克"],
        "https://www.thoughtworks.com/", "https://www.thoughtworks.com/zh-cn/careers",
        verification="official",
        query_note="思特沃克中国官网招聘入口已确认；首版未适配自动读取。",
    ),
    _entry(
        "manulife", "宏利金融 Manulife", ["Manulife", "宏利金融", "宏利"],
        "https://www.manulife.com/", "https://careers.manulife.com/",
        verification="official",
        query_note="宏利金融全球招聘官网已确认（含成都岗位）；首版未适配自动读取。",
    ),
    _entry(
        "maersk", "马士基 Maersk", ["Maersk", "马士基"],
        "https://www.maersk.com/", "https://www.maersk.com.cn/careers/vacancies",
        verification="official",
        query_note="马士基中国官网招聘入口已确认（含成都岗位）；首版未适配自动读取。",
    ),
]


def match_registry(company: Any) -> dict[str, Any] | None:
    """按别名匹配已登记的官方入口；若有多个命中，取别名最长（最具体）的一个。"""
    cn = normalize_company(company)
    if not cn:
        return None
    hits: list[tuple[int, int, dict[str, Any]]] = []
    for idx, entry in enumerate(OFFICIAL_REGISTRY):
        best = 0
        for alias in entry["aliases"]:
            an = normalize_company(alias)
            if not an or len(an) < 2:
                continue
            if an == cn or an in cn or cn in an:
                best = max(best, len(an))
        if best:
            hits.append((best, -idx, entry))
    if not hits:
        return None
    hits.sort(reverse=True, key=lambda x: (x[0], x[1]))
    return hits[0][2]


def registry_public() -> list[dict[str, Any]]:
    """给前端的状态说明用，不包含 adapter_config 细节。"""
    return [
        {
            "key": e["key"], "company": e["company"], "official_site": e["official_site"],
            "careers_url": e["careers_url"], "adapter": e["adapter"] or "",
            "adapter_supported": bool(e["adapter"]), "verification": e["verification"],
            "query_note": e["query_note"],
        }
        for e in OFFICIAL_REGISTRY
    ]
