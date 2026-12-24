/*
 * 给 Java / AI 目标样本中的领英岗位补 JD（列表级 → 详情级）。
 * 只打开 payload 中实际入样的 LinkedIn externalId；不投递、不抓招聘者/候选人信息。
 * 用法：node scripts\platforms\enrich_linkedin_details.cjs
 */
const fs = require('fs');
const path = require('path');
function loadPlaywright() {
  const candidates = [];
  if (process.env.PLAYWRIGHT_CORE) candidates.push(process.env.PLAYWRIGHT_CORE);
  candidates.push('playwright-core');
  let lastError;
  for (const name of candidates) {
    try { return require(name); } catch (err) { lastError = err; }
  }
  throw new Error('缺少 playwright-core：请先在仓库根目录运行 npm install，或设置 PLAYWRIGHT_CORE 指向已安装的 playwright-core 目录。' + (lastError ? `（${lastError.message}）` : ''));
}
const { chromium } = loadPlaywright();

const ROOT = path.resolve(__dirname, '..', '..');
const PLAT = path.join(ROOT, 'data', 'imports', 'platforms');
const CDP = process.env.PLATFORM_CDP || 'http://127.0.0.1:9333';

function nowIso() {
  const d = new Date(); const p = n => String(n).padStart(2, '0');
  const off = -d.getTimezoneOffset(); const sign = off >= 0 ? '+' : '-'; const abs = Math.abs(off);
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}${sign}${p(Math.floor(abs / 60))}:${p(abs % 60)}`;
}

function extractDescription(body) {
  const markers = ['关于职位', 'About the job'];
  for (const m of markers) {
    const i = body.indexOf(m);
    if (i >= 0) {
      let d = body.slice(i + m.length).trim();
      if (d.length < 40) continue;
      return d.slice(0, 8000);
    }
  }
  return '';
}

async function main() {
  const targetIds = new Set();
  for (const name of ['java_payload.json', 'ai_payload.json']) {
    for (const j of JSON.parse(fs.readFileSync(path.join(PLAT, name), 'utf8'))) {
      if (j.source === 'linkedin' && j.externalId) targetIds.add(String(j.externalId));
    }
  }
  const rawPath = path.join(PLAT, 'linkedin_raw.json');
  const raw = JSON.parse(fs.readFileSync(rawPath, 'utf8'));
  const targets = raw.filter(j => targetIds.has(String(j.externalId)));
  const browser = await chromium.connectOverCDP(CDP);
  const ctx = browser.contexts()[0];
  let page = ctx.pages().find(p => p.url().includes('linkedin.com/jobs'));
  if (!page) page = await ctx.newPage();
  let ok = 0, failed = 0, empty = 0, skipped = 0;
  const failedIds = [];
  for (let idx = 0; idx < targets.length; idx++) {
    const j = targets[idx];
    if (len(j.description) >= 80) { skipped++; continue; }
    let desc = '';
    for (let attempt = 0; attempt < 2 && desc.length < 80; attempt++) {
      try {
        await page.goto(`https://www.linkedin.com/jobs/view/${j.externalId}/`, { waitUntil: 'domcontentloaded', timeout: 45000 });
        await page.waitForTimeout(attempt === 0 ? 1600 : 2600);
        const body = await page.locator('body').innerText({ timeout: 8000 });
        desc = extractDescription(body);
      } catch (e) { /* retry */ }
    }
    if (desc.length >= 80) {
      j.description = desc; j.detailLevel = 'detail'; j.detailsFetchedAt = nowIso(); ok++;
    } else {
      failed++; failedIds.push(String(j.externalId));
    }
    if ((idx + 1) % 5 === 0 || idx + 1 === targets.length) {
      console.log(`linkedin ${idx + 1}/${targets.length} ok=${ok} failed=${failed} skipped=${skipped}`);
    }
    fs.writeFileSync(rawPath, JSON.stringify(raw, null, 2), 'utf8');
    await page.waitForTimeout(700);
  }
  await browser.close();
  fs.writeFileSync(path.join(PLAT, 'details_meta_linkedin.json'), JSON.stringify({
    fetched_at: nowIso(), targets: targets.length, ok, failed, empty, skipped, failed_ids: failedIds,
  }, null, 2), 'utf8');
  console.log(JSON.stringify({ targets: targets.length, ok, failed, skipped, failedIds: failedIds.slice(0, 10) }));
}

function len(v) { return String(v || '').trim().length; }

main().catch(e => { console.error('ERR', e && e.message ? e.message : e); process.exit(1); });
