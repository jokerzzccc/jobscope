"""企业性质标注：只给有公开依据的公司定性，查不到就如实标“待核实”。

说明：
- 这里的“外企”按用户语境指外资背景企业（含美资/外资集团大中华上市主体）；
- “中外合资”单独列出，不强行并入外企或国内企业；
- 不根据公司名称或行业猜测，也不把同名个体户/不同主体混在一起。
"""
from __future__ import annotations

from typing import Any

from .normalize import normalize_company

GROUP_LABELS = {
    "foreign": "外企",
    "jv": "中外合资",
    "domestic": "国内企业",
    "hmt": "港澳台企业",
    "unknown": "待核实",
}

# 输出名单时把“外企”和“中外合资”放在同一个“外资/合资”大类里，同时保留细分性质。
GROUP_ORDER = {"foreign": 0, "jv": 0, "hmt": 0, "domestic": 1, "unknown": 2}


def _src(title: str, url: str) -> dict[str, str]:
    return {"title": title, "url": url}


OWNERSHIP_RULES: list[dict[str, Any]] = [
    {
        "key": "fesco-adecco",
        "aliases": ["外企德科", "FESCO Adecco"],
        "group": "jv",
        "label": "中外合资",
        "basis": "外企德科（FESCO Adecco）是北京国际人力集团（FESCO）与瑞士德科集团（The Adecco Group）于 2010 年成立的中外合资人力资源服务企业。",
        "sources": [_src("FESCO Adecco 官网 · 公司介绍", "https://www.fescoadecco.com/index.php/about/introduction.html")],
        "confidence": "高（公司官网）",
    },
    {
        "key": "manpower-greater-china",
        "aliases": ["万宝盛华"],
        "group": "foreign",
        "label": "外企（美资背景，港股上市）",
        "basis": "万宝盛华大中华有限公司于开曼群岛注册、香港上市（2180.HK），最大利益相关者为纽约上市的 ManpowerGroup Inc.（MAN）。按外资人力资源品牌归入“外企（美资背景）”；如需严格按境内工商登记主体认定，请以营业执照为准。",
        "sources": [
            _src("万宝盛华大中华 2024 年中期报告（港交所）", "https://www1.hkexnews.hk/listedco/listconews/sehk/2024/0913/2024091300910_c.pdf"),
            _src("万宝盛华大中华公司资料（2020）", "https://www.manpowergrc.com/pdf/ir_reports/20200427183001_76178541_tc.pdf"),
        ],
        "confidence": "中高（按上市集团与品牌归属；境内招聘主体需复核）",
    },
    {
        "key": "newegg",
        "aliases": ["Newegg", "新蛋"],
        "group": "foreign",
        "label": "外企（美资）",
        "basis": "新蛋集团总部位于美国洛杉矶，纳斯达克上市（NEGG）；成都设有新蛋中国技术支持/研发团队（NESC）。",
        "sources": [
            _src("新蛋集团官网 · AboutUs", "https://www.newegg.cn/AboutUs.html"),
            _src("新蛋技术服务中心 · 关于我们", "https://join.newegg.com.cn/AboutUs#1"),
        ],
        "confidence": "高（公司官网）",
    },
    {
        "key": "huawei",
        "aliases": ["华为"],
        "group": "domestic",
        "label": "国内企业（员工持股民营）",
        "basis": "华为投资控股有限公司总部位于深圳，是员工持股的私营企业（华为官方 Company Facts）。",
        "sources": [_src("Huawei · Company Facts", "https://www.huawei.com/en/media-center/company-facts")],
        "confidence": "高（公司官网）",
    },
    {
        "key": "skyverse",
        "aliases": ["中科飞测", "Skyverse"],
        "group": "domestic",
        "label": "国内企业（科创板上市）",
        "basis": "深圳中科飞测科技股份有限公司成立于 2014 年，2023 年科创板上市（688361）。",
        "sources": [_src("中科飞测官网 · 关于飞测", "https://www.skyverse.cn/about.html")],
        "confidence": "高（公司官网）",
    },
    {
        "key": "sunrise",
        "aliases": ["曦望芯科", "上海曦望芯科", "Sunrise"],
        "group": "domestic",
        "label": "国内企业（AI 推理 GPU）",
        "basis": "曦望（Sunrise）是国内全栈自研 AI 推理 GPU 企业，前身为商汤科技大芯片部门，总部位于上海。",
        "sources": [_src("新华财经 · 曦望专访（2026-05）", "https://www.cnfin.com/gs-lb/detail/20260514/4412760_1.html")],
        "confidence": "中高（公开报道；未核验本轮招聘法人主体）",
    },
    {
        "key": "symbio",
        "aliases": ["信必优", "Symbio"],
        "group": "domestic",
        "label": "国内企业（总部北京）",
        "basis": "信必优集团（Symbio）1994 年成立，总部位于北京，在北京、成都、深圳等地设有分子公司，主营 IT 外包/研发服务。",
        "sources": [_src("信必优官网 · 新闻", "https://www.symbio.com.cn/category/press/page/2/")],
        "confidence": "中高（公司新闻；有海外业务但与外资控股不同）",
    },
    {
        "key": "xingchenjia",
        "aliases": ["四川星辰佳", "星辰佳"],
        "group": "domestic",
        "label": "国内企业（自然人控股）",
        "basis": "四川星辰佳信息技术有限公司为位于成都的有限责任公司（自然人投资或控股），主营信息系统集成服务。",
        "sources": [_src("百度百科 · 四川星辰佳信息技术有限公司（工商信息摘要）", "https://baike.baidu.com/item/%E5%9B%9B%E5%B7%9D%E6%98%9F%E8%BE%B0%E4%BD%B3%E4%BF%A1%E6%81%AF%E6%8A%80%E6%9C%AF%E6%9C%89%E9%99%90%E5%85%AC%E5%8F%B8")],
        "confidence": "中（第三方工商摘要）",
    },
    {
        "key": "tianyuzhiyun",
        "aliases": ["天宇智云", "四川天宇智云"],
        "group": "domestic",
        "label": "国内企业（自然人股东）",
        "basis": "四川天宇智云科技有限公司 2025 年报显示股东为两名境内自然人。",
        "sources": [_src("天眼查 · 四川天宇智云科技有限公司 2025 年报", "https://www.tianyancha.com/annualReport/3194935238/2025")],
        "confidence": "中（第三方企业年报摘要）",
    },
    {
        "key": "wenfangfang",
        "aliases": ["文方房", "四川文方房"],
        "group": "domestic",
        "label": "国内企业（自然人股东）",
        "basis": "四川文方房科技有限公司 2025 年报显示股东为两名境内自然人，社保人数 3 人。",
        "sources": [_src("天眼查 · 四川文方房科技有限公司 2025 年报", "https://www.tianyancha.com/annualReport/5532922358/2025")],
        "confidence": "中（第三方企业年报摘要）",
    },
    {
        "key": "jushuimu",
        "aliases": ["巨水母", "四川巨水母"],
        "group": "domestic",
        "label": "国内企业（成都）",
        "basis": "四川巨水母网络科技有限公司为成都天府新区登记的境内公司，曾中标四川省骨科医院信息化软件项目。",
        "sources": [_src("四川政府采购网 · 中标结果公告（2026-11）", "https://ggzyjy.sc.gov.cn//jyxx/002002/002002003/20261118/8a69d166a1e9bd7201a1ec9affa07f05.html")],
        "confidence": "中（政府采购公告）",
    },
    {
        "key": "doutuan",
        "aliases": ["南京抖团", "抖团信息"],
        "group": "domestic",
        "label": "国内企业（自然人投资）",
        "basis": "南京抖团信息咨询服务有限公司为境内有限责任公司（工商信息）。",
        "sources": [_src("天眼查 · 南京抖团信息咨询服务有限公司", "https://www.tianyancha.com/company/7945105842")],
        "confidence": "中（第三方工商信息摘要）",
    },
    {
        "key": "lingjie-auto",
        "aliases": ["零界汽车"],
        "group": "unknown",
        "label": "待核实",
        "basis": "BOSS 企业页显示为新能源汽车企业（100-499人、天使轮），但公开工商检索出现同名汽车维修个体户，无法确认本轮招聘主体，故不强行归为外企或国内企业。",
        "sources": [],
        "confidence": "低（主体待核实）",
    },
    # ── 多平台（猎聘/脉脉/领英）新样本：优先补充高置信度的外企/合资主体 ──
    {
        "key": "syntronic",
        "aliases": ["Syntronic"],
        "group": "foreign",
        "label": "外企（瑞典背景，工程与制造服务）",
        "basis": "Syntronic 官网显示其在瑞典 Kumla、Sandviken 设有生产与工程基地，是总部位于瑞典的工程与制造服务集团；招聘页面主体为 Syntronic - A Global Design House（成都）。具体签约法人以 Offer/劳动合同为准。",
        "sources": [_src("Syntronic 官网 · Production Sweden", "https://syntronic.com/production-sweden/")],
        "confidence": "中高（官网；按品牌集团归属，境内招聘法人待复核）",
    },
    {
        "key": "aia-tech",
        "aliases": ["友邦科技", "友邦创新科技"],
        "group": "foreign",
        "label": "外企（AIA 友邦保险集团）",
        "basis": "AIA 中国 2024 年度信息披露报告的关联方清单列示友邦创新科技（成都）有限公司、友邦资讯科技（广州）有限公司等受同一最终控股公司控制；友邦科技招聘岗位按 AIA 科技体系归入外企（AIA 集团）。具体签约主体以 Offer/劳动合同为准。",
        "sources": [_src("友邦人寿 · 2024 年年度信息披露报告（关联方清单）", "https://www.aia.com.cn/content/dam/cn/zh-cn/docs/about-aia/nianduxinxipilu/2024%E5%B9%B4%E5%B9%B4%E5%BA%A6%E4%BF%A1%E6%81%AF%E6%8A%AB%E9%9C%B2%E6%8A%A5%E5%91%8A.pdf")],
        "confidence": "中高（集团年报关联方；招聘品牌对应主体需复核）",
    },
    {
        "key": "ncs-singtel",
        "aliases": ["恩士迅", "NCS Group"],
        "group": "foreign",
        "label": "外企（新加坡背景，Singtel 旗下）",
        "basis": "恩士迅（NCS）是总部位于新加坡的数字化技术服务商，隶属于新加坡电信集团（Singtel Group）；在中国大陆以恩士迅信息科技（上海）有限公司等主体开展业务。",
        "sources": [
            _src("NCS 中国官网", "https://www.ncs.com.cn/zh-cn"),
            _src("恩士迅（NCS）官方公众号 · 公司介绍", "http://mp.weixin.qq.com/s?__biz=MzAxMjY5NDIyMA==&mid=2247493716&idx=1&sn=3352056bb36cc5c0b32d15d981631d37"),
        ],
        "confidence": "中高（官网/公司公众号；境内招聘主体需复核）",
    },
    {
        "key": "mps",
        "aliases": ["Monolithic Power Systems", "芯源系统", "成都芯源系统"],
        "group": "foreign",
        "label": "外企（美资，纳斯达克上市）",
        "basis": "MPS（Monolithic Power Systems, Inc.）为美国模拟 IC 半导体公司，纳斯达克上市（MPWR）；自 2003 年起在成都、杭州、上海、深圳等地设分支，成都芯源系统有限公司为其中方主体。",
        "sources": [
            _src("MPS 中国官网", "https://www.monolithicpower.cn/"),
            _src("北京大学就业信息网 · MPS 2027 校园招聘简章", "https://scc.pku.edu.cn/frontpage/pku/html/recruitmentinfoForm.html?positionDetailId=67dedd584abc4845a1728dc2703b0d8b"),
        ],
        "confidence": "高（官网/高校校招简章）",
    },
    {
        "key": "razer",
        "aliases": ["Razer", "雷蛇"],
        "group": "foreign",
        "label": "外企（新加坡/美国背景，游戏科技）",
        "basis": "雷蛇（Razer）官网介绍其 2005 年创立于美国尔湾与新加坡之间，总部位于新加坡，是全球游戏外设、软件与支付服务公司。",
        "sources": [_src("Razer 官网 · About Razer", "https://www.razer.com/about-razer")],
        "confidence": "中高（公司官网）",
    },
    {
        "key": "harman-samsung",
        "aliases": ["哈曼", "HARMAN"],
        "group": "foreign",
        "label": "外企（美资，三星电子子公司）",
        "basis": "HARMAN（哈曼国际）总部位于美国康涅狄格州斯坦福德，是音频与车载电子科技公司；自 2017 年起作为独立子公司由三星电子（Samsung Electronics）控股。",
        "sources": [_src("HARMAN 官方支持 · Is HARMAN owned by Samsung?", "https://help.harmanpro.com/en_US/is-harman-owned-by-samsung")],
        "confidence": "高（集团官方支持页）",
    },
    {
        "key": "avl-list",
        "aliases": ["李斯特技术中心", "AVL List"],
        "group": "foreign",
        "label": "外企（奥地利 AVL 集团）",
        "basis": "AVL List GmbH 是总部位于奥地利的动力总成与移动出行技术公司；AVL 官网将李斯特技术中心（AVL List Technical Center Co., Ltd）列为在华技术中心。",
        "sources": [_src("AVL 官网 · AVL List Technical Center Co., Ltd", "https://www.avl.com/de-at/locations/avl-list-technical-center-co-ltd")],
        "confidence": "中高（集团官网；境内签约主体需复核）",
    },
    {
        "key": "casco",
        "aliases": ["卡斯柯", "CASCO"],
        "group": "jv",
        "label": "中外合资（中国通号 × 阿尔斯通）",
        "basis": "卡斯柯信号有限公司是由中国铁路通信信号集团（CRSC/中国通号）与法国阿尔斯通（Alstom）合资设立的中国轨道交通信号系统企业；阿尔斯通公告将 CASCO 列为其中方合资公司。",
        "sources": [_src("Alstom 公告 · Alstom and its Chinese JVs（含 CASCO）", "https://www.alstom.com/sites/alstom.com/files/2018/07/08/Global/Group/Resources/Documents/Investors%20document/Regulated%20Information/PR_Alstom_240211.pdf")],
        "confidence": "中高（阿尔斯通公告；股权比例以最新工商登记为准）",
    },
    {
        "key": "ycshell",
        "aliases": ["延长壳牌"],
        "group": "jv",
        "label": "中外合资（延长石油 × 壳牌）",
        "basis": "延长壳牌石油有限公司官网显示，公司成立于 2008 年 12 月，由陕西延长石油（集团）有限责任公司、壳牌（中国）有限公司为主要股东共同投资设立，经营成品油销售业务。",
        "sources": [_src("延长壳牌石油有限公司官网 · 关于我们", "https://www.ycshell.com/abouts.html")],
        "confidence": "高（公司官网）",
    },
    {
        "key": "faw-volkswagen",
        "aliases": ["一汽-大众", "一汽大众"],
        "group": "jv",
        "label": "中外合资（一汽集团 × 大众集团）",
        "basis": "一汽-大众汽车有限公司是由中国第一汽车集团有限公司与德国大众汽车集团合资经营的大型乘用车生产企业（公开公司资料）。",
        "sources": [_src("一汽-大众官网", "https://www.faw-vw.com/")],
        "confidence": "高（公开公司资料）",
    },
    {
        "key": "td-synnex",
        "aliases": ["TD SYNNEX"],
        "group": "foreign",
        "label": "外企（美资，纽交所上市）",
        "basis": "TD SYNNEX（纽交所代码 SNX）总部位于美国，是全球 IT 分销、系统集成与技术服务公司；领英/官网招聘入口可见成都软件工程师岗位。",
        "sources": [
            _src("TD SYNNEX 官网", "https://www.tdsynnex.com/"),
            _src("TD SYNNEX Careers（含 Chengdu 岗位）", "https://careers.tdsynnex.com/us/en"),
        ],
        "confidence": "高（公司官网/招聘官网）",
    },
    {
        "key": "epam",
        "aliases": ["EPAM Systems", "EPAM"],
        "group": "foreign",
        "label": "外企（美资，纽交所上市）",
        "basis": "EPAM Systems 总部位于美国宾夕法尼亚州，是纽交所上市的全球软件工程与数字平台服务公司；官网招聘可见成都办公室的 Java Backend Engineer 等岗位。",
        "sources": [
            _src("EPAM 官网", "https://www.epam.com/"),
            _src("EPAM Careers · Java Backend Engineer（成都）", "https://careers.epam.com/en/vacancy/java-backend-engineer-bltrrs88oqs8ioclu5h_en"),
        ],
        "confidence": "高（公司官网/招聘官网）",
    },
    {
        "key": "thoughtworks",
        "aliases": ["Thoughtworks", "思特沃克"],
        "group": "foreign",
        "label": "外企（美资背景，全球软件咨询）",
        "basis": "Thoughtworks 是一家总部位于美国芝加哥的全球软件技术与咨询公司；中国招聘主体为思特沃克软件技术（中国）有限公司，官网设有中国招聘入口。",
        "sources": [
            _src("Thoughtworks Careers", "https://www.thoughtworks.com/careers"),
            _src("Thoughtworks 中国官网 · Careers", "https://www.thoughtworks.com/zh-cn/careers"),
        ],
        "confidence": "中高（公司官网；境内签约主体以劳动合同为准）",
    },
    {
        "key": "ericsson",
        "aliases": ["Ericsson", "爱立信"],
        "group": "foreign",
        "label": "外企（瑞典，通信设备）",
        "basis": "爱立信（Telefonaktiebolaget LM Ericsson）总部位于瑞典斯德哥尔摩，是全球通信设备与移动网络服务商；官网招聘入口 jobs.ericsson.com 含成都岗位。",
        "sources": [
            _src("Ericsson 官网 · About us", "https://www.ericsson.com/en/about-us"),
            _src("Ericsson Jobs", "https://jobs.ericsson.com/"),
        ],
        "confidence": "高（公司官网/招聘官网）",
    },
    {
        "key": "workstream",
        "aliases": ["Workstream"],
        "group": "foreign",
        "label": "外企背景（美资风投支持的 HR SaaS）",
        "basis": "Workstream 是面向小时工企业的 HR、薪资与招聘 SaaS（Workstream AI），公开招聘资料显示其获 Founders Fund、BOND、Coatue 等美国风投支持，在成都招聘 Software Engineer（混合办公）。境内签约主体未在公开列表披露，按品牌/融资背景标为外企背景，需以劳动合同为准。",
        "sources": [
            _src("Levels.fyi · Workstream Senior Software Engineer（Chengdu）", "https://www.levels.fyi/jobs?jobId=1y23sht6e6d83"),
            _src("Notable Capital Job Board · Workstream Senior Software Engineer（Chengdu）", "https://jobs.ggvc.com/companies/workstream-2/jobs/103562512-senior-software-engineer"),
        ],
        "confidence": "中（招聘页/融资背景；境内法人待核实）",
    },
    {
        "key": "vertechs",
        "aliases": ["Vertechs"],
        "group": "foreign",
        "label": "外企（美资总部，能源技术）",
        "basis": "Vertechs Group 官网称其为国际能源技术公司，亚太总部位于成都，中东总部位于沙特达曼，并在美国、加拿大、香港设分支；第三方公司资料列其总部为美国得克萨斯州 Sugar Land。",
        "sources": [
            _src("Vertechs Group 官网", "https://www.vertechs.com/"),
            _src("Crustdata · Vertechs Group 公司资料", "https://profiles.crustdata.com/company/vertechs-group"),
        ],
        "confidence": "中（官网+第三方公司资料；境内主体待核实）",
    },
    {
        "key": "manulife",
        "aliases": ["Manulife", "宏利金融", "宏利人寿", "宏利"],
        "group": "foreign",
        "label": "外企（加拿大金融集团）",
        "basis": "宏利金融（Manulife Financial）成立于 1887 年、总部位于加拿大多伦多，是加拿大及亚洲领先的金融服务集团；官网招聘 careers.manulife.com 有成都的 IT Business Analyst、宏利金融全球服务中心（成都）等岗位。",
        "sources": [
            _src("Manulife Careers", "https://careers.manulife.com/"),
            _src("宏利金融全球服务中心（成都）· 智联招聘", "https://zq.zhaopin.com//companyDetail/CZ333435910/review"),
        ],
        "confidence": "高（公司招聘官网/集团资料）",
    },
    {
        "key": "maersk",
        "aliases": ["Maersk", "马士基", "A.P. Moller-Maersk"],
        "group": "foreign",
        "label": "外企（丹麦航运物流集团）",
        "basis": "A.P. Moller-Maersk（马士基）总部位于丹麦哥本哈根，是全球航运与综合物流集团；官网招聘 Workday 及马士基信息处理（成都）有限公司有成都岗位（含 Associate AI/ML Engineer 等）。",
        "sources": [
            _src("Maersk 中国官网 · Careers", "https://www.maersk.com.cn/careers/vacancies"),
            _src("Maersk Careers（Workday）", "https://maersk.wd3.myworkdayjobs.com/en-US/Maersk_Careers"),
        ],
        "confidence": "高（公司招聘官网）",
    },
]


