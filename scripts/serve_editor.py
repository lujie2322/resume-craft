#!/usr/bin/env python3
"""
Resume-Craft Studio Server & Headless Pure-Vector PDF / PNG Exporter (serve_editor.py)

Examples:
  1. Launch interactive freeform Studio (Resume + PPT + Custom Canvas) in browser:
     python3 scripts/serve_editor.py --data schema/sample_resume.json --serve

  2. Export 100% pure vector ATS-friendly PDF + visual QA screenshot (auto-adapts to A4 / PPT 16:9 / Custom WxH):
     python3 scripts/serve_editor.py --data schema/sample_resume.json --template classic-bw \
         --export-pdf output/resume.pdf --screenshot output/preview.png
"""
import argparse
import base64
import gzip
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from parse_resume import parse_resume_bytes
except Exception:
    parse_resume_bytes = None
try:
    import sync_jobs
except Exception:
    sync_jobs = None

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    shutil.which("google-chrome"),
    shutil.which("chromium"),
    shutil.which("chromium-browser"),
]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    raise RuntimeError("未找到 Chrome/Chromium 浏览器。请使用 --serve 在浏览器中点击「导出纯矢量 PDF」。")


def infer_canvas_size(data_path: Path, template: str):
    if template == "ppt-cover":
        return 1280, 720
    if template == "xhs-card":
        return 900, 1200
    try:
        obj = json.loads(data_path.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and obj.get("width") and obj.get("height"):
            return int(obj["width"]), int(obj["height"])
    except Exception:
        pass
    return 794, 1123


def get_ai_proxy_config():
    api_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("AI_API_KEY") or ""
    if os.environ.get("DEEPSEEK_API_KEY") and not os.environ.get("AI_BASE_URL"):
        base_url = "https://api.deepseek.com/v1"
        model = os.environ.get("AI_MODEL", "deepseek-chat")
    else:
        base_url = os.environ.get("AI_BASE_URL", "https://api.openai.com/v1")
        model = os.environ.get("AI_MODEL", "gpt-4o-mini")
    return api_key, base_url.rstrip("/"), model


def load_career_memory() -> dict:
    default_mem = {
        "preferredCities": ["北京", "上海", "杭州", "深圳", "南京"],
        "preferredTracks": ["运营/内容", "销售/BD", "市场/营销", "管培/储干", "HR/职能"],
        "likedIds": [],
        "dismissedIds": [],
        "likedCompanies": [],
        "mutedKeywords": [],
        "updatedAt": "",
    }
    if sync_jobs:
        return sync_jobs.load_json(sync_jobs.MEMORY_PATH, default_mem)
    return default_mem


def ai_filter_jobs(query: str, jobs: list, resume_text: str = "") -> dict:
    """
    Hybrid AI Job Filter + Dot-Style Persistent Career Memory:
      - Fast local Chinese NLU parses cities, tracks, company nature, batch, referral preference, and exclusions.
      - Cross-scores every job against resume keywords + user query + persistent career_memory.json (likes/mutes).
    """
    import re as _re

    mem = load_career_memory()
    liked_ids = set(mem.get("likedIds") or [])
    dismissed_ids = set(mem.get("dismissedIds") or [])
    liked_comps = set(mem.get("likedCompanies") or [])
    muted_kws = [k.lower() for k in (mem.get("mutedKeywords") or []) if k]

    q = (query or "").strip()
    r_txt = (resume_text or "").lower()
    cities = ["北京", "上海", "深圳", "广州", "杭州", "南京", "武汉", "成都", "苏州", "厦门", "青岛", "西安", "温州", "合肥", "郑州", "大连", "全国"]
    want_cities = [c for c in cities if c in q]
    if not want_cities and not q:
        want_cities = mem.get("preferredCities") or []
    want_nature = [n for n in ["央国企", "民企", "外企", "事业单位"] if n in q]
    if "国企" in q or "央企" in q or "银行" in q:
        if "央国企" not in want_nature:
            want_nature.append("央国企")
    want_intern = any(k in q for k in ["实习", "寒假", "日常"])
    want_autumn = any(k in q for k in ["秋招", "春招", "校招", "正式"])
    want_code = any(k in q for k in ["内推", "内推码", "直达"])
    want_new = any(k in q for k in ["最新", "今日", "新开", "上新"])
    want_tracks = []
    track_kws = {
        "销售": ["销售", "BD", "商业化", "客户", "渠道", "采销", "大客户"],
        "运营": ["运营", "内容", "社媒", "新媒体", "直播", "短视频", "电商", "用户增长"],
        "市场": ["市场", "营销", "品牌", "策划", "广告", "公关", "PR", "投放"],
        "职能": ["人力", "HR", "招聘", "职能", "行政", "法务", "财务", "会计"],
        "管培": ["管培", "培训生", "储备", "企管", "TET", "MT"],
        "产品": ["产品", "PM", "项目管理", "项管", "策划"],
        "金融商分": ["商分", "数据", "金融", "投资", "银行", "券商", "咨询", "战略"],
        "供应链": ["供应链", "采购", "物流", "仓储", "寻源"],
        "设计": ["设计", "UI", "UX", "交互", "视觉", "美术", "编导"],
        "技术": ["研发", "开发", "算法", "后端", "前端", "芯片", "硬件", "测试", "大模型"],
    }
    for tr, kws in track_kws.items():
        if any(k.lower() in q.lower() for k in kws):
            want_tracks.append(tr)

    exclude_tech = any(k in q for k in ["不要研发", "不看技术", "非技术", "不要算法", "不要医生", "不要老师", "商科"])
    resume_signals = [w for w in ["营销", "运营", "销售", "市场", "新媒体", "直播", "短视频", "python", "ai", "金融", "企业管理", "管培", "人力", "招聘", "渠道", "社群", "小红书", "调研"] if w in r_txt]

    scored = []
    for job in jobs:
        if job.get("id") in dismissed_ids:
            continue
        hay = f"{job.get('company','')} {job.get('sector','')} {job.get('industry','')} {job.get('roles','')} {job.get('city','')} {job.get('nature','')} {job.get('batch','')} {' '.join(job.get('jobFamilies') or [])}".lower()
        if any(mk in hay for mk in muted_kws):
            continue
        fams = job.get("jobFamilies") or job.get("tracks") or []
        score = 52
        reasons = []

        if exclude_tech and not job.get("bizFit"):
            continue

        # Dot-style memory boosts
        if job.get("id") in liked_ids or job.get("company") in liked_comps:
            score += 14
            reasons.append("记忆偏好加权(已收藏同类)")

        # City match
        if want_cities:
            job_cities = job.get("cities") or []
            hit_c = [c for c in want_cities if c in job_cities or c in (job.get("city") or "") or "全国" in (job.get("city") or "")]
            if hit_c:
                score += 16
                reasons.append(f"地点命中 {'/'.join(hit_c[:2])}")
            elif q:
                score -= 22

        # Job family match
        if want_tracks:
            hit_t = [t for t in want_tracks if t in fams]
            if hit_t:
                score += 22
                reasons.append(f"职类吻合 {'/'.join(hit_t[:2])}")
            else:
                score -= 20
        elif job.get("bizFit"):
            score += 14
            reasons.append(f"匹配商科职类 {'/'.join(fams[:2])}")

        # Nature & Program
        if want_nature:
            if job.get("nature") in want_nature:
                score += 14
                reasons.append(f"符合{job.get('nature')}偏好")
            else:
                score -= 18
        progs = job.get("programs") or []
        if want_intern:
            if "暑期实习" in progs or "日常实习" in progs or "实习" in (job.get("batch") or ""):
                score += 16
                reasons.append("开放实习通道")
            else:
                score -= 16
        elif want_autumn:
            if "校招全职" in progs or any(k in (job.get("batch") or "") for k in ["秋招", "春招", "校招"]):
                score += 10
                reasons.append("27届校招全职")

        if want_new and job.get("isNewToday"):
            score += 12
            reasons.append("🆕 刚刚同步上新")

        # Referral bonus
        if job.get("code"):
            score += 12 if want_code else 6
            reasons.append(f"带内推码 {job.get('code')}")
        elif want_code:
            score -= 20

        # Resume skill/experience alignment
        hit_r = [w for w in resume_signals if w in hay]
        if hit_r:
            score += min(16, len(hit_r) * 4)
            reasons.append(f"简历重合({'/'.join(hit_r[:3])})")

        q_tokens = [tok for tok in _re.split(r"[\s,，、/；;]+", q) if len(tok) >= 2 and tok not in ("我想找", "优先", "公司", "岗位", "匹配", "自动", "当前", "简历", "筛选")]
        direct_hits = [tok for tok in q_tokens if tok.lower() in hay]
        if direct_hits:
            score += min(15, len(direct_hits) * 6)

        final_score = max(25, min(99, score))
        if final_score >= 58 or not q:
            scored.append({
                "id": job["id"],
                "score": final_score,
                "reason": " · ".join(reasons[:3]) if reasons else "基础条件相符，建议查看岗位明细",
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    top_scored = scored[:300]
    summary = f"AI 筛选引擎 + 长期求职记忆已解析意图（" + " / ".join(
        ([f"城市:{','.join(want_cities[:4])}"] if want_cities else []) +
        ([f"方向:{','.join(want_tracks[:4])}"] if want_tracks else []) +
        ([f"性质:{','.join(want_nature)}"] if want_nature else []) +
        (["实习优先"] if want_intern else []) +
        (["内推优先"] if want_code else []) +
        ([f"已自动过滤 {len(dismissed_ids)} 条屏蔽项"] if dismissed_ids else [])
    ) + f"），从 {len(jobs)} 条库中为你优选 Top {len(top_scored)} 条。"
    if "（）" in summary:
        summary = f"已结合你的简历与长期记忆档案，从 {len(jobs)} 条岗位中智能排序 Top {len(top_scored)} 条。"

    return {"ok": True, "mode": "dot-memory-nlu", "summary": summary, "matches": top_scored}


def make_handler(data_path: Path):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT_DIR), **kwargs)

        def log_message(self, fmt, *args):
            pass

        def _send_json(self, code: int, obj: dict):
            raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ae = self.headers.get("Accept-Encoding", "")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            if "gzip" in ae and len(raw) > 2048:
                raw = gzip.compress(raw, compresslevel=5)
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/resume":
                raw = data_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if parsed.path == "/api/ai/status":
                key, base, model = get_ai_proxy_config()
                self._send_json(200, {"configured": bool(key), "model": model if key else ""})
                return
            if parsed.path == "/api/jobs":
                if sync_jobs:
                    db = sync_jobs.load_json(sync_jobs.JOBS_DB_PATH, {"lastSyncedAt": "", "jobs": [], "history": []})
                    self._send_json(200, db)
                else:
                    self._send_json(200, {"jobs": []})
                return
            if parsed.path == "/api/wiki":
                if sync_jobs:
                    wiki = sync_jobs.load_json(sync_jobs.WIKI_DB_PATH, sync_jobs.get_default_wiki())
                    self._send_json(200, wiki)
                else:
                    self._send_json(200, {"interview_qa": [], "experiences": [], "directories": [], "guides": []})
                return
            if parsed.path == "/api/sync/config":
                if sync_jobs:
                    cfg = sync_jobs.load_json(sync_jobs.SYNC_CFG_PATH, {})
                    self._send_json(200, cfg)
                else:
                    self._send_json(200, {})
                return
            if parsed.path == "/api/memory":
                self._send_json(200, load_career_memory())
                return
            if parsed.path in ("/", ""):
                idx = ROOT_DIR / "index.html"
                if idx.exists():
                    raw = idx.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self.send_response(302)
                    self.send_header("Location", "/editor/index.html")
                    self.end_headers()
                return
            super().do_GET()

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            if parsed.path == "/api/resume":
                parsed_json = json.loads(body.decode("utf-8"))
                data_path.write_text(json.dumps(parsed_json, ensure_ascii=False, indent=2), encoding="utf-8")
                self._send_json(200, {"ok": True})
                return
            if parsed.path == "/api/parse-resume":
                if not parse_resume_bytes:
                    self._send_json(500, {"error": "parse_resume module unavailable"})
                    return
                try:
                    req_body = json.loads(body.decode("utf-8"))
                    fname = req_body.get("filename") or "resume.pdf"
                    raw_b64 = req_body.get("dataBase64") or ""
                    if "," in raw_b64:
                        raw_b64 = raw_b64.split(",", 1)[1]
                    file_bytes = base64.b64decode(raw_b64)
                    use_llm = bool(req_body.get("useLlm", False))
                    resume_obj, mode = parse_resume_bytes(fname, file_bytes, use_llm=use_llm)
                    self._send_json(200, {"ok": True, "mode": mode, "resume": resume_obj})
                except Exception as exc:
                    self._send_json(400, {"error": f"简历解析失败: {exc}"})
                return
            if parsed.path == "/api/memory":
                if not sync_jobs:
                    self._send_json(500, {"error": "sync_jobs unavailable"})
                    return
                mem = json.loads(body.decode("utf-8"))
                sync_jobs.save_json(sync_jobs.MEMORY_PATH, mem)
                self._send_json(200, {"ok": True})
                return
            if parsed.path == "/api/sync/config":
                if not sync_jobs:
                    self._send_json(500, {"error": "sync_jobs unavailable"})
                    return
                cfg = json.loads(body.decode("utf-8"))
                sync_jobs.save_json(sync_jobs.SYNC_CFG_PATH, cfg)
                self._send_json(200, {"ok": True})
                return
            if parsed.path == "/api/sync/run":
                if not sync_jobs:
                    self._send_json(500, {"error": "sync_jobs unavailable"})
                    return
                res = sync_jobs.run_sync()
                self._send_json(200, res)
                return
            if parsed.path == "/api/webhook/jobs":
                if not sync_jobs:
                    self._send_json(500, {"error": "sync_jobs unavailable"})
                    return
                expected_tok = os.environ.get("RC_WEBHOOK_TOKEN", "").strip()
                if expected_tok:
                    auth_hdr = (self.headers.get("Authorization") or "").replace("Bearer ", "").strip()
                    if auth_hdr != expected_tok:
                        self._send_json(401, {"error": "Unauthorized webhook token"})
                        return
                try:
                    payload = json.loads(body.decode("utf-8"))
                    res = sync_jobs.ingest_webhook_payload(payload)
                    self._send_json(200, res)
                except Exception as exc:
                    self._send_json(400, {"error": f"Webhook payload 解析失败: {exc}"})
                return
            if parsed.path == "/api/jobs/import":
                if not sync_jobs:
                    self._send_json(500, {"error": "sync_jobs unavailable"})
                    return
                req_body = json.loads(body.decode("utf-8"))
                raw_text = req_body.get("text") or ""
                src_label = req_body.get("source") or "我的表格·手动导入"
                incoming = sync_jobs.parse_tabular_text(raw_text, src_label)
                db = sync_jobs.load_json(sync_jobs.JOBS_DB_PATH, {"jobs": [], "history": []})
                merged, added, updated = sync_jobs.merge_jobs(db.get("jobs") or [], incoming)
                db["jobs"] = merged
                db["totalCount"] = len(merged)
                db["bizFitCount"] = sum(1 for j in merged if j.get("bizFit"))
                sync_jobs.save_json(sync_jobs.JOBS_DB_PATH, db)
                self._send_json(200, {"ok": True, "added": added, "updated": updated, "total": len(merged)})
                return
            if parsed.path == "/api/jobs/import-file":
                if not sync_jobs:
                    self._send_json(500, {"error": "sync_jobs unavailable"})
                    return
                try:
                    req_body = json.loads(body.decode("utf-8"))
                    fname = (req_body.get("filename") or "import.xlsx").strip()
                    raw_b64 = req_body.get("dataBase64") or ""
                    if "," in raw_b64:
                        raw_b64 = raw_b64.split(",", 1)[1]
                    file_bytes = base64.b64decode(raw_b64)
                    ext = Path(fname).suffix.lower()
                    wiki_added = 0
                    summary = ""
                    if ext == ".xlsx":
                        incoming, w_add, summary = sync_jobs.parse_xlsx_bytes(file_bytes, f"我的表格·{Path(fname).stem[:8]}")
                        wiki_added = sum(len(v) for v in w_add.values())
                        if wiki_added:
                            sync_jobs.merge_wiki(w_add)
                    elif ext == ".json":
                        obj = json.loads(file_bytes.decode("utf-8-sig", errors="ignore"))
                        incoming = obj.get("jobs") if isinstance(obj, dict) else obj
                        summary = f"JSON 解析 {len(incoming)} 条"
                    else:
                        txt = file_bytes.decode("utf-8-sig", errors="ignore")
                        incoming = sync_jobs.parse_tabular_text(txt, f"我的表格·{Path(fname).stem[:8]}")
                        summary = f"表格解析 {len(incoming)} 条"
                    db = sync_jobs.load_json(sync_jobs.JOBS_DB_PATH, {"jobs": [], "history": []})
                    merged, added, updated = sync_jobs.merge_jobs(db.get("jobs") or [], incoming)
                    db["jobs"] = merged
                    db["totalCount"] = len(merged)
                    db["bizFitCount"] = sum(1 for j in merged if j.get("bizFit"))
                    sync_jobs.save_json(sync_jobs.JOBS_DB_PATH, db)
                    self._send_json(200, {
                        "ok": True, "added": added, "updated": updated, "wikiAdded": wiki_added,
                        "total": len(merged), "summary": summary,
                    })
                except Exception as exc:
                    self._send_json(400, {"error": f"文件解析失败: {exc}"})
                return
            if parsed.path == "/api/jobs/ai-filter":
                req_body = json.loads(body.decode("utf-8"))
                query = req_body.get("query") or ""
                resume_text = req_body.get("resumeText") or ""
                if not resume_text and data_path.exists():
                    try:
                        resume_text = data_path.read_text(encoding="utf-8")
                    except Exception:
                        pass
                db = sync_jobs.load_json(sync_jobs.JOBS_DB_PATH, {"jobs": []}) if sync_jobs else {"jobs": []}
                res = ai_filter_jobs(query, db.get("jobs") or [], resume_text)
                self._send_json(200, res)
                return
            if parsed.path == "/api/ai/chat":
                key, base, model = get_ai_proxy_config()
                if not key:
                    self._send_json(400, {"error": "Server AI key not configured"})
                    return
                try:
                    req_body = json.loads(body.decode("utf-8"))
                    payload = json.dumps({
                        "model": req_body.get("model") or model,
                        "messages": req_body.get("messages") or [],
                        "temperature": 0.65,
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        f"{base}/chat/completions",
                        data=payload,
                        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    content = data["choices"][0]["message"]["content"]
                    self._send_json(200, {"content": content})
                except Exception as exc:
                    self._send_json(502, {"error": str(exc)})
                return
            self.send_error(404)

    return Handler


def main():
    ap = argparse.ArgumentParser(description="Resume-Craft Studio Server & PDF Exporter")
    ap.add_argument("--data", required=True, help="Path to resume.json or studio project json")
    ap.add_argument("--template", default="", help="Template override (classic-bw|tech-blue|executive-navy|academic|ppt-cover|xhs-card)")
    ap.add_argument("--port", type=int, default=0, help="Port for local server (0 = auto)")
    ap.add_argument("--serve", action="store_true", help="Launch interactive Studio in browser")
    ap.add_argument("--no-open", action="store_true", help="Do not auto-open system browser when --serve is set")
    ap.add_argument("--export-pdf", default="", help="Output path for pure vector PDF")
    ap.add_argument("--screenshot", default="", help="Output path for visual QA PNG screenshot")
    ap.add_argument("--ui-screenshot", default="", help="Output path for interactive 1440x900 Studio UI screenshot")
    ap.add_argument("--ui-path", default="/editor/index.html", help="URL path for --ui-screenshot (e.g. / or /jobs/index.html)")
    ap.add_argument("--ui-query", default="", help="Extra query params for UI screenshot (e.g. selectIdx=2 or openAI=1)")
    args = ap.parse_args()

    data_path = Path(args.data).resolve()
    if not data_path.exists():
        print(f"Error: {data_path} does not exist.", file=sys.stderr)
        sys.exit(1)

    port = args.port if args.port else (8765 if args.serve else 0)
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), make_handler(data_path))
    actual_port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    qs = {"data": "/api/resume"}
    if args.template:
        qs["template"] = args.template

    if args.export_pdf or args.screenshot or args.ui_screenshot:
        chrome = find_chrome()
        w, h = infer_canvas_size(data_path, args.template)
        print_qs = dict(qs, print="1")
        url = f"http://127.0.0.1:{actual_port}/editor/index.html?{urllib.parse.urlencode(print_qs)}"

        if args.export_pdf:
            pdf_out = Path(args.export_pdf).resolve()
            pdf_out.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                chrome, "--headless=new", "--disable-gpu",
                "--virtual-time-budget=2000",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_out}",
                url,
            ]
            subprocess.run(cmd, check=True, stderr=subprocess.DEVNULL)
            print(f"✅ Exported vector PDF ({w}x{h}) -> {pdf_out} ({pdf_out.stat().st_size // 1024} KB)")

        if args.screenshot:
            png_out = Path(args.screenshot).resolve()
            png_out.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                chrome, "--headless=new", "--disable-gpu",
                "--virtual-time-budget=2000",
                f"--window-size={w},{h}",
                "--force-device-scale-factor=2",
                "--hide-scrollbars",
                f"--screenshot={png_out}",
                url,
            ]
            subprocess.run(cmd, check=True, stderr=subprocess.DEVNULL)
            print(f"✅ Exported visual QA PNG ({w}x{h}) -> {png_out} ({png_out.stat().st_size // 1024} KB)")

        if args.ui_screenshot:
            ui_out = Path(args.ui_screenshot).resolve()
            ui_out.parent.mkdir(parents=True, exist_ok=True)
            ui_qs = dict(qs)
            if args.ui_query:
                for pair in args.ui_query.split("&"):
                    if "=" in pair:
                        k, v = pair.split("=", 1)
                        ui_qs[k] = v
            ui_url = f"http://127.0.0.1:{actual_port}{args.ui_path}"
            if ui_qs and args.ui_path.startswith("/editor"):
                ui_url += f"?{urllib.parse.urlencode(ui_qs)}"
            elif args.ui_query:
                ui_url += f"?{args.ui_query}"
            cmd = [
                chrome, "--headless=new", "--disable-gpu",
                "--virtual-time-budget=2000",
                "--window-size=1440,900",
                "--force-device-scale-factor=2",
                f"--screenshot={ui_out}",
                ui_url,
            ]
            subprocess.run(cmd, check=True, stderr=subprocess.DEVNULL)
            print(f"✅ Exported Studio UI screenshot (1440x900) -> {ui_out} ({ui_out.stat().st_size // 1024} KB)")

    if args.serve:
        url = f"http://127.0.0.1:{actual_port}/editor/index.html?{urllib.parse.urlencode(qs)}"
        print(f"🚀 Resume-Craft Studio running at: {url}", flush=True)
        print(f"   Linked file: {data_path} (Ctrl+C to stop)", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass

    httpd.shutdown()


if __name__ == "__main__":
    main()
