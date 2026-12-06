const { chromium } = require("playwright");
(async () => {
  const b = await chromium.launch(); const c = await b.newContext({ viewport: { width: 390, height: 800 } }); const p = await c.newPage();
  await p.goto("http://localhost:8000/login"); await p.fill("#email", "manager@assetpulse.local"); await p.fill("#pw", "Manager@123"); await p.click("button.btn"); await p.waitForSelector(".sidebar");
  for (const url of ["/", "/assets", "/assets/AST-013", "/maintenance", "/predictions", "/assistant", "/analytics", "/reports", "/data"]) {
    await p.goto("http://localhost:8000" + url); await p.waitForTimeout(900);
    const r = await p.evaluate(() => { const W = window.innerWidth; const bad = []; document.querySelectorAll(".main *").forEach((e) => { const r = e.getBoundingClientRect(); if (r.right > W + 2 && !e.closest(".table-wrap") && !e.closest("pre")) bad.push(e.tagName + "." + (e.className || "").toString().slice(0, 30) + " right=" + Math.round(r.right)); }); return { sw: document.documentElement.scrollWidth, bad: bad.slice(0, 4) }; });
    console.log(url, r.sw, JSON.stringify(r.bad));
  }
  await b.close();
})();
