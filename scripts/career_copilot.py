#!/usr/bin/env python3
"""
Resume-Craft · Layer 2 Career Copilot Engines (career_copilot.py)

Provides zero-dependency (with optional LLM enhancement) backend engines for:
  1. BOSS Zhipin / Liepin / Shixiseng Risk Scoring & Personalized Hook Greeting Generator
  2. Open-Ended Application Q&A Generator + Automatic qaBank Learning
  3. RFC 5545 `.ics` Calendar Feed + Interview/Exam Conflict Detection
  4. Pre-Interview 5-Minute Battlecard Generator (with applied resume variant snapshot)
  5. Viral Resume Roast & Anti-AI Audit Engine (/api/roast)
  6. Interview Audio/Transcript Review Analyzer + 1-Click Wiki Archiver
  7. Sankey Funnel Analytics Aggregator
  8. Daily 08:30 Smart Digest Builder & Multi-Channel Webhook Pusher (Feishu/WeCom/DingTalk/ServerChan)
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import core_engine
import otp_broker

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DIGEST_CFG_PATH = DATA_DIR / "digest_config.json"
MEMORY_PATH = DATA_DIR / "career_memory.json"
WIKI_DB_PATH = DATA_DIR / "wiki_db.json"

AI_CLICHES = [
    "赋能", "闭环", "抓手", "生态", "全链路", "沉淀方法论", "深度参与",
    "有效提升", "显著增长", "大幅提升", "高度认可", "全面负责", "统筹一切",
    "打通底层逻辑", "多维度", "全方位", "颗粒度", "底层逻辑", "组合拳",
    "强强联合", "破局", "发力", "对齐", "拉通", "协同增效", "矩阵式",
]
PASSIVE_STARTERS = ["负责", "参与", "协助", "配合", "帮助", "完成", "进行"]

BOSS_RED_FLAGS = [
    ("外包/驻场", re.compile(r"外包|驻场|劳务派遣|人力外派|od岗|外派", re.I), -28),
    ("电销/陌拜风险", re.compile(r"电话销售|电销|呼出|无底薪|纯提成|底薪加提成|保单|保险代理|信用卡推广", re.I), -32),
    ("培训贷/付费风险", re.compile(r"先培训后上岗|培训费|学徒|零基础包就业|缴纳押金|带薪培训.*扣", re.I), -45),
    ("疑似刷KPI/高频重发", re.compile(r"急招大量|大量招聘|保底高薪|月入过万不是梦|日结", re.I), -22),
]

BOSS_ACTIVITY_SCORES = [
    ("刚刚活跃", 24, "hot"),
    ("今日活跃", 18, "hot"),
    ("3日内活跃", 12, "warm"),
    ("本周活跃", 8, "warm"),
    ("本月活跃", -16, "cold"),
    ("近半年活跃", -32, "zombie"),
    ("半年前活跃", -38, "zombie"),
]


def _get_ai_cfg() -> Tuple[str, str, str]:
    key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("AI_API_KEY") or ""
    if os.environ.get("DEEPSEEK_API_KEY") and not os.environ.get("AI_BASE_URL"):
        return key, "https://api.deepseek.com/v1", os.environ.get("AI_MODEL", "deepseek-chat")
    return key, os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/"), os.environ.get("AI_MODEL", "gpt-4o-mini")


def _call_llm_optional(system_prompt: str, user_prompt: str, max_tokens: int = 450, temperature: float = 0.65) -> Optional[str]:
    key, base, model = _get_ai_cfg()
    if not key:
        return None
    try:
        payload = json.dumps(
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{base}/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=22) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def _load_memory() -> Dict[str, Any]:
    return core_engine._load_json(
        MEMORY_PATH,
        {
            "preferredCities": ["北京", "上海", "杭州", "深圳", "南京"],
            "preferredTracks": ["运营/内容", "销售/BD", "市场/营销", "管培/储干", "HR/职能"],
            "likedCompanies": [],
            "mutedKeywords": [],
        },
    )


# ===== 1. BOSS Zhipin / Liepin Risk Scoring & Personalized Hook Greeting =====

def score_boss_job(job: Dict[str, Any], base_profile: Dict[str, Any]) -> Dict[str, Any]:
    title = str(job.get("title") or job.get("jobName") or "").strip()
    company = str(job.get("company") or job.get("brandName") or "").strip()
    salary = str(job.get("salary") or job.get("salaryDesc") or "").strip()
    city = str(job.get("city") or job.get("cityName") or "").strip()
    hr_name = str(job.get("hrName") or job.get("bossName") or "").strip()
    hr_title = str(job.get("hrTitle") or job.get("bossTitle") or "").strip()
    active_txt = str(job.get("activeStatus") or job.get("activeTimeDesc") or "").strip()
    jd_text = str(job.get("jd") or job.get("description") or "").strip()
    tags = job.get("tags") or []
    full = f"{title} {company} {salary} {city} {hr_title} {active_txt} {' '.join(str(x) for x in tags)} {jd_text}"

    mem = _load_memory()
    score = 56
    flags: List[Dict[str, str]] = []
    active_level = "unknown"

    # 1. HR Activity check
    for kw, delta, lvl in BOSS_ACTIVITY_SCORES:
        if kw in active_txt or kw in full:
            score += delta
            active_level = lvl
            if delta > 0:
                flags.append({"type": "good", "text": f"🔥 {kw}（高回复概率）"})
            else:
                flags.append({"type": "danger", "text": f"🧟 {kw}（僵尸岗警告）"})
            break

    # 2. HR Role weight (Business hiring manager > pure junior recruiter)
    if re.search(r"总监|经理|负责人|主管|vp|ceo|创始人|合伙人|leader|组长|业务", hr_title, re.I):
        score += 12
        flags.append({"type": "good", "text": f"🎯 业务方直聊（{hr_title}）"})
    elif re.search(r"猎头|顾问", hr_title, re.I):
        score -= 6
        flags.append({"type": "warn", "text": "猎头代招，注意确认真实甲方"})

    # 3. Red flags (outsourcing / telemarketing / training scam)
    for label, rx, penalty in BOSS_RED_FLAGS:
        if rx.search(full):
            score += penalty
            flags.append({"type": "danger", "text": f"⛔ 命中排雷：{label}"})

    # 4. User muted keywords
    for mk in mem.get("mutedKeywords") or []:
        if mk and mk.lower() in full.lower():
            score -= 30
            flags.append({"type": "danger", "text": f"已命中个人屏蔽词「{mk}」"})

    # 5. City preference
    pref_cities = mem.get("preferredCities") or []
    if any(c in city for c in pref_cities):
        score += 10
        flags.append({"type": "good", "text": f"📍 命中意向城市 {city}"})

    # 6. Auto-detect best resume variant
    variant_prof = core_engine.resolve_variant_profile(base_profile, "auto", f"{title} {jd_text}")
    av = variant_prof.get("activeVariant") or {}
    if av.get("id") and av.get("id") != "master":
        score += 10
        flags.append({"type": "good", "text": f"✨ 匹配「{av.get('name')}」"})

    # 7. Cross-check local 18k DB / Crowd Pulse for same company
    cn = core_engine.normalize_company_name(company)
    pulse = core_engine.get_pulse_summary_map([cn]).get(cn) if cn else None
    if pulse and pulse.get("total", 0) > 0:
        bad_tags = [t for t in (pulse.get("tags") or {}) if t in ("已锁HC", "疑似KPI岗", "薪资倒挂")]
        if bad_tags:
            score -= 10
            flags.append({"type": "warn", "text": f"社区提醒：{', '.join(bad_tags)}"})
        else:
            flags.append({"type": "good", "text": f"已有 {pulse['total']} 条进度打卡"})

    final = max(5, min(99, score))
    if final >= 78:
        verdict = "强烈建议沟通"
    elif final >= 60:
        verdict = "值得尝试"
    elif final >= 42:
        verdict = "谨慎评估"
    else:
        verdict = "建议避雷"

    return {
        "ok": True,
        "score": final,
        "verdict": verdict,
        "activeLevel": active_level,
        "flags": flags[:6],
        "recommendedVariant": av,
        "companyNorm": cn,
        "hrDisplay": f"{hr_name} · {hr_title}".strip(" ·"),
    }


def _extract_top_metric_snippet(prof: Dict[str, Any]) -> str:
    """Pull one concise, verifiable metric clause from the user's prioritized experience/project."""
    candidates = list(prof.get("experiences") or []) + list(prof.get("projects") or [])
    for item in candidates:
        desc = str(item.get("description") or "")
        for clause in re.split(r"[\n。；;，,]", desc):
            clean = re.sub(r"^[•\-·\s]*[^：:]{2,12}[：:]", "", clause).strip("•- \t")
            if 10 <= len(clean) <= 38 and re.search(r"\d+(?:\.\d+)?\s*(?:余|多)?(?:万|w|%|个|所|家|名|场|篇|倍|人|\+)|0到1|0-1", clean, re.I):
                return clean
    if candidates:
        c0 = candidates[0]
        return f"在{c0.get('org','过往项目')}担任{c0.get('role','核心成员')}并落地核心业务"
    return "有多段商业运营与跨团队项目落地经历"