def ownership_for(company_name: str) -> dict[str, Any]:
    """返回公司性质标注；未收录公司为“待核实”，不按名称猜测。"""
    normalized = normalize_company(company_name or "")
    for rule in OWNERSHIP_RULES:
        for alias in rule["aliases"]:
            needle = normalize_company(alias)
            if needle and needle in normalized:
                return {
                    "key": rule["key"],
                    "group": rule["group"],
                    "group_label": GROUP_LABELS.get(rule["group"], "待核实"),
                    "label": rule["label"],
                    "basis": rule["basis"],
                    "sources": rule["sources"],
                    "confidence": rule["confidence"],
                }
    return {
        "key": "",
        "group": "unknown",
        "group_label": GROUP_LABELS["unknown"],
        "label": "待核实",
        "basis": "未收录该企业的公开性质依据；不从公司名称或行业猜测，需人工查阅官网/工商登记后再标注。",
        "sources": [],
        "confidence": "低（待核实）",
    }


def is_foreign_related(ownership: dict[str, Any]) -> bool:
    return ownership.get("group") in ("foreign", "jv", "hmt")


def ownership_source_text(ownership: dict[str, Any]) -> str:
    urls = [s.get("url") for s in ownership.get("sources", []) if s.get("url")]
    return " ; ".join(urls)


