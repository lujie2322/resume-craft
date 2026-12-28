#!/usr/bin/env python3
"""
Resume-Craft · Smart Poster OCR, WeChat/XHS Referral Text Parser & Mock Interview Engine (smart_ingest.py)

Zero third-party Python dependencies (Python 3.9+ compatible):
  1. Free local Chinese/English OCR on macOS using Apple's built-in Vision.framework via `swift`
     (with automatic fallback to `tesseract` on Windows/Linux).
  2. Heuristic + optional LLM parser extracting structured job records (company, roles, city,
     referral code, deadline, batch, URL) from messy WeChat group / Xiaohongshu / poster text.
  3. Pressure Mock Interview generator & STAR evaluator drilling 3 layers deep into active resume.
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SWIFT_VISION_OCR = r"""
import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 2 else { exit(2) }
let imgUrl = URL(fileURLWithPath: args[1])
guard let nsImg = NSImage(contentsOf: imgUrl),
      let cgImg = nsImg.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    fputs("Failed to decode image\n", stderr)
    exit(3)
}

let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
req.usesLanguageCorrection = true

let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
do {
    try handler.perform([req])
    let lines = (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }
    print(lines.joined(separator: "\n"))
} catch {
    fputs("Vision OCR error: \(error)\n", stderr)
    exit(4)
}
"""

CITIES = [
    "北京", "上海", "深圳", "广州", "杭州", "南京", "成都", "武汉", "苏州", "西安",
    "厦门", "青岛", "长沙", "合肥", "郑州", "大连", "天津", "重庆", "珠海", "宁波", "无锡", "全国",
]
URL_RE = re.compile(r"https?://[^\s<>\"'）)】，。]+", re.I)
CODE_RE = re.compile(
    r"(?:内推码|推荐码|邀请码|专属码|内推口令|referral\s*code|invite\s*code)[\s:：为是【\[\(（]*([A-Za-z0-9]{4,14})",
    re.I,
)
DATE_RE = re.compile(r"(?:截止|截至|结束|deadline|before)[^\d]{0,8}(\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}|\d{1,2}月\d{1,2}日)", re.I)
COMPANY_BRACKET_RE = re.compile(r"【([^】]{2,26})】")
COMPANY_LINE_RE = re.compile(
    r"(?:公司名称|招聘单位|企业名称|公司|企业)[\s:：]+([^\n,，。;；]{2,26})|"
    r"([A-Za-z0-9\u4e00-\u9fa5&·]{2,20}?)(?:202[6-8]届?|27届|28届)?(?:春季|秋季|暑期|寒假|日常|校园|实习)?(?:校招|招聘|秋招|春招|内推|实习生招聘)",
    re.I,
)
ROLE_LINE_RE = re.compile(
    r"(?:招聘岗位|热招岗位|在招岗位|岗位方向|岗位名称|岗位|职位)[\s:：]+([^\n]{2,140})",
    re.I,
)


def ocr_image_bytes(img_bytes: bytes, ext: str = ".png") -> Tuple[str, str]:
    """
    Returns (extracted_text, engine_name). Raises RuntimeError if no local OCR engine is available.
    """
    if not img_bytes:
        raise ValueError("图片数据为空")
    ext = ext if ext.startswith(".") else f".{ext}"

    with tempfile.TemporaryDirectory(prefix="rc_ocr_") as td:
        img_path = Path(td) / f"poster{ext}"
        img_path.write_bytes(img_bytes)

        # 1. macOS built-in Apple Vision OCR (zero pip deps, ultra-accurate Chinese OCR)
        if platform.system() == "Darwin" and shutil.which("swift"):
            swift_path = Path(td) / "ocr.swift"
            swift_path.write_text(SWIFT_VISION_OCR, encoding="utf-8")
            proc = subprocess.run(
                ["swift", str(swift_path), str(img_path)],
                capture_output=True,
                text=True,
                timeout=35,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip(), "macOS Apple Vision (本地零费用)"

        # 2. Cross-platform fallback: Tesseract CLI
        if shutil.which("tesseract"):
            proc = subprocess.run(
                ["tesseract", str(img_path), "stdout", "-l", "chi_sim+eng"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip(), "Tesseract Local OCR"

    raise RuntimeError(
        "本机未检测到可用本地 OCR 引擎（macOS 需安装 Xcode Command Line Tools 提供 swift；Windows/Linux 可安装 tesseract）。你也可以直接复制海报文字粘到下方解析。"
    )


def _extract_one_block(block: str, source_label: str) -> Optional[Dict[str, Any]]:
    txt = block.strip()
    if len(txt) < 8:
        return None

    # Company name extraction
    company = ""
    bm = COMPANY_BRACKET_RE.search(txt)
    if bm:
        cand = bm.group(1).strip()
        if not any(noise in cand for noise in ("内推", "急招", "校招", "实习", "通知", "提醒", "置顶")):
            company = cand
    if not company:
        cm = COMPANY_LINE_RE.search(txt)
        if cm:
            company = (cm.group(1) or cm.group(2) or "").strip()
    if not company:
        first_line = txt.splitlines()[0].strip()
        company = re.sub(r"[🔥🚀🎉📢⚡【】\[\]\s]+", " ", first_line).strip()[:22]
    if not company:
        return None

    # Clean trailing recruitment words from company name
    company = re.sub(r"(?:202[5-9]届?|27届|28届|春招|秋招|校招|内推|招聘|热招).*$", "", company).strip() or company

    # URL & referral code
    url_m = URL_RE.search(txt)
    url = url_m.group(0).rstrip(".,;。，；") if url_m else ""
    code_m = CODE_RE.search(txt)
    code = code_m.group(1).strip() if code_m else ""

    # Cities
    hit_cities = [c for c in CITIES if c in txt]
    city = " / ".join(hit_cities[:4]) if hit_cities else "全国多地"

    # Roles
    role_lines = [m.group(1).strip() for m in ROLE_LINE_RE.finditer(txt)]
    if role_lines:
        roles = "；".join(role_lines)[:140]
    else:
        role_kws = re.findall(
            r"[\u4e00-\u9fa5A-Za-z]{2,12}(?:管培生|运营|产品经理|销售|市场|营销|策划|BD|HR|人力|商分|数据分析|财务|金融|算法|开发|工程师|实习生|专员|助理)",
            txt,
        )
        dedup_roles = list(dict.fromkeys(role_kws))
        roles = "、".join(dedup_roles[:8]) if dedup_roles else txt.replace("\n", " ")[:60]

    # Batch & deadline
    batch = "日常/暑期实习" if "实习" in txt else ("27届春招" if "春招" in txt else "27届校招")
    dl_m = DATE_RE.search(txt)
    deadline = dl_m.group(1) if dl_m else "尽快投递"

    today = datetime.date.today().strftime("%Y-%m-%d")
    return {
        "id": f"ing_{abs(hash(company + roles[:24] + code + url)) % 10**9}",
        "source": source_label,
        "company": company,
        "industry": "海报/内推解析",
        "nature": "企业",
        "batch": batch,
        "roles": roles,
        "city": city,
        "startDate": today,
        "updated": today,
        "deadline": deadline,
        "code": code,
        "url": url,
        "jdRaw": txt[:500],
    }


def parse_referral_text(raw_text: str, source_label: str = "我的表格·海报/微信解析") -> List[Dict[str, Any]]:
    text = (raw_text or "").strip()
    if not text:
        return []
    # Split multi-company posts separated by blank lines or divider lines
    blocks = re.split(r"\n\s*[-=—_*]{3,}\s*\n|\n{2,}(?=\s*(?:【|\d+[\.、]|[🔥🚀📌]))", text)
    jobs: List[Dict[str, Any]] = []
    seen = set()
    for blk in blocks:
        item = _extract_one_block(blk, source_label)
        if item:
            k = (item["company"], item["roles"][:16])
            if k not in seen:
                seen.add(k)
                jobs.append(item)
    if not jobs:
        single = _extract_one_block(text, source_label)
        if single:
            jobs.append(single)
    return jobs


# ===== Pressure Mock Interview Engine (3-Layer Resume Deep-Dive + STAR Scoring) =====

def generate_mock_interview(
    profile: Dict[str, Any],
    company: str = "",
    role: str = "",
    track: str = "运营/内容",
) -> Dict[str, Any]:
    exps = (profile.get("experiences") or []) + (profile.get("projects") or [])
    exp0 = exps[0] if exps else {}
    exp_name = exp0.get("org") or "你最核心的一段实习/项目经历"
    exp_role = exp0.get("role") or role or track
    comp_label = company or "目标大厂"

    questions = [
        {
            "id": "q1",
            "layer": "L1 · 破冰与岗位匹配",
            "question": f"先用 60 秒做个自我介绍，并直接告诉我：为什么你觉得自己适合 {comp_label} 的「{role or track}」岗位，而不是去干别的方向？",
            "drillHint": "别背简历！公式：1句背景定位 + 2段最贴合该岗位的量化战绩 + 1句为什么非贵司不可。",
            "trap": "忌泛泛谈“我学习能力强/抗压好/热爱贵司文化”，面试官听到直接走神。",
        },
        {
            "id": "q2",
            "layer": "L2 · 经历数据深挖（防造假追问）",
            "question": f"看你简历里写了「{exp_name}（{exp_role}）」。请拆解你最拿得出手的一个结果数字：基准线是多少？增长里有几成是自然流量、几成是你个人动作带来的？",
            "drillHint": "拿出分子/分母与归因拆解（A/B 对照、渠道归因、时间前后对比），展现业务 owner 视角。",
            "trap": "忌把团队/平台自带红利全算自己头上，或被问到具体转化率/成本时支支吾吾。",
        },
        {
            "id": "q3",
            "layer": "L3 · 压力反事实追问（上限测试）",
            "question": f"在「{exp_name}」那件事里，如果当时预算砍半、或者核心合作方突然放鸽子，你现在回头看会怎么重构方案？你当时踩过最大的坑是什么？",
            "drillHint": "讲一个真实踩坑 → 当场止损方案 → 沉淀成可复用 SOP/方法论，体现高复盘力。",
            "trap": "忌伪装完美（“其实没什么大困难，靠沟通就解决了”）——面试官最怕没复盘能力的候选人。",
        },
        {
            "id": "q4",
            "layer": "L4 · 业务场景实战题",
            "question": f"假设你下周入职 {comp_label} 的「{role or track}」，老板给你 30 天时间从 0 推动一个校园/新用户增长小项目，你会怎么定北极星指标、拆解前两周动作？",
            "drillHint": "按「目标指标拆解 → 最小可行试点（MVP）→ 数据回收迭代 → 风险预案」4 步结构化作答。",
            "trap": "忌上来就拍脑袋提十个零散创意，却没有优先级和投入产出（ROI）评估。",
        },
        {
            "id": "q5",
            "layer": "L5 · 反问面试官（临门一脚）",
            "question": "我这边问题差不多了，你对我们团队或这个岗位有什么想问我的吗？",
            "drillHint": "高分反问方向：① 该岗位入职前 90 天最重要的交付目标是什么？② 团队目前业务最大的增长卡点在哪？",
            "trap": "忌问“加班多不多 / 薪资多少 / 我表现怎么样”（业务面留给 HR 面再谈薪）。",
        },
    ]
    return {
        "ok": True,
        "company": comp_label,
        "role": role or track,
        "anchorExp": exp_name,
        "questions": questions,
    }


def evaluate_mock_answer(question: str, answer: str, layer: str = "") -> Dict[str, Any]:
    ans = (answer or "").strip()
    if len(ans) < 15:
        return {
            "ok": True,
            "score": 42,
            "grade": "需大幅补充",
            "star": {"S": False, "T": False, "A": False, "R": False},
            "feedback": ["回答过短（不足 15 字），尚未展开具体场景与你的核心动作。"],
            "followUp": "能把当时的具体背景、你亲自做了哪 2 个关键动作、最后拿到什么数据结果完整讲一遍吗？",
        }

    has_s = bool(re.search(r"当时|背景|面对|项目|期间|学校|公司|需求|阶段", ans))
    has_t = bool(re.search(r"目标|指标|KPI|需要|解决|提升|增长|负责|转化", ans))
    has_a = bool(re.search(r"首先|其次|第一|拆解|搭建|通过|设计|调研|优化|复盘|推动|筛选", ans))
    nums = re.findall(r"\d+(?:\.\d+)?(?:%|万|千|倍|人|场|篇|家|天|小时|元|k|w|\+)", ans, re.I)
    has_r = len(nums) >= 1 or bool(re.search(r"结果|最终|实现|达成|留存|转化|涨粉|阅读|成交", ans))
    cliches = [w for w in ("赋能", "闭环", "抓手", "生态", "深度参与", "高度认可") if w in ans]

    score = 52
    if has_s:
        score += 9
    if has_t:
        score += 9
    if has_a:
        score += 14
    if has_r:
        score += 10
    score += min(10, len(nums) * 4)
    if 80 <= len(ans) <= 450:
        score += 6
    score -= len(cliches) * 5
    score = max(35, min(96, score))

    fb: List[str] = []
    if not has_a:
        fb.append("缺少清晰的「结构化行动步骤」：建议用“第一/第二/第三”把你亲自做的关键动作拎出来。")
    if len(nums) == 0:
        fb.append("缺少「硬量化数字」：至少补 1~2 个具体数据（样本量、转化率、耗时缩短或增长幅度）。")
    if cliches:
        fb.append(f"口语中夹杂了空洞黑话（{' / '.join(cliches)}），面试官会觉得不接地气，换成大白话动作。")
    if len(ans) < 70:
        fb.append("细节偏薄，容易在二面/主管面被一口气问穿，建议补充一个踩坑或取舍细节。")
    if not fb:
        fb.append("STAR 结构完整、动作具体且有数据支撑，表达自然克制！")

    follow = (
        f"追问：你刚刚提到的关键结果（{nums[0] if nums else '核心指标'}），如果让你给一个完全不懂这行的新人复盘，最决定成败的那个变量是什么？"
        if score >= 75
        else "追问：听起来偏宏观，能具体举一个你在执行中最棘手的卡点，以及你当时具体怎么解决的吗？"
    )

    return {
        "ok": True,
        "score": score,
        "grade": "S · 过面水准" if score >= 85 else ("A · 表现扎实" if score >= 74 else ("B · 及格偏虚" if score >= 62 else "C · 高危被刷")),
        "star": {"S": has_s, "T": has_t, "A": has_a, "R": has_r},
        "numCount": len(nums),
        "cliches": cliches,
        "feedback": fb,
        "followUp": follow,
    }