def generate_boss_greeting(
    job: Dict[str, Any],
    base_profile: Dict[str, Any],
    variant_id: str = "auto",
    style: str = "direct",
) -> Dict[str, Any]:
    title = str(job.get("title") or job.get("jobName") or "该岗位").strip()
    company = str(job.get("company") or job.get("brandName") or "贵司").strip()
    hr_name = str(job.get("hrName") or job.get("bossName") or "").strip()
    jd_text = str(job.get("jd") or job.get("description") or "").strip()

    vprof = core_engine.resolve_variant_profile(base_profile, variant_id, f"{title} {jd_text}")
    av = vprof.get("activeVariant") or {}
    edu = vprof.get("education") or {}
    basics = vprof.get("basics") or {}
    school = edu.get("school") or "双一流高校"
    major = edu.get("major") or "商科专业"
    avail = (basics.get("availableDate") or "一周可出勤4-5天，可立即到岗").split("/")[0].strip()
    top_proof = _extract_top_metric_snippet(vprof)
    hook_angle = av.get("bossHookAngle") or top_proof
    salutation = f"{hr_name[:1]}老师您好！" if hr_name and re.match(r"[\u4e00-\u9fff]", hr_name) else "您好！"

    # Deterministic 3-variant candidates (always fast, zero AI cliches, varied wording to avoid BOSS spam filter)
    direct_msg = (
        f"{salutation}看到{company}在招「{title}」，和我的经历非常贴合。"
        f"我是{school}{major}背景，过往{hook_angle}（曾做到{top_proof}）。"
        f"{avail}，期待发一份针对该岗位整理的简历供您参考！"
    )
    proof_msg = (
        f"{salutation}对{company}「{title}」非常感兴趣。之前在相关项目里{top_proof}，"
        f"习惯直接拿结果和数据复盘，{avail}。方便的话发您完整简历看看是否匹配？"
    )
    short_msg = (
        f"{salutation}{school}{major}，应聘「{title}」。"
        f"过往{hook_angle}，上手快、{avail}，希望能和您进一步沟通~"
    )

    candidates = [
        {"style": "direct", "label": "战绩直球版", "text": direct_msg},
        {"style": "proof", "label": "数据痛点版", "text": proof_msg},
        {"style": "short", "label": "干练短句版", "text": short_msg},
    ]

    # Optional LLM polish if key configured
    llm_text = _call_llm_optional(
        "你是大厂业务主管视角下的求职开场白教练。严禁编造任何未提供的事实或数字；严禁出现“赋能/闭环/抓手/生态/全链路/深度参与/高度认可”等AI黑话；输出一段65-95字真人自然口吻的BOSS直聘打招呼消息，直接给正文不要引号和解释。",
        f"目标公司：{company}\n目标岗位：{title}\nHR称呼：{salutation}\nJD摘要：{jd_text[:500]}\n求职者学校专业：{school} {major}\n匹配战绩：{hook_angle}；{top_proof}\n到岗：{avail}",
        max_tokens=180,
    )
    if llm_text:
        candidates.insert(0, {"style": "llm", "label": "✨ AI 深度定制版", "text": llm_text.strip('"\'“” ')})

    primary = next((c for c in candidates if c["style"] == style), candidates[0])
    return {
        "ok": True,
        "greeting": primary["text"],
        "candidates": candidates,
        "variant": av,
        "recommendedPdfName": av.get("recommendedPdfName", ""),
    }


