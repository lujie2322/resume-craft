#!/usr/bin/env python3
"""
Resume-Craft · High-Speed Multi-Source Automated Recruitment & Wiki Sync Engine (sync_jobs.py)

100% Documented, Sanctioned, Fast Python Automated Channels:
  1. Official Feishu Bitable OpenAPI (open.feishu.cn)
     - Auto-discovers ALL tables via GET /apps/{app_token}/tables
     - Paginates at max page_size=500 (pulls 10,000+ rows in ~15 seconds)
     - Auto-routes job tables -> data/jobs_db.json AND interview/wiki/directory tables -> data/wiki_db.json
  2. Official Tencent Docs Export OpenAPI + Zero-Dependency Pure-Python Multi-Sheet .xlsx Parser
     - Parses all sheets of any .xlsx workbook (job sheets + resource/guide sheets)
     - Normalizes Excel serial dates into YYYY-MM-DD startDate & deadline
  3. Public Open-Source GitHub Datasets (Uncapped China Domestic Pool):
     - sin0317/autumn-recruit-workbench (2027 Big-Tech & SOE official URLs + publish/deadline)
     - ruyi1/campus-radar (Daily official portal SQLite radar: JD/Xiaohongshu/Kuaishou/PDD/Taotian)
     - kknee-dev/recruit-hub (MIT License full domestic JSON dataset: 91job/iguopin/zhiye/mokahr/hotjob)
     - Lucluss/2027-2028-China-Campus-Jobs (Daily 2027/2028 Fortune 500/Foreign/SOE/Internships feed)
     - formulahendry/955.WLB (36.4k-star 955 WLB whitelist for automatic WLB tagging)
  4. Curated Fortune 500, Foreign Enterprises, Top SOEs & Private Leaders Official Career Portals
  5. Remote CSV/JSON Feeds & Local Drop-Folder (data/imports/*.xlsx, *.csv, *.tsv, *.json)

Runs via:
  - CLI: python3 scripts/sync_jobs.py
  - Website 1-click button: POST /api/sync/run
  - macOS launchd daily 09:00 / GitHub Actions daily 09:00 UTC+8
"""
import csv
import datetime
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
JOBS_DB_PATH = DATA_DIR / "jobs_db.json"
WIKI_DB_PATH = DATA_DIR / "wiki_db.json"
SYNC_CFG_PATH = DATA_DIR / "sync_config.json"
MEMORY_PATH = DATA_DIR / "career_memory.json"
IMPORTS_DIR = DATA_DIR / "imports"

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from wiki_seed import CURATED_OPEN_JOBS, FORTUNE500_AND_WAIQI_COMPANIES, get_default_wiki
except Exception:
    CURATED_OPEN_JOBS, FORTUNE500_AND_WAIQI_COMPANIES = [], set()
    def get_default_wiki():
        return {"categories": [], "interview_qa": [], "experiences": [], "directories": [], "guides": []}

DEFAULT_SOURCES = {
    "qq_url": "https://docs.qq.com/sheet/DS0JPSmtaZk5SUHdw?tab=BB08J2",
    "feishu_url": "https://yal2at57cvq.feishu.cn/base/GtSLbyyR3aCENOsJYC6cdlsVnih?from=from_copylink",
    "open_sources": [
        "https://github.com/sin0317/autumn-recruit-workbench",
        "https://github.com/ruyi1/campus-radar",
        "https://github.com/kknee-dev/recruit-hub",
        "https://github.com/Lucluss/2027-2028-China-Campus-Jobs",
        "https://github.com/formulahendry/955.WLB",
    ],
}

# Overseas sources to exclude from China campus pool
OVERSEAS_SOURCES = {"jobstreet_sg", "jobstreet_my", "indeed_sg", "seek_au", "linkedin_us"}
OVERSEAS_CITIES = {"新加坡", "Singapore", "Malaysia", "USA", "UK", "Japan", "Australia", "Sydney", "Melbourne", "Kuala Lumpur"}

WLB_DEFAULT_SET = {
    "microsoft", "微软", "google", "谷歌", "amazon", "亚马逊", "apple", "苹果", "intel", "英特尔",
    "nvidia", "英伟达", "amd", "qualcomm", "高通", "bosch", "博世", "siemens", "西门子", "sap",
    "思爱普", "ibm", "oracle", "甲骨文", "cisco", "思科", "dell", "戴尔", "hp", "惠普", "honeywell",
    "霍尼韦尔", "schneider", "施耐德", "paypal", "ebay", "airbnb", "booking", "ikea", "宜家",
    "decathlon", "迪卡侬", "宝洁", "p&g", "联合利华", "unilever", "玛氏", "mars", "雀巢", "nestle",
    "强生", "阿斯利康", "辉瑞", "礼来", "汇丰", "hsbc", "渣打", "携程", "腾讯", "美的", "迈瑞",
}


