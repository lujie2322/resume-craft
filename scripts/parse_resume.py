#!/usr/bin/env python3
"""
Resume-Craft · Hybrid PDF / DOCX / TXT Resume Parser -> resume.schema.json
- Uses PyMuPDF (fitz) for visual-order text extraction + automatic headshot photo extraction
- Fallback to pypdf / python-docx / plain UTF-8
- Tier 1: Deterministic Chinese/English resume structure parser (0 API cost, millisecond latency)
- Tier 2 (Optional): LLM JSON upgrade when DEEPSEEK_API_KEY / OPENAI_API_KEY is available
"""
import base64
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

SECTION_PATTERNS = [
    ("education", r"^(教育经历|教育背景|学历背景|Education)\s*$"),
    ("intern", r"^(实习经历|工作经历|实习与工作经历|工作与实习经历|Internship|Work Experience|Experience)\s*$"),
    ("project", r"^(项目经历|项目与实践经历|实践经历|科研与项目经历|科研经历|Projects?)\s*$"),
    ("campus", r"^(校园经历|社团经历|学生工作|校园与社会实践|在校经历|Campus|Leadership)\s*$"),
    ("skills", r"^(个人技能|专业技能|技能清单|技能与证书|技能特长|Skills?)\s*$"),
    ("awards", r"^(荣誉奖项|获奖情况|奖项荣誉|Awards?|Honors?)\s*$"),
    ("summary", r"^(自我评价|个人简介|个人总结|Summary|About)\s*$"),
]

DATE_RE = re.compile(
    r"((?:19|20)\d{2}[./年-]\s*\d{1,2}(?:月)?\s*(?:[-–—~至到]\s*(?:(?:19|20)\d{2}[./年-]\s*\d{1,2}(?:月)?|至今|现在|Present))?)"
)


def extract_from_pdf(data: bytes):
    """Extract visually ordered lines + embedded headshot photo (if any) via PyMuPDF."""
    lines = []
    photo_data_url = ""
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(stream=data, filetype="pdf")
        # Extract portrait/avatar image from page 1 if present
        if len(doc) > 0:
            p0 = doc[0]
            best_img = None
            best_area = 0
            for img_info in p0.get_images(full=True):
                xref = img_info[0]
                base = doc.extract_image(xref)
                w, h = base.get("width", 0), base.get("height", 0)
                if w >= 60 and h >= 60:
                    ratio = h / max(1, w)
                    # typical ID photo or avatar ratio 0.7 ~ 2.0
                    if 0.65 <= ratio <= 2.1 and w * h > best_area:
                        best_area = w * h
                        ext = base.get("ext", "png")
                        b64 = base64.b64encode(base["image"]).decode("ascii")
                        best_img = f"data:image/{ext};base64,{b64}"
            if best_img:
                photo_data_url = best_img

        # Visual-order line extraction (group spans by rounded y-coordinate per page)
        for page in doc:
            d = page.get_text("dict")
            row_buckets = []
            for b in d.get("blocks", []):
                if b.get("type") != 0:
                    continue
                for ln in b.get("lines", []):
                    y0 = ln["bbox"][1]
                    x0 = ln["bbox"][0]
                    txt = "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip()
                    if not txt:
                        continue
                    # Merge onto an existing visual row within 3.5pt vertical tolerance
                    placed = False
                    for bucket in row_buckets:
                        if abs(bucket["y"] - y0) <= 3.8:
                            bucket["items"].append((x0, txt))
                            placed = True
                            break
                    if not placed:
                        row_buckets.append({"y": y0, "items": [(x0, txt)]})
            row_buckets.sort(key=lambda r: r["y"])
            for r in row_buckets:
                r["items"].sort(key=lambda it: it[0])
                joined = "  ".join(it[1] for it in r["items"]).strip()
                if joined:
                    lines.append(joined)
        doc.close()
        return lines, photo_data_url
    except Exception:
        pass

    # Fallback: pypdf
    try:
        import io
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        for page in reader.pages:
            txt = page.extract_text() or ""
            for ln in txt.splitlines():
                if ln.strip():
                    lines.append(ln.strip())
    except Exception as exc:
        raise RuntimeError(f"PDF 解析失败: {exc}")
    return lines, photo_data_url


