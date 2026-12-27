#!/usr/bin/env python3
"""
Resume-Craft Automated Quality Auditor (audit_resume.py)
Checks a resume.json file for:
  1. AI buzzword blacklist violations
  2. Passive bullet openers ("负责/协助/参与")
  3. Timeline ordering & date sanity (start <= end, reverse-chronological per section)
  4. Skills fluff ("熟练掌握/英文文献/性格开朗" etc.)
  5. Redundant parenthetical data notes (e.g. "(94)", "(已通过)", "(前5%)")
  6. Bullet length balance (too thin < 32 chars or bloated > 150 chars)
"""
import json
import re
import sys
from pathlib import Path

AI_BUZZWORDS = [
    "赋能", "闭环", "抓手", "打法", "心智", "颗粒度", "组合拳",
    "底层逻辑", "全链路", "深度参与", "有效提升", "显著增长",
    "轻资产变现", "梯度议价", "流量池",
]
PASSIVE_OPENERS = ("负责", "协助", "参与", "帮忙")
SKILLS_FLUFF = ["熟练掌握", "熟练使用", "具备良好", "文献阅读", "性格开朗", "抗压能力", "团队合作"]
REDUNDANT_PARENS = re.compile(r"[（(](?:\d+(?:\.\d+)?分?|前\d+%|已通过|20\d{2}|专业第一)[）)]")
DATE_RE = re.compile(r"(\d{4})\.(\d{2})")


def parse_ym_range(period: str):
    matches = DATE_RE.findall(period or "")
    if not matches:
        return None, None
    start = int(matches[0][0]) * 100 + int(matches[0][1])
    if "至今" in (period or ""):
        end = 999912
    elif len(matches) >= 2:
        end = int(matches[1][0]) * 100 + int(matches[1][1])
    else:
        end = start
    return start, end


def audit(path: Path) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    warnings = []

    # 1. Education checks
    edu_starts = []
    for ed in data.get("education", []):
        s, e = parse_ym_range(ed.get("period", ""))
        if s:
            edu_starts.append(s)
        if s and e and e < s:
            errors.append(f"[时间线错误] 教育经历 {ed.get('school')} 结束时间早于开始时间: {ed.get('period')}")
        for dt in ed.get("details", []):
            val = dt.get("value", "")
            if REDUNDANT_PARENS.search(val):
                warnings.append(f"[冗余括号] 教育经历「{dt.get('label')}」含数据括号: {REDUNDANT_PARENS.findall(val)}")

    earliest_edu = min(edu_starts) if edu_starts else None

    # 2. Experience sections checks
    total_bullets = 0
    for sec in data.get("sections", []):
        stitle = sec.get("title", "")
        prev_end = None
        for item in sec.get("items", []):
            org = item.get("org", "")
            period = item.get("period", "")
            s, e = parse_ym_range(period)
            if s and e and e < s:
                errors.append(f"[时间线错误] {stitle}/{org} 起止时间倒置: {period}")
            if earliest_edu and s and s < earliest_edu:
                warnings.append(f"[时间线提示] {stitle}/{org} ({period}) 早于最早学历起始时间 ({earliest_edu})，请核实是否冲突")
            if prev_end is not None and e is not None and e > prev_end:
                warnings.append(f"[倒序提示] {stitle} 中「{org}」({period}) 晚于上一条经历，建议按时间倒序排列")
            if e is not None:
                prev_end = e

            for b in item.get("bullets", []):
                total_bullets += 1
                lbl = b.get("label", "")
                txt = b.get("text", "")
                full = f"{lbl}：{txt}"

                for bw in AI_BUZZWORDS:
                    if bw in full:
                        errors.append(f"[AI黑话] {org}/{lbl} 命中禁用词「{bw}」")

                if txt.startswith(PASSIVE_OPENERS):
                    warnings.append(f"[被动开头] {org}/{lbl} 以「{txt[:2]}」开头，建议换用强动作动词")

                if REDUNDANT_PARENS.search(full):
                    warnings.append(f"[冗余括号] {org}/{lbl} 含冗余数据括号: {REDUNDANT_PARENS.findall(full)}")

                if len(txt) < 32:
                    warnings.append(f"[内容偏薄] {org}/{lbl} 仅 {len(txt)} 字，建议补充具体动作与业务细节")
                elif len(txt) > 155:
                    warnings.append(f"[内容偏长] {org}/{lbl} 达 {len(txt)} 字，容易超 3 行挤压字号")

    # 3. Skills checks
    for sk in data.get("skills", []):
        lbl = sk.get("label", "")
        txt = sk.get("text", "")
        if "AI" not in lbl.upper():
            for fl in SKILLS_FLUFF:
                if fl in txt:
                    warnings.append(f"[技能废话] 个人技能「{lbl}」包含冗余表述「{fl}」，建议精简为纯工具/证书名")
        if REDUNDANT_PARENS.search(txt):
            warnings.append(f"[冗余括号] 个人技能「{lbl}」含冗余括号: {REDUNDANT_PARENS.findall(txt)}")

    # 4. Print report
    print(f"=== Resume-Craft Audit Report: {path.name} ===")
    print(f"板块数: {len(data.get('sections', []))} | 核心要点总数: {total_bullets} | 技能行数: {len(data.get('skills', []))}")
    print(f"硬错误 (Errors): {len(errors)} | 优化建议 (Warnings): {len(warnings)}")
    if errors:
        print("\n[ERRORS - 必须修复]")
        for msg in errors:
            print("  ✖", msg)
    if warnings:
        print("\n[WARNINGS - 建议核对]")
        for msg in warnings:
            print("  ⚠", msg)
    if not errors and not warnings:
        print("\n✅ 全部质检项通过（零黑话、零时间线冲突、零废话技能、字数密度均衡）。")

    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 scripts/audit_resume.py <resume.json>")
        sys.exit(2)
    sys.exit(audit(Path(sys.argv[1])))
