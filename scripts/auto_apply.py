#!/usr/bin/env python3
"""
Resume-Craft · Human-in-the-Loop Semi-Automatic Batch Application Runner (auto_apply.py)

Optional power-user companion to the zero-dependency Chrome/Edge extension:
  - Launches a persistent real Chrome profile (~/.resume-craft/chrome-profile) so ATS logins
    (Beisen / Moka / IGuopin / Hotjob) stay authenticated across sessions.
  - Reads your local Autofill Profile & Apply Queue from Resume-Craft (127.0.0.1:8765).
  - Auto-fills standard form controls (React/Vue compatible) with Green/Orange visual review borders.
  - Auto-attaches your exported vector PDF resume to visible file inputs (`--resume-pdf`).
  - Fetches live SMS/Email OTPs on demand via local `/api/otp/wait`.
  - Human-in-the-loop safety guardrails: NEVER clicks final Submit buttons and NEVER attempts
    to bypass CAPTCHAs or slider challenges.

Usage:
  python3 scripts/auto_apply.py --resume-pdf output/resume.pdf
  python3 scripts/auto_apply.py --url "https://company.zhiye.com/campus" --resume-pdf output/resume.pdf
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import otp_broker  # noqa: E402

FILL_JS = r"""
(prof) => {
  const b = prof.basics || {};
  const e = prof.education || {};
  const exp0 = (prof.experiences || [])[0] || {};
  const proj0 = (prof.projects || [])[0] || {};
  const qa = prof.qaBank || [];
  const findQa = (rx) => { const h = qa.find(x => rx.test(x.q || '')); return h ? h.a : ''; };

  const matchers = [
    { rx: /姓名|真实姓名|full\s*name|\bname\b/i, val: b.name, deny: /公司|学校|院校|专业|项目|紧急|推荐人/i },
    { rx: /手机|联系电话|mobile|phone|tel/i, val: b.phone, deny: /紧急|座机|验证码|code|otp/i },
    { rx: /邮箱|email|e-mail/i, val: b.email, deny: /验证码|code|otp/i },
    { rx: /性别|gender|sex/i, val: b.gender },
    { rx: /政治面貌/i, val: b.politicalStatus },
    { rx: /出生日期|生日|birth/i, val: b.birthDate },
    { rx: /身份证|证件号/i, val: b.idCard },
    { rx: /微信|wechat/i, val: b.wechat },
    { rx: /意向城市|期望地点|工作地点/i, val: b.expectedCities },
    { rx: /现居|所在城市/i, val: b.currentCity },
    { rx: /期望薪资|salary/i, val: b.expectedSalary || findQa(/薪资/) },
    { rx: /到岗|入职时间|实习时长/i, val: b.availableDate || findQa(/到岗|时长/) },
    { rx: /毕业院校|学校名称|就读学校|大学|university|school/i, val: e.school, deny: /学院|专业|时间/i },
    { rx: /学院|院系/i, val: e.college },
    { rx: /专业名称|所学专业|\b专业\b|major/i, val: e.major, deny: /技能|排名/i },
    { rx: /最高学历|\b学历\b|degree/i, val: e.degree },
    { rx: /gpa|绩点/i, val: e.gpa },
    { rx: /排名|rank/i, val: e.rank },
    { rx: /获奖|荣誉|奖学金/i, val: e.honors },
    { rx: /实习公司|公司名称|单位名称/i, val: exp0.org },
    { rx: /实习岗位|担任职位|职位名称/i, val: exp0.role },
    { rx: /实习描述|工作内容|实习经历/i, val: exp0.description },
    { rx: /项目名称/i, val: proj0.org },
    { rx: /项目描述|项目经历/i, val: proj0.description },
    { rx: /专业技能|技能特长|skill/i, val: prof.skills },
    { rx: /自我评价|个人简介|个人优势|为什么选择/i, val: prof.selfIntro || findQa(/优势|为什么/) },
    { rx: /调剂/i, val: findQa(/调剂/) },
  ];

  function setVal(el, val) {
    if (!val) return false;
    const tag = el.tagName.toLowerCase();
    if (tag === 'select') {
      const opts = Array.from(el.options || []);
      const hit = opts.find(o => o.value === val || o.text.trim() === val || o.text.includes(val));
      if (!hit) return false;
      el.value = hit.value;
      el.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    }
    const proto = tag === 'textarea' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const desc = Object.getOwnPropertyDescriptor(proto, 'value');
    el.focus();
    if (desc && desc.set) desc.set.call(el, String(val));
    else el.value = String(val);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    el.dispatchEvent(new Event('blur', { bubbles: true }));
    return true;
  }

  function ctxOf(el) {
    const p = [el.getAttribute('aria-label') || '', el.placeholder || '', el.name || '', el.id || ''];
    if (el.id) {
      try { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) p.push(l.innerText || ''); } catch (_) {}
    }
    let cur = el.parentElement;
    for (let i = 0; i < 4 && cur; i++) {
      const l = cur.querySelector("label, .ant-form-item-label, .el-form-item__label, [class*='label']");
      if (l && !l.contains(el) && (l.innerText || '').trim().length <= 40) { p.push(l.innerText.trim()); break; }
      cur = cur.parentElement;
    }
    return p.join(' ').replace(/\s+/g, ' ').trim();
  }

  let filled = 0, review = 0;
  for (const el of document.querySelectorAll('input, textarea, select')) {
    const st = getComputedStyle(el);
    if (el.disabled || st.display === 'none' || st.visibility === 'hidden') continue;
    const t = (el.type || '').toLowerCase();
    if (['hidden', 'password', 'file', 'submit', 'button', 'checkbox', 'radio'].includes(t)) continue;
    const ctx = ctxOf(el);
    if (!ctx || /验证码|图形|滑块|captcha|otp/i.test(ctx)) continue;
    if (el.readOnly && !el.value) {
      el.style.outline = '2px dashed #f59e0b';
      review++;
      continue;
    }
    for (const m of matchers) {
      if (!m.val) continue;
      if (m.deny && m.deny.test(ctx)) continue;
      if (m.rx.test(ctx)) {
        if (setVal(el, m.val)) {
          el.style.outline = '2px solid #10b981';
          el.style.backgroundColor = '#f0fdf4';
          filled++;
        }
        break;
      }
    }
  }
  return { filled, review };
}
"""

FILL_OTP_JS = r"""
(code) => {
  const inputs = Array.from(document.querySelectorAll('input')).filter(el => {
    const st = getComputedStyle(el);
    return !el.disabled && st.display !== 'none' && !['hidden', 'password', 'checkbox', 'radio', 'file'].includes((el.type || '').toLowerCase());
  });
  const target = inputs.find(el => {
    const s = `${el.placeholder || ''} ${el.name || ''} ${el.id || ''} ${el.getAttribute('aria-label') || ''}`;
    return /验证码|校验码|动态码|短信|code|otp|verify/i.test(s) && !/图形|图片|captcha/i.test(s);
  });
  if (!target) return false;
  const desc = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  target.focus();
  if (desc && desc.set) desc.set.call(target, String(code));
  else target.value = String(code);
  target.dispatchEvent(new Event('input', { bubbles: true }));
  target.dispatchEvent(new Event('change', { bubbles: true }));
  target.style.outline = '2px solid #10b981';
  return true;
}
"""


def _api_post(server: str, path: str, body: Dict[str, Any]) -> Dict[str, Any]:
    req = urllib.request.Request(
        f"{server.rstrip('/')}{path}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=65) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description="Resume-Craft 半自动批量网申填表引擎 (Playwright + 持久化登录态)")
    ap.add_argument("--server", default="http://127.0.0.1:8765", help="本地 Resume-Craft 服务地址")
    ap.add_argument("--resume", default=str(ROOT_DIR / "schema" / "sample_resume.json"), help="简历 JSON 路径")
    ap.add_argument("--resume-pdf", default="", help="导出的纯矢量 PDF 简历路径（检测到上传框时自动挂附件）")
    ap.add_argument("--url", default="", help="单独指定一个网申链接（不填则自动读取待投递队列）")
    ap.add_argument("--profile-dir", default=str(Path.home() / ".resume-craft" / "chrome-profile"), help="Chrome 持久化登录态目录")
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("未检测到 Playwright。如需使用进阶批量模式，请先运行：")
        print("  pip3 install playwright && python3 -m playwright install chromium")
        print("提示：不安装 Playwright 也可以直接在浏览器使用零依赖「Resume-Craft 自动填表扩展」！")
        sys.exit(1)

    profile = otp_broker.load_autofill_profile(Path(args.resume))
    targets: List[Dict[str, Any]] = []
    if args.url:
        targets = [{"id": "cli_single", "company": "指定网申", "url": args.url, "status": "待投递"}]
    else:
        targets = [x for x in otp_broker.load_apply_queue() if x.get("url") and x.get("status") != "已投递"]

    if not targets:
        print("待投递队列为空。请在网页 /apply/index.html 加入岗位，或使用 --url https://... 指定网申地址。")
        return

    pdf_path: Optional[Path] = Path(args.resume_pdf).resolve() if args.resume_pdf else None
    if pdf_path and not pdf_path.exists():
        print(f"⚠️ 指定的简历 PDF 不存在：{pdf_path}（将跳过自动上传附件）")
        pdf_path = None

    Path(args.profile_dir).mkdir(parents=True, exist_ok=True)
    print(f"🚀 启动持久化 Chrome Profile（{args.profile_dir}），共 {len(targets)} 个待投递岗位。")
    print("🛡️ 安全护栏：脚本只填表/拉验证码/传附件，绝不自动点提交，遇图形滑块请直接手动操作。")

    with sync_playwright() as p:
        try:
            ctx = p.chromium.launch_persistent_context(
                args.profile_dir,
                channel="chrome",
                headless=False,
                viewport={"width": 1360, "height": 860},
            )
        except Exception:
            ctx = p.chromium.launch_persistent_context(
                args.profile_dir,
                headless=False,
                viewport={"width": 1360, "height": 860},
            )

        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        for idx, job in enumerate(targets, start=1):
            print(f"\n================ [{idx}/{len(targets)}] {job.get('company')} ================")
            print(f"打开链接：{job['url']}")
            if job.get("code"):
                print(f"🎁 内推码：{job['code']}")
            try:
                page.goto(job["url"], wait_until="domcontentloaded", timeout=30000)
                time.sleep(2.0)
            except Exception as exc:
                print(f"页面加载超时/异常（可继续在浏览器操作）：{exc}")

            while True:
                res = page.evaluate(FILL_JS, profile)
                print(f"✨ 已自动填充 {res.get('filled', 0)} 项，{res.get('review', 0)} 项橙框下拉/日期请人工核对。")

                if pdf_path:
                    try:
                        f_in = page.locator('input[type="file"]').first
                        if f_in.count() > 0:
                            f_in.set_input_files(str(pdf_path))
                            print(f"📎 已自动挂载简历 PDF：{pdf_path.name}")
                    except Exception:
                        pass

                cmd = input(
                    "\n指令：[f] 再填当前页(跳下一步表单后用) | [o] 自动等待并填入手机/邮箱验证码 | [Enter] 已手动核对提交并跳下一家 | [s] 跳过 | [q] 退出 > "
                ).strip().lower()

                if cmd == "f":
                    continue
                if cmd == "o":
                    print("⏳ 正在等待短信/邮箱新验证码（最长 45 秒）…")
                    try:
                        r = _api_post(args.server, "/api/otp/wait", {"channel": "any", "timeout": 45})
                        otp = r.get("otp")
                    except Exception:
                        otp = otp_broker.wait_for_otp(channel="any", timeout=45).get("otp")
                    if otp and otp.get("code"):
                        code = otp["code"]
                        ok = page.evaluate(FILL_OTP_JS, code)
                        print(f"✅ 收到验证码 {code}（{otp.get('brand')}），{'已自动填入框内' if ok else '未定位到输入框，请直接粘贴'}。")
                    else:
                        print("⚠️ 等待超时未收到新验证码。")
                    continue
                if cmd == "s":
                    print("⏭ 已跳过该岗位。")
                    break
                if cmd == "q":
                    print("👋 已安全退出，Chrome 登录态已保存。")
                    ctx.close()
                    return
                # Default Enter -> mark applied
                if job.get("id") != "cli_single":
                    otp_broker.upsert_apply_queue({**job, "status": "已投递"})
                print(f"✅ 已标记「{job.get('company')}」为已投递。")
                break

        print("\n🎉 本批次待投递队列全部处理完毕！")
        ctx.close()


if __name__ == "__main__":
    main()