def extract_from_docx(data: bytes):
    import io
    import docx

    doc = docx.Document(io.BytesIO(data))
    lines = []
    for p in doc.paragraphs:
        if p.text.strip():
            lines.append(p.text.strip())
    for tbl in doc.tables:
        for row in tbl.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                lines.append("  ".join(cells))
    return lines, ""


def detect_section(line: str):
    clean = re.sub(r"[\s:：|/\\]+$", "", line.strip())
    for key, pat in SECTION_PATTERNS:
        if re.match(pat, clean, re.I):
            return key, clean
    return None, None


def merge_wrapped_lines(raw_lines):
    """Merge soft-wrapped Chinese/English bullet continuations back into full sentences."""
    merged = []
    for ln in raw_lines:
        s = ln.strip()
        if not s:
            continue
        is_bullet = bool(re.match(r"^[•·▪●\-\*\d]+[.、\s)]?", s)) and (
            s[0] in "•·▪●-*" or bool(re.match(r"^\d+[.、)]", s))
        )
        has_date = bool(DATE_RE.search(s))
        has_label = bool(re.match(r"^(学业成绩|辅修专业|核心课程|核心荣誉|GPA|专业排名|语言能力|专业技能|AI\s*应用|技能|荣誉)[：:]", s))
        if not merged or is_bullet or has_date or has_label:
            merged.append(s)
        else:
            # Join continuation line onto previous bullet/paragraph
            prev = merged[-1]
            sep = "" if (re.search(r"[\u4e00-\u9fff，。、；：）]$", prev) or re.match(r"^[\u4e00-\u9fff]", s)) else " "
            merged[-1] = prev + sep + s
    return merged


def parse_lines_to_resume(lines, photo_data_url=""):
    blocks = []
    header_lines = []
    cur_sec = None

    for ln in lines:
        sec_key, sec_title = detect_section(ln)
        if sec_key:
            cur_sec = {"key": sec_key, "title": sec_title, "lines": []}
            blocks.append(cur_sec)
        elif cur_sec is None:
            header_lines.append(ln)
        else:
            cur_sec["lines"].append(ln)

    # Parse Basics
    name = "候选人"
    meta = []
    for idx, hl in enumerate(header_lines):
        compact = re.sub(r"\s+", " ", hl).strip()
        if idx == 0 and len(compact.replace(" ", "")) <= 10 and not re.search(r"[@\d]{5,}", compact):
            name = compact.replace(" ", "") if re.match(r"^[\u4e00-\u9fff\s]+$", compact) else compact
        else:
            parts = [p.strip() for p in re.split(r"[|｜丨/]+|\s{2,}", compact) if p.strip()]
            meta.extend(parts)

    education = []
    sections = []
    skills = []

    for blk in blocks:
        key = blk["key"]
        m_lines = merge_wrapped_lines(blk["lines"])

        if key == "education":
            cur_ed = None
            for ln in m_lines:
                dm = DATE_RE.search(ln)
                if dm and (cur_ed is None or not re.match(r"^(学业|辅修|核心|GPA|荣誉)", ln)):
                    period = dm.group(1).strip()
                    left = ln.replace(period, "").strip()
                    cols = [c.strip() for c in re.split(r"\s{2,}", left) if c.strip()]
                    school = cols[0] if cols else left
                    major = " · ".join(cols[1:]) if len(cols) > 1 else ""
                    cur_ed = {"school": school, "major": major, "period": period, "details": []}
                    education.append(cur_ed)
                else:
                    if cur_ed is None:
                        cur_ed = {"school": ln, "major": "", "period": "", "details": []}
                        education.append(cur_ed)
                        continue
                    lm = re.match(r"^([^：:]{2,12})[：:]\s*(.+)$", ln)
                    if lm:
                        cur_ed["details"].append({"label": lm.group(1).strip(), "value": lm.group(2).strip()})
                    else:
                        cur_ed["details"].append({"label": "补充信息", "value": ln})

        elif key == "skills":
            for ln in m_lines:
                clean = re.sub(r"^[•·▪●\-\*\s]+", "", ln).strip()
                lm = re.match(r"^([^：:]{2,14})[：:]\s*(.+)$", clean)
                if lm:
                    skills.append({"label": lm.group(1).strip(), "text": lm.group(2).strip()})
                elif clean:
                    skills.append({"label": "技能", "text": clean})

        else:
            items = []
            cur_item = None
            for ln in m_lines:
                dm = DATE_RE.search(ln)
                is_bullet = bool(re.match(r"^[•·▪●\-\*]", ln))
                if dm and not is_bullet:
                    period = dm.group(1).strip()
                    left = ln.replace(period, "").strip()
                    cols = [c.strip() for c in re.split(r"\s{2,}", left) if c.strip()]
                    org = cols[0] if cols else left
                    role = " ".join(cols[1:]) if len(cols) > 1 else ""
                    cur_item = {"org": org, "role": role, "period": period, "bullets": []}
                    items.append(cur_item)
                else:
                    if cur_item is None:
                        cur_item = {"org": blk["title"], "role": "", "period": "", "bullets": []}
                        items.append(cur_item)
                    clean = re.sub(r"^[•·▪●\-\*\s]+", "", ln).strip()
                    lm = re.match(r"^([^：:]{2,16})[：:]\s*(.+)$", clean)
                    if lm:
                        cur_item["bullets"].append({"label": lm.group(1).strip(), "text": lm.group(2).strip()})
                    elif clean:
                        cur_item["bullets"].append({"label": "", "text": clean})
            if items:
                sections.append({"title": blk["title"], "items": items})

    if not education and not sections and lines:
        sections.append({
            "title": "简历正文内容",
            "items": [{
                "org": name,
                "role": "",
                "period": "",
                "bullets": [{"label": "", "text": ln} for ln in merge_wrapped_lines(lines[1:])],
            }],
        })

    return {
        "basics": {
            "name": name,
            "meta": meta[:6],
            "photo": photo_data_url,
        },
        "education": education,
        "sections": sections,
        "skills": skills,
        "style": {
            "template": "ce-lbz",
            "fontSizePt": 10.3,
            "lineHeight": 1.48,
            "bodyColor": "#333333",
            "showPhoto": bool(photo_data_url),
        },
    }