# ===== 2. Open-Ended Application Question Answerer + qaBank Auto-Learn =====

def answer_open_question(
    question: str,
    company: str,
    role: str,
    base_profile: Dict[str, Any],
    save_to_bank: bool = False,
) -> Dict[str, Any]:
    q = (question or "").strip()
    if not q:
        return {"ok": False, "error": "题干为空"}

    # 1. Check existing qaBank first
    for item in base_profile.get("qaBank") or []:
        iq = str(item.get("q") or "")
        if iq and (iq in q or q in iq or any(k in q and k in iq for k in ["薪资", "调剂", "到岗", "实习时长", "渠道", "来源"])):
            return {"ok": True, "source": "qaBank", "answer": item.get("a", ""), "matchedQuestion": iq}

    vprof = core_engine.resolve_variant_profile(base_profile, "auto", f"{company} {role} {q}")
    exps = list(vprof.get("experiences") or []) + list(vprof.get("projects") or [])
    exp_summary = "\n".join(
        f"- {e.get('org','')}（{e.get('role','')}，{e.get('period','')}）：{str(e.get('description',''))[:220]}"
        for e in exps[:3]
    )

    llm_ans = _call_llm_optional(
        "你是反AI味校招网申答题专家。严格基于候选人提供的真实经历作答，绝不编造公司、职位或数据；禁止使用赋能/闭环/抓手/生态/全链路/深度参与等空话；字数控制在150-240字，逻辑清晰、直接输出可直接粘贴进网申框的答案。",
        f"公司：{company}\n岗位：{role}\n网申题目：{q}\n候选人真实经历：\n{exp_summary}\n技能：{vprof.get('skills','')}",
        max_tokens=360,
    )

    if llm_ans:
        ans = llm_ans
        src = "llm"
    else:
        e0 = exps[0] if exps else {}
        e1 = exps[1] if len(exps) > 1 else {}
        if re.search(r"为什么|原因|动机|吸引|选择.*公司", q):
            ans = (
                f"选择{company or '贵司'}「{role or '该岗位'}」主要基于两点：第一，我长期关注贵司在该业务线上的产品与增长打法，希望在实战密度高的团队里持续深耕；"
                f"第二，我过往在{e0.get('org','实际项目')}担任{e0.get('role','核心成员')}期间，沉淀了{_extract_top_metric_snippet(vprof)}的一手经验，与本岗位所需能力高度契合，入职后能快速进入业务节奏并产出可量化结果。"
            )
        elif re.search(r"成就|困难|挑战|团队|协作|冲突|失败|复盘", q):
            e1_org = e1.get("org") if e1 else ""
            e1_tail = f"，后续在{e1_org}中也成功复用了这套方法" if e1_org else ""
            ans = (
                f"最有代表性的一次经历是在{e0.get('org','校园/实习项目')}担任{e0.get('role','负责人')}期间。"
                f"当时面对冷启动获客与多方协作的瓶颈，我没有停留在被动执行，而是先拆解核心转化链路并制定明确的分工与排班机制；"
                f"最终推进落地了{_extract_top_metric_snippet(vprof)}。这段经历让我形成了用数据和复盘驱动决策的习惯"
                f"{e1_tail}。"
            )
        else:
            ans = (
                f"结合我过往在{e0.get('org','实习与项目')}的实战积累（{_extract_top_metric_snippet(vprof)}），"
                f"我对{role or '目标岗位'}的核心工作节奏与结果要求有清晰认知。我的优势在于上手快、能把模糊需求拆成可执行动作并持续复盘优化，"
                f"同时熟练使用数据分析与 AI 工具提效，期待在{company or '贵司'}快速承接业务并创造实际价值。"
            )
        src = "local_star"

    if save_to_bank:
        bank = list(base_profile.get("qaBank") or [])
        bank.insert(0, {"q": q[:48], "a": ans})
        base_profile["qaBank"] = bank[:40]
        otp_broker.save_autofill_profile(base_profile)

    return {"ok": True, "source": src, "answer": ans}


# ===== 3. RFC 5545 `.ics` Calendar Feed & Conflict Detector =====

def _parse_datetime_hint(text: str) -> Optional[Tuple[datetime.datetime, datetime.datetime]]:
    """Extract interview/exam start & end datetimes from natural Chinese email/note text."""
    now = datetime.datetime.now()
    # Match YYYY-MM-DD HH:MM or MM月DD日 HH:MM
    m = re.search(r"(202\d)[-/.年](\d{1,2})[-/.月](\d{1,2})日?\s*(?:周[一二三四五六日天]|星期[一二三四五六日天])?\s*(\d{1,2})[:：](\d{2})", text)
    if m:
        dt = datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))
        return dt, dt + datetime.timedelta(hours=1)
    m2 = re.search(r"(\d{1,2})月(\d{1,2})日\s*(?:周[一二三四五六日天]|星期[一二三四五六日天])?\s*(\d{1,2})[:：](\d{2})", text)
    if m2:
        dt = datetime.datetime(now.year, int(m2.group(1)), int(m2.group(2)), int(m2.group(3)), int(m2.group(4)))
        return dt, dt + datetime.timedelta(hours=1)
    m3 = re.search(r"(202\d)[-/.年](\d{1,2})[-/.月](\d{1,2})", text)
    if m3:
        dt = datetime.datetime(int(m3.group(1)), int(m3.group(2)), int(m3.group(3)), 19, 0)
        return dt, dt + datetime.timedelta(hours=1)
    return None


