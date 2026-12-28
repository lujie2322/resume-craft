#!/usr/bin/env python3
"""
Resume-Craft · Zero-Install Static Site Builder (build_static_site.py)

Builds a self-contained static bundle (`_site/`) suitable for GitHub Pages / Cloudflare Pages:
  - Rewrites root-relative asset & route links for subpath hosting (e.g. `/resume-craft`)
  - Injects `assets/static_runtime.js` + `window.__RC_STATIC_MODE__ = true`
  - Packages `downloads/resume-craft-autofill-extension.zip` directly into the static bundle
  - Trims `data/jobs_db.json` to top 4,000 high-signal roles (< 3.5 MB) for instant browser loading
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import otp_broker  # noqa: E402

STATIC_DIRS = ["assets", "jobs", "radar", "roast", "wiki", "editor", "apply", "sync", "offer", "schema"]
STATIC_FILES = ["index.html", "manifest.webmanifest", "sw.js"]
PATH_PREFIXES = (
    "/assets/",
    "/jobs/",
    "/radar/",
    "/roast/",
    "/wiki/",
    "/editor/",
    "/apply/",
    "/sync/",
    "/offer/",
    "/data/",
    "/schema/",
    "/downloads/",
    "/manifest.webmanifest",
    "/sw.js",
)


def rewrite_html(html: str, base: str) -> str:
    # Rewrite `/api/extension/download` to static bundled zip
    out = html.replace('href="/api/extension/download"', f'href="{base}/downloads/resume-craft-autofill-extension.zip"')
    if base:
        for pref in PATH_PREFIXES:
            out = out.replace(f'href="{pref}', f'href="{base}{pref}')
            out = out.replace(f'src="{pref}', f'src="{base}{pref}')
            out = out.replace(f"'{pref}", f"'{base}{pref}")
            out = out.replace(f'"{pref}', f'"{base}{pref}')
        out = out.replace('href="/"', f'href="{base}/"')
        out = out.replace('href=\'/\'', f"href='{base}/'")

    inject = (
        f'<script>window.__RC_STATIC_MODE__=true;window.__RC_BASE_PATH__={json.dumps(base)};</script>\n'
        f'<script src="{base}/assets/static_runtime.js"></script>\n'
    )
    if "static_runtime.js" not in out:
        if "</head>" in out:
            out = out.replace("</head>", inject + "</head>", 1)
        else:
            out = inject + out
    return out


def build(out_dir: Path, base_path: str, max_jobs: int = 4000) -> None:
    base = ("/" + base_path.strip("/")) if base_path.strip("/") else ""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Copy dirs & root files
    for d in STATIC_DIRS:
        src = ROOT / d
        if src.exists():
            shutil.copytree(src, out_dir / d)
    for f in STATIC_FILES:
        src = ROOT / f
        if src.exists():
            shutil.copy2(src, out_dir / f)

    # Prepare trimmed fast-loading data snapshots
    data_out = out_dir / "data"
    data_out.mkdir(parents=True, exist_ok=True)
    jobs_src = ROOT / "data" / "jobs_db.json"
    if jobs_src.exists():
        db = json.loads(jobs_src.read_text(encoding="utf-8"))
        jobs = db.get("jobs") or []
        # Prioritize Fortune 500, WLB, referral-code & bizFit roles for instant static browsing
        jobs.sort(
            key=lambda j: (
                bool(j.get("code")),
                bool(j.get("isFortune500") or j.get("isWlb")),
                bool(j.get("bizFit")),
                str(j.get("updated") or ""),
            ),
            reverse=True,
        )
        db["jobs"] = jobs[:max_jobs]
        db["totalCount"] = len(db["jobs"])
        db["staticTrimmedNote"] = f"在线体验版精选展示 Top {len(db['jobs'])} 条高价值岗位（本地完整版含 {len(jobs)} 条）"
        (data_out / "jobs_db.json").write_text(json.dumps(db, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    wiki_src = ROOT / "data" / "wiki_db.json"
    if wiki_src.exists():
        shutil.copy2(wiki_src, data_out / "wiki_db.json")

    # Package browser extension zip into static downloads
    dl_dir = out_dir / "downloads"
    dl_dir.mkdir(parents=True, exist_ok=True)
    (dl_dir / "resume-craft-autofill-extension.zip").write_bytes(otp_broker.build_extension_zip_bytes())

    # Rewrite HTML & command_palette.js subpath links
    for html_fp in out_dir.rglob("*.html"):
        txt = html_fp.read_text(encoding="utf-8")
        html_fp.write_text(rewrite_html(txt, base), encoding="utf-8")

    if base:
        cp_fp = out_dir / "assets" / "command_palette.js"
        if cp_fp.exists():
            cp_txt = cp_fp.read_text(encoding="utf-8")
            for pref in PATH_PREFIXES:
                cp_txt = cp_txt.replace(f'"{pref}', f'"{base}{pref}')
            cp_fp.write_text(cp_txt, encoding="utf-8")

    # Add .nojekyll for GitHub Pages
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    print(f"✅ Built zero-install static site at {out_dir} (base='{base or '/'}', max_jobs={max_jobs})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "_site"), help="Output directory")
    ap.add_argument("--base", default="", help="Base URL subpath, e.g. /resume-craft")
    ap.add_argument("--max-jobs", type=int, default=4000, help="Max jobs in static snapshot")
    args = ap.parse_args()
    build(Path(args.out).resolve(), args.base, args.max_jobs)
