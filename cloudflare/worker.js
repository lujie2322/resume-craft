/**
 * Resume-Craft Edge Worker (Cloudflare Workers + D1 + Email Routing)
 * Free tier handles 100k req/day & 5M D1 reads/day:
 *  1. Anonymous Crowd Pulse API (GET/POST /api/pulse) — zero PII, community-wide interview stage radar
 *  2. Zero-Password Email Routing OTP Relay (`async email(message, env)`) — extracts verification codes
 *     from forwarded recruitment emails and relays them to your personal Resume-Craft webhook
 */
const ALLOWED_STAGES = new Set(["已投递", "收到测评", "约一面", "约二面/终面", "已OC/Offer", "感谢信"]);

function corsHeaders() {
  return {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
  };
}

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...corsHeaders() },
  });
}

function normCompany(s) {
  return String(s || "")
    .replace(/(?:股份有限公司|有限责任公司|集团有限公司|科技有限公司|有限公司|集团|校招|招聘)/g, "")
    .trim()
    .toLowerCase();
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders() });
    }
    const url = new URL(request.url);

    // Anonymous Crowd Pulse Aggregation
    if (url.pathname === "/api/pulse" && request.method === "GET") {
      const comp = normCompany(url.searchParams.get("company") || "");
      if (!comp) return json({ ok: false, error: "company required" }, 400);
      const since = Math.floor(Date.now() / 1000) - 30 * 86400;
      const { results } = await env.DB.prepare(
        "SELECT stage, tags_json, created_at FROM crowd_pulse WHERE company_norm = ? AND created_at >= ? ORDER BY created_at DESC LIMIT 300"
      ).bind(comp, since).all();

      const stages = {};
      const tags = {};
      for (const row of results || []) {
        stages[row.stage] = (stages[row.stage] || 0) + 1;
        try {
          for (const t of JSON.parse(row.tags_json || "[]")) {
            tags[t] = (tags[t] || 0) + 1;
          }
        } catch (_) {}
      }
      return json({ ok: true, company: comp, total: (results || []).length, stages, tags });
    }

    if (url.pathname === "/api/pulse" && request.method === "POST") {
      const body = await request.json().catch(() => ({}));
      const display = String(body.company || "").trim().slice(0, 40);
      const comp = normCompany(display);
      const stage = String(body.stage || "").trim();
      if (!comp || !ALLOWED_STAGES.has(stage)) {
        return json({ ok: false, error: "invalid company or stage" }, 400);
      }
      const tags = Array.isArray(body.tags) ? body.tags.map((x) => String(x).slice(0, 16)).slice(0, 5) : [];
      await env.DB.prepare(
        "INSERT INTO crowd_pulse (company_norm, company_display, stage, tags_json, created_at) VALUES (?, ?, ?, ?, ?)"
      ).bind(comp, display, stage, JSON.stringify(tags), Math.floor(Date.now() / 1000)).run();
      return json({ ok: true });
    }

    return json({ ok: true, service: "resume-craft-edge", endpoints: ["GET /api/pulse?company=...", "POST /api/pulse"] });
  },

  // Zero-Password Email Routing Worker for forwarded OTP / recruitment mails
  async email(message, env) {
    if (!env.OTP_WEBHOOK_URL) return;
    const raw = await new Response(message.raw).text();
    const subject = message.headers.get("subject") || "";
    const from = message.from || "";
    const m = raw.match(/(?:验证码|校验码|动态码|verification\s*code|otp|code)[^\dA-Za-z]{0,12}([0-9]{4,8})/i);
    await fetch(env.OTP_WEBHOOK_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-RC-Token": env.OTP_WEBHOOK_TOKEN || "",
      },
      body: JSON.stringify({
        channel: "email",
        source: "cloudflare_email_worker",
        sender: from,
        subject,
        body: raw.slice(0, 1600),
        code: m ? m[1] : "",
      }),
    });
  },
};
