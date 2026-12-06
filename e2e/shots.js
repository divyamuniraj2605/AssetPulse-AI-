const { chromium } = require("playwright");
const path = require("path");
const OUT = "/home/claude/AssetPulse-AI/docs/screenshots";
const BASE = "http://localhost:8000";
const problems = [];

async function login(page, email, pw) {
  await page.goto(BASE + "/login");
  await page.fill("#email", email); await page.fill("#pw", pw);
  await Promise.all([page.waitForURL(BASE + "/"), page.click("button.btn")]);
  await page.waitForSelector(".sidebar");
}
async function shot(page, name, wait = 700) {
  await page.waitForTimeout(wait);
  await page.screenshot({ path: path.join(OUT, name + ".png"), fullPage: true });
  console.log("shot", name);
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 850 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) problems.push(`[console.${m.type()}] ${m.text()}`); });
  page.on("pageerror", (e) => problems.push("[pageerror] " + e.message));
  page.on("response", (r) => { if (r.status() >= 400 && !r.url().includes("/api/auth/login")) problems.push(`[http ${r.status()}] ${r.url()}`); });

  // login page + wrong password
  await page.goto(BASE + "/login"); await shot(page, "01_login");
  await page.fill("#email", "admin@assetpulse.local"); await page.fill("#pw", "wrong");
  await page.click("button.btn"); await page.waitForSelector(".alert.err");
  console.log("wrong-password message:", await page.textContent(".alert.err"));

  await login(page, "admin@assetpulse.local", "Admin@123");
  await shot(page, "02_dashboard", 1200);

  await page.goto(BASE + "/assets"); await shot(page, "03_assets");
  await page.click("text=+ Register asset"); await page.fill("#aid", "AST-099"); await page.fill("#an", "Demo Pump Z-99"); await page.fill("#mt", "Centrifugal Pump"); await page.fill("#lc", "Plant A - Line 1");
  await shot(page, "04_asset_register_form", 300);
  await page.click("form .btn:not(.secondary)"); await page.waitForSelector(".alert.ok"); console.log("create asset:", await page.textContent(".alert.ok"));
  await page.fill('input[placeholder^="Search"]', "Z-99"); await page.waitForTimeout(600);
  console.log("search rows:", await page.locator("tbody tr").count());

  await page.goto(BASE + "/assets/AST-013"); await page.waitForSelector("text=Sensor history");
  await page.click("text=Run ML prediction"); await page.waitForSelector("text=Latest prediction details");
  await page.click("text=AI recommendation"); await page.waitForSelector("text=Suggested next steps");
  await shot(page, "05_asset_detail", 800);

  await page.goto(BASE + "/data");
  const csv = "/tmp/claude-0/e2e/upload.csv";
  require("fs").writeFileSync(csv, "asset_id,timestamp,temperature,vibration,pressure,rotational_speed,current,operating_hours\nAST-002,2026-12-10 08:00,64.1,2.2,83.9,2890,14.3,4100\nAST-002,2026-12-10 08:00,64.1,2.2,83.9,2890,14.3,4100\nAST-002,2026-12-11 08:00,,2.3,83.5,2885,14.4,4120\nAST-002,2026-12-12 08:00,64.5,9999,83.5,2885,14.4,4140\n");
  await page.setInputFiles("#f", csv); await page.click("text=Upload & run ETL"); await page.waitForSelector("text=ETL report");
  await shot(page, "06_data_upload_etl", 500);

  await page.goto(BASE + "/predictions"); await page.click("text=Worn-looking"); await page.click("form.card button.btn"); await page.waitForSelector("text=Condition (classification)");
  await shot(page, "07_ml_prediction", 1200);

  await page.goto(BASE + "/maintenance"); await shot(page, "08_maintenance");
  await page.click("text=+ New task");
  await page.selectOption("#ta", "AST-012"); await page.fill("#ti", "E2E: inspect fan bearing noise"); await page.selectOption("#tf", "Bearing wear"); await page.selectOption("#tt", { index: 1 });
  await page.click("form .btn:not(.secondary)"); await page.waitForSelector(".alert.ok"); console.log("create task:", await page.textContent(".alert.ok"));
  await page.click("text=Schedule"); await shot(page, "09_maintenance_schedule", 600);

  await page.goto(BASE + "/assistant");
  await page.click("text=Which machines have a critical status?"); await page.waitForSelector(".msg.bot >> nth=1", { timeout: 8000 }); await page.waitForTimeout(500);
  await page.click("text=Show open maintenance tasks"); await page.waitForTimeout(900);
  await shot(page, "10_ai_assistant", 400);

  await page.goto(BASE + "/reports"); await page.click("text=Generate report"); await page.waitForSelector(".report-md"); await shot(page, "11_ai_report", 600);
  await page.goto(BASE + "/analytics"); await shot(page, "12_analytics", 1200);
  await page.goto(BASE + "/users"); await shot(page, "13_users");

  // role-based access: technician
  const t = await browser.newContext({ viewport: { width: 1366, height: 850 } }); const tp = await t.newPage();
  tp.on("pageerror", (e) => problems.push("[tech pageerror] " + e.message));
  await login(tp, "tech1@assetpulse.local", "Tech@1234");
  const nav = await tp.locator(".nav a").allTextContents(); console.log("technician nav:", nav.join(" | "));
  await tp.goto(BASE + "/users"); await tp.waitForTimeout(500); console.log("technician /users ->", new URL(tp.url()).pathname);
  await tp.goto(BASE + "/maintenance"); await tp.waitForSelector("tbody tr"); await shot(tp, "14_technician_view", 300);
  console.log("technician task rows:", await tp.locator("tbody tr").count());

  // mobile
  const m = await browser.newContext({ viewport: { width: 390, height: 800 }, deviceScaleFactor: 1 }); const mp = await m.newPage();
  await login(mp, "manager@assetpulse.local", "Manager@123"); await shot(mp, "15_mobile_dashboard", 1200);
  const overflow = await mp.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2); console.log("mobile horizontal overflow:", overflow);

  console.log("\nPROBLEMS:", problems.length ? "\n" + [...new Set(problems)].join("\n") : "none");
  await browser.close();
})().catch((e) => { console.error("E2E FAILED:", e.message); process.exit(1); });