def maybe_llm_refine(raw_text: str, photo_data_url: str):
    """Tier 2 optional LLM structured extraction when API key is set in env."""
    api_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("AI_API_KEY")
    if not api_key:
        return None
    base = os.environ.get("AI_BASE_URL") or ("https://api.deepseek.com/v1" if os.environ.get("DEEPSEEK_API_KEY") else "https://api.openai.com/v1")
    model = os.environ.get("AI_MODEL") or ("deepseek-chat" if os.environ.get("DEEPSEEK_API_KEY") else "gpt-4o-mini")
    prompt = (
        "把下面这份简历纯文本严格解析为合法 JSON（严禁增删改任何事实与数字，仅做结构归类），格式如下：\n"
        '{"basics":{"name":"","meta":["性别","电话","邮箱"]},"education":[{"school":"","major":"","period":"","details":[{"label":"","value":""}]}],'
        '"sections":[{"title":"实习经历","items":[{"org":"","role":"","period":"","bullets":[{"label":"","text":""}]}]}],'
        '"skills":[{"label":"","text":""}]}\n\n简历原文：\n' + raw_text[:6000]
    )
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base.rstrip('/')}/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(data["choices"][0]["message"]["content"])
        if isinstance(parsed, dict) and parsed.get("basics"):
            parsed["basics"]["photo"] = photo_data_url
            parsed["style"] = {
                "template": "ce-lbz", "fontSizePt": 10.3, "lineHeight": 1.48,
                "bodyColor": "#333333", "showPhoto": bool(photo_data_url),
            }
            return parsed
    except Exception:
        return None
    return None


def parse_resume_bytes(filename: str, data: bytes, use_llm: bool = False):
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        lines, photo = extract_from_pdf(data)
    elif ext == ".docx":
        lines, photo = extract_from_docx(data)
    else:
        text = data.decode("utf-8", errors="ignore")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        photo = ""

    if use_llm and lines:
        llm_res = maybe_llm_refine("\n".join(lines), photo)
        if llm_res:
            return llm_res, "llm"

    return parse_lines_to_resume(lines, photo), "local"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 parse_resume.py <path-to-pdf-or-docx>", file=sys.stderr)
        sys.exit(1)
    p = Path(sys.argv[1])
    res, mode = parse_resume_bytes(p.name, p.read_bytes())
    preview = json.loads(json.dumps(res))
    if preview["basics"].get("photo"):
        preview["basics"]["photo"] = f"<extracted image {len(preview['basics']['photo'])} chars>"
    print(f"Parser mode: {mode}")
    print(json.dumps(preview, ensure_ascii=False, indent=2))
