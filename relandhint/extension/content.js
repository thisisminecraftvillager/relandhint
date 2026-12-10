(() => {
  const ID = "reland-hint-badge";
  let current = null;

  const changeFromUrl = () => {
    const m = location.pathname.match(/\/\+\/(\d+)/);
    return m ? m[1] : null;
  };

  const remove = () => { const el = document.getElementById(ID); if (el) el.remove(); };

  const box = (html, tone) => {
    let el = document.getElementById(ID);
    if (!el) { el = document.createElement("div"); el.id = ID; document.body.appendChild(el); }
    el.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483647;width:270px;padding:12px 14px;" +
      "border-radius:10px;font:13px/1.4 system-ui,sans-serif;box-shadow:0 2px 10px rgba(0,0,0,.25);" +
      "background:#fff;color:#1f2933;border-left:6px solid " + tone;
    el.innerHTML = html;
  };

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const render = (res) => {
    const b = res.body || {};
    if (b.is_revert === false) { remove(); return; }
    if (res.status !== 200 || b.error) {
      box("<b>RelandHint</b><br><span style='color:#7b8794'>" + esc(b.error || "No result") + "</span>", "#9aa5b1");
      return;
    }
    const p = Math.round(b.probability * 100);
    const tone = { high: "#2f9e44", medium: "#e8a317", low: "#7b8794" }[b.band] || "#9aa5b1";
    const label = { high: "likely relanded", medium: "uncertain", low: "less likely relanded" }[b.band];
    const drv = (b.drivers || []).map((d) => {
      const up = d.effect_pp > 0;
      return "<div style='display:flex;gap:6px;margin-top:3px'><span style='color:" + (up ? "#2f9e44" : "#7b8794") + ";font-weight:700;white-space:nowrap'>" +
        (up ? "▲ +" : "▼ ") + d.effect_pp + "</span><span>" + esc(d.text) + "</span></div>";
    }).join("");
    const why = drv ? "<div style='margin-top:8px;border-top:1px solid #e4e7eb;padding-top:6px'><div style='font-size:11px;color:#7b8794'>Why (points vs. a typical revert)</div>" + drv + "</div>" : "";
    box(
      "<div style='font-weight:600'>RelandHint</div>" +
      "<div style='font-size:22px;font-weight:700;margin:2px 0'>" + p + "% <span style='font-size:13px;font-weight:500'>" + label + "</span></div>" +
      "<div style='height:6px;background:#e4e7eb;border-radius:3px;margin:4px 0'><div style='height:6px;width:" + p + "%;background:" + tone + ";border-radius:3px'></div></div>" +
      "<div style='color:#52606d'>Typical revert: " + Math.round(b.base_rate * 100) + "%. Original change " + esc(b.original_change) + ".</div>" + why +
      "<div style='color:#7b8794;font-size:11px;margin-top:6px'>Structural model, ROC-AUC about 0.75 on later reverts. A coarse triage signal only.</div>",
      tone
    );
  };

  const update = () => {
    const change = changeFromUrl();
    if (change === current) return;
    current = change;
    remove();
    if (!change) return;
    box("<b>RelandHint</b><br><span style='color:#7b8794'>Checking change " + esc(change) + "…</span>", "#9aa5b1");
    chrome.runtime.sendMessage({ type: "predict", change }, (res) => {
      if (current !== change) return; // the user navigated away meanwhile
      if (chrome.runtime.lastError || !res) { box("<b>RelandHint</b><br>Extension error", "#9aa5b1"); return; }
      render(res);
    });
  };

  update();
  setInterval(update, 1000); // Gerrit is a single-page app: watch for URL changes
})();
