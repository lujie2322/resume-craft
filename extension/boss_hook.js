/**
 * Resume-Craft Passive XHR/Fetch Observer (runs in MAIN world on BOSS/Liepin/Shixiseng)
 * Zero extra network calls, zero anti-bot footprint: simply mirrors already-fetched job list/detail JSON
 * to our isolated content.js via window.postMessage for local risk scoring & greeting generation.
 */
(function () {
  if (window.__RC_BOSS_HOOKED__) return;
  window.__RC_BOSS_HOOKED__ = true;

  function normalizeBossJob(raw) {
    if (!raw || typeof raw !== "object") return null;
    const title = raw.jobName || raw.title || raw.positionName || "";
    const company = raw.brandName || raw.compName || raw.companyName || (raw.comp && raw.comp.compName) || "";
    if (!title || !company) return null;
    const encId = raw.encryptJobId || raw.jobId || raw.id || "";
    const url = encId && location.hostname.includes("zhipin.com")
      ? `https://www.zhipin.com/job_detail/${encId}.html`
      : raw.link || raw.url || location.href;
    const active = raw.bossOnline
      ? "刚刚活跃"
      : raw.activeTimeDesc || raw.lastActive || raw.activeStatus || "";
    return {
      id: String(encId || `${company}_${title}`),
      title: String(title),
      company: String(company),
      salary: String(raw.salaryDesc || raw.salary || ""),
      city: String(raw.cityName || raw.dq || raw.city || ""),
      area: String(raw.areaDistrict || raw.businessDistrict || ""),
      hrName: String(raw.bossName || raw.recruiterName || ""),
      hrTitle: String(raw.bossTitle || raw.recruiterTitle || ""),
      activeStatus: String(active),
      tags: Array.isArray(raw.jobLabels) ? raw.jobLabels : Array.isArray(raw.skills) ? raw.skills : [],
      jd: String(raw.postDescription || raw.jobDescription || raw.description || ""),
      url,
    };
  }

  function extractJobsFromPayload(payload) {
    if (!payload || typeof payload !== "object") return [];
    const zp = payload.zpData || payload.data || payload;
    const lists = [
      zp && zp.jobList,
      zp && zp.list,
      zp && zp.data && zp.data.jobCardList,
      zp && zp.data && zp.data.list,
    ];
    const out = [];
    for (const arr of lists) {
      if (Array.isArray(arr)) {
        for (const item of arr) {
          const core = item && item.job ? { ...item.job, ...(item.comp || {}), ...(item.recruiter || {}) } : item;
          const norm = normalizeBossJob(core);
          if (norm) out.push(norm);
        }
      }
    }
    if (zp && zp.jobInfo) {
      const merged = { ...zp.jobInfo, ...(zp.brandComInfo || {}), ...(zp.bossInfo || {}) };
      const norm = normalizeBossJob(merged);
      if (norm) out.push(norm);
    }
    return out;
  }

  function inspectResponseText(url, text) {
    if (!url || !text) return;
    if (!/(joblist|job\/detail|recommend\/job|search\/job|jobCard|position)/i.test(url)) return;
    try {
      const json = JSON.parse(text);
      const jobs = extractJobsFromPayload(json);
      if (jobs.length) {
        window.postMessage({ source: "RC_BOSS_HOOK", jobs: jobs.slice(0, 40) }, "*");
      }
    } catch (_) {}
  }

  // Passive fetch observer
  const origFetch = window.fetch;
  if (typeof origFetch === "function") {
    window.fetch = function (...args) {
      const reqUrl = typeof args[0] === "string" ? args[0] : (args[0] && args[0].url) || "";
      const p = origFetch.apply(this, args);
      p.then((resp) => {
        try {
          if (resp && resp.clone && /(joblist|job\/detail|recommend|search|jobCard)/i.test(reqUrl)) {
            resp.clone().text().then((txt) => inspectResponseText(reqUrl, txt)).catch(() => {});
          }
        } catch (_) {}
      }).catch(() => {});
      return p;
    };
  }

  // Passive XHR observer
  const origOpen = XMLHttpRequest.prototype.open;
  const origSend = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    this.__rcUrl = typeof url === "string" ? url : "";
    return origOpen.call(this, method, url, ...rest);
  };
  XMLHttpRequest.prototype.send = function (...args) {
    this.addEventListener("load", function () {
      try {
        if (this.__rcUrl && this.responseType in { "": 1, text: 1 }) {
          inspectResponseText(this.__rcUrl, this.responseText);
        }
      } catch (_) {}
    });
    return origSend.apply(this, args);
  };
})();
