#!/usr/bin/env python3
"""
Resume-Craft · Layer 1 Core Storage, FTS5 Search, Multi-Source Dedup,
Resume Variants Matrix, Crowd Pulse & Web Clipper Engine (core_engine.py)

100% Python Standard Library (sqlite3 + FTS5 + concurrent.futures, zero external deps).
"""
from __future__ import annotations

import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "resume_craft.db"
JOBS_DB_PATH = DATA_DIR / "jobs_db.json"
WIKI_DB_PATH = DATA_DIR / "wiki_db.json"
VARIANTS_PATH = DATA_DIR / "resume_variants.json"
DIGEST_CFG_PATH = DATA_DIR / "digest_config.json"

_DB_LOCK = threading.RLock()

COMPANY_NOISE_RE = re.compile(
    r"(?:股份有限公司|有限责任公司|集团有限公司|控股有限公司|科技有限公司|信息科技有限公司|"
    r"网络科技有限公司|文化传媒有限公司|管理咨询有限公司|有限公司|集团|股份|"
    r"202[5-9]届?|校招|校园招聘|秋季招聘|春季招聘|秋招|春招|实习招聘|暑期实习|社会招聘|"
    r"（中国）|\(中国\)|（上海）|（北京）|官方直投|内推直达|招聘官网)",
    re.I,
)

COMPANY_ALIASES: Dict[str, str] = {
    "字节": "字节跳动",
    "bytedance": "字节跳动",
    "抖音集团": "字节跳动",
    "腾讯科技": "腾讯",
    "tencent": "腾讯",
    "阿里巴巴": "阿里",
    "淘天集团": "阿里",
    "蚂蚁集团": "蚂蚁",
    "pdd": "拼多多",
    "拼多多集团": "拼多多",
    "美团点评": "美团",
    "京东集团": "京东",
    "小红书科技": "小红书",
    "快手科技": "快手",
    "华为技术": "华为",
    "美的集团": "美的",
    "海尔智家": "海尔",
    "p&g": "宝洁",
    "procter & gamble": "宝洁",
    "unilever": "联合利华",
    "l'oreal": "欧莱雅",
    "loreal": "欧莱雅",
    "mars": "玛氏",
    "nestle": "雀巢",
}

PULSE_STAGES = ["已投递", "收到测评", "约一面", "约二面/终面", "已OC/Offer", "感谢信"]
PULSE_TAG_PRESETS = [
    "回复快",
    "体验好",
    "面试官专业",
    "流程透明",
    "955不加班",
    "流程慢",
    "已锁HC",
    "疑似KPI岗",
    "笔试极难",
    "薪资倒挂",
]


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_company_name(name: str) -> str:
    raw = str(name or "").strip()
    if not raw:
        return ""
    s = re.sub(r"[\s·•\-—_|【】\[\]()（）]+", "", raw)
    s = COMPANY_NOISE_RE.sub("", s).strip().lower()
    if not s:
        s = raw.strip().lower()
    return COMPANY_ALIASES.get(s, s)


def _cjk_bigrams(text: str) -> str:
    """Emit space-separated CJK bigrams + ASCII words so SQLite FTS5 unicode61 matches Chinese substrings."""
    if not text:
        return ""
    tokens: List[str] = []
    # Keep ASCII words/numbers
    for w in re.findall(r"[a-z0-9\+\#\.]{2,}", text.lower()):
        tokens.append(w)
    # Extract CJK runs and emit 2-grams (plus single chars if short)
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        if len(run) <= 2:
            tokens.append(run)
        else:
            tokens.append(run)
            for i in range(len(run) - 1):
                tokens.append(run[i : i + 2])
    # Dedupe while preserving order
    seen = set()
    uniq = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return " ".join(uniq[:400])


def _get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    return conn