def upsert_calendar_event(ev: Dict[str, Any]) -> Dict[str, Any]:
    core_engine.init_db()
    eid = str(ev.get("id") or f"ev_{int(time.time() * 1000)}")
    company = str(ev.get("company") or "招聘日程").strip()[:48]
    title = str(ev.get("title") or f"{company} 面试/笔试").strip()[:100]
    stage = str(ev.get("stage") or "面试邀请").strip()[:24]
    start_iso = str(ev.get("startIso") or ev.get("start_iso") or "").strip()
    end_iso = str(ev.get("endIso") or ev.get("end_iso") or "").strip()
    if not start_iso:
        dt = datetime.datetime.now().replace(minute=0, second=0, microsecond=0) + datetime.timedelta(days=1, hours=2)
        start_iso = dt.strftime("%Y-%m-%dT%H:%M")
    if not end_iso:
        try:
            dt0 = datetime.datetime.fromisoformat(start_iso)
            end_iso = (dt0 + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
        except Exception:
            end_iso = start_iso

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with core_engine._DB_LOCK:
        conn = core_engine._get_conn()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO calendar_events
                (id, company, title, stage, start_iso, end_iso, location_or_url, notes, source, job_id, variant_id, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    eid,
                    company,
                    title,
                    stage,
                    start_iso,
                    end_iso,
                    str(ev.get("locationOrUrl") or ev.get("location_or_url") or "")[:300],
                    str(ev.get("notes") or "")[:600],
                    str(ev.get("source") or "manual")[:24],
                    str(ev.get("jobId") or ev.get("job_id") or "")[:64],
                    str(ev.get("variantId") or ev.get("variant_id") or "")[:32],
                    now_str,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return {"ok": True, "id": eid}


def delete_calendar_event(eid: str) -> Dict[str, Any]:
    core_engine.init_db()
    with core_engine._DB_LOCK:
        conn = core_engine._get_conn()
        try:
            conn.execute("DELETE FROM calendar_events WHERE id=?", (eid,))
            conn.commit()
        finally:
            conn.close()
    return {"ok": True}


def ingest_email_events_to_calendar(events: List[Dict[str, Any]]) -> int:
    added = 0
    for ev in events:
        if ev.get("stage") not in ("面试邀请", "在线笔试", "行测测评"):
            continue
        parsed = _parse_datetime_hint(f"{ev.get('subject','')} {ev.get('deadlineHint','')} {ev.get('snippet','')}")
        if not parsed:
            continue
        s_dt, e_dt = parsed
        eid = f"mail_{ev.get('uid') or abs(hash(ev.get('subject','')))}"
        upsert_calendar_event(
            {
                "id": eid,
                "company": ev.get("company") or "招聘通知",
                "title": f"[{ev.get('stage')}] {ev.get('company')} · {ev.get('subject','')[:42]}",
                "stage": ev.get("stage"),
                "startIso": s_dt.strftime("%Y-%m-%dT%H:%M"),
                "endIso": e_dt.strftime("%Y-%m-%dT%H:%M"),
                "locationOrUrl": ev.get("actionUrl") or "",
                "notes": ev.get("snippet") or "",
                "source": "email_radar",
            }
        )
        added += 1
    return added


def list_calendar_events_with_conflicts() -> Dict[str, Any]:
    core_engine.init_db()
    with core_engine._DB_LOCK:
        conn = core_engine._get_conn()
        try:
            rows = conn.execute("SELECT * FROM calendar_events ORDER BY start_iso ASC").fetchall()
            events = [dict(r) for r in rows]
        finally:
            conn.close()

    parsed_intervals: List[Tuple[int, datetime.datetime, datetime.datetime]] = []
    for idx, ev in enumerate(events):
        ev["conflictsWith"] = []
        try:
            s = datetime.datetime.fromisoformat(ev["start_iso"])
            e = datetime.datetime.fromisoformat(ev["end_iso"])
            if e <= s:
                e = s + datetime.timedelta(hours=1)
            parsed_intervals.append((idx, s, e))
        except Exception:
            continue

    conflicts: List[Dict[str, Any]] = []
    for i in range(len(parsed_intervals)):
        idx_a, sa, ea = parsed_intervals[i]
        for j in range(i + 1, len(parsed_intervals)):
            idx_b, sb, eb = parsed_intervals[j]
            # Overlap or gap < 20 minutes
            if sb < ea + datetime.timedelta(minutes=20) and sa < eb + datetime.timedelta(minutes=20):
                overlap = sb < ea and sa < eb
                kind = "时间重叠" if overlap else "间隔不足20分钟"
                events[idx_a]["conflictsWith"].append({"id": events[idx_b]["id"], "title": events[idx_b]["title"], "kind": kind})
                events[idx_b]["conflictsWith"].append({"id": events[idx_a]["id"], "title": events[idx_a]["title"], "kind": kind})
                conflicts.append(
                    {
                        "aId": events[idx_a]["id"],
                        "bId": events[idx_b]["id"],
                        "aTitle": events[idx_a]["title"],
                        "bTitle": events[idx_b]["title"],
                        "kind": kind,
                    }
                )

    return {"ok": True, "events": events, "conflicts": conflicts, "conflictCount": len(conflicts)}


def _ics_escape(s: str) -> str:
    return str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics_feed(base_url: str = "http://127.0.0.1:8765") -> str:
    data = list_calendar_events_with_conflicts()
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Resume-Craft//Campus Recruitment Calendar//ZH",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Resume-Craft 笔面试日程",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ]
    now_stamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    for ev in data["events"]:
        try:
            s_dt = datetime.datetime.fromisoformat(ev["start_iso"])
            e_dt = datetime.datetime.fromisoformat(ev["end_iso"])
        except Exception:
            continue
        battle_url = f"{base_url.rstrip('/')}/radar/index.html?battlecard={urllib.parse.quote(ev['company'])}"
        desc = f"阶段：{ev['stage']}\\n链接：{ev.get('location_or_url') or '无'}\\n战前作战卡：{battle_url}\\n备注：{ev.get('notes') or ''}"
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{ev['id']}@resume-craft.local",
                f"DTSTAMP:{now_stamp}",
                f"DTSTART;TZID=Asia/Shanghai:{s_dt.strftime('%Y%m%dT%H%M%S')}",
                f"DTEND;TZID=Asia/Shanghai:{e_dt.strftime('%Y%m%dT%H%M%S')}",
                f"SUMMARY:{_ics_escape(ev['title'])}",
                f"LOCATION:{_ics_escape(ev.get('location_or_url') or '')}",
                f"DESCRIPTION:{_ics_escape(desc)}",
                "BEGIN:VALARM",
                "TRIGGER:-PT30M",
                "ACTION:DISPLAY",
                f"DESCRIPTION:30分钟后开始：{_ics_escape(ev['title'])}",
                "END:VALARM",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ===== 4. Pre-Interview 5-Minute Battlecard =====

def build_battlecard(
    company: str,
    role: str = "",
    variant_id: str = "auto",
    resume_path: Optional[Path] = None,
) -> Dict[str, Any]:
    comp = (company or "").strip()
    if not comp:
        return {"ok": False, "error": "请指定公司名称"}
    cn = core_engine.normalize_company_name(comp)

    # 1. Check apply_queue to find which resume variant was actually submitted to this company
    queue = otp_broker.load_apply_queue()
    matched_q = next(
        (x for x in queue if core_engine.normalize_company_name(x.get("company") or "") == cn or comp.lower() in str(x.get("company") or "").lower()),
        None,
    )
    eff_variant_id = variant_id
    if eff_variant_id == "auto" and matched_q and matched_q.get("variantId"):
        eff_variant_id = matched_q["variantId"]
    eff_role = role or (matched_q.get("roles") if matched_q else "") or ""

    base_prof = otp_broker.load_autofill_profile(resume_path or (ROOT_DIR / "schema" / "sample_resume.json"))
    vprof = core_engine.resolve_variant_profile(base_prof, eff_variant_id, f"{comp} {eff_role}")

    # 2. Search matching jobs in SQLite
    sr = core_engine.search_jobs(q=comp, dedup=True, page_size=5)
    jobs_matched = sr.get("items") or []

    # 3. Search matching wiki experiences & interview_qa
    wiki = core_engine._load_json(WIKI_DB_PATH, {"interview_qa": [], "experiences": [], "directories": [], "guides": []})
    exps_hit = [
        x for x in (wiki.get("experiences") or [])
        if comp.lower() in f"{x.get('company','')} {x.get('role','')} {x.get('summary','')}".lower()
    ][:4]
    qa_hit = [
        x for x in (wiki.get("interview_qa") or [])
        if not eff_role or any(w in f"{x.get('track','')} {x.get('question','')}".lower() for w in [eff_role[:2].lower(), "通用", "行为", "运营", "销售", "市场"])
    ][:5]

    # 4. Generate 5 targeted anti-bluff grilling questions based on actual submitted experiences
    user_exps = list(vprof.get("experiences") or []) + list(vprof.get("projects") or [])
    grilling = []
    for idx, item in enumerate(user_exps[:3]):
        org = item.get("org") or f"经历{idx+1}"
        rl = item.get("role") or ""
        grilling.append(
            {
                "q": f"深挖「{org}（{rl}）」：这件事最核心的瓶颈是什么？你做了哪 2 个非显而易见的决策才把结果拉起来的？如果再做一次你会怎么优化？",
                "trap": "防穿帮红线：切忌只背简历上的动作动词，必须讲出具体业务数据口径、失败过的备选方案和你的个人边界。",
                "prepHint": str(item.get("description") or "")[:140],
            }
        )
    grilling.append(
        {
            "q": f"为什么选 {comp} 的「{eff_role or '这个方向'}」而不是同行竞品？你对我们过去半年最关键的一次业务变化怎么看？",
            "trap": "切忌空夸公司平台大；按「用户/商业模式痛点 → 我们竞品差异 → 我入职前 30 天能切入的小事」三段式答。",
            "prepHint": f"关联你的核心卖点：{(vprof.get('activeVariant') or {}).get('bossHookAngle', '')}",
        }
    )
    grilling.append(
        {
            "q": "反问环节（必拿加分项）：你有什么想问我的？",
            "trap": "不要问官网查得到的问题，问团队当前季度最想攻克的业务指标、或该岗位前 3 个月衡量优秀的标准。",
            "prepHint": "建议直接问：「如果我入职这个岗位，前三个月您最期待我解决哪一件具体业务问题？」",
        }
    )

    pulse = core_engine.list_company_pulse(comp, limit=10)

    return {
        "ok": True,
        "company": comp,
        "companyNorm": cn,
        "role": eff_role,
        "appliedRecord": matched_q,
        "resumeSnapshot": {
            "variant": vprof.get("activeVariant"),
            "basics": vprof.get("basics"),
            "education": vprof.get("education"),
            "experiences": vprof.get("experiences", [])[:3],
            "projects": vprof.get("projects", [])[:3],
            "selfIntro": vprof.get("selfIntro", ""),
        },
        "companyJobs": jobs_matched[:3],
        "wikiExperiences": exps_hit,
        "wikiQa": qa_hit,
        "pulse": pulse.get("summary") or {},
        "grillingQuestions": grilling,
    }


# ===== 5. Viral Resume Roast & Anti-AI Mirror (/api/roast) =====

TRACK_KEYWORDS: Dict[str, List[str]] = {
    "运营/内容": ["增长", "留存", "转化", "私域", "小红书", "公众号", "短视频", "直播", "复盘", "拉新", "日活", "曝光", "社群"],
    "销售/BD": ["洽谈", "转化", "成交", "客户", "渠道", "复购", "谈判", "业绩", "客单价", "拓客", "异业", "地推", "目标"],
    "市场/营销": ["调研", "洞察", "竞品", "品牌", "投放", "声量", "策划", "传播", "转化率", "预算", "推广", "gtm"],
    "管培/HR": ["统筹", "管理", "招募", "跨部门", "流程", "sop", "排班", "绩效", "推动", "落地", "协调", "预算"],
    "通用商科": ["数据", "分析", "落地", "增长", "转化", "复盘", "跨部门", "调研", "执行", "结果"],
}


def roast_resume(text: str, target_track: str = "运营/内容") -> Dict[str, Any]:
    raw = (text or "").strip()
    if len(raw) < 20:
        return {"ok": False, "error": "请粘贴至少 20 字简历内容，或拖入 PDF / 导入当前画布简历。"}

    lines = [l.strip() for l in re.split(r"[\r\n]+", raw) if l.strip()]
    bullets = [l for l in lines if len(l) >= 12]

    # 1. AI Cliche scan
    hit_cliches = []
    for w in AI_CLICHES:
        cnt = raw.count(w)
        if cnt > 0:
            hit_cliches.append({"word": w, "count": cnt})
    cliche_total = sum(x["count"] for x in hit_cliches)
    anti_ai_score = max(18, 100 - cliche_total * 11)

    # 2. Quantification density
    quant_lines = [l for l in bullets if re.search(r"\d+(?:\.\d+)?\s*(?:%|万|w|k|倍|名|人|家|所|场|篇|元|天|月|次|\+)", l, re.I)]
    quant_ratio = len(quant_lines) / max(1, len(bullets))
    quant_score = min(100, max(20, int(round(quant_ratio * 135))))

    # 3. Passive verb audit
    passive_hits = []
    for l in bullets:
        clean = l.lstrip("•-·*1234567890.、 ")
        for pv in PASSIVE_STARTERS:
            if clean.startswith(pv):
                passive_hits.append({"verb": pv, "line": clean[:64]})
                break
    verb_score = max(25, 100 - len(passive_hits) * 14)

    # 4. Track ATS keyword hit rate
    tkws = TRACK_KEYWORDS.get(target_track) or TRACK_KEYWORDS["通用商科"]
    hits = [k for k in tkws if k.lower() in raw.lower()]
    misses = [k for k in tkws if k.lower() not in raw.lower()]
    ats_score = min(100, max(25, int(round((len(hits) / max(1, len(tkws))) * 118))))

    # 5. Information density / length check
    char_len = len(re.sub(r"\s+", "", raw))
    if 450 <= char_len <= 1350:
        layout_score = 92
    elif char_len < 300:
        layout_score = 48
    elif char_len > 1900:
        layout_score = 62
    else:
        layout_score = 78

    overall = int(round(anti_ai_score * 0.25 + quant_score * 0.28 + verb_score * 0.17 + ats_score * 0.18 + layout_score * 0.12))
    hr_seconds = round(2.0 + ((overall / 100.0) ** 1.45) * 14.5, 1)

    if overall >= 86:
        tier = "SSP 终面收割机"
        tier_badge = "S 级"
        tier_color = "#047857"
    elif overall >= 74:
        tier = "大厂一面稳过候选人"
        tier_badge = "A 级"
        tier_color = "#2563eb"
    elif overall >= 60:
        tier = "简历池海投陪跑选手"
        tier_badge = "B 级"
        tier_color = "#d97706"
    else:
        tier = "大厂 HR 3 秒划走级"
        tier_badge = "C 级"
        tier_color = "#be123c"

    roasts: List[str] = []
    if hit_cliches:
        top_w = "、".join(x["word"] for x in hit_cliches[:5])
        roasts.append(f"AI 味警报拉满：通篇出现「{top_w}」共 {cliche_total} 次——业务面试官看到这些词默认你拿 ChatGPT 一键生成的，直接脑内扣 20 分。")
    else:
        roasts.append("去 AI 味做得不错，没踩“赋能/闭环/抓手”这套互联网黑话大雷，天然比 70% 校招简历更像真人写的。")

    if quant_score < 65:
        roasts.append(f"量化密度偏虚（仅 {int(quant_ratio*100)}% 句子带具体数字）：HR 扫简历只看「做了多少规模、拉高多少转化」，没数字的描述约等于没做。")
    else:
        roasts.append(f"数据锚点扎实（{len(quant_lines)} 处量化结果），但注意面试时必须说得清每个数字的分子分母和个人贡献占比。")

    if passive_hits:
        roasts.append(f"检测到 {len(passive_hits)} 处「负责/参与/协助」打工人口吻开头——这几个字翻译给 HR 听就是“我只是打杂的”，全换成「拆解/搭建/谈判/拉动/主导」。")
    else:
        roasts.append("动作动词挺干脆，没有满屏“协助/参与”的边缘人气质。")

    if misses:
        roasts.append(f"瞄准「{target_track}」赛道还缺关键信号词：{'、'.join(misses[:5])}，ATS 机筛和业务初筛容易漏掉。")

    # Rewrite examples
    rewrites = []
    for ph in passive_hits[:3]:
        rewrites.append(
            {
                "before": ph["line"],
                "issue": f"被动动词「{ph['verb']}」开头",
                "after": f"改写建议：删掉「{ph['verb']}」，直接用【动作对象 + 具体抓手/工具 + 量化产出】重写，如「独立搭建 XX 流程，通过 XX 方法带动 XX 指标提升 X%」。",
            }
        )
    if not rewrites and hit_cliches:
        w0 = hit_cliches[0]["word"]
        rewrites.append(
            {
                "before": f"含黑话「{w0}」的句子",
                "issue": "空洞 AI 商业黑话",
                "after": f"把「{w0}」拆解成肉眼可见的具体动作（例：发了多少篇内容、谈了哪几家渠道、省了多少小时人工）。",
            }
        )

    return {
        "ok": True,
        "overallScore": overall,
        "tier": tier,
        "tierBadge": tier_badge,
        "tierColor": tier_color,
        "hrStaySeconds": hr_seconds,
        "targetTrack": target_track,
        "charLength": char_len,
        "dimensions": {
            "antiAi": anti_ai_score,
            "quant": quant_score,
            "verb": verb_score,
            "ats": ats_score,
            "layout": layout_score,
        },
        "hitCliches": hit_cliches,
        "passiveHits": passive_hits[:8],
        "keywordHits": hits,
        "keywordMisses": misses[:8],
        "roasts": roasts,
        "rewrites": rewrites,
    }


# ===== 6. Interview Audio/Transcript Review & Wiki Archiver =====

def analyze_interview_review(
    company: str,
    role: str,
    round_name: str,
    transcript: str,
    audio_b64: str = "",
    audio_ext: str = ".m4a",
    save_to_wiki: bool = False,
) -> Dict[str, Any]:
    core_engine.init_db()
    text = (transcript or "").strip()
    transcribe_note = ""

    # Optional local audio transcription if mlx_whisper or whisper CLI is installed
    if audio_b64 and not text:
        whisper_bin = shutil.which("mlx_whisper") or shutil.which("whisper")
        if not whisper_bin:
            return {
                "ok": False,
                "error": "未检测到本机 whisper / mlx_whisper 命令。可直接粘贴飞书妙记/腾讯会议/iPhone 语音备忘录转出的逐字稿，或运行 pip3 install mlx-whisper 后再拖音频。",
            }
        import base64

        if "," in audio_b64:
            audio_b64 = audio_b64.split(",", 1)[1]
        raw_audio = base64.b64decode(audio_b64)
        with tempfile.TemporaryDirectory() as td:
            in_path = Path(td) / f"interview{audio_ext or '.m4a'}"
            in_path.write_bytes(raw_audio)
            cmd = [whisper_bin, str(in_path), "--output-dir", td, "--output-format", "txt"]
            subprocess.run(cmd, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            txt_files = list(Path(td).glob("*.txt"))
            if txt_files:
                text = txt_files[0].read_text(encoding="utf-8", errors="ignore").strip()
                transcribe_note = f"已通过本机 {Path(whisper_bin).name} 自动转写音频（{len(text)} 字）"

    if len(text) < 15:
        return {"ok": False, "error": "请输入或粘贴至少 15 字的面试逐字稿/记录。"}

    # Parse Q&A lines heuristically
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    qa_pairs: List[Dict[str, str]] = []
    cur_q = ""
    cur_a: List[str] = []
    for l in lines:
        if re.match(r"^(?:Q\d*|问|面试官|HR|Interviewer)[\s:：]", l, re.I) or l.endswith(("?", "？")):
            if cur_q:
                qa_pairs.append({"q": cur_q, "a": " ".join(cur_a).strip()})
            cur_q = re.sub(r"^(?:Q\d*|问|面试官|HR|Interviewer)[\s:：]+", "", l, flags=re.I).strip()
            cur_a = []
        else:
            clean_a = re.sub(r"^(?:A\d*|答|我|候选人)[\s:：]+", "", l, flags=re.I).strip()
            if cur_q:
                cur_a.append(clean_a)
    if cur_q:
        qa_pairs.append({"q": cur_q, "a": " ".join(cur_a).strip()})

    weaknesses = []
    improvements = []
    for idx, pair in enumerate(qa_pairs[:8], start=1):
        a = pair["a"]
        if len(a) < 25:
            weaknesses.append(f"Q{idx}「{pair['q'][:26]}」回答偏短或未记录完整，缺乏 STAR 过程细节。")
            improvements.append(f"Q{idx} 重构框架：先给 1 句结论，再补「背景指标 → 你做的 2 个具体动作 → 最终量化结果」。")
        elif not re.search(r"\d", a):
            weaknesses.append(f"Q{idx}「{pair['q'][:26]}」全程无量化数字，说服力偏弱。")
            improvements.append(f"Q{idx} 补数建议：给这段经历补 1 个规模数字（人数/曝光/场次）和 1 个效率/转化对比。")

    if not weaknesses:
        weaknesses.append("整体问答结构完整，重点检查面试官二次追问（Why / How）是否露出边界漏洞。")
    if not improvements:
        improvements.append("把高频 3 题的回答压缩到 90 秒内，并把反问环节做成针对业务痛点的专业提问。")

    summary = f"{company} {round_name}复盘：共拆解 {len(qa_pairs)} 道问答，定位 {len(weaknesses)} 处可提分点。{transcribe_note}".strip()
    rid = f"rev_{int(time.time() * 1000)}"
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    with core_engine._DB_LOCK:
        conn = core_engine._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO interview_reviews
                (id, company, role, round_name, interview_date, transcript, qa_json, summary, weaknesses_json, improvements_json, saved_to_wiki, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    rid,
                    company or "面试复盘",
                    role,
                    round_name or "一面",
                    datetime.date.today().isoformat(),
                    text[:15000],
                    json.dumps(qa_pairs, ensure_ascii=False),
                    summary,
                    json.dumps(weaknesses, ensure_ascii=False),
                    json.dumps(improvements, ensure_ascii=False),
                    1 if save_to_wiki else 0,
                    now_str,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    if save_to_wiki:
        wiki = core_engine._load_json(WIKI_DB_PATH, {"interview_qa": [], "experiences": [], "directories": [], "guides": []})
        wiki.setdefault("experiences", []).insert(
            0,
            {
                "id": rid,
                "company": company or "个人面经",
                "role": role or "校招岗位",
                "track": "我的复盘",
                "round": round_name or "一面",
                "summary": summary,
                "questions": [p["q"] for p in qa_pairs[:10]],
                "tips": "；".join(improvements[:3]),
                "source": "面试复盘沉淀",
                "createdAt": now_str,
            },
        )
        core_engine._save_json(WIKI_DB_PATH, wiki)

    return {
        "ok": True,
        "id": rid,
        "company": company,
        "role": role,
        "round": round_name,
        "summary": summary,
        "qaPairs": qa_pairs,
        "weaknesses": weaknesses,
        "improvements": improvements,
        "savedToWiki": save_to_wiki,
    }


def list_interview_reviews(limit: int = 20) -> List[Dict[str, Any]]:
    core_engine.init_db()
    with core_engine._DB_LOCK:
        conn = core_engine._get_conn()
        try:
            rows = conn.execute("SELECT * FROM interview_reviews ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["qaPairs"] = json.loads(d.pop("qa_json", "[]") or "[]")
                d["weaknesses"] = json.loads(d.pop("weaknesses_json", "[]") or "[]")
                d["improvements"] = json.loads(d.pop("improvements_json", "[]") or "[]")
                out.append(d)
            return out
        finally:
            conn.close()


# ===== 7. Sankey Funnel Analytics Aggregator =====

def get_funnel_analytics() -> Dict[str, Any]:
    queue = otp_broker.load_apply_queue()
    cal = list_calendar_events_with_conflicts().get("events") or []

    channels: Dict[str, int] = {"官网直投": 0, "BOSS直聘": 0, "内推通道": 0, "其他渠道": 0}
    stages: Dict[str, int] = {
        "待反馈/筛选中": 0,
        "测评/笔试": 0,
        "一面": 0,
        "二面/终面": 0,
        "Offer": 0,
        "感谢信": 0,
    }

    applied_items = [x for x in queue if x.get("status") != "待投递"]
    for it in applied_items:
        src = str(it.get("source") or it.get("channel") or "")
        if "boss" in src.lower() or "zhipin" in str(it.get("url") or "").lower():
            channels["BOSS直聘"] += 1
        elif it.get("code") or "内推" in src:
            channels["内推通道"] += 1
        elif str(it.get("url") or "").startswith("http"):
            channels["官网直投"] += 1
        else:
            channels["其他渠道"] += 1

        st = str(it.get("status") or "已投递")
        if "offer" in st.lower() or "oc" in st.lower() or "录用" in st:
            stages["Offer"] += 1
        elif any(k in st for k in ["二面", "三面", "终面", "hr面"]):
            stages["二面/终面"] += 1
        elif "面" in st:
            stages["一面"] += 1
        elif any(k in st for k in ["笔试", "测评", "行测"]):
            stages["测评/笔试"] += 1
        elif any(k in st for k in ["挂", "感谢", "拒", "淘汰"]):
            stages["感谢信"] += 1
        else:
            stages["待反馈/筛选中"] += 1

    # Also factor in calendar events if queue is still light
    cal_interviews = sum(1 for e in cal if "面" in str(e.get("stage", "")))
    cal_exams = sum(1 for e in cal if any(k in str(e.get("stage", "")) for k in ["笔试", "测评"]))
    if stages["一面"] < cal_interviews:
        stages["一面"] = cal_interviews
    if stages["测评/笔试"] < cal_exams:
        stages["测评/笔试"] = cal_exams

    total_applied = max(len(applied_items), sum(stages.values()))
    pending_queue = sum(1 for x in queue if x.get("status") == "待投递")

    return {
        "ok": True,
        "totalApplied": total_applied,
        "pendingQueue": pending_queue,
        "channels": channels,
        "stages": stages,
        "isDemoFallback": total_applied == 0,
        "demoPreset": {
            "totalApplied": 86,
            "channels": {"官网直投": 42, "BOSS直聘": 26, "内推通道": 14, "其他渠道": 4},
            "stages": {"待反馈/筛选中": 28, "测评/笔试": 22, "一面": 16, "二面/终面": 7, "Offer": 3, "感谢信": 10},
        },
    }


# ===== 8. Daily 08:30 Smart Digest Builder & Webhook Pusher =====

def load_digest_config() -> Dict[str, Any]:
    return core_engine._load_json(
        DIGEST_CFG_PATH,
        {
            "channel": "feishu",  # feishu | wecom | dingtalk | serverchan | custom
            "webhookUrl": "",
            "sendHour": "08:30",
            "topN": 10,
            "onlyBizFit": True,
            "cities": ["北京", "上海", "杭州", "深圳"],
            "lastSentAt": "",
        },
    )


def save_digest_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    cur = load_digest_config()
    cur.update(cfg or {})
    core_engine._save_json(DIGEST_CFG_PATH, cur)
    return cur


def build_daily_digest(cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    c = cfg or load_digest_config()
    top_n = max(3, min(25, int(c.get("topN") or 10)))
    only_biz = bool(c.get("onlyBizFit", True))

    urgent = core_engine.search_jobs(only_biz=only_biz, dedup=True, sort_by="deadline", page_size=top_n).get("items") or []
    newest = core_engine.search_jobs(only_biz=only_biz, dedup=True, sort_by="newest", page_size=top_n).get("items") or []
    with_code = core_engine.search_jobs(only_biz=only_biz, only_code=True, dedup=True, sort_by="newest", page_size=5).get("items") or []

    today = datetime.date.today().isoformat()
    lines = [
        f"## 🌅 Resume-Craft 校招精准晨报（{today}）",
        "",
        "### 🔥 即将截止 / 黄金直投 Top 5",
    ]
    for it in urgent[:5]:
        code_tag = f" | 内推码 `{it.get('code')}`" if it.get("code") else ""
        lines.append(f"- **{it.get('companyDisplay')}**（{it.get('cityDisplay','全国')} · 截止 {it.get('deadline','招满即止')}）{code_tag} → {it.get('rolesDisplay','')[:36]} {it.get('url','')}")

    lines.append("")
    lines.append("### 🆕 最新上新 & 带内推码精选")
    seen_ids = {it.get("id") for it in urgent[:5]}
    picks = [x for x in (with_code + newest) if x.get("id") not in seen_ids][:5]
    for it in picks:
        code_tag = f" | 内推码 `{it.get('code')}`" if it.get("code") else ""
        lines.append(f"- **{it.get('companyDisplay')}**（{it.get('nature','')} · {it.get('cityDisplay','')}）{code_tag} → {it.get('rolesDisplay','')[:36]} {it.get('url','')}")

    cal = list_calendar_events_with_conflicts().get("events") or []
    upcoming = [e for e in cal if e.get("start_iso", "") >= today][:3]
    if upcoming:
        lines.append("")
        lines.append("### 📅 近期笔面试提醒")
        for e in upcoming:
            lines.append(f"- `{e['start_iso'].replace('T',' ')}` **{e['title']}**")

    md = "\n".join(lines)
    return {"ok": True, "date": today, "markdown": md, "urgentCount": len(urgent), "picksCount": len(picks)}


def send_daily_digest(override_cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = load_digest_config()
    if override_cfg:
        cfg.update(override_cfg)
    url = str(cfg.get("webhookUrl") or "").strip()
    if not url:
        return {"ok": False, "error": "请先填写飞书 / 企业微信 / 钉钉 / Server酱 Webhook URL。"}

    digest = build_daily_digest(cfg)
    ch = cfg.get("channel") or "feishu"
    md = digest["markdown"]

    if ch == "feishu":
        payload = {"msg_type": "text", "content": {"text": md.replace("**", "").replace("## ", "").replace("### ", "")}}
    elif ch == "wecom":
        payload = {"msgtype": "markdown", "markdown": {"content": md}}
    elif ch == "dingtalk":
        payload = {"msgtype": "markdown", "markdown": {"title": f"校招晨报 {digest['date']}", "text": md}}
    elif ch == "serverchan":
        payload = {"title": f"Resume-Craft 校招晨报 {digest['date']}", "desp": md}
    else:
        payload = {"title": f"Resume-Craft 校招晨报 {digest['date']}", "content": md}

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            resp_txt = resp.read().decode("utf-8", errors="ignore")[:240]
        cfg["lastSentAt"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_digest_config(cfg)
        return {"ok": True, "response": resp_txt, "sentAt": cfg["lastSentAt"]}
    except Exception as exc:
        return {"ok": False, "error": f"推送失败: {exc}"}
