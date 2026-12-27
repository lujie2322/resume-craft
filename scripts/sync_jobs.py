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
    txt = f"{raw or ''} {company or ''}"
    if any(k in txt for k in ["外企", "外资", "合资", "跨国", "四大"]) or any(
        k.lower() in (company or "").lower()
        for k in ["p&g", "宝洁", "联合利华", "欧莱雅", "玛氏", "雀巢", "微软", "亚马逊", "aws", "苹果",
                  "英特尔", "intel", "英伟达", "博世", "bosch", "西门子", "sap", "强生", "阿斯利康",
                  "辉瑞", "礼来", "默沙东", "汇丰", "渣打", "普华永道", "德勤", "安永", "毕马威",
                  "宜家", "迪卡侬", "耐克", "nike", "施耐德", "霍尼韦尔", "嘉士伯", "可口可乐", "百事", "paypal"]
    ):
        return "外企"
    if any(k in txt for k in ["事业", "高校", "医院", "研究院", "科研院所", "政府"]):
        return "事业单位"
    if any(k in txt for k in ["央企", "国企", "央国企", "国有", "中国移动", "中国电信", "中国联通",
                              "国家电网", "中国石油", "中国石化", "工商银行", "建设银行", "农业银行",
                              "中国银行", "交通银行", "招商银行", "华润", "中粮", "招商局", "中建", "中铁"]):
        return "央国企"
    return "民企"


# Track-scoped classifier (inspired by career-ops-china track_filters: positive + hard negative per track)
HARD_NON_BIZ_RE = re.compile(
    r"主治医师|护师|护士|临床医学|药剂师|外科|内科|口腔科|麻醉|中小学教师|语文教师|数学教师|化学教师|物理教师|生物教师|焊工|电工|钳工|普工|操作工|叉车",
    re.I,
)


def classify_job(job: dict, wlb_names: set = None) -> dict:
    roles = str(job.get("roles") or "")
    comp = str(job.get("company") or "")
    ind = str(job.get("industry") or "")
    txt = f"{roles} {ind}"
    wlb_set = wlb_names or WLB_DEFAULT_SET

    # Normalize dates & metadata cleanly
    start_d = normalize_date(job.get("startDate") or job.get("publishDate") or job.get("firstSeenDate") or job.get("updated"))
    upd_d = normalize_date(job.get("updated") or start_d)
    dl_raw = str(job.get("deadline") or "").strip()
    dl_d = normalize_date(dl_raw) if re.search(r"\d{4}[./年-]\d{1,2}", dl_raw) else (dl_raw or "招满即止")

    job["startDate"] = start_d or upd_d or datetime.date.today().strftime("%Y-%m-%d")
    job["updated"] = upd_d or job["startDate"]
    job["deadline"] = dl_d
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

    # Track-scoped business classification
    tracks = []
    best_jd = "bytedance-xhs-ops"
    if not HARD_NON_BIZ_RE.search(roles):
        if re.search(r"销售|客户经理|BD|渠道|拓展|商务|商业化|大客户|采销|招商|客户发展|Sales|Account", txt, re.I):
            tracks.append("销售/BD")
            best_jd = "bytedance-sales-bd"
        if re.search(r"运营|社媒|KOL|广告投放|内容|短视频|AIGC|直播|用户增长|活动|社区|电商|新媒体|Operation|E-Commerce", txt, re.I):
            tracks.append("运营/内容")
            best_jd = "bytedance-xhs-ops"
        if re.search(r"市场|营销|品牌|策划|推广|公关|PR|媒介|Marketing|Brand", txt, re.I):
            tracks.append("市场/营销")
            best_jd = "bigtech-marketing"
        if re.search(r"人力|HR|招聘|企业文化|职能|行政|综合管理|党务|法务|组织发展", txt, re.I):
            tracks.append("HR/职能")
            best_jd = "bigtech-hr-hrbp"
        if re.search(r"管培|培训生|储备干部|企业管理|TET|管理类|经营管理|GMTP|MT\b", txt, re.I):
            tracks.append("管培/储干")
            best_jd = "bigtech-mt"
        if re.search(r"产品经理|产品类|AI产品|项目管|产品策划|产品运营|PM\b", txt, re.I):
            tracks.append("产品/项管")
            best_jd = "bigtech-pm"
        if re.search(r"商业分析|数据分析|投资|投融资|金融|财务|战略|咨询|风控|经济|会计|审计|税务|财经|CMK", txt, re.I):
            tracks.append("商分/金融")
            best_jd = "bigtech-ba"

    biz_fit = len(tracks) > 0
    job["bizFit"] = biz_fit
    job["tracks"] = tracks if biz_fit else ["研发/技术/专业岗"]
    job["bestJdId"] = best_jd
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


if __name__ == "__main__":
    res = run_sync()
    print(json.dumps(res, ensure_ascii=False, indent=2))