# 不属于本次 BOSS 样本、但用户点名希望看到的公开线索。单独存放，不混入样本统计。
EXTERNAL_LEADS = [
    {
        "company": "友邦人寿保险有限公司",
        "ownership_group": "foreign",
        "ownership_group_label": "外企",
        "ownership_label": "外企（AIA 集团）",
        "ownership_basis": "友邦保险（AIA）为亚太区上市保险集团，友邦人寿为其在中国大陆的全资寿险子公司。",
        "ownership_sources": [_src("码士集团岗位页（含公司介绍）", "https://www.mashibing.com/job/6379")],
        "size": "未注明（本次未收录）",
        "size_rank": -1,
        "jobs": [{"title": "AI开发工程师", "salary": "20-40K", "location": "成都", "experience": "3-5年", "degree": "本科"}],
        "source_name": "码士集团岗位聚合页（第三方，非官方招聘页）",
        "source_url": "https://www.mashibing.com/job/6379",
        "source_updated": "页面标注更新时间 2026-07-28",
        "caveat": "仅作为你点名的外企线索：来自第三方岗位聚合页，更新时间为 2026-07-28，早于本轮采集日（2026-12-21），未核实当前是否仍在招；企业规模未验证。后续应到友邦官方招聘渠道核对。",
        "target_related": "AI应用开发（JD 含大模型、RAG、AI Agent、Python；Java/C++ 用于性能组件）",
    }
]