def load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(path: Path, obj, compact: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    else:
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _http_get_bytes(url: str, timeout: int = 25, headers: dict = None) -> bytes:
    h = {"User-Agent": "Resume-Craft-Radar/3.0"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def normalize_date(val) -> str:
    """Normalize various date formats (YYYY.MM.DD, YYYY/M/D, ms timestamp, Excel serial) to YYYY-MM-DD."""
    if val is None:
        return ""
    if isinstance(val, (int, float)):
        if val > 1_500_000_000_000:
            return datetime.datetime.fromtimestamp(val / 1000).strftime("%Y-%m-%d")
        if val > 1_500_000_000:
            return datetime.datetime.fromtimestamp(val).strftime("%Y-%m-%d")
        if 40000 <= val <= 55000:
            base = datetime.date(1899, 12, 30)
            return (base + datetime.timedelta(days=int(val))).strftime("%Y-%m-%d")
        return str(val)
    s = str(val).strip()
    if not s:
        return ""
    m = re.search(r"(\d{4})[./年-](\d{1,2})[./月-](\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m2 = re.search(r"^(\d{1,2})[./月-](\d{1,2})日?$", s)
    if m2:
        yr = datetime.date.today().year
        return f"{yr:04d}-{int(m2.group(1)):02d}-{int(m2.group(2)):02d}"
    return s


def normalize_nature(raw: str, company: str = "") -> str:
    raw_s = str(raw or "").strip()
    comp_s = str(company or "").strip()
    comp_l = comp_s.lower()
    txt = f"{raw_s} {comp_s}"

    # 1. Check 事业单位 / 高校 / 医院 / 科研院所 FIRST (prevents e.g. 北京大学汇丰商学院 -> 外企, and never match 事业部!)
    raw_no_bu = raw_s.replace("事业部", "")
    comp_no_bu = comp_s.replace("事业部", "")
    is_corp_bu = "事业部" in comp_s and not re.search(r"大学|学院|医院|研究院|科研院所|政府|机关", comp_no_bu)
    if not is_corp_bu and (any(k in raw_no_bu for k in ["事业单位", "事业编", "高校", "医院", "科研院所", "政府", "机关"]) or re.search(
        r"大学|学院|医学院|附属医院|人民医院|中医院|肿瘤医院|卫生院|疾控中心|中学|小学|幼儿园|科研院所|地质勘查|科学院|党校|人民政府|教育局|卫健委|海关|法院|检察院",
        comp_no_bu,
    )):
        # Allow corporate research institutes of tech/SOE giants to stay 企业 unless raw says 事业
        if not any(corp in comp_s for corp in ["华为", "腾讯", "阿里", "字节", "百度", "美团", "京东", "小米", "比亚迪", "宁德", "招商", "中信", "平安"]):
            return "事业单位"

    # 2. Check 外企 / 跨国 / 四大 (only explicit foreign cues, not substring collisions)
    if any(k in raw_s for k in ["外企", "外资", "合资", "跨国", "四大"]) or any(
        k in comp_l
        for k in [
            "p&g", "宝洁", "联合利华", "unilever", "欧莱雅", "l'oreal", "玛氏", "mars", "雀巢", "nestle",
            "微软", "microsoft", "亚马逊", "amazon", "aws", "苹果", "apple", "谷歌", "google",
            "英特尔", "intel", "英伟达", "nvidia", "博世", "bosch", "西门子", "siemens", "sap",
            "强生", "j&j", "阿斯利康", "辉瑞", "pfizer", "礼来", "lilly", "默沙东", "msd", "罗氏", "诺华", "赛诺菲", "拜耳",
            "汇丰银行", "汇丰科技", "hsbc", "渣打", "花旗", "摩根", "高盛", "瑞银",
            "普华永道", "pwc", "德勤", "deloitte", "安永", "毕马威", "kpmg", "麦肯锡", "贝恩", "bcg", "埃森哲",
            "宜家", "ikea", "迪卡侬", "decathlon", "耐克", "nike", "阿迪达斯", "施耐德", "霍尼韦尔",
            "嘉士伯", "可口可乐", "百事", "达能", "亿滋", "paypal", "airbnb", "tesla", "特斯拉",
            "宝马", "奔驰", "大众汽车", "丰田", "本田", "abb", "巴斯夫", "basf", "壳牌", "欧姆龙",
        ]
    ):
        return "外企"

    # 3. Check 央企 / 国企 / 国有银行
    if any(k in txt for k in [
        "央企", "国企", "央国企", "国央企", "国有", "中国移动", "中国电信", "中国联通", "中国通服", "中国铁塔",
        "国家电网", "南方电网", "国家能源", "国家电投", "华能", "大唐", "华电", "三峡", "中广核", "中核",
        "中国石油", "中石油", "中国石化", "中石化", "中海油", "中国中化", "中国化学",
        "工商银行", "建设银行", "农业银行", "中国银行", "交通银行", "邮储银行", "招商银行", "招商局", "招商租赁", "招商证券", "中信", "光大",
        "华润", "中粮", "保利", "中海", "中国建筑", "中建", "中国中铁", "中铁", "中国铁建", "中交", "中国电建", "中国能建", "中国建筑材料",
        "航天科技", "航天科工", "航空工业", "中国船舶", "中国兵器", "中国电科", "中国中车", "中国商飞", "中国邮政", "中远海运",
        "中国烟草", "中储粮", "宝武", "五矿", "中铝", "国药", "建发", "象屿", "物产中大",
    ]):
        return "央国企"

    return "民企"


# ===== Big-Tech Standard Taxonomy Engine (ByteDance × Tencent × Alibaba × Meituan × FMCG/Big4) =====

# Standardized 12 Industry Sectors (+ fallback)
SECTOR_RULES = [
    ("传媒 / 游戏 / 文旅文娱", r"游戏|互娱|文化|传媒|影视|广电|新闻|出版|艺术|旅游|文旅|酒店|餐饮|娱乐|体育|广告|公关|MCN|直播|音乐|动漫"),
    ("互联网 / AI / 软件", r"互联网|人工智能|大模型|软件|网络安全|云计算|信息传输|信息技术|SaaS|\bAI\b|数据服务|电商平台|社交|搜索引擎|通信运营|电信|联通|移动|5G|光通信|光纤"),
    ("金融 / 银行 / 券商", r"金融|银行|证券|券商|基金|期货|保险|信托|投融资|资管|财富管理|农商行|城商行|信用社|支付|征信|评级|财务公司|融资租赁|租赁"),
    ("快消 / 零售 / 电商", r"快消|零售|食品|酒水|饮料|美妆|日化|护理|电商|跨境|服装|纺织|鞋服|百货|超市|连锁|商贸|贸易|批发|家居|厨卫|农林|畜牧|农业|烟草|消费品"),
    ("消费电子 / 芯片 / 硬件", r"半导体|芯片|集成电路|消费电子|光学|光电|硬件|电子|智能家居|家电|电器|机器人|无人机|物联网|安防|声学|显示|面板|传感器|手机|电脑|通信设备"),
    ("汽车 / 新能源 / 出行", r"汽车|车企|新能源|智能驾驶|自动驾驶|锂电|动力电池|储能|充电|出行|整车|零部件|车载|电池|光伏|风电"),
    ("先进制造 / 装备 / 军工", r"机械|装备|自动化|智能制造|工业|航空|航天|船舶|国防|军工|卫星|轨道交通装备|仪器|仪表|模具|精密|重工|制造业|制造"),
    ("能源 / 化工 / 建筑基建", r"能源|电力|电网|燃气|核能|石油|石化|化工|化学|矿产|钢铁|冶金|有色|煤炭|建筑|市政|工程|基建|水利|环保|环境|建材|规划|园林|水务|热力"),
    ("医药 / 医疗 / 生命科学", r"医药|制药|生物|医疗|医院|器械|健康|卫生|临床|基因|诊断|康复|牙科|眼科|药业|生命科学"),
    ("咨询 / 专业服务 / 地产", r"咨询|审计|税务|会计|律所|法律|商务服务|人力|猎头|物业|产业园|商业租赁|地产|房产|翻译|知识产权|检测|认证|专业服务|会展"),
    ("物流 / 交通 / 供应链", r"物流|仓储|快递|邮政|交通|运输|航空运输|航运|港口|铁路|货运|供应链|顺丰|菜鸟"),
    ("教育 / 科研 / 公共事业", r"教育|培训|学校|大学|学院|高校|科研|研究院|研究所|实验室|学术|政府|机关|事业单位|非盈利|协会|公益|社工"),
]

COMP_SECTOR_HINTS = [
    ("传媒 / 游戏 / 文旅文娱", r"米哈游|库洛|叠纸|莉莉丝|鹰角|灵犀|西山居|三七|完美世界|游族|巨人|波克|乐元素|趣加|腾讯音乐|网易云|芒果|爱奇艺|优酷|B站|哔哩|光线|华策|中影|新华|央视|SMG|广电|泡泡玛特|乐信圣文|麦当劳|星巴克|肯德基|百胜|海底捞|华住|锦江|万豪|希尔顿|迪士尼|环球影城"),
    ("金融 / 银行 / 券商", r"银行|农行|工行|建行|中行|交行|邮储|招行|招银|兴业|浦发|民生|中信|光大|华夏|平安|广发|浙商|恒丰|渤海|汇丰|HSBC|渣打|花旗|摩根|高盛|瑞银|中金|证券|华泰|国泰君安|海通|申万|银河|国信|东方财富|同花顺|九方智投|中国人寿|人保|太保|泰康|友邦|银联|网联|基金|信托|期货|保险|租赁|金科"),
    ("互联网 / AI / 软件", r"字节|腾讯|阿里|美团|拼多多|百度|京东|网易|快手|小红书|携程|滴滴|蚂蚁|华为|奇安信|深信服|科大讯飞|商汤|旷视|智谱|月之暗面|MiniMax|北森|58同城|贝壳|得物|微博|知乎|金山|用友|金蝶|帆软|神州信息|满帮|去哪儿|同程|美图|映客|陌陌|拉勾|BOSS|脉脉|飞书|钉钉|高德|阿里云|腾讯云|火山|抖音|TikTok|微软|谷歌|Google|Amazon|亚马逊|SAP|Oracle|IBM|Salesforce|PayPal|Shopee|Airbnb|Booking|中国移动|中国电信|中国联通|中国通服|中国通信|铁塔"),
    ("消费电子 / 芯片 / 硬件", r"美的|海尔|格力|海信|TCL|小米|OPPO|vivo|荣耀|苹果|Apple|联想|海康威视|大华|大疆|歌尔|立讯|蓝思|京东方|华星|绿联|安克|Anker|韶音|影石|Insta360|拓竹|大寰|追觅|石头科技|科沃斯|九号|小天才|步步高|传音|英伟达|NVIDIA|英特尔|Intel|AMD|高通|Qualcomm|德州仪器|博通|联发科|中芯|北方华创|卓胜微|兆易|韦尔|寒武纪|壁仞|摩尔线程|沐曦|曦望|汇川|雷赛|施耐德|西门子|霍尼韦尔|飞利浦|索尼|松下|戴尔|惠普|思科|智平方|图拉斯"),
    ("汽车 / 新能源 / 出行", r"宁德时代|比亚迪|理想|蔚来|小鹏|赛力斯|吉利|奇瑞|长城|长安|上汽|一汽|广汽|北汽|东风|宇通|特斯拉|Tesla|宝马|奔驰|大众|丰田|本田|博世|采埃孚|亿纬|国轩|欣旺达|中创新航|隆基|阳光电源|通威|晶科|天合|金风|远景|明阳|小马智行|文远知行|轻舟智航|地平线|黑芝麻|Momenta|酷睿程|飞步|禾赛|速腾|德赛西威|经纬恒润|福耀"),
    ("快消 / 零售 / 电商", r"宝洁|P&G|联合利华|欧莱雅|玛氏|雀巢|可口可乐|百事|达能|亿滋|嘉士伯|百威|茅台|五粮液|伊利|蒙牛|农夫山泉|元气森林|康师傅|统一|旺旺|海天|李锦记|双汇|牧原|温氏|新希望|中粮|华润万家|永辉|盒马|山姆|沃尔玛|宜家|IKEA|迪卡侬|耐克|Nike|阿迪|安踏|李宁|波司登|优衣库|ZARA|LVMH|雅诗兰黛|资生堂|花西子|珀莱雅|薇诺娜|贝泰妮|名创优品|曼伦|FMG|SHEIN|Temu|希音|赛维|致欧|乐歌|三只松鼠|良品铺子|蜜雪|瑞幸|霸王茶姬|喜茶"),
    ("咨询 / 专业服务 / 地产", r"麦肯锡|波士顿|BCG|贝恩|Bain|罗兰贝格|科尔尼|埃森哲|Accenture|普华永道|PwC|德勤|Deloitte|安永|EY|毕马威|KPMG|立信|天健|科锐|万宝盛华|任仕达|仲量联行|世邦魏理仕|第一太平|万科|保利|中海|龙湖|华润置地|绿城|招商蛇口|滨江|越秀|金地|碧桂园|链家|自如"),
    ("能源 / 化工 / 建筑基建", r"国家电网|南方电网|华能|大唐|华电|国电投|国家能源|三峡|中广核|中核|中石油|中石化|中海油|中化|万华|恒力|荣盛|宝武|鞍钢|五矿|中铝|紫金|陕煤|兖矿|中国建筑|中建|中国中铁|中铁|中国铁建|中交|中国电建|中国能建|中国化学|中国冶金|上海建工|隧道股份|巴斯夫|BASF|陶氏|杜邦|壳牌|BP|道达尔|地质勘查"),
    ("医药 / 医疗 / 生命科学", r"恒瑞|迈瑞|药明|联影|百济神州|信达|君实|复星医药|云南白药|片仔癀|华东医药|石药|齐鲁制药|扬子江|国药|华润医药|上药|九州通|爱尔眼科|通策|金域|华大|强生|辉瑞|阿斯利康|默沙东|礼来|罗氏|诺华|赛诺菲|拜耳|美敦力|雅培|GE医疗|飞利浦医疗|医院|医学院|卫生院|疾控"),
    ("先进制造 / 装备 / 军工", r"航空工业|航天科技|航天科工|中船|中国船舶|兵器|中电科|中国中车|中车|商飞|航发|三一|徐工|中联重科|潍柴|振华|海天国际|树根|中集|福田|迈为|先导智能|捷佳|北方重工|沈鼓|哈电|东方电气|上海电气|特变电工|正泰|公牛|欧姆龙|发那科|ABB|库卡|卡特彼勒|建筑设备"),
    ("物流 / 交通 / 供应链", r"顺丰|京东物流|中通|圆通|韵达|申通|极兔|德邦|跨越|菜鸟|中国邮政|中远海运|招商轮船|国航|东航|南航|海航|厦航|川航|春秋航空|机场|地铁|轨交|铁路局|港务|港口|DHL|FedEx|UPS|马士基|中外运|物产中大|建发|象屿|国贸"),
    ("教育 / 科研 / 公共事业", r"大学|学院|中学|小学|幼儿园|学校|研究院|研究所|科学院|实验室|新东方|好未来|学而思|高途|粉笔|中公|华图|作业帮|猿辅导|网易有道|教育部|人才中心|政府|海关|法院|检察院|公安|气象"),
]

# 2-Level Job Family Rules (classified STRICTLY from roles + batch + role-tags in company, NEVER raw industry!)
FAMILY_RULES = [
    ("运营", r"运营|社媒|KOL|MCN|内容策划|内容编辑|新媒体|短视频|直播|主播|用户增长|活动策划|活动执行|社区|电商|店铺|买手|商品运营|客户运营|商家运营|品类运营|出海运营|跨境运营|信息流|AIGC内容|Operation|E-Commerce", [
        ("内容/新媒体运营", r"内容|新媒体|社媒|小红书|抖音|公众号|短视频|编辑|文案|AIGC|KOL|达人"),
        ("用户/活动运营", r"用户|活动|社群|社区|增长|留存|私域|会员|拉新"),
        ("电商/商家运营", r"电商|商家|店铺|类目|品类|商品运营|直播|主播|跨境|出海"),
        ("产品/商业运营", r"产品运营|商业运营|策略运营|数据运营|游戏运营|业务运营|运营类"),
    ]),
    ("市场", r"市场|营销|品牌|公关|\bPR\b|传播|推广|广告|媒介|企划|渠道营销|整合营销|市场调研|洞察|用户研究|Marketing|Brand|\bGTM\b", [
        ("品牌/整合营销", r"品牌|整合营销|Brand|GTM|品宣|企划|全案"),
        ("市场策划/推广", r"市场|营销|推广|活动营销|线上营销|线下营销|区域市场"),
        ("公关/PR传播", r"公关|\bPR\b|传播|政府关系|\bGR\b|公共关系|媒介|媒体"),
        ("广告投放/洞察", r"投放|广告|SEM|SEO|信息流|市场调研|用户研究|消费者洞察|CMK"),
    ]),
    ("销售", r"销售|客户经理|\bBD\b|渠道|拓展|商务|商业化|大客户|\bKA\b|采销|招商|客户发展|客户成功|售前|解决方案|外贸|国际贸易|海外业务|门店|零售管理|Sales|Account|Business Development", [
        ("大客户/KA销售", r"大客户|\bKA\b|政企|企业客户|客户经理|Key Account"),
        ("商业化/BD拓展", r"商业化|\bBD\b|商务|拓展|合作|生态|招商|广告销售"),
        ("渠道/区域销售", r"渠道|区域销售|省区|地推|终端|门店|海外销售|外贸|国际贸易|国际业务"),
        ("采销/客户成功", r"采销|客户成功|CSM|售前|解决方案|客服|服务支持|销售类"),
    ]),
    ("管培", r"管培|培训生|储备干部|储干|TET|GMTP|LTDP|未来领袖|管理类|经营管理|总裁办|青芒|启航|星火|润未来|美的小将|U家|Management Trainee|\bMT\b", [
        ("综合管培生", r"综合|管培|培训生|储备干部|储干|TET|GMTP|LTDP|未来领袖|管理类|经营管理|\bMT\b"),
        ("营销/商业管培", r"营销管培|市场管培|销售管培|商业管培|零售管培|电商管培"),
    ]),
    ("职能", r"人力|\bHR\b|HRBP|招聘专员|招聘经理|招聘实习|招聘顾问|招聘运营|校招运营|人才招聘|薪酬|绩效|培训发展|组织发展|\bOD\b|企业文化|财务|会计|审计|税务|出纳|资金|财经|财会|法务|合规|内控|知识产权|行政|综合管理|综合类|职能|党务|党建|文秘|董办|证券事务|公共事务|总务|\bEHS\b", [
        ("人力资源/HR", r"人力|\bHR\b|HRBP|招聘专员|招聘经理|招聘实习|招聘顾问|人才招聘|薪酬|绩效|组织发展|\bOD\b|企业文化|员工关系|培训发展"),
        ("财务/会计审计", r"财务|会计|财会|审计|税务|财经|资金|出纳|成本核算|总账"),
        ("法务/合规风控", r"法务|律师|合规|内控|知识产权|专利|法学"),
        ("行政/综合职能", r"行政|综合管理|综合类|职能|党务|党建|文秘|秘书|总裁办|董办|公共事务|后勤|总务"),
    ]),
    ("产品", r"产品经理|产品类|AI产品|产品策划|产品专员|产品助理|商业产品|数据产品|策略产品|硬件产品|金融产品|游戏策划|数值策划|关卡策划|文案策划|项目管理|项管|PMO|\bPM\b|(?:^|[\s/、|｜,，])产品(?:$|[\s/、|｜,，])", [
        ("互联网/AI产品", r"产品经理|AI产品|产品类|产品策划|产品专员|产品助理|策略产品|硬件产品|\bPM\b|(?:^|[\s/、|｜,，])产品(?:$|[\s/、|｜,，])"),
        ("商业/金融产品", r"商业产品|数据产品|金融产品|B端产品|供应链产品"),
        ("游戏策划", r"游戏策划|数值|关卡|系统策划|战斗策划|剧情策划|策划类"),
        ("项目管理/PMO", r"项目管理|项管|PMO|项目经理|项目专员|交付管理"),
    ]),
    ("金融商分", r"商业分析|商分|数据分析|数据科学|战略|投资|投融资|投行|IBD|行研|行业研究|证券研究|量化|精算|风控|信贷|柜员|金融|银行|基金|券商|咨询|顾问|管理咨询|商业洞察|\bBA\b|\bDA\b|Consulting", [
        ("商业分析/DA", r"商业分析|商分|数据分析|数据科学|经营分析|商业洞察|\bBA\b|\bDA\b"),
        ("战略/管理咨询", r"战略|咨询|顾问|战投|战规|管理咨询|Consulting"),
        ("银行/投行券商", r"银行|柜员|信贷|投行|IBD|券商|证券|行研|行业研究|固定收益|交易员"),
        ("基金/保险/风控", r"基金|保险|精算|投资|投融资|资管|信托|风控|金融"),
    ]),
    ("供应链", r"供应链|采购|寻源|Sourcing|物流|仓储|计划|\bPMC\b|调度|关务|报关|进出口|单证|货代|航运|运力|生产计划|库存|物料|商品企划|生鲜采购|Supply Chain|Procurement|Logistics", [
        ("采购/寻源", r"采购|寻源|Sourcing|Procurement|供应商管理|SQE|招标"),
        ("供应链/计划", r"供应链|计划|\bPMC\b|库存|物料|产销协同|S&OP|Supply Chain"),
        ("物流/仓储运营", r"物流|仓储|运力|调度|关务|报关|单证|货代|运输|配送|Logistics"),
    ]),
    ("设计", r"设计|\bUI\b|\bUX\b|交互|视觉|平面|美工|原画|游戏美术|3D|动效|插画|工业设计|ID设计|包装设计|空间设计|服装设计|摄影|摄像|后期|剪辑|编导|导演|制片|音频|音效|配音|美术", [
        ("UI/UX交互设计", r"\bUI\b|\bUX\b|交互|体验设计|UED"),
        ("视觉/品牌设计", r"视觉|平面|品牌设计|包装|美工|设计类|工业设计|ID设计|空间设计|服装设计"),
        ("游戏美术/动效", r"游戏美术|原画|3D|建模|动效|特效|美术|音频|音效"),
        ("编导/影视后期", r"编导|导演|剪辑|后期|摄影|摄像|制片|视频制作"),
    ]),
    ("技术", r"研发|开发|工程师|算法|架构|后端|前端|全栈|客户端|Android|iOS|鸿蒙|Java|Python|C\+\+|Go|Golang|Rust|测试|测开|\bQA\b|运维|SRE|网络安全|信息安全|网安|大数据|数据开发|数仓|DBA|\bAI\b|大模型|机器学习|深度学习|NLP|CV|芯片|\bIC\b|FPGA|Soc|射频|硬件|嵌入式|单片机|PCB|结构|机械|电气|自动化|工艺|制造|质量|品质|材料|化工|土木|建筑|给排水|暖通|测绘|地质|通信|\bIT\b|技术类|软件|计算机|工程类|仿真|控制|(?:^|[\s/、|｜,，])技术(?:$|[\s/、|｜,，])", [
        ("软件/前后端开发", r"后端|前端|全栈|客户端|Java|C\+\+|Go|Python|Android|iOS|鸿蒙|软件开发|研发工程师|应用开发|\bIT\b|开发"),
        ("AI/算法/大模型", r"算法|\bAI\b|大模型|LLM|Agent|机器学习|深度学习|NLP|CV|推荐|搜索|量化研发|语音|多模态|智驾"),
        ("数据/测试/运维安全", r"测试|测开|\bQA\b|运维|SRE|网络安全|信息安全|网安|大数据|数据开发|数仓|ETL|DBA|技术支持"),
        ("芯片/硬件/嵌入式", r"芯片|\bIC\b|FPGA|Soc|射频|硬件|嵌入式|PCB|声学|光学|电子|器件|天线|驱动"),
        ("机械/电气/制造工程", r"机械|电气|自动化|结构|工艺|质量|品质|制造|材料|化工|土木|建筑|暖通|能源|电力|控制|工程技术|工程管理|造价|安全工程"),
    ]),
]

FAMILY_TO_BEST_JD = {
    "运营": "bytedance-xhs-ops",
    "销售": "bytedance-sales-bd",
    "市场": "bigtech-marketing",
    "管培": "bigtech-mt",
    "职能": "bigtech-hr-hrbp",
    "产品": "bigtech-pm",
    "金融商分": "bigtech-ba",
    "供应链": "bigtech-ba",
    "设计": "bytedance-xhs-ops",
    "技术": "bigtech-pm",
}

FAMILY_TO_LEGACY_TRACK = {
    "运营": "运营/内容",
    "销售": "销售/BD",
    "市场": "市场/营销",
    "管培": "管培/储干",
    "职能": "HR/职能",
    "产品": "产品/项管",
    "金融商分": "商分/金融",
    "供应链": "供应链/物流",
    "设计": "设计/创意",
    "技术": "研发/技术/专业岗",
    "医疗教育": "医疗/教育/科研",
    "综合多岗": "管培/储干",
}

CANONICAL_CITIES = [
    # 一线与新一线核心城市
    "北京", "上海", "深圳", "广州", "杭州", "成都", "南京", "武汉", "苏州", "西安",
    "重庆", "天津", "长沙", "合肥", "郑州", "青岛", "厦门", "宁波", "佛山", "东莞",
    "无锡", "济南", "福州", "大连", "沈阳", "哈尔滨", "长春", "昆明", "贵阳", "南宁",
    "南昌", "太原", "石家庄", "雄安", "珠海", "惠州", "中山", "常州", "南通", "温州",
    "嘉兴", "绍兴", "金华", "泉州", "烟台", "潍坊", "徐州", "扬州", "海口", "三亚",
    "兰州", "乌鲁木齐", "银川", "西宁", "呼和浩特", "拉萨", "香港", "澳门", "台湾",
    # 华东地级市与强县级市
    "芜湖", "湖州", "台州", "舟山", "衢州", "丽水", "盐城", "镇江", "泰州", "淮安",
    "宿迁", "连云港", "昆山", "常熟", "张家港", "太仓", "义乌", "马鞍山", "滁州", "蚌埠",
    "阜阳", "安庆", "宣城", "铜陵", "六安", "黄山", "漳州", "莆田", "宁德", "龙岩",
    "三明", "南平", "赣州", "九江", "上饶", "宜春", "吉安", "抚州", "景德镇", "新余",
    "威海", "淄博", "临沂", "济宁", "东营", "德州", "泰安", "日照", "滨州", "聊城",
    "菏泽", "枣庄",
    # 华南地级市
    "汕头", "江门", "肇庆", "湛江", "清远", "河源", "韶关", "揭阳", "茂名", "梅州",
    "潮州", "阳江", "汕尾", "云浮", "柳州", "桂林", "北海", "梧州", "玉林", "钦州",
    # 华北与东北地级市
    "保定", "唐山", "廊坊", "邯郸", "沧州", "秦皇岛", "邢台", "张家口", "承德", "衡水",
    "包头", "鄂尔多斯", "赤峰", "大同", "长治", "运城", "晋中", "临汾",
    "吉林", "四平", "延边", "鞍山", "抚顺", "锦州", "营口", "盘锦", "大庆", "齐齐哈尔", "牡丹江",
    # 华中地级市
    "洛阳", "新乡", "南阳", "许昌", "焦作", "安阳", "开封", "商丘", "信阳", "平顶山",
    "宜昌", "襄阳", "荆州", "孝感", "黄石", "黄冈", "十堰", "荆门", "鄂州", "咸宁",
    "株洲", "湘潭", "岳阳", "衡阳", "常德", "郴州", "益阳", "永州", "怀化", "邵阳", "娄底",
    # 西南与西北地级市
    "绵阳", "德阳", "宜宾", "泸州", "南充", "乐山", "眉山", "达州", "自贡", "内江", "遂宁", "攀枝花",
    "遵义", "六盘水", "毕节", "曲靖", "大理", "玉溪", "红河", "保山",
    "咸阳", "宝鸡", "榆林", "渭南", "延安", "汉中", "天水", "酒泉", "克拉玛依", "喀什", "伊犁",
]
DISTRICT_TO_CITY = {
    "昌平": "北京", "海淀": "北京", "朝阳": "北京", "丰台": "北京", "大兴": "北京", "顺义": "北京", "通州": "北京", "亦庄": "北京",
    "浦东": "上海", "闵行": "上海", "徐汇": "上海", "嘉定": "上海", "松江": "上海", "张江": "上海", "虹桥": "上海",
    "南山": "深圳", "福田": "深圳", "宝安": "深圳", "龙岗": "深圳", "天河": "广州", "余杭": "杭州", "滨江": "杭州",
}
OVERSEAS_CITY_RE = re.compile(r"海外|新加坡|菲律宾|印度尼西亚|印尼|马来西亚|泰国|越南|日本|韩国|美国|英国|德国|法国|澳洲|澳大利亚|欧洲|北美|中东|迪拜|阿联酋|俄罗斯|印度|巴西|墨西哥|沙特|非洲|Singapore|USA|UK|Japan|Malaysia|Global", re.I)

HARD_NON_BIZ_RE = re.compile(
    r"主治医师|医师|医生|护师|护士|临床医学|药剂师|外科|内科|口腔科|麻醉|检验科|中小学教师|语文教师|数学教师|化学教师|物理教师|生物教师|体育教师|焊工|电工|钳工|普工|操作工|叉车",
    re.I,
)


def normalize_sector(raw_ind: str, comp: str, roles: str) -> str:
    ind = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", str(raw_ind or "")).strip()
    generic = {"", "内推直达", "综合", "央国企", "民企", "民营企业", "国央企", "央企", "其他", "导入来源", "多元化综合业务集团公司/投资集团", "集团", "企业", "服务业", "居民服务、修理和其他服务业", "租赁和商务服务业"}
    # Company-level priority for well-known game/finance/auto/fmcg brands when raw industry is generic or overly broad
    if ind in generic or ind in ("互联网大厂", "互联网/人工智能/软件/网络安全/游戏", "制造业"):
        for sec, pat in COMP_SECTOR_HINTS:
            if re.search(pat, comp or "", re.I):
                return sec
    if ind and ind not in generic:
        for sec, pat in SECTOR_RULES:
            if re.search(pat, ind, re.I):
                return sec
    for sec, pat in COMP_SECTOR_HINTS:
        if re.search(pat, comp or "", re.I):
            return sec
    if ind:
        for sec, pat in SECTOR_RULES:
            if re.search(pat, ind, re.I):
                return sec
    r = str(roles or "")
    if re.search(r"医师|护士|药师|临床|检验科|麻醉", r):
        return "医药 / 医疗 / 生命科学"
    if re.search(r"中小学教师|语文教师|数学教师|英语教师|辅导员|讲师|教授", r):
        return "教育 / 科研 / 公共事业"
    if re.search(r"游戏策划|游戏美术|关卡设计|数值策划", r):
        return "传媒 / 游戏 / 文旅文娱"
    return "综合集团 / 其他"


def normalize_cities(raw_city: str) -> tuple:
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", str(raw_city or "")).strip()
    if not s or s in ("不限", "全国", "全国多地", "多地", "各地", "待定", "-"):
        return ["全国多地"], "全国多地"
    found = []
    seen_c = set()
    for c in CANONICAL_CITIES:
        pos = s.find(c)
        if pos != -1 and c not in seen_c:
            # Avoid matching 吉林 city inside 吉林省长春 when 长春 is already present
            if c == "吉林" and "吉林省" in s and any(x in s for x in ("长春", "四平", "延边", "通化", "白山", "松原", "白城", "辽源")):
                continue
            found.append((pos, c))
            seen_c.add(c)
    for dist, parent_c in DISTRICT_TO_CITY.items():
        pos = s.find(dist)
        if pos != -1 and parent_c not in seen_c:
            found.append((pos, parent_c))
            seen_c.add(parent_c)
    found.sort(key=lambda x: x[0])
    found = [c for _, c in found]
    if OVERSEAS_CITY_RE.search(s) and "海外" not in found:
        found.append("海外")
    if ("全国" in s or "多地" in s) and not found:
        return ["全国多地"], "全国多地"
    if not found:
        # Clean short fallback token (e.g. standalone province like 广东/江苏/浙江)
        first_tok = re.split(r"[\s,，、/；;|｜]+", s)[0]
        first_tok = re.sub(r"(?:省|市|自治区|特别行政区)$", "", first_tok)[:10]
        return [first_tok or "全国多地"], (first_tok or "全国多地")
    if len(found) == 1:
        disp = found[0] + (" 等多地" if ("全国" in s or "等" in s) else "")
    elif len(found) == 2:
        disp = f"{found[0]} · {found[1]}"
    else:
        disp = f"{found[0]} · {found[1]} 等{len(found)}城"
    return found, disp


def normalize_deadline_display(dl_raw: str) -> tuple:
    """Return (short_deadline, deadline_note) so card badges NEVER overflow."""
    s = re.sub(r"[\u200b\u200c\u200d\ufeff\r\n]+", " ", str(dl_raw or "")).strip()
    if not s:
        return "招满即止", ""
    # Pure YYYY-MM-DD
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s, ""
    # If short enough already (<= 10 chars), keep clean
    if len(s) <= 10:
        m = re.search(r"(\d{4})[./年-](\d{1,2})[./月-](\d{1,2})", s)
        if m:
            return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", ""
        return s, ""
    # Long explanatory text -> extract concise badge + save full text as deadlineNote
    note = s
    m_full = re.search(r"截止[约于为：:\s]*(\d{4})[./年-](\d{1,2})[./月-](\d{1,2})", s) or re.search(r"(\d{4})[./年-](\d{1,2})[./月-](\d{1,2})[\s]*截止", s)
    if m_full:
        return f"{int(m_full.group(1)):04d}-{int(m_full.group(2)):02d}-{int(m_full.group(3)):02d}", note
    m_md = re.search(r"截止[约于为：:\s]*(\d{1,2})[./月-](\d{1,2})", s)
    if m_md:
        return f"{int(m_md.group(1))}月{int(m_md.group(2))}日止", note
    if "招满即止" in s:
        return "招满即止", note
    m_mon = re.search(r"预计[^\d]*(\d{1,2}[-~到]\d{1,2}月|\d{1,2}月)", s)
    if m_mon:
        return f"预计{m_mon.group(1)}", note
    if "待官网" in s or "待发布" in s or "未发布" in s:
        return "待官网公告", note
    return "见官网公告", note


def normalize_programs(batch: str, roles: str, comp: str, has_mt: bool) -> tuple:
    b_str = str(batch or "")
    r_str = str(roles or "")
    c_str = str(comp or "")
    # If company/roles explicitly declare 秋招/校招/博士 without 实习, don't let generic sheet batch "实习/校招·内推" add 实习
    if b_str == "实习/校招·内推" and re.search(r"秋招|校招|博士|技术大咖", c_str) and "实习" not in c_str and "实习" not in r_str:
        b_str = "27届校招"
    txt = f"{b_str} {r_str} {c_str}"
    progs = []
    if any(k in txt for k in ["暑期实习", "暑期", "实习转正", "ByteIntern", "青桔", "腾飞实习"]):
        progs.append("暑期实习")
    if any(k in txt for k in ["日常实习", "寒假实习", "实习生", "实习"]) and "暑期实习" not in progs:
        progs.append("日常实习")
    elif any(k in txt for k in ["日常实习", "寒假实习"]):
        progs.append("日常实习")
    if any(k in txt for k in ["秋招", "春招", "校招", "正式批", "提前批", "补录", "27届", "2027届", "26届", "2026届", "应届"]):
        progs.append("校招全职")
    if has_mt or any(k in txt for k in ["管培", "培训生", "储备干部", "储干", "TET", "GMTP", "LTDP", "青云", "青芒", "启航", "润未来", "美的小将", "U家"]):
        progs.append("管培专项")
    if not progs:
        progs.append("校招全职")

    # Single compact display label
    if "暑期实习" in progs and "校招全职" in progs:
        lbl = "校招 · 暑期实习"
    elif "日常实习" in progs and "校招全职" in progs:
        lbl = "校招 · 实习"
    elif "管培专项" in progs and len(progs) == 1:
        lbl = "管培专项"
    elif "暑期实习" in progs:
        lbl = "暑期实习"
    elif "日常实习" in progs:
        lbl = "日常/寒假实习"
    elif "提前批" in b_str:
        lbl = "校招提前批"
    elif "春招" in b_str or "补录" in b_str:
        lbl = "春招/补录"
    else:
        lbl = "27届校招"
    return progs, lbl


def clean_company_display(comp: str) -> str:
    s = re.sub(r"\s+", " ", str(comp or "")).strip()
    # Strip verbose hospital / institutional parenthetical aliases (>14 chars inside parens) for card display
    if len(s) > 22:
        short = re.sub(r"[（(][^）)]{10,}[）)]", "", s).strip()
        if len(short) >= 4:
            s = short
    return s


def clean_roles_display(roles: str) -> str:
    s = str(roles or "").replace("\r", " ").replace("\n", " · ")
    s = re.sub(r"\s*[|｜/、;；]\s*", " · ", s)
    s = re.sub(r"(?:\s*·\s*){2,}", " · ", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" ·")
    return s or "查看官网在招岗位"


def classify_job(job: dict, wlb_names: set = None) -> dict:
    roles = str(job.get("roles") or "")
    comp = str(job.get("company") or "")
    batch = str(job.get("batch") or "")
    ind = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", str(job.get("industry") or "")).strip()
    wlb_set = wlb_names or WLB_DEFAULT_SET

    # Normalize dates & metadata cleanly
    start_d = normalize_date(job.get("startDate") or job.get("publishDate") or job.get("firstSeenDate") or job.get("updated"))
    upd_d = normalize_date(job.get("updated") or start_d)
    dl_short, dl_note = normalize_deadline_display(job.get("deadlineNote") or job.get("deadline") or "")

    job["startDate"] = start_d or upd_d or datetime.date.today().strftime("%Y-%m-%d")
    job["updated"] = upd_d or job["startDate"]
    job["deadline"] = dl_short
    if dl_note:
        job["deadlineNote"] = dl_note
    job["nature"] = normalize_nature(job.get("nature", ""), comp)

    # Source group: my_sheet vs open_pool
    src = str(job.get("source") or "")
    if any(k in src for k in ["腾讯文档", "飞书", "导入", "我的"]):
        job["sourceGroup"] = "my_sheet"
    else:
        job["sourceGroup"] = "open_pool"

    # Fortune 500 & 955 WLB flags
    comp_l = comp.lower()
    job["isFortune500"] = any(f.lower() in comp_l for f in FORTUNE500_AND_WAIQI_COMPANIES)
    job["isWlb"] = any(w in comp_l for w in wlb_set)

    # 1. Standardized Sector (12 clean industries)
    job["sector"] = normalize_sector(ind, comp, roles)

    # 2. Big-Tech 2-Level Job Families (NEVER polluted by raw industry keywords!)
    comp_role_hint = comp if re.search(r"管培|培训生|TET|储备|营销专场|技术大咖|研发专场|实习|校招", comp, re.I) else ""
    role_txt = f"{roles} {batch} {comp_role_hint}"

    families = []
    sub_roles = []
    # Academic / Postdoc / Clinical pure-track override
    is_pure_academic_or_clinical = bool(re.search(r"博士后|主治医师|住院医师|临床医师|护士|护师|中小学教师|辅导员|班主任", roles)) and not re.search(r"运营|市场|营销|销售|管培|产品经理|人力资源|财务|法务|行政", roles)
    if is_pure_academic_or_clinical:
        families = ["医疗教育"]
    else:
        for fam, pat, sub_rules in FAMILY_RULES:
            if re.search(pat, role_txt, re.I):
                families.append(fam)
                for sname, spat in sub_rules:
                    if re.search(spat, role_txt, re.I) and sname not in sub_roles:
                        sub_roles.append(sname)
                        if len(sub_roles) >= 6:
                            break

    if not families:
        if HARD_NON_BIZ_RE.search(roles) or re.search(r"教师|讲师|教授|科研|博士后|医疗|医学|护理|药学", roles):
            families = ["医疗教育"]
        elif re.search(r"100\+|全岗|综合|多岗|见公告|校招岗位|待定", roles):
            families = ["综合多岗"]
        else:
            families = ["技术"]

    biz_families = {"运营", "市场", "销售", "管培", "职能", "产品", "金融商分", "供应链"}
    has_biz = any(f in biz_families for f in families) or ("综合多岗" in families)
    biz_fit = has_biz and not HARD_NON_BIZ_RE.search(roles)

    # Primary family selection (prefer user-relevant business family if present, else first)
    primary_fam = families[0]
    for pref in ("运营", "市场", "销售", "管培", "产品", "金融商分", "职能", "供应链", "设计", "技术", "医疗教育", "综合多岗"):
        if pref in families:
            primary_fam = pref
            break

    # Normalized programs, cities, and display-safe strings
    progs, prog_lbl = normalize_programs(batch, roles, comp, "管培" in families)
    cities, city_disp = normalize_cities(job.get("city") or "")

    job["jobFamilies"] = families
    job["subRoles"] = sub_roles
    job["primaryFamily"] = primary_fam
    job["isMultiRole"] = len(families) >= 3 or "综合多岗" in families
    job["programs"] = progs
    job["programLabel"] = prog_lbl
    job["cities"] = cities
    job["cityDisplay"] = city_disp
    job["companyDisplay"] = clean_company_display(comp)
    job["rolesDisplay"] = clean_roles_display(roles)
    job["bizFit"] = biz_fit
    # Keep legacy `tracks` accurate for backward compatibility
    legacy_tracks = []
    for f in families:
        lt = FAMILY_TO_LEGACY_TRACK.get(f)
        if lt and lt not in legacy_tracks:
            legacy_tracks.append(lt)
    job["tracks"] = legacy_tracks or ["研发/技术/专业岗"]
    job["bestJdId"] = FAMILY_TO_BEST_JD.get(primary_fam, "bytedance-xhs-ops")
    return job


# ===== Channel 0: formulahendry/955.WLB Whitelist =====
def fetch_wlb_whitelist() -> tuple:
    names = set(WLB_DEFAULT_SET)
    try:
        raw = _http_get_bytes("https://raw.githubusercontent.com/formulahendry/955.WLB/master/README.md", 12).decode("utf-8", errors="ignore")
        added = 0
        for line in raw.splitlines():
            m = re.match(r"^\s*[\*-]\s+([A-Za-z0-9\u4e00-\u9fa5&.\s]{2,32}?)\s*[-–—(（]", line)
            if m:
                nm = m.group(1).strip().lower()
                if len(nm) >= 2 and nm not in ("目前名单", "不能保证", "就算部门", "名单中部分"):
                    names.add(nm)
                    added += 1
        return names, f"955.WLB 白名单(36k★): 加载 {len(names)} 家高WLB企业标识"
    except Exception:
        return names, f"955.WLB 白名单(本地内置): 加载 {len(names)} 家企业标识"


# ===== Channel 1: sin0317/autumn-recruit-workbench (2027 Big-Tech & SOE Pool) =====
def sync_github_autumn_2027() -> tuple:
    url = "https://raw.githubusercontent.com/sin0317/autumn-recruit-workbench/main/recruit-data.json"
    try:
        obj = json.loads(_http_get_bytes(url, 15).decode("utf-8"))
        recs = obj.get("records") or []
        out = []
        for r in recs:
            cat = r.get("category") or "综合"
            pub = normalize_date(r.get("publishedAt") or "")
            out.append({
                "id": f"gh_aut_{r.get('id', abs(hash(r.get('org', ''))) % 10**8)}",
                "source": "开源·27届大厂央企池",
                "company": (r.get("org") or "").strip(),
                "industry": cat,
                "nature": cat,
                "batch": r.get("batch") or "27届秋招",
                "roles": (r.get("position") or "综合校招岗位").strip(),
                "city": r.get("city") or "全国多地",
                "startDate": pub or datetime.date.today().strftime("%Y-%m-%d"),
                "updated": pub or datetime.date.today().strftime("%Y-%m-%d"),
                "deadline": r.get("deadline") or r.get("deadlineNote") or "尽快投递",
                "education": r.get("target") or "2027届本科及以上",
                "code": "",
                "url": r.get("url") or "",
                "jdRaw": " | ".join([x for x in [r.get("target"), r.get("deadlineNote"), r.get("source")] if x]),
            })
        return out, f"27届大厂央企池: 同步 {len(out)} 家官方直投"
    except Exception as exc:
        return [], f"27届大厂央企池跳过: {exc}"


# ===== Channel 2: ruyi1/campus-radar (Uncapped Daily Official Big-Tech Radar) =====
def sync_github_campus_radar() -> tuple:
    url = "https://raw.githubusercontent.com/ruyi1/campus-radar/main/data/jobs.db"
    try:
        raw_db = _http_get_bytes(url, 25)
        out = []
        with tempfile.NamedTemporaryFile(suffix=".db") as tf:
            tf.write(raw_db)
            tf.flush()
            con = sqlite3.connect(tf.name)
            rows = con.execute(
                "SELECT company, job_id, title, category, location, url, publish_time, tags, first_seen, last_seen "
                "FROM jobs ORDER BY last_seen DESC, first_seen DESC"
            ).fetchall()
            con.close()

        for comp, jid, title, cat, loc, jurl, pub, tags, first_seen, last_seen in rows:
            if not comp or not title:
                continue
            start_d = normalize_date(pub or first_seen or last_seen)
            upd_d = normalize_date(last_seen or first_seen or pub)
            out.append({
                "id": f"gh_rad_{comp}_{jid}",
                "source": "开源·大厂官网雷达",
                "company": (comp or "").strip(),
                "industry": "互联网大厂",
                "nature": "民企",
                "batch": "实习" if "实习" in f"{title} {cat} {tags}" else "27届校招",
                "roles": f"{title}" + (f"（{cat}）" if cat and cat not in (title or "") else ""),
                "city": (loc or "全国多地").strip() or "全国多地",
                "startDate": start_d,
                "updated": upd_d,
                "deadline": "官网在招（雷达每日监测）",
                "education": "本科及以上",
                "code": "",
                "url": (jurl or "").strip(),
                "jdRaw": f"官网类别：{cat or '通用'} | 标签：{tags or '校招'} | 首次监测：{(first_seen or '')[:10]}",
                "firstSeenDate": (first_seen or "")[:10],
            })
        return out, f"大厂官网雷达(全量无上限): 同步 {len(out)} 条实时直投"
    except Exception as exc:
        return [], f"大厂官网雷达跳过: {exc}"


# ===== Channel 3: kknee-dev/recruit-hub (MIT License Uncapped China Domestic Pool) =====
def sync_github_recruit_hub() -> tuple:
    try:
        meta_raw = _http_get_bytes("https://api.github.com/repos/kknee-dev/recruit-hub/contents/data", 15)
        files = json.loads(meta_raw.decode("utf-8"))
        json_files = sorted(
            [f for f in files if f.get("name", "").startswith("jobs-") and f.get("name", "").endswith(".json") and f.get("size", 0) > 50000],
            key=lambda x: x["name"],
            reverse=True,
        )
        if not json_files:
            return [], "recruit-hub 未找到最新数据文件"
        latest = json_files[0]
        raw = _http_get_bytes(latest["download_url"], 35).decode("utf-8", errors="ignore")
        obj = json.loads(raw)
        raw_jobs = obj.get("jobs") or []

        out = []
        for r in raw_jobs:
            src_code = (r.get("source") or "").strip()
            city = (r.get("city") or "").strip()
            if src_code in OVERSEAS_SOURCES or city in OVERSEAS_CITIES:
                continue
            comp = (r.get("company") or "").strip()
            pos = (r.get("position") or "").strip()
            if not comp or not pos:
                continue
            pub_d = normalize_date(r.get("publish_date") or "")
            dl_d = normalize_date(r.get("deadline") or "") or "尽快投递"
            ctype = (r.get("company_type") or "").strip()
            edu = (r.get("education") or "").strip()
            sal = (r.get("salary") or "").strip()
            out.append({
                "id": f"gh_rh_{abs(hash(comp + pos + city + dl_d)) % 10**9}",
                "source": "开源·校招宝MIT全库",
                "company": comp,
                "industry": (r.get("industry") or ctype or "综合").strip(),
                "nature": ctype,
                "batch": (r.get("batch") or "27届校招").strip(),
                "roles": pos,
                "city": city or "全国多地",
                "startDate": pub_d,
                "updated": pub_d,
                "deadline": dl_d,
                "education": edu or (f"{r.get('grad_year')}届" if r.get("grad_year") else ""),
                "salary": sal,
                "code": "",
                "url": (r.get("source_url") or "").strip(),
                "jdRaw": " | ".join([
                    x for x in [
                        f"学历:{edu}" if edu else "",
                        f"薪资:{sal}" if sal else "",
                        f"渠道:{src_code}" if src_code else "",
                        f"官网源:{r.get('source_domain')}" if r.get("source_domain") else "",
                    ] if x
                ]),
            })
        return out, f"校招宝MIT全库({latest['name']}): 同步 {len(out)} 条国内岗位（完整保留发布与截止日期）"
    except Exception as exc:
        return [], f"校招宝MIT全库跳过: {exc}"


# ===== Channel 4: Lucluss/2027-2028-China-Campus-Jobs (Daily Markdown Tables) =====
def sync_github_lucluss() -> tuple:
    base = "https://raw.githubusercontent.com/Lucluss/2027-2028-China-Campus-Jobs/main"
    targets = [
        ("README.md", "27届秋招"),
        ("docs/soe.md", "央国企27届"),
        ("docs/internships.md", "日常实习"),
    ]
    out = []
    try:
        for path, default_batch in targets:
            txt = _http_get_bytes(f"{base}/{path}", 12).decode("utf-8", errors="ignore")
            for line in txt.splitlines():
                if not line.startswith("| **"):
                    continue
                cols = [c.strip().replace("**", "") for c in line.strip("|").split("|")]
                if len(cols) < 6:
                    continue
                comp = cols[0]
                if path == "docs/internships.md":
                    nature, roles, batch, city, upd = cols[1], cols[2], cols[3], cols[4], cols[5]
                    ind = "互联网/科技"
                else:
                    nature, ind, roles, city, batch, upd = cols[1], cols[2], cols[3], cols[4], cols[5], (cols[6] if len(cols) > 6 else "")
                d = normalize_date(upd) or datetime.date.today().strftime("%Y-%m-%d")
                out.append({
                    "id": f"gh_luc_{abs(hash(comp + roles + batch)) % 10**9}",
                    "source": "开源·27/28日更榜",
                    "company": comp,
                    "industry": ind,
                    "nature": nature,
                    "batch": batch or default_batch,
                    "roles": roles,
                    "city": city or "全国",
                    "startDate": d,
                    "updated": d,
                    "deadline": "招满即止",
                    "url": f"https://www.baidu.com/s?wd={urllib.parse.quote(comp + ' 校园招聘 官网')}",
                    "jdRaw": f"每日最新开放企业 · 来源: Lucluss/2027-2028-China-Campus-Jobs ({path})",
                })
        return out, f"27/28届日更榜(含外企/央国企/实习): 同步 {len(out)} 条最新快报"
    except Exception as exc:
        return [], f"27/28届日更榜跳过: {exc}"


# ===== Channel 5: Curated Fortune 500, Foreign Enterprises & Top SOEs =====
def sync_curated_fortune500() -> tuple:
    out = []
    today_s = datetime.date.today().strftime("%Y-%m-%d")
    for idx, item in enumerate(CURATED_OPEN_JOBS):
        row = dict(item)
        row["id"] = f"cur_f500_{idx+1}"
        row["source"] = "精选·500强外企名企直投"
        row["updated"] = row.get("updated") or today_s
        row["code"] = row.get("code", "")
        out.append(row)
    return out, f"世界500强·外企·头部央民企直投池: 加载 {len(out)} 家核心企业官方入口"


def _extract_feishu_text(val) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, (int, float)):
        if val > 1_500_000_000_000:
            return datetime.datetime.fromtimestamp(val / 1000).strftime("%Y-%m-%d")
        return str(val)
    if isinstance(val, dict):
        return str(val.get("link") or val.get("text") or val.get("name") or "").strip()
    if isinstance(val, list):
        return "、".join([p for p in (_extract_feishu_text(x) for x in val) if p])
    return str(val).strip()


# ===== Channel 6: Official Feishu Bitable Multi-Table Fast OpenAPI (page_size=500) =====
def sync_feishu_bitable(cfg: dict) -> tuple:
    """
    Returns (jobs_list, wiki_additions_dict, log_msg).
    Auto-discovers ALL tables when tableIds is empty, pulls up to 500 rows/page,
    and routes non-job tabs (面试常见问题/面经/名录/说明) directly to wiki_db!
    """
    fs = cfg.get("feishu") or {}
    app_id = (fs.get("appId") or os.environ.get("FEISHU_APP_ID") or "").strip()
    app_secret = (fs.get("appSecret") or os.environ.get("FEISHU_APP_SECRET") or "").strip()
    app_token = (fs.get("appToken") or os.environ.get("FEISHU_APP_TOKEN") or "").strip()
    user_token = (fs.get("userAccessToken") or os.environ.get("FEISHU_USER_ACCESS_TOKEN") or "").strip()
    user_refresh = (fs.get("userRefreshToken") or os.environ.get("FEISHU_USER_REFRESH_TOKEN") or "").strip()
    configured_tables = fs.get("tableIds") or []
    if isinstance(configured_tables, str):
        configured_tables = [t.strip() for t in configured_tables.split(",") if t.strip()]

    wiki_add = {"interview_qa": [], "experiences": [], "directories": [], "guides": []}
    if not app_token or not (user_token or (app_id and app_secret)):
        return [], wiki_add, "飞书官方 OpenAPI 未配置凭证（在「同步与记忆」页填入即可 15 秒全量同步全部子表）"

    try:
        token = ""
        # Mode 1: Direct user_access_token or OAuth refresh_token (for external collaborator Bitables / lark-mcp OAuth)
        if user_refresh and app_id and app_secret:
            # First get app_access_token to refresh user_access_token
            at_req = urllib.request.Request(
                "https://open.feishu.cn/open-apis/auth/v3/app_access_token/internal",
                data=json.dumps({"app_id": app_id, "app_secret": app_secret}).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(at_req, timeout=20) as resp:
                app_tok = json.loads(resp.read().decode("utf-8")).get("app_access_token", "")
            if app_tok:
                rf_req = urllib.request.Request(
                    "https://open.feishu.cn/open-apis/authen/v1/oidc/refresh_access_token",
                    data=json.dumps({"grant_type": "refresh_token", "refresh_token": user_refresh}).encode("utf-8"),
                    headers={"Content-Type": "application/json; charset=utf-8", "Authorization": f"Bearer {app_tok}"},
                    method="POST",
                )
                with urllib.request.urlopen(rf_req, timeout=20) as resp:
                    rf_data = json.loads(resp.read().decode("utf-8"))
                token = (rf_data.get("data") or {}).get("access_token", "")
        if not token and user_token:
            token = user_token
        # Mode 2: Standard tenant_access_token (self-owned or app-collaborator Bitable, never expires)
        if not token and app_id and app_secret:
            auth_req = urllib.request.Request(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                data=json.dumps({"app_id": app_id, "app_secret": app_secret}).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(auth_req, timeout=20) as resp:
                auth_data = json.loads(resp.read().decode("utf-8"))
            token = auth_data.get("tenant_access_token") or ""
            if not token:
                return [], wiki_add, f"飞书鉴权失败: {auth_data.get('msg', 'unknown')}"

        # Auto-discover all tables in this Bitable app
        tbl_url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables?page_size=100"
        tbl_req = urllib.request.Request(tbl_url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(tbl_req, timeout=20) as resp:
            tbl_data = json.loads(resp.read().decode("utf-8"))
        if tbl_data.get("code") != 0:
            return [], wiki_add, f"飞书表目录读取失败(请确认应用已被添加为文档协作者): {tbl_data.get('msg')}"

        all_tables = (tbl_data.get("data") or {}).get("items") or []
        if configured_tables:
            tables_to_read = [t for t in all_tables if t.get("table_id") in configured_tables]
            if not tables_to_read:
                tables_to_read = [{"table_id": tid, "name": tid} for tid in configured_tables]
        else:
            tables_to_read = all_tables

        fetched_jobs = []
        max_pages = int(fs.get("maxPages", 30))  # 30 * 500 = 15,000 rows per table!
        table_summaries = []

        for tbl in tables_to_read:
            tid = tbl.get("table_id")
            tname = (tbl.get("name") or tid or "").strip()
            page_token = ""
            pages_read = 0
            t_count = 0

            is_qa = any(k in tname for k in ["面试", "常见问题", "问答", "Q&A"])
            is_exp = any(k in tname for k in ["面经", "复盘", "分享"])
            is_dir = any(k in tname for k in ["名录", "企业库", "央国企", "外企名单"])
            is_guide = any(k in tname for k in ["说明", "教程", "攻略", "工具", "资料"])

            while pages_read < max_pages:
                qs = {"page_size": 500}
                if page_token:
                    qs["page_token"] = page_token
                rurl = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{tid}/records?{urllib.parse.urlencode(qs)}"
                rreq = urllib.request.Request(rurl, headers={"Authorization": f"Bearer {token}"})
                with urllib.request.urlopen(rreq, timeout=30) as resp:
                    rdata = json.loads(resp.read().decode("utf-8"))
                if rdata.get("code") != 0:
                    break
                items = (rdata.get("data") or {}).get("items") or []
                for item in items:
                    f = item.get("fields") or {}
                    rid = item.get("record_id", "")
                    if is_qa:
                        q_title = _extract_feishu_text(f.get("问题") or f.get("题目") or f.get("面试问题") or next(iter(f.values()), ""))
                        q_ans = _extract_feishu_text(f.get("参考答案") or f.get("答案") or f.get("解析") or f.get("回答思路"))
                        if q_title and q_ans:
                            wiki_add["interview_qa"].append({
                                "id": f"fs_qa_{rid}", "title": q_title, "tag": f"飞书·{tname[:10]}",
                                "source": f"我的飞书表·{tname}", "summary": q_ans[:90], "content": q_ans,
                            })
                            t_count += 1
                    elif is_exp:
                        comp = _extract_feishu_text(f.get("公司") or f.get("公司名称") or f.get("标题") or next(iter(f.values()), ""))
                        body = "\n".join(f"- **{k}**：{_extract_feishu_text(v)}" for k, v in f.items() if _extract_feishu_text(v))
                        if comp:
                            wiki_add["experiences"].append({
                                "id": f"fs_exp_{rid}", "company": comp,
                                "role": _extract_feishu_text(f.get("岗位") or f.get("职位") or "综合岗"),
                                "round": _extract_feishu_text(f.get("轮次") or "多轮面试"),
                                "tag": _extract_feishu_text(f.get("方向") or "飞书同步"),
                                "source": f"我的飞书表·{tname}", "highlights": body[:100], "details": body,
                            })
                            t_count += 1
                    elif is_dir:
                        nm = _extract_feishu_text(f.get("企业名称") or f.get("公司名称") or f.get("单位名称") or next(iter(f.values()), ""))
                        if nm:
                            wiki_add["directories"].append({
                                "name": nm,
                                "nature": _extract_feishu_text(f.get("企业性质") or f.get("类别") or "央国企/名企"),
                                "wlb": False,
                                "industry": _extract_feishu_text(f.get("行业") or f.get("所属行业") or "综合"),
                                "cities": _extract_feishu_text(f.get("地点") or f.get("工作地点") or "全国"),
                                "roles": _extract_feishu_text(f.get("岗位") or f.get("招聘专业") or "见官网"),
                                "timeline": _extract_feishu_text(f.get("时间") or f.get("批次") or "秋招/春招"),
                                "url": _extract_feishu_text(f.get("官网") or f.get("官网链接") or f.get("投递链接") or ""),
                            })
                            t_count += 1
                    elif is_guide:
                        gt = _extract_feishu_text(f.get("标题") or f.get("名称") or next(iter(f.values()), ""))
                        gc = "\n".join(f"- **{k}**：{_extract_feishu_text(v)}" for k, v in f.items() if _extract_feishu_text(v))
                        if gt:
                            wiki_add["guides"].append({
                                "id": f"fs_g_{rid}", "title": gt, "tag": f"飞书·{tname[:10]}",
                                "source": f"我的飞书表·{tname}", "content": gc,
                            })
                            t_count += 1
                    else:
                        company = _extract_feishu_text(f.get("公司名称") or f.get("企业名称") or f.get("公司") or f.get("招聘单位"))
                        if not company:
                            continue
                        roles = _extract_feishu_text(f.get("招聘岗位") or f.get("岗位") or f.get("岗位名称") or f.get("职位"))
                        start_d = _extract_feishu_text(f.get("开始时间") or f.get("网申开始") or f.get("发布时间") or f.get("更新时间"))
                        dl_d = _extract_feishu_text(f.get("截止时间") or f.get("网申截止") or f.get("结束时间"))
                        fetched_jobs.append({
                            "id": f"fs_api_{tid}_{rid}",
                            "source": f"我的飞书·{tname[:10]}",
                            "company": company,
                            "industry": _extract_feishu_text(f.get("行业分类") or f.get("行业大类") or f.get("行业")) or "综合",
                            "nature": _extract_feishu_text(f.get("企业性质") or f.get("公司性质")) or "企业",
                            "batch": _extract_feishu_text(f.get("批次") or f.get("招聘类型")) or ("实习" if "实习" in tname else "27届校招"),
                            "roles": roles or "见公告",
                            "city": _extract_feishu_text(f.get("工作地点") or f.get("城市") or f.get("Base")) or "全国多地",
                            "startDate": start_d,
                            "updated": _extract_feishu_text(f.get("更新时间")) or start_d or datetime.date.today().strftime("%Y-%m-%d"),
                            "deadline": dl_d or "尽快投递",
                            "education": _extract_feishu_text(f.get("学历要求") or f.get("学历")),
                            "major": _extract_feishu_text(f.get("专业要求") or f.get("面向专业")),
                            "writtenTest": _extract_feishu_text(f.get("是否笔试") or f.get("笔试")),
                            "code": _extract_feishu_text(f.get("内推码") or f.get("内推码/备注")),
                            "url": _extract_feishu_text(f.get("投递链接") or f.get("投递方式") or f.get("网申链接") or f.get("公告链接")) or DEFAULT_SOURCES["feishu_url"],
                            "jdRaw": _extract_feishu_text(f.get("岗位职责") or f.get("备注") or f.get("岗位要求")),
                        })
                        t_count += 1

                pages_read += 1
                if not (rdata.get("data") or {}).get("has_more"):
                    break
                page_token = (rdata.get("data") or {}).get("page_token", "")
            if t_count > 0:
                table_summaries.append(f"{tname}({t_count}条)")

        return fetched_jobs, wiki_add, f"飞书官方多表同步完成: {', '.join(table_summaries) or '0条'}"
    except Exception as exc:
        return [], wiki_add, f"飞书 OpenAPI 同步异常: {exc}"


# ===== Channel 7: Zero-Dependency Pure-Python Multi-Sheet .xlsx Parser =====
def _col_letters_to_idx(col_ref: str) -> int:
    letters = re.sub(r"[^A-Za-z]", "", col_ref).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def parse_xlsx_bytes(raw_bytes: bytes, source_prefix: str = "导入Excel") -> tuple:
    """
    Pure stdlib (zipfile + xml.etree) multi-sheet .xlsx parser.
    Extracts every worksheet (jobs + interview/guide sheets), dates, and hyperlinks!
    Returns (jobs_list, wiki_additions_dict, summary_str).
    """
    jobs_out = []
    wiki_add = {"interview_qa": [], "experiences": [], "directories": [], "guides": []}
    sheet_logs = []

    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        # 1. Shared strings table
        shared_strings = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root_ss = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root_ss.findall("m:si", ns):
                parts = [t.text or "" for t in si.findall(".//m:t", ns)]
                shared_strings.append("".join(parts))

        # 2. Workbook sheet names & rIds
        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_map = {}
        if "xl/_rels/workbook.xml.rels" in zf.namelist():
            rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rels_root:
                rid = rel.attrib.get("Id", "")
                tgt = rel.attrib.get("Target", "").lstrip("/")
                if not tgt.startswith("xl/"):
                    tgt = f"xl/{tgt}"
                rels_map[rid] = tgt

        sheets = []
        for sh in wb_root.findall(".//m:sheet", ns):
            sname = sh.attrib.get("name", "Sheet")
            rid = sh.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", "")
            path = rels_map.get(rid, "")
            if path in zf.namelist():
                sheets.append((sname, path))

        for sname, spath in sheets:
            # Skip expired historical archives, dashboard charts, personal tracker tabs, and exam-cheating ads
            if any(skip_k in sname for skip_k in ["已结束", "2025", "2026秋招", "线上考试AI", "仪表盘", "投递记录管理"]):
                continue
            # Parse hyperlinks for this sheet if available
            link_map = {}
            rel_path = spath.replace("worksheets/", "worksheets/_rels/") + ".rels"
            h_rels = {}
            if rel_path in zf.namelist():
                hroot = ET.fromstring(zf.read(rel_path))
                for rel in hroot:
                    h_rels[rel.attrib.get("Id", "")] = rel.attrib.get("Target", "")

            sroot = ET.fromstring(zf.read(spath))
            for hl in sroot.findall(".//m:hyperlink", ns):
                ref = hl.attrib.get("ref", "")
                rid = hl.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", "")
                if ref and rid in h_rels:
                    link_map[ref] = h_rels[rid]

            rows = []
            row_links = []
            for row_el in sroot.findall(".//m:sheetData/m:row", ns):
                cells = {}
                clinks = {}
                max_c = 0
                for c_el in row_el.findall("m:c", ns):
                    ref = c_el.attrib.get("r", "")
                    cidx = _col_letters_to_idx(ref) if ref else max_c
                    max_c = max(max_c, cidx + 1)
                    ctype = c_el.attrib.get("t", "")
                    val = ""
                    if ctype == "s":
                        v_el = c_el.find("m:v", ns)
                        if v_el is not None and v_el.text and v_el.text.isdigit():
                            si_i = int(v_el.text)
                            val = shared_strings[si_i] if si_i < len(shared_strings) else ""
                    elif ctype == "inlineStr":
                        val = "".join(t.text or "" for t in c_el.findall(".//m:t", ns))
                    else:
                        v_el = c_el.find("m:v", ns)
                        val = (v_el.text or "").strip() if v_el is not None else ""
                        if val and re.fullmatch(r"\d{5}(\.\d+)?", val):
                            num = float(val)
                            if 43000 <= num <= 52000:
                                val = normalize_date(num)
                    if ref in link_map:
                        clinks[cidx] = link_map[ref]
                    cells[cidx] = val.strip()
                if cells:
                    rows.append([cells.get(i, "") for i in range(max_c)])
                    row_links.append(clinks)

            if len(rows) < 2:
                continue

            # Route sheet by name: Wiki vs Jobs
            is_qa = any(k in sname for k in ["面试", "常见问题", "问答"])
            is_exp = any(k in sname for k in ["面经", "复盘", "分享"])
            is_dir = any(k in sname for k in ["名录", "央国企名单", "外企名单"])
            is_guide = any(k in sname for k in ["资料", "说明", "工具", "攻略", "教程"])

            if is_qa or is_exp or is_dir or is_guide:
                cnt = 0
                for r_idx, r in enumerate(rows[1:], start=1):
                    non_empty = [x for x in r if x]
                    if not non_empty:
                        continue
                    title = non_empty[0].replace("\n", " ").strip()
                    if any(ad in "".join(non_empty) for ad in ["易查AI", "检测不了", "强制全屏幕"]):
                        continue
                    links_in_row = [u for u in row_links[r_idx].values() if u]
                    body_parts = []
                    for ci, cell_txt in enumerate(r):
                        if not cell_txt:
                            continue
                        u = row_links[r_idx].get(ci, "")
                        if u and u not in cell_txt:
                            body_parts.append(f"- {cell_txt} ([点击打开]({u}))")
                        else:
                            body_parts.append(f"- {cell_txt}")
                    body = "\n".join(body_parts)
                    if is_qa:
                        wiki_add["interview_qa"].append({
                            "id": f"xlsx_qa_{abs(hash(sname + title)) % 10**8}",
                            "title": title[:120], "tag": f"我的表格·{sname[:10]}",
                            "source": f"{source_prefix}·{sname}", "summary": (non_empty[1] if len(non_empty) > 1 else body)[:90],
                            "content": body,
                        })
                    elif is_exp:
                        wiki_add["experiences"].append({
                            "id": f"xlsx_exp_{abs(hash(sname + title)) % 10**8}",
                            "company": title[:60], "role": non_empty[1][:40] if len(non_empty) > 1 else "综合岗",
                            "round": "面经整理", "tag": f"我的表格·{sname[:10]}",
                            "source": f"{source_prefix}·{sname}", "highlights": body[:100], "details": body,
                        })
                    elif is_dir:
                        url_m = links_in_row[0] if links_in_row else (re.search(r"https?://\S+", " ".join(r)).group(0) if re.search(r"https?://\S+", " ".join(r)) else "")
                        wiki_add["directories"].append({
                            "name": title[:50], "nature": non_empty[1][:20] if len(non_empty) > 1 else "名企",
                            "wlb": False, "industry": non_empty[2][:20] if len(non_empty) > 2 else "综合",
                            "cities": "全国", "roles": "见官网", "timeline": "秋招/春招",
                            "url": url_m,
                        })
                    else:
                        wiki_add["guides"].append({
                            "id": f"xlsx_g_{abs(hash(sname + title + body[:30])) % 10**8}",
                            "title": title[:100], "tag": f"我的表格·{sname[:8]}",
                            "source": f"{source_prefix}·{sname}", "content": body,
                        })
                    cnt += 1
                if cnt:
                    sheet_logs.append(f"{sname}(资料 {cnt} 条)")
            else:
                # Smart direct extraction preserving separate announcementUrl (col K) & direct apply url (col L)
                header_idx = -1
                header = []
                for ri, r in enumerate(rows[:8]):
                    joined = "".join(r)
                    if "公司名称" in joined or ("企业名称" in joined and "岗位" in joined):
                        header_idx = ri
                        header = [c.strip() for c in r]
                        break

                if header_idx >= 0 and "公司名称" in header and ("行业大类" in header or "内推码" in header):
                    is_ref_sheet = "内推码" in header and "行业大类" not in header
                    parsed_jobs = []
                    for ri in range(header_idx + 1, len(rows)):
                        r = rows[ri]
                        lk = row_links[ri]
                        def get_c(idx):
                            return r[idx].strip() if idx < len(r) else ""

                        if is_ref_sheet:
                            # 内推信息汇总表: 更新日期 | 公司名称 | 岗位 | 工作地点 | 内推码 | 内推链接
                            upd = get_c(0)
                            comp = get_c(1)
                            roles = get_c(2)
                            city = get_c(3)
                            code = get_c(4)
                            raw_link_txt = get_c(5)
                            url_m = re.search(r"https?://[^\s,，;；\"'<>]+", raw_link_txt)
                            apply_url = lk.get(5) or (url_m.group(0) if url_m else DEFAULT_SOURCES["qq_url"])
                            if not comp or comp in ("公司名称", "企业名称"):
                                continue
                            parsed_jobs.append({
                                "id": f"qq_ref_{abs(hash(comp + code + roles[:20])) % 10**9}",
                                "source": "我的腾讯表·内推",
                                "company": comp,
                                "industry": "内推直达",
                                "nature": "企业",
                                "batch": "实习/校招·内推",
                                "roles": roles or "见内推链接",
                                "city": city or "全国多地",
                                "startDate": upd,
                                "updated": upd or datetime.date.today().strftime("%Y-%m-%d"),
                                "deadline": "招满即止",
                                "code": code,
                                "url": apply_url,
                                "announcementUrl": "",
                                "jdRaw": f"腾讯文档内推汇总表直达 · 内推码：{code}" if code else "腾讯文档内推汇总表直达",
                            })
                        else:
                            # 2027实习+校招汇总表:
                            # 0:序号 1:公司名称 2:行业大类 3:企业性质 4:批次 5:招聘岗位 6:招聘对象
                            # 7:工作地点 8:更新时间 9:截止时间 10:官方公告(含URL) 11:投递方式(含URL) 12:内推码/备注
                            seq = get_c(0)
                            comp = get_c(1)
                            if not comp or comp == "公司名称" or (seq and not seq.isdigit()):
                                continue
                            ind = get_c(2) or "综合"
                            nat = get_c(3) or "企业"
                            batch = get_c(4) or "27届校招"
                            roles = get_c(5) or "校招在招岗位"
                            target_edu = get_c(6).replace("\n", " ")
                            city = get_c(7) or "全国多地"
                            upd = get_c(8)
                            dl = get_c(9) or "招满即止"
                            ann_url = lk.get(10, "")
                            apply_url = lk.get(11, "") or ann_url or DEFAULT_SOURCES["qq_url"]
                            note = get_c(12)
                            if note in ("\\", "/", "-", "无"):
                                note = ""
                            code_m = re.search(r"(?:内推码[：:\s]*)([A-Za-z0-9]{4,16})", note)
                            code = code_m.group(1) if code_m else ""
                            parsed_jobs.append({
                                "id": f"qq_main_{seq or abs(hash(comp + roles[:24] + upd)) % 10**9}",
                                "source": "我的腾讯表·27主表",
                                "company": comp,
                                "industry": ind,
                                "nature": nat,
                                "batch": batch,
                                "roles": roles,
                                "city": city,
                                "startDate": upd,
                                "updated": upd or datetime.date.today().strftime("%Y-%m-%d"),
                                "deadline": dl,
                                "education": target_edu,
                                "code": code,
                                "url": apply_url,
                                "announcementUrl": ann_url if ann_url != apply_url else "",
                                "jdRaw": " | ".join(x for x in [f"招聘对象:{target_edu}" if target_edu else "", f"备注:{note}" if note else ""] if x),
                            })
                    jobs_out.extend(parsed_jobs)
                    if parsed_jobs:
                        sheet_logs.append(f"{sname}(岗位 {len(parsed_jobs)} 条)")
                else:
                    # Fallback generic TSV header parser
                    buf = io.StringIO()
                    w = csv.writer(buf, delimiter="\t")
                    for ri, r in enumerate(rows):
                        lk = row_links[ri]
                        merged_r = [
                            (f"{c} {lk[ci]}".strip() if ci in lk and lk[ci] not in c else c)
                            for ci, c in enumerate(r)
                        ]
                        w.writerow(merged_r)
                    parsed_jobs = parse_tabular_text(buf.getvalue(), f"{source_prefix}·{sname[:10]}")
                    jobs_out.extend(parsed_jobs)
                    if parsed_jobs:
                        sheet_logs.append(f"{sname}(岗位 {len(parsed_jobs)} 条)")

    return jobs_out, wiki_add, (", ".join(sheet_logs) if sheet_logs else "未识别有效数据")


# ===== Channel 8: Official Tencent Docs OpenAPI v2 (OAuth2 refresh_token + async-export) =====
def _tdocs_refresh_token(client_id: str, client_secret: str, refresh_token: str) -> str:
    qs = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    })
    url = f"https://docs.qq.com/oauth/v2/token?{qs}"
    data = json.loads(_http_get_bytes(url, 20).decode("utf-8", errors="ignore"))
    return (data.get("access_token") or "").strip()


def sync_tencent_docs_api(cfg: dict) -> tuple:
    """
    Official Tencent Docs OpenAPI v2 automated export pipeline:
      1. Auto-refresh access_token via refresh_token (1-year TTL) when client_id + client_secret + refresh_token are set.
      2. POST /openapi/drive/v2/files/{fileID}/async-export -> operationID
      3. Poll GET /openapi/drive/v2/files/{fileID}/export-progress?operationID=... -> download .xlsx
      4. Parse ALL sheets via zero-dependency parse_xlsx_bytes() -> jobs_db + wiki_db.
    """
    import time as _time

    td = cfg.get("tencentDocs") or {}
    file_id = (td.get("fileId") or os.environ.get("TDOCS_FILE_ID") or "").strip()
    client_id = (td.get("clientId") or os.environ.get("TDOCS_CLIENT_ID") or "").strip()
    client_secret = (td.get("clientSecret") or os.environ.get("TDOCS_CLIENT_SECRET") or "").strip()
    open_id = (td.get("openId") or os.environ.get("TDOCS_OPEN_ID") or "").strip()
    refresh_token = (td.get("refreshToken") or os.environ.get("TDOCS_REFRESH_TOKEN") or "").strip()
    token = (td.get("accessToken") or os.environ.get("TDOCS_ACCESS_TOKEN") or "").strip()
    wiki_add = {"interview_qa": [], "experiences": [], "directories": [], "guides": []}

    if not file_id or not (token or (client_id and client_secret and refresh_token)):
        return [], wiki_add, "腾讯文档官方 OpenAPI v2 未配置凭证（填入 Client-Id / Refresh-Token 即可每日自动异步导出）"

    try:
        if client_id and client_secret and refresh_token:
            refreshed = _tdocs_refresh_token(client_id, client_secret, refresh_token)
            if refreshed:
                token = refreshed
        if not token:
            return [], wiki_add, "腾讯文档 Token 刷新失败：请检查 client_id / client_secret / refresh_token"

        headers = {"Access-Token": token, "Client-Id": client_id, "Content-Type": "application/json"}
        if open_id:
            headers["Open-Id"] = open_id

        # Step 1: Trigger async export task
        exp_url = f"https://docs.qq.com/openapi/drive/v2/files/{file_id}/async-export"
        exp_req = urllib.request.Request(
            exp_url,
            data=json.dumps({"exportType": "xlsx"}).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(exp_req, timeout=25) as resp:
            exp_res = json.loads(resp.read().decode("utf-8", errors="ignore"))
        op_id = (exp_res.get("data") or {}).get("operationID") or exp_res.get("operationID") or ""
        if not op_id:
            msg = exp_res.get("msg") or exp_res.get("message") or str(exp_res)[:120]
            return [], wiki_add, f"腾讯文档异步导出发起失败(常见原因: 无该文档导出权限): {msg}"

        # Step 2: Poll export progress up to 30s
        dl_url = ""
        prog_url = f"https://docs.qq.com/openapi/drive/v2/files/{file_id}/export-progress?operationID={urllib.parse.quote(op_id)}"
        for _ in range(15):
            _time.sleep(2)
            prog = json.loads(_http_get_bytes(prog_url, 20, headers=headers).decode("utf-8", errors="ignore"))
            pdata = prog.get("data") or prog
            dl_url = pdata.get("url") or pdata.get("downloadURL") or pdata.get("downloadUrl") or ""
            if dl_url:
                break
            if str(pdata.get("status", "")).lower() in ("failed", "error"):
                return [], wiki_add, f"腾讯文档导出任务失败: {pdata}"

        if not dl_url:
            return [], wiki_add, "腾讯文档异步导出超时，请稍后重试"

        # Step 3: Download .xlsx and parse ALL sheets (jobs + wiki)
        raw = _http_get_bytes(dl_url, 40)
        if raw[:2] == b"PK":
            jobs_out, w_add, summary = parse_xlsx_bytes(raw, "我的腾讯文档·API")
            return jobs_out, w_add, f"腾讯文档 OpenAPI v2 同步成功: {summary}"
        return [], wiki_add, "腾讯文档导出文件非标准 xlsx 格式"
    except Exception as exc:
        return [], wiki_add, f"腾讯文档 OpenAPI v2 异常: {exc}"


def parse_tabular_text(text: str, source_label: str) -> list:
    rows = []
    sample = text[:2000]
    delimiter = "\t" if sample.count("\t") >= sample.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows = [r for r in reader if any(c.strip() for c in r)]
    if not all_rows:
        return []
    header = None
    start_idx = 0
    for i, r in enumerate(all_rows[:6]):
        joined = "".join(r)
        if any(k in joined for k in ["公司名称", "企业名称", "招聘岗位", "工作地点", "内推链接", "企业性质", "公司"]):
            header = [c.strip() for c in r]
            start_idx = i + 1
            break

    def col_val(row, names, fallback=""):
        if header:
            for nm in names:
                for idx, h in enumerate(header):
                    if nm in h and idx < len(row) and row[idx].strip():
                        return row[idx].strip()
        return fallback

    def extract_url(val_str: str) -> str:
        m = re.search(r"https?://[^\s,，;；\"'<>]+", val_str or "")
        return m.group(0) if m else (val_str if (val_str or "").startswith("http") else "")

    for r in all_rows[start_idx:]:
        cols = [c.strip() for c in r]
        if header:
            company = col_val(cols, ["公司名称", "企业名称", "招聘单位", "公司"])
            if not company or company in ("公司名称", "企业名称"):
                continue
            roles = col_val(cols, ["招聘岗位", "岗位名称", "岗位", "职位", "方向"])
            start_d = col_val(cols, ["开始时间", "网申开始", "发布时间", "发布日期", "更新时间", "更新日期"])
            upd_d = col_val(cols, ["更新时间", "更新日期", "发布时间"], start_d)
            dl_d = col_val(cols, ["截止时间", "网申截止", "结束时间", "截止"], "尽快投递")
            raw_url = col_val(cols, ["投递链接", "内推链接", "网申链接", "投递方式", "官方公告", "官网"])
            url = extract_url(raw_url) or extract_url(" ".join(cols)) or DEFAULT_SOURCES["qq_url"]
            rows.append({
                "id": f"imp_{abs(hash(company + roles[:24] + dl_d)) % 10**9}",
                "source": source_label,
                "company": company,
                "industry": col_val(cols, ["行业大类", "行业分类", "所属行业", "行业"], "综合"),
                "nature": col_val(cols, ["企业性质", "公司性质", "性质"], "企业"),
                "batch": col_val(cols, ["批次", "招聘类型", "届别"], "27届校招/实习"),
                "roles": roles or "见公告",
                "city": col_val(cols, ["工作地点", "地点", "城市", "Base"], "全国多地"),
                "startDate": start_d,
                "updated": upd_d or datetime.date.today().strftime("%Y-%m-%d"),
                "deadline": dl_d,
                "education": col_val(cols, ["学历要求", "学历"]),
                "major": col_val(cols, ["专业要求", "面向专业", "专业"]),
                "writtenTest": col_val(cols, ["是否笔试", "笔试"]),
                "code": col_val(cols, ["内推码", "内推码/备注"]),
                "url": url,
                "jdRaw": col_val(cols, ["岗位职责", "岗位要求", "备注"]),
            })
        elif len(cols) >= 2:
            url_col = extract_url(" ".join(cols))
            rows.append({
                "id": f"imp_{abs(hash(cols[0] + cols[1][:24])) % 10**9}",
                "source": source_label,
                "company": cols[0],
                "industry": "导入来源",
                "nature": "企业",
                "batch": "校招/实习",
                "roles": cols[1],
                "city": cols[2] if len(cols) > 2 and cols[2] != url_col else "全国多地",
                "startDate": datetime.date.today().strftime("%Y-%m-%d"),
                "updated": datetime.date.today().strftime("%Y-%m-%d"),
                "deadline": "见官网",
                "code": "",
                "url": url_col or DEFAULT_SOURCES["qq_url"],
                "jdRaw": "",
            })
    return rows


def sync_remote_feeds(cfg: dict) -> tuple:
    feeds = cfg.get("feeds") or []
    fetched, notes = [], []
    wiki_add = {"interview_qa": [], "experiences": [], "directories": [], "guides": []}
    for feed in feeds:
        url = (feed.get("url") or "").strip()
        label = feed.get("name") or "外部订阅源"
        if not url:
            continue
        try:
            raw_b = _http_get_bytes(url, 25)
            if raw_b[:2] == b"PK":
                items, wa, sm = parse_xlsx_bytes(raw_b, label)
                for k in wiki_add:
                    wiki_add[k].extend(wa[k])
                fetched.extend(items)
                notes.append(f"{label}: {sm}")
            else:
                raw = raw_b.decode("utf-8", errors="ignore")
                items = json.loads(raw) if raw.lstrip().startswith(("[", "{")) else parse_tabular_text(raw, label)
                if isinstance(items, dict):
                    items = items.get("jobs") or items.get("records") or []
                fetched.extend(items)
                notes.append(f"{label}: {len(items)} 条")
        except Exception as exc:
            notes.append(f"{label} 失败: {exc}")
    return fetched, wiki_add, ("；".join(notes) if notes else "")


def sync_local_imports() -> tuple:
    wiki_add = {"interview_qa": [], "experiences": [], "directories": [], "guides": []}
    if not IMPORTS_DIR.exists():
        return [], wiki_add, ""
    fetched, files_done = [], []
    for fp in sorted(IMPORTS_DIR.iterdir()):
        if not fp.is_file():
            continue
        suf = fp.suffix.lower()
        try:
            if suf == ".xlsx":
                items, wa, sm = parse_xlsx_bytes(fp.read_bytes(), f"我的表格·{fp.stem[:8]}")
                fetched.extend(items)
                for k in wiki_add:
                    wiki_add[k].extend(wa[k])
                files_done.append(f"{fp.name}[{sm}]")
            elif suf in (".csv", ".tsv", ".json"):
                raw = fp.read_text(encoding="utf-8-sig", errors="ignore")
                items = json.loads(raw) if suf == ".json" else parse_tabular_text(raw, f"我的表格·{fp.stem[:8]}")
                if isinstance(items, dict):
                    items = items.get("jobs") or []
                fetched.extend(items)
                files_done.append(f"{fp.name}({len(items)}条)")
        except Exception:
            pass
    return fetched, wiki_add, (f"本地文件导入: {', '.join(files_done)}" if files_done else "")


def merge_jobs(existing: list, incoming: list, today_str: str = "", wlb_names: set = None) -> tuple:
    today_str = today_str or datetime.date.today().strftime("%Y-%m-%d")
    by_key = {}
    for j in existing:
        j = classify_job(j, wlb_names)
        k = f"{j.get('company', '').strip()}|{j.get('roles', '').strip()[:26]}"
        by_key[k] = j

    added, updated = 0, 0
    new_list = []

    for inc in incoming:
        if not inc.get("company"):
            continue
        inc = classify_job(inc, wlb_names)
        k = f"{inc.get('company', '').strip()}|{inc.get('roles', '').strip()[:26]}"
        if k in by_key:
            old = by_key[k]
            changed = False
            for fld in ("startDate", "deadline", "updated", "url", "announcementUrl", "code", "jdRaw", "city", "education", "salary", "major", "writtenTest"):
                if inc.get(fld) and inc.get(fld) not in ("尽快投递", "招满即止", "全国多地") and inc.get(fld) != old.get(fld):
                    old[fld] = inc[fld]
                    changed = True
            # Upgrade sourceGroup if incoming is from user's own sheet
            if inc.get("sourceGroup") == "my_sheet" and old.get("sourceGroup") != "my_sheet":
                old["sourceGroup"] = "my_sheet"
                old["source"] = inc.get("source")
                changed = True
            if changed:
                updated += 1
        else:
            if not inc.get("firstSeenDate"):
                inc["firstSeenDate"] = today_str
            inc["isNewToday"] = True
            by_key[k] = inc
            new_list.append(inc)
            added += 1

    merged = list(by_key.values())

    def sort_key(j):
        is_my = 0 if j.get("sourceGroup") == "my_sheet" else 1
        has_code = 0 if j.get("code") else 1
        is_f500 = 0 if (j.get("isFortune500") or j.get("nature") == "外企") else 1
        biz = 0 if j.get("bizFit") else 1
        # Reverse chronological on startDate/updated
        dt = j.get("updated") or j.get("startDate") or "2025-01-01"
        return (is_my, has_code, biz, is_f500, "" if dt == "9999" else dt)

    # Sort descending by date inside each priority bucket
    merged.sort(key=lambda j: (j.get("updated") or j.get("startDate") or ""), reverse=True)
    merged.sort(key=lambda j: (
        0 if j.get("sourceGroup") == "my_sheet" else 1,
        0 if j.get("code") else 1,
        0 if j.get("bizFit") else 1,
        0 if (j.get("isFortune500") or j.get("nature") == "外企") else 1,
    ))
    return merged, added, updated


def merge_wiki(wiki_add: dict) -> dict:
    base = get_default_wiki()
    existing = load_json(WIKI_DB_PATH, base)
    # Keep curated defaults + append unique synced items from user's Feishu/Excel sheets
    out = {
        "updatedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "categories": base["categories"],
    }
    for sec, key_field in [
        ("interview_qa", "title"),
        ("experiences", "company"),
        ("directories", "name"),
        ("guides", "title"),
    ]:
        seen = {}
        merged_sec = []
        for lst in (base.get(sec) or [], existing.get(sec) or [], wiki_add.get(sec) or []):
            for item in lst:
                k = str(item.get(key_field) or "").strip()
                if not k or k in seen:
                    continue
                seen[k] = True
                merged_sec.append(item)
        out[sec] = merged_sec
    save_json(WIKI_DB_PATH, out)
    return out


def run_sync(enable_open_sources: bool = True) -> dict:
    db = load_json(JOBS_DB_PATH, {"lastSyncedAt": "", "sources": DEFAULT_SOURCES, "jobs": [], "history": []})
    cfg = load_json(SYNC_CFG_PATH, {})
    existing = db.get("jobs") or []
    for j in existing:
        j["isNewToday"] = False

    today_str = datetime.date.today().strftime("%Y-%m-%d")
    all_incoming = []
    wiki_add = {"interview_qa": [], "experiences": [], "directories": [], "guides": []}
    logs = []

    wlb_names, wlb_msg = fetch_wlb_whitelist()
    logs.append(wlb_msg)

    if enable_open_sources and cfg.get("enableOpenSources", True):
        for fn in (
            sync_curated_fortune500,
            sync_github_autumn_2027,
            sync_github_lucluss,
            sync_github_campus_radar,
            sync_github_recruit_hub,
        ):
            items, msg = fn()
            all_incoming.extend(items)
            if msg:
                logs.append(msg)

    fs_items, fs_wiki, fs_msg = sync_feishu_bitable(cfg)
    all_incoming.extend(fs_items)
    for k in wiki_add:
        wiki_add[k].extend(fs_wiki[k])
    if fs_msg:
        logs.append(fs_msg)

    td_items, td_wiki, td_msg = sync_tencent_docs_api(cfg)
    all_incoming.extend(td_items)
    for k in wiki_add:
        wiki_add[k].extend(td_wiki[k])
    if td_msg:
        logs.append(td_msg)

    fd_items, fd_wiki, fd_msg = sync_remote_feeds(cfg)
    all_incoming.extend(fd_items)
    for k in wiki_add:
        wiki_add[k].extend(fd_wiki[k])
    if fd_msg:
        logs.append(fd_msg)

    loc_items, loc_wiki, loc_msg = sync_local_imports()
    all_incoming.extend(loc_items)
    for k in wiki_add:
        wiki_add[k].extend(loc_wiki[k])
    if loc_msg:
        logs.append(loc_msg)

    merged, added, updated = merge_jobs(existing, all_incoming, today_str, wlb_names)
    wiki_db = merge_wiki(wiki_add)

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stats = {
        "total": len(merged),
        "bizFit": sum(1 for j in merged if j.get("bizFit")),
        "mySheet": sum(1 for j in merged if j.get("sourceGroup") == "my_sheet"),
        "openPool": sum(1 for j in merged if j.get("sourceGroup") == "open_pool"),
        "foreignOrF500": sum(1 for j in merged if j.get("nature") == "外企" or j.get("isFortune500")),
        "soe": sum(1 for j in merged if j.get("nature") == "央国企"),
        "wlb": sum(1 for j in merged if j.get("isWlb")),
        "wikiTotal": sum(len(wiki_db.get(k) or []) for k in ("interview_qa", "experiences", "directories", "guides")),
    }
    db["lastSyncedAt"] = now_str
    db["sources"] = DEFAULT_SOURCES
    db["totalCount"] = stats["total"]
    db["bizFitCount"] = stats["bizFit"]
    db["stats"] = stats
    db["jobs"] = merged
    hist = db.get("history") or []
    hist.insert(0, {"time": now_str, "added": added, "updated": updated, "total": len(merged), "logs": logs})
    db["history"] = hist[:20]

    save_json(JOBS_DB_PATH, db, compact=True)
    return {
        "ok": True,
        "lastSyncedAt": now_str,
        "added": added,
        "updated": updated,
        "stats": stats,
        "total": len(merged),
        "bizFitCount": stats["bizFit"],
        "logs": logs,
    }


def ingest_webhook_payload(payload: dict) -> dict:
    """
    Compatible with WorkBuddy's sync_to_website.py & external scheduled pushers.
    Accepts {"records": [...], "source": "...", "synced_at": "..."} or {"jobs": [...]}.
    """
    raw_recs = payload.get("records") or payload.get("jobs") or []
    src_label = payload.get("source") or "我的腾讯表·Webhook推送"
    incoming = []
    for r in raw_recs:
        if not isinstance(r, dict):
            continue
        comp = (r.get("公司名称") or r.get("company") or "").strip()
        if not comp:
            continue
        ann_url = (r.get("官方公告URL") or r.get("announcementUrl") or "").strip()
        apply_url = (r.get("投递方式URL") or r.get("url") or ann_url or DEFAULT_SOURCES["qq_url"]).strip()
        upd = (r.get("更新时间") or r.get("updated") or r.get("startDate") or "").strip()
        edu = (r.get("招聘对象") or r.get("education") or "").replace("\n", " ").strip()
        note = (r.get("内推码/备注") or r.get("投递方式") or r.get("jdRaw") or "").strip()
        if note in ("\\", "/", "-"):
            note = ""
        code = (r.get("内推码") or r.get("code") or "").strip()
        if not code and note:
            cm = re.search(r"(?:内推码[：:\s]*)([A-Za-z0-9]{4,16})", note)
            code = cm.group(1) if cm else ""
        incoming.append({
            "id": f"wh_{r.get('序号') or abs(hash(comp + str(r.get('招聘岗位') or r.get('roles') or '')[:24])) % 10**9}",
            "source": src_label,
            "company": comp,
            "industry": (r.get("行业大类") or r.get("industry") or "综合").strip(),
            "nature": (r.get("企业性质") or r.get("nature") or "企业").strip(),
            "batch": (r.get("批次") or r.get("batch") or "27届校招").strip(),
            "roles": (r.get("招聘岗位") or r.get("roles") or "校招在招岗位").strip(),
            "city": (r.get("工作地点") or r.get("city") or "全国多地").strip(),
            "startDate": upd,
            "updated": upd or datetime.date.today().strftime("%Y-%m-%d"),
            "deadline": (r.get("截止时间") or r.get("deadline") or "招满即止").strip(),
            "education": edu,
            "code": code,
            "url": apply_url,
            "announcementUrl": ann_url if ann_url != apply_url else "",
            "jdRaw": " | ".join(x for x in [f"招聘对象:{edu}" if edu else "", f"备注:{note}" if note else ""] if x),
        })

    db = load_json(JOBS_DB_PATH, {"lastSyncedAt": "", "sources": DEFAULT_SOURCES, "jobs": [], "history": []})
    merged, added, updated = merge_jobs(db.get("jobs") or [], incoming)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db["lastSyncedAt"] = now_str
    db["totalCount"] = len(merged)
    db["bizFitCount"] = sum(1 for j in merged if j.get("bizFit"))
    db["jobs"] = merged
    hist = db.get("history") or []
    hist.insert(0, {"time": now_str, "added": added, "updated": updated, "total": len(merged), "logs": [f"Webhook({src_label}): 接收 {len(incoming)} 条，新增 {added}，更新 {updated}"]})
    db["history"] = hist[:20]
    save_json(JOBS_DB_PATH, db, compact=True)
    return {"ok": True, "received": len(incoming), "added": added, "updated": updated, "total": len(merged), "lastSyncedAt": now_str}


def reclassify_local_db() -> dict:
    """Fast local re-classification of all existing jobs in data/jobs_db.json without network fetches."""
    db = load_json(JOBS_DB_PATH, {"lastSyncedAt": "", "sources": DEFAULT_SOURCES, "jobs": [], "history": []})
    jobs = [classify_job(j) for j in (db.get("jobs") or [])]
    db["jobs"] = jobs
    db["totalCount"] = len(jobs)
    db["bizFitCount"] = sum(1 for j in jobs if j.get("bizFit"))
    if isinstance(db.get("stats"), dict):
        db["stats"]["total"] = len(jobs)
        db["stats"]["bizFit"] = db["bizFitCount"]
        db["stats"]["foreignOrF500"] = sum(1 for j in jobs if j.get("nature") == "外企" or j.get("isFortune500"))
        db["stats"]["soe"] = sum(1 for j in jobs if j.get("nature") == "央国企")
    save_json(JOBS_DB_PATH, db, compact=True)
    return {"ok": True, "reclassified": len(jobs), "bizFitCount": db["bizFitCount"]}


if __name__ == "__main__":
    if "--reclassify" in sys.argv:
        res = reclassify_local_db()
    else:
        res = run_sync()
    print(json.dumps(res, ensure_ascii=False, indent=2))