def init_db() -> None:
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    k TEXT PRIMARY KEY,
                    v TEXT
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    company TEXT,
                    company_display TEXT,
                    company_norm TEXT,
                    source TEXT,
                    source_group TEXT,
                    industry TEXT,
                    sector TEXT,
                    nature TEXT,
                    batch TEXT,
                    program_label TEXT,
                    programs_json TEXT,
                    roles TEXT,
                    roles_display TEXT,
                    city TEXT,
                    city_display TEXT,
                    cities_json TEXT,
                    start_date TEXT,
                    updated TEXT,
                    deadline TEXT,
                    deadline_sort TEXT,
                    code TEXT,
                    url TEXT,
                    announcement_url TEXT,
                    jd_raw TEXT,
                    is_fortune500 INTEGER DEFAULT 0,
                    is_wlb INTEGER DEFAULT 0,
                    biz_fit INTEGER DEFAULT 0,
                    is_new_today INTEGER DEFAULT 0,
                    tracks_json TEXT,
                    job_families_json TEXT,
                    best_jd_id TEXT,
                    is_primary_dedup INTEGER DEFAULT 1,
                    merged_sources_count INTEGER DEFAULT 1,
                    merged_codes TEXT DEFAULT '',
                    raw_json TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_comp_norm ON jobs(company_norm);
                CREATE INDEX IF NOT EXISTS idx_jobs_nature ON jobs(nature);
                CREATE INDEX IF NOT EXISTS idx_jobs_source_group ON jobs(source_group);
                CREATE INDEX IF NOT EXISTS idx_jobs_flags ON jobs(biz_fit, is_fortune500, is_wlb, is_primary_dedup);
                CREATE INDEX IF NOT EXISTS idx_jobs_deadline ON jobs(deadline_sort);
                CREATE INDEX IF NOT EXISTS idx_jobs_start ON jobs(start_date DESC);

                CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5(
                    job_id UNINDEXED,
                    search_blob,
                    tokenize = 'unicode61'
                );

                CREATE TABLE IF NOT EXISTS crowd_pulse (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_norm TEXT NOT NULL,
                    company_name TEXT NOT NULL,
                    job_id TEXT DEFAULT '',
                    stage TEXT NOT NULL,
                    tags_json TEXT DEFAULT '[]',
                    note TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pulse_comp ON crowd_pulse(company_norm);
                CREATE INDEX IF NOT EXISTS idx_pulse_job ON crowd_pulse(job_id);

                CREATE TABLE IF NOT EXISTS link_health (
                    url TEXT PRIMARY KEY,
                    status_code INTEGER,
                    alive INTEGER DEFAULT 1,
                    checked_at TEXT NOT NULL,
                    note TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS calendar_events (
                    id TEXT PRIMARY KEY,
                    company TEXT NOT NULL,
                    title TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    start_iso TEXT NOT NULL,
                    end_iso TEXT NOT NULL,
                    location_or_url TEXT DEFAULT '',
                    notes TEXT DEFAULT '',
                    source TEXT DEFAULT 'manual',
                    job_id TEXT DEFAULT '',
                    variant_id TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_cal_start ON calendar_events(start_iso);

                CREATE TABLE IF NOT EXISTS interview_reviews (
                    id TEXT PRIMARY KEY,
                    company TEXT NOT NULL,
                    role TEXT DEFAULT '',
                    round_name TEXT DEFAULT '一面',
                    interview_date TEXT DEFAULT '',
                    transcript TEXT NOT NULL,
                    qa_json TEXT DEFAULT '[]',
                    summary TEXT DEFAULT '',
                    weaknesses_json TEXT DEFAULT '[]',
                    improvements_json TEXT DEFAULT '[]',
                    saved_to_wiki INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS web_clips (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT DEFAULT '',
                    company TEXT DEFAULT '',
                    referral_code TEXT DEFAULT '',
                    content TEXT NOT NULL,
                    routed_target TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.commit()
        finally:
            conn.close()


def _deadline_sort_key(dl: str) -> str:
    s = str(dl or "").strip()
    m = re.search(r"(202\d)[-/.年](\d{1,2})[-/.月](\d{1,2})", s)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return "9999-12-31"


def _richness_score(j: Dict[str, Any]) -> int:
    score = 0
    if j.get("sourceGroup") == "my_sheet":
        score += 30
    if j.get("code"):
        score += 25
    if j.get("url"):
        score += 20
    if j.get("announcementUrl"):
        score += 15
    if re.search(r"202\d[-/.]\d{1,2}[-/.]\d{1,2}", str(j.get("deadline") or "")):
        score += 12
    if j.get("startDate"):
        score += 8
    score += min(20, len(str(j.get("roles") or "")) // 15)
    score += min(15, len(str(j.get("jdRaw") or "")) // 25)
    return score


def rebuild_jobs_index(force: bool = False) -> Dict[str, Any]:
    """Sync data/jobs_db.json into SQLite + FTS5 + normalized multi-source dedup groups."""
    init_db()
    if not JOBS_DB_PATH.exists():
        return {"ok": True, "rebuilt": False, "count": 0}

    mtime = str(round(JOBS_DB_PATH.stat().st_mtime, 3))
    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute("SELECT v FROM meta WHERE k='jobs_mtime'").fetchone()
            existing_cnt = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            if not force and row and row["v"] == mtime and existing_cnt > 0:
                return {"ok": True, "rebuilt": False, "count": existing_cnt}

            t0 = time.time()
            db = _load_json(JOBS_DB_PATH, {"jobs": []})
            jobs = db.get("jobs") or []

            # Group by (company_norm, program_bucket) for intelligent multi-source deduplication
            groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
            for j in jobs:
                cn = normalize_company_name(j.get("companyDisplay") or j.get("company") or "")
                progs = j.get("programs") or []
                is_intern = any("实习" in str(p) for p in progs) and not any("全职" in str(p) for p in progs)
                bucket = "intern" if is_intern else "campus"
                key = (cn or str(j.get("id")), bucket)
                groups.setdefault(key, []).append(j)

            primary_map: Dict[str, Tuple[int, str, str, str]] = {}
            # job_id -> (merged_count, merged_codes, best_announcement, best_deadline)
            primary_ids = set()
            for key, grp in groups.items():
                grp.sort(key=_richness_score, reverse=True)
                best = grp[0]
                bid = str(best.get("id"))
                primary_ids.add(bid)
                codes = []
                best_ann = best.get("announcementUrl") or ""
                best_dl = best.get("deadline") or ""
                for item in grp:
                    c = str(item.get("code") or "").strip()
                    if c and c not in codes:
                        codes.append(c)
                    if not best_ann and item.get("announcementUrl"):
                        best_ann = item["announcementUrl"]
                    if _deadline_sort_key(item.get("deadline") or "") < _deadline_sort_key(best_dl):
                        best_dl = item["deadline"]
                primary_map[bid] = (len(grp), " / ".join(codes[:3]), best_ann, best_dl)

            conn.execute("DELETE FROM jobs")
            conn.execute("DELETE FROM jobs_fts")

            job_rows = []
            fts_rows = []
            for j in jobs:
                jid = str(j.get("id") or "")
                if not jid:
                    continue
                cn = normalize_company_name(j.get("companyDisplay") or j.get("company") or "")
                is_prim = 1 if jid in primary_ids else 0
                m_cnt, m_codes, m_ann, m_dl = primary_map.get(jid, (1, str(j.get("code") or ""), j.get("announcementUrl") or "", j.get("deadline") or ""))
                eff_code = j.get("code") or (m_codes.split(" / ")[0] if m_codes else "")
                eff_ann = j.get("announcementUrl") or m_ann
                eff_dl = m_dl if is_prim and m_dl else (j.get("deadline") or "")
                dl_sort = _deadline_sort_key(eff_dl)

                search_src = " ".join(
                    [
                        str(j.get("company") or ""),
                        str(j.get("companyDisplay") or ""),
                        cn,
                        str(j.get("roles") or ""),
                        str(j.get("city") or ""),
                        str(j.get("sector") or ""),
                        str(j.get("industry") or ""),
                        str(j.get("nature") or ""),
                        str(j.get("batch") or ""),
                        str(eff_code or ""),
                        " ".join(j.get("jobFamilies") or []),
                        " ".join(j.get("tracks") or []),
                    ]
                )
                fts_blob = _cjk_bigrams(search_src)

                enriched = dict(j)
                if eff_code and not enriched.get("code"):
                    enriched["code"] = eff_code
                if eff_ann and not enriched.get("announcementUrl"):
                    enriched["announcementUrl"] = eff_ann
                if eff_dl and is_prim:
                    enriched["deadline"] = eff_dl
                enriched["companyNorm"] = cn
                enriched["mergedSourcesCount"] = m_cnt

                job_rows.append(
                    (
                        jid,
                        str(j.get("company") or ""),
                        str(j.get("companyDisplay") or j.get("company") or ""),
                        cn,
                        str(j.get("source") or ""),
                        str(j.get("sourceGroup") or "open_pool"),
                        str(j.get("industry") or ""),
                        str(j.get("sector") or ""),
                        str(j.get("nature") or ""),
                        str(j.get("batch") or ""),
                        str(j.get("programLabel") or ""),
                        json.dumps(j.get("programs") or [], ensure_ascii=False),
                        str(j.get("roles") or ""),
                        str(j.get("rolesDisplay") or j.get("roles") or ""),
                        str(j.get("city") or ""),
                        str(j.get("cityDisplay") or j.get("city") or ""),
                        json.dumps(j.get("cities") or [], ensure_ascii=False),
                        str(j.get("startDate") or ""),
                        str(j.get("updated") or ""),
                        str(eff_dl),
                        dl_sort,
                        str(eff_code or ""),
                        str(j.get("url") or ""),
                        str(eff_ann or ""),
                        str(j.get("jdRaw") or ""),
                        1 if j.get("isFortune500") else 0,
                        1 if j.get("isWlb") else 0,
                        1 if j.get("bizFit") else 0,
                        1 if j.get("isNewToday") else 0,
                        json.dumps(j.get("tracks") or [], ensure_ascii=False),
                        json.dumps(j.get("jobFamilies") or [], ensure_ascii=False),
                        str(j.get("bestJdId") or ""),
                        is_prim,
                        m_cnt,
                        m_codes,
                        json.dumps(enriched, ensure_ascii=False, separators=(",", ":")),
                    )
                )
                fts_rows.append((jid, fts_blob))

            conn.executemany(
                """
                INSERT OR REPLACE INTO jobs (
                    id, company, company_display, company_norm, source, source_group,
                    industry, sector, nature, batch, program_label, programs_json,
                    roles, roles_display, city, city_display, cities_json,
                    start_date, updated, deadline, deadline_sort, code, url,
                    announcement_url, jd_raw, is_fortune500, is_wlb, biz_fit,
                    is_new_today, tracks_json, job_families_json, best_jd_id,
                    is_primary_dedup, merged_sources_count, merged_codes, raw_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                job_rows,
            )
            conn.executemany("INSERT INTO jobs_fts (job_id, search_blob) VALUES (?, ?)", fts_rows)
            conn.execute("INSERT OR REPLACE INTO meta (k, v) VALUES ('jobs_mtime', ?)", (mtime,))
            conn.execute(
                "INSERT OR REPLACE INTO meta (k, v) VALUES ('dedup_count', ?)",
                (str(len(primary_ids)),),
            )
            conn.commit()
            elapsed = round((time.time() - t0) * 1000)
            return {
                "ok": True,
                "rebuilt": True,
                "count": len(job_rows),
                "dedupCount": len(primary_ids),
                "duplicatesMerged": len(job_rows) - len(primary_ids),
                "elapsedMs": elapsed,
            }
        finally:
            conn.close()


def ensure_index() -> None:
    rebuild_jobs_index(force=False)


def get_pulse_summary_map(company_norms: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
    init_db()
    with _DB_LOCK:
        conn = _get_conn()
        try:
            if company_norms:
                uniq = list({c for c in company_norms if c})
                if not uniq:
                    return {}
                ph = ",".join("?" for _ in uniq)
                rows = conn.execute(
                    f"SELECT company_norm, stage, tags_json, created_at FROM crowd_pulse WHERE company_norm IN ({ph}) ORDER BY id DESC",
                    uniq,
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT company_norm, stage, tags_json, created_at FROM crowd_pulse ORDER BY id DESC LIMIT 2000"
                ).fetchall()

            agg: Dict[str, Dict[str, Any]] = {}
            for r in rows:
                cn = r["company_norm"]
                entry = agg.setdefault(
                    cn,
                    {
                        "total": 0,
                        "stages": {},
                        "tags": {},
                        "latestAt": r["created_at"],
                        "latestStage": r["stage"],
                    },
                )
                entry["total"] += 1
                st = r["stage"]
                entry["stages"][st] = entry["stages"].get(st, 0) + 1
                try:
                    for tg in json.loads(r["tags_json"] or "[]"):
                        entry["tags"][tg] = entry["tags"].get(tg, 0) + 1
                except Exception:
                    pass
            return agg
        finally:
            conn.close()


def record_crowd_pulse(
    company: str,
    stage: str,
    tags: Optional[List[str]] = None,
    note: str = "",
    job_id: str = "",
) -> Dict[str, Any]:
    init_db()
    cn = normalize_company_name(company)
    if not cn:
        return {"ok": False, "error": "公司名称不能为空"}
    st = stage if stage in PULSE_STAGES else "已投递"
    clean_tags = [str(t).strip()[:16] for t in (tags or []) if str(t).strip()][:5]
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "INSERT INTO crowd_pulse (company_norm, company_name, job_id, stage, tags_json, note, created_at) VALUES (?,?,?,?,?,?,?)",
                (cn, company.strip()[:48], str(job_id or ""), st, json.dumps(clean_tags, ensure_ascii=False), note.strip()[:200], now_str),
            )
            conn.commit()
        finally:
            conn.close()
    summary = get_pulse_summary_map([cn]).get(cn, {})
    return {"ok": True, "companyNorm": cn, "summary": summary}


def list_company_pulse(company: str, limit: int = 30) -> Dict[str, Any]:
    init_db()
    cn = normalize_company_name(company)
    with _DB_LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT id, company_name, job_id, stage, tags_json, note, created_at FROM crowd_pulse WHERE company_norm=? ORDER BY id DESC LIMIT ?",
                (cn, limit),
            ).fetchall()
            items = []
            for r in rows:
                try:
                    tgs = json.loads(r["tags_json"] or "[]")
                except Exception:
                    tgs = []
                items.append(
                    {
                        "id": r["id"],
                        "company": r["company_name"],
                        "jobId": r["job_id"],
                        "stage": r["stage"],
                        "tags": tgs,
                        "note": r["note"],
                        "createdAt": r["created_at"],
                    }
                )
        finally:
            conn.close()
    return {
        "ok": True,
        "companyNorm": cn,
        "summary": get_pulse_summary_map([cn]).get(cn, {"total": 0, "stages": {}, "tags": {}}),
        "items": items,
        "stageOptions": PULSE_STAGES,
        "tagPresets": PULSE_TAG_PRESETS,
    }


def search_jobs(
    q: str = "",
    city: str = "",
    family: str = "",
    nature: str = "",
    program: str = "",
    source_group: str = "",
    only_code: bool = False,
    only_f500: bool = False,
    only_wlb: bool = False,
    only_biz: bool = False,
    dedup: bool = False,
    sort_by: str = "smart",
    page: int = 1,
    page_size: int = 30,
) -> Dict[str, Any]:
    """Millisecond SQLite FTS5 search with server-side pagination, dedup & pulse hydration."""
    t0 = time.time()
    ensure_index()
    page = max(1, int(page or 1))
    page_size = max(1, min(100, int(page_size or 30)))
    offset = (page - 1) * page_size

    where = []
    params: List[Any] = []
    join_fts = False

    q_clean = (q or "").strip()
    if q_clean:
        # Build FTS5 MATCH expression across whitespace-separated terms
        terms = [t for t in re.split(r"[\s,，、/]+", q_clean) if t]
        fts_parts = []
        for term in terms[:6]:
            bg = _cjk_bigrams(term)
            sub_toks = [re.sub(r'["\'\*\(\)]', "", x) for x in bg.split() if x]
            if sub_toks:
                fts_parts.append("(" + " AND ".join(f'"{tok}"*' for tok in sub_toks[:5]) + ")")
        if fts_parts:
            join_fts = True
            where.append("jobs_fts MATCH ?")
            params.append(" AND ".join(fts_parts))

    if dedup:
        where.append("j.is_primary_dedup = 1")
    if city:
        where.append("(j.city LIKE ? OR j.city LIKE '%全国%')")
        params.append(f"%{city}%")
    if family:
        where.append("(j.job_families_json LIKE ? OR j.tracks_json LIKE ? OR j.roles LIKE ?)")
        params.extend([f"%{family}%", f"%{family}%", f"%{family}%"])
    if nature:
        where.append("j.nature = ?")
        params.append(nature)
    if program:
        where.append("(j.programs_json LIKE ? OR j.batch LIKE ?)")
        params.extend([f"%{program}%", f"%{program}%"])
    if source_group in ("my_sheet", "open_pool"):
        where.append("j.source_group = ?")
        params.append(source_group)
    if only_code:
        where.append("j.code != ''")
    if only_f500:
        where.append("j.is_fortune500 = 1")
    if only_wlb:
        where.append("j.is_wlb = 1")
    if only_biz:
        where.append("j.biz_fit = 1")

    from_sql = "FROM jobs j" + (" INNER JOIN jobs_fts ON jobs_fts.job_id = j.id" if join_fts else "")
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    if sort_by == "deadline":
        order_sql = "ORDER BY j.deadline_sort ASC, j.is_fortune500 DESC"
    elif sort_by == "newest":
        order_sql = "ORDER BY j.start_date DESC, j.updated DESC"
    elif sort_by == "code":
        order_sql = "ORDER BY (j.code != '') DESC, j.is_fortune500 DESC, j.start_date DESC"
    else:
        if join_fts:
            order_sql = "ORDER BY bm25(jobs_fts), j.is_fortune500 DESC, (j.code != '') DESC"
        else:
            order_sql = "ORDER BY j.is_new_today DESC, j.is_fortune500 DESC, (j.code != '') DESC, j.start_date DESC"

    with _DB_LOCK:
        conn = _get_conn()
        try:
            total = conn.execute(f"SELECT COUNT(*) {from_sql} {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT j.raw_json, j.company_norm, j.merged_sources_count, j.merged_codes {from_sql} {where_sql} {order_sql} LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
            dedup_row = conn.execute("SELECT v FROM meta WHERE k='dedup_count'").fetchone()
            total_all = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        finally:
            conn.close()

    items = []
    cns = []
    for r in rows:
        try:
            obj = json.loads(r["raw_json"])
        except Exception:
            continue
        obj["companyNorm"] = r["company_norm"]
        obj["mergedSourcesCount"] = r["merged_sources_count"]
        if r["merged_codes"]:
            obj["mergedCodes"] = r["merged_codes"]
        items.append(obj)
        cns.append(r["company_norm"])

    pulse_map = get_pulse_summary_map(cns)
    for it in items:
        p = pulse_map.get(it.get("companyNorm") or "")
        if p:
            it["pulse"] = p

    return {
        "ok": True,
        "total": total,
        "totalAll": total_all,
        "dedupTotal": int(dedup_row["v"]) if dedup_row else total_all,
        "page": page,
        "pageSize": page_size,
        "hasMore": offset + len(items) < total,
        "elapsedMs": round((time.time() - t0) * 1000, 1),
        "items": items,
    }


def check_dead_links(limit: int = 20, only_unchecked: bool = True) -> Dict[str, Any]:
    """Asynchronously probe recruitment URLs with HEAD/GET to detect 404 / expired portals."""
    ensure_index()
    limit = max(1, min(60, int(limit or 20)))
    with _DB_LOCK:
        conn = _get_conn()
        try:
            if only_unchecked:
                rows = conn.execute(
                    """
                    SELECT j.id, j.company_display, j.url FROM jobs j
                    LEFT JOIN link_health lh ON lh.url = j.url
                    WHERE j.url LIKE 'http%' AND lh.url IS NULL AND j.is_primary_dedup = 1
                    ORDER BY j.is_fortune500 DESC, j.start_date DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, company_display, url FROM jobs WHERE url LIKE 'http%' AND is_primary_dedup = 1 LIMIT ?",
                    (limit,),
                ).fetchall()
        finally:
            conn.close()

    def _probe(r: sqlite3.Row) -> Dict[str, Any]:
        url = r["url"]
        code = 0
        alive = 1
        note = "OK"
        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0"}
        try:
            req = urllib.request.Request(url, headers=headers, method="HEAD")
            with urllib.request.urlopen(req, timeout=6) as resp:
                code = resp.status
                alive = 1 if code < 400 else 0
        except urllib.error.HTTPError as e:
            code = e.code
            # 403/405 often means WAF blocks HEAD, still alive for browser
            alive = 0 if code in (404, 410) else 1
            note = f"HTTP {code}"
        except Exception as e:
            code = 0
            alive = 0
            note = str(e)[:60]
        return {"id": r["id"], "company": r["company_display"], "url": url, "statusCode": code, "alive": bool(alive), "note": note}

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(_probe, rows):
            results.append(res)

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.executemany(
                "INSERT OR REPLACE INTO link_health (url, status_code, alive, checked_at, note) VALUES (?,?,?,?,?)",
                [(x["url"], x["statusCode"], 1 if x["alive"] else 0, now_str, x["note"]) for x in results],
            )
            conn.commit()
        finally:
            conn.close()

    dead = [x for x in results if not x["alive"]]
    return {"ok": True, "checked": len(results), "deadCount": len(dead), "results": results}


# ===== Multi-Variant Resume Matrix (Master -> Track Views) =====

DEFAULT_VARIANTS = [
    {
        "id": "master",
        "name": "通用全量主档",
        "track": "通用",
        "badge": "Master",
        "keywords": [],
        "pdfNamePattern": "{name}-{school}-校招简历.pdf",
        "headline": "商科复合背景 · 跨业务项目落地与数据驱动增长",
        "selfIntroOverride": "",
        "preferKeywords": [],
        "bossHookAngle": "复合商科背景 + 多段真实从 0 到 1 项目落地经验",
    },
    {
        "id": "ops_content",
        "name": "运营 / 内容增长版",
        "track": "运营/内容",
        "badge": "运营增长",
        "keywords": ["运营", "内容", "新媒体", "社媒", "小红书", "短视频", "直播", "社群", "用户增长", "电商", "活动", "达人"],
        "pdfNamePattern": "{name}-{school}-运营内容-可立即到岗.pdf",
        "headline": "内容策划 × 私域增长 × 社媒爆款落地",
        "selfIntroOverride": "深耕内容运营与社媒增长，具备公众号/小红书/直播从 0 到 1 起盘与 30w+ 曝光活动操盘经验，擅长结合用户洞察做精细化留存与数据复盘，一周可出勤 4-5 天、随时到岗。",
        "preferKeywords": ["新媒体", "公众号", "小红书", "短视频", "社群", "直播", "内容", "拉新", "私域"],
        "bossHookAngle": "有公众号/小红书从0起盘、30w+直播统筹和200+私域群沉淀的实战战绩",
    },
    {
        "id": "sales_bd",
        "name": "销售 / BD 商业化版",
        "track": "销售/BD",
        "badge": "销售BD",
        "keywords": ["销售", "bd", "商业化", "客户", "渠道", "大客户", "ka", "拓展", "采销", "商务", "招商", "地推"],
        "pdfNamePattern": "{name}-{school}-销售BD商业化-可立即到岗.pdf",
        "headline": "异业 BD 谈判 × 多校渠道拓展 × 高目标达成",
        "selfIntroOverride": "强结果导向，具备独立冷启动陌生拜访、异业机构线下商务谈判及多校渠道铺设落地经验；擅长拆解客户痛点达成资源置换与转化成交，抗压强、响应快，可立即到岗。",
        "preferKeywords": ["异业", "洽谈", "渠道", "拓展", "成交", "导流", "地推", "客户", "商业"],
        "bossHookAngle": "独立做过小红书寻源+线下机构商务谈判与多校渠道拓展，强结果导向",
    },
    {
        "id": "marketing",
        "name": "市场 / 品牌营销版",
        "track": "市场/营销",
        "badge": "市场营销",
        "keywords": ["市场", "营销", "品牌", "策划", "公关", "pr", "广告", "投放", "mkt", "gtm", "产品营销", "调研"],
        "pdfNamePattern": "{name}-{school}-市场营销-可立即到岗.pdf",
        "headline": "市场调研洞察 × 整合营销策划 × 校园声量引爆",
        "selfIntroOverride": "工商管理与金融复合背景，具备 10+ 高校系统市场调研建库、品牌专题策划（单场 30w+ 声量）及多渠道推广实战经验，熟练使用 Python/SPSS 与 AI 工具做竞品分析与物料提效。",
        "preferKeywords": ["市场", "调研", "宣传", "专题", "传播", "推广", "策划", "品牌"],
        "bossHookAngle": "做过10余所高校系统市场调研建库+多场10w+/30w+曝光专题传播落地",
    },
    {
        "id": "mt_hr",
        "name": "管培生 / HR 职能版",
        "track": "管培/HR",
        "badge": "管培职能",
        "keywords": ["管培", "培训生", "储备", "企管", "hr", "人力", "招聘", "组织", "职能", "bp", "行政", "项目经理"],
        "pdfNamePattern": "{name}-{school}-管培生职能-可立即到岗.pdf",
        "headline": "团队统筹管理 × 跨部门协作 × 业务全局视角",
        "selfIntroOverride": "工商管理专业排名前列（双一流+985企管保研），具备从 0 招募并管理 30 人团队、制定分级结算与排班流程的组织实战经验；沟通逻辑清晰、擅长跨部门推进与流程标准化。",
        "preferKeywords": ["统筹", "管理", "招募", "团队", "协作", "流程", "跨部门", "排班", "部长"],
        "bossHookAngle": "有招募统筹30人团队、制定分级激励与SOP排班的真实组织管理经历",
    },
]


def load_resume_variants() -> List[Dict[str, Any]]:
    data = _load_json(VARIANTS_PATH, None)
    if not isinstance(data, list) or not data:
        data = DEFAULT_VARIANTS
        _save_json(VARIANTS_PATH, data)
    return data


def save_resume_variants(variants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    _save_json(VARIANTS_PATH, variants)
    return variants


def detect_best_variant(page_context: str, variants: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    vlist = variants or load_resume_variants()
    ctx = (page_context or "").lower()
    if not ctx:
        return vlist[0]
    best = vlist[0]
    best_hits = 0
    for v in vlist:
        kws = v.get("keywords") or []
        hits = sum(1 for k in kws if k.lower() in ctx)
        if hits > best_hits:
            best_hits = hits
            best = v
    return best


def _score_entry_for_variant(entry: Dict[str, Any], prefer_kws: List[str]) -> int:
    if not prefer_kws:
        return 0
    hay = f"{entry.get('org','')} {entry.get('role','')} {entry.get('description','')}".lower()
    return sum(1 for k in prefer_kws if k.lower() in hay)


def resolve_variant_profile(
    base_profile: Dict[str, Any],
    variant_id: str = "auto",
    page_context: str = "",
) -> Dict[str, Any]:
    """Hydrate a track-specialized autofill profile + recommended PDF filename from master profile."""
    variants = load_resume_variants()
    if variant_id and variant_id != "auto":
        chosen = next((v for v in variants if v.get("id") == variant_id), variants[0])
    else:
        chosen = detect_best_variant(page_context, variants)

    prof = json.loads(json.dumps(base_profile))  # deep copy
    pref = chosen.get("preferKeywords") or []

    if pref:
        exps = list(prof.get("experiences") or [])
        projs = list(prof.get("projects") or [])
        exps.sort(key=lambda x: _score_entry_for_variant(x, pref), reverse=True)
        projs.sort(key=lambda x: _score_entry_for_variant(x, pref), reverse=True)
        prof["experiences"] = exps
        prof["projects"] = projs

    if chosen.get("selfIntroOverride"):
        prof["selfIntro"] = chosen["selfIntroOverride"]

    b = prof.get("basics") or {}
    e = prof.get("education") or {}
    safe_name = re.sub(r"[\\/:*?\"<>|\s]+", "", b.get("name") or "求职者")
    safe_school = re.sub(r"[\\/:*?\"<>|\s]+", "", e.get("school") or "高校")
    safe_track = re.sub(r"[\\/:*?\"<>|\s/]+", "", chosen.get("badge") or chosen.get("track") or "校招")
    pattern = chosen.get("pdfNamePattern") or "{name}-{school}-{track}.pdf"
    rec_pdf_name = pattern.format(name=safe_name, school=safe_school, track=safe_track)

    prof["activeVariant"] = {
        "id": chosen.get("id"),
        "name": chosen.get("name"),
        "track": chosen.get("track"),
        "badge": chosen.get("badge"),
        "headline": chosen.get("headline", ""),
        "bossHookAngle": chosen.get("bossHookAngle", ""),
        "recommendedPdfName": rec_pdf_name,
    }
    prof["availableVariants"] = [
        {"id": v["id"], "name": v["name"], "track": v.get("track", ""), "badge": v.get("badge", "")}
        for v in variants
    ]
    return prof


# ===== Universal Web Clipper (Auto-route -> Jobs / Wiki / Referral Code) =====

def ingest_web_clip(
    title: str,
    url: str,
    content: str,
    kind: str = "auto",
    company: str = "",
) -> Dict[str, Any]:
    """Clip any webpage (Xiaohongshu / Nowcoder / WeChat / Career Portal) & auto-route into Jobs or Wiki."""
    init_db()
    title = (title or "").strip()[:120]
    url = (url or "").strip()[:400]
    content = (content or "").strip()[:12000]
    full = f"{title}\n{content}"

    # Extract referral code if present
    ref_m = re.search(r"(?:内推码|推荐码|邀请码|referral\s*code)[：:\s\*#]*([A-Za-z0-9]{4,14})", full, re.I)
    ref_code = ref_m.group(1).upper() if ref_m else ""

    # Infer company if omitted
    comp = company.strip()
    if not comp:
        cm = re.search(r"【([^】]{2,18})】|([^\s\-–—|·]{2,10})(?:202[6-8]届?|校招|实习|一面|二面|面经|内推)", title)
        if cm:
            comp = (cm.group(1) or cm.group(2) or "").strip()
    if not comp:
        comp = title.split("-")[0].split("|")[0].strip()[:18] or "网页剪藏"

    # Classify kind
    if kind == "auto":
        if any(k in full for k in ["面经", "一面", "二面", "终面", "面试题", "面试官问", "自我介绍", "复盘", "八股"]):
            kind = "wiki_exp"
        elif any(k in full for k in ["投递", "网申", "校招", "招聘", "岗位", "内推", "简历投递", "JD", "任职要求"]):
            kind = "job"
        else:
            kind = "wiki_guide"

    routed_target = ""
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    clip_id = f"clip_{int(time.time() * 1000)}"

    if kind == "job":
        # Merge into jobs_db.json and reindex
        db = _load_json(JOBS_DB_PATH, {"jobs": []})
        jobs = db.get("jobs") or []
        dl_m = re.search(r"(?:截止|deadline)[^\d]{0,6}(202\d[-/.年]\d{1,2}[-/.月]\d{1,2}|\d{1,2}月\d{1,2}日)", full, re.I)
        new_job = {
            "id": f"clip_job_{hashlib.md5((url or title).encode('utf-8')).hexdigest()[:10]}",
            "source": "网页剪藏",
            "sourceGroup": "my_sheet",
            "company": comp,
            "companyDisplay": comp,
            "industry": "网页剪藏",
            "sector": "精选剪藏",
            "nature": "民企",
            "batch": "2027 校招/实习",
            "roles": title,
            "rolesDisplay": title,
            "city": "待确认",
            "cityDisplay": "待确认",
            "cities": [],
            "startDate": datetime.date.today().isoformat(),
            "updated": datetime.date.today().isoformat(),
            "deadline": dl_m.group(1) if dl_m else "招满即止",
            "code": ref_code,
            "url": url,
            "announcementUrl": url if "mp.weixin.qq.com" in url or "xiaohongshu" in url else "",
            "jdRaw": content[:1500],
            "isFortune500": False,
            "isWlb": False,
            "bizFit": True,
            "isNewToday": True,
            "tracks": ["运营/内容"],
            "jobFamilies": ["运营"],
            "programs": ["校招全职"],
            "programLabel": "网页剪藏",
        }
        # If ref_code exists, also backfill matching company jobs missing code
        backfilled = 0
        cn = normalize_company_name(comp)
        if ref_code and cn:
            for existing in jobs:
                if normalize_company_name(existing.get("companyDisplay") or existing.get("company") or "") == cn and not existing.get("code"):
                    existing["code"] = ref_code
                    backfilled += 1
        jobs.insert(0, new_job)
        db["jobs"] = jobs
        db["totalCount"] = len(jobs)
        _save_json(JOBS_DB_PATH, db)
        rebuild_jobs_index(force=True)
        routed_target = f"投递大厅（已入库{f'，并回填 {backfilled} 条同公司内推码' if backfilled else ''}）"
    else:
        # Route into wiki_db.json
        wiki = _load_json(WIKI_DB_PATH, {"interview_qa": [], "experiences": [], "directories": [], "guides": []})
        if kind == "wiki_exp":
            bucket = wiki.setdefault("experiences", [])
            bucket.insert(
                0,
                {
                    "id": clip_id,
                    "company": comp,
                    "role": title,
                    "track": "面经剪藏",
                    "round": "全流程",
                    "summary": content[:240],
                    "questions": [line.strip("•- 1234567890.、") for line in content.splitlines() if "?" in line or "？" in line][:8],
                    "tips": f"来源剪藏：{url}" if url else "来自浏览器网页剪藏",
                    "source": "网页剪藏",
                    "url": url,
                    "createdAt": now_str,
                },
            )
            routed_target = "校招资料库 · 面经拆解"
        else:
            bucket = wiki.setdefault("guides", [])
            bucket.insert(
                0,
                {
                    "id": clip_id,
                    "title": title or comp,
                    "tag": "网页剪藏",
                    "summary": content[:260],
                    "content": content[:4000],
                    "url": url,
                    "source": "网页剪藏",
                    "createdAt": now_str,
                },
            )
            routed_target = "校招资料库 · 攻略资料"
        _save_json(WIKI_DB_PATH, wiki)

    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "INSERT INTO web_clips (id, kind, title, url, company, referral_code, content, routed_target, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (clip_id, kind, title, url, comp, ref_code, content[:4000], routed_target, now_str),
            )
            conn.commit()
        finally:
            conn.close()

    return {
        "ok": True,
        "id": clip_id,
        "kind": kind,
        "company": comp,
        "referralCode": ref_code,
        "routedTarget": routed_target,
    }


def list_web_clips(limit: int = 30) -> List[Dict[str, Any]]:
    init_db()
    with _DB_LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT id, kind, title, url, company, referral_code, routed_target, created_at FROM web_clips ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


if __name__ == "__main__":
    res = rebuild_jobs_index(force=True)
    print("Index build:", json.dumps(res, ensure_ascii=False))
    sr = search_jobs(q="字节 运营", dedup=True, page_size=5)
    print(f"Search '字节 运营': {sr['total']} hits in {sr['elapsedMs']}ms, dedupTotal={sr['dedupTotal']}")
    for it in sr["items"]:
        print(" -", it.get("companyDisplay"), "|", it.get("rolesDisplay", "")[:40], "| code:", it.get("code"))
