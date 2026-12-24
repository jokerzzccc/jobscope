/*
 * 领英（LinkedIn）成都岗位列表采集（列表级）。
 *
 * 前置：已启动带远程调试端口的专用 Chrome，并已由用户本人登录 LinkedIn。
 *   默认 CDP http://127.0.0.1:9333，geoId 107650347 = 成都市。
 * 用法：
 *   node scripts\platforms\collect_linkedin.cjs
 * 输出：
 *   data\imports\platforms\linkedin_raw.json
 *   data\imports\platforms\collection_meta_linkedin.json
 *
 * 只读取登录后页面可见的职位卡片，不打开/抓取应聘者信息，不投递、不发送消息。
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
const OUT_DIR = process.env.JOB_SCOPE_CN_OUT || path.join(ROOT, 'data', 'imports', 'platforms');
const CDP = process.env.PLATFORM_CDP || 'http://127.0.0.1:9333';
const GEO_ID = process.env.LINKEDIN_GEO_ID || '107650347';
// 领英主要用英文岗位名检索：中文需求（Java 开发 / AI 全栈）要转成这些英文关键词。
// 可用 --queries "AI Agent Developer,Generative AI Engineer" 或环境变量 LINKEDIN_QUERIES 覆盖。
const ARG_Q = process.argv.indexOf('--queries');
const CLI_QUERIES = ARG_Q >= 0 ? (process.argv[ARG_Q + 1] || '') : '';
const QUERIES = (CLI_QUERIES || process.env.LINKEDIN_QUERIES || 'Java,Java Developer,Java Backend Engineer,Java Full Stack,AI Application Developer,AI Agent Developer,Generative AI Engineer,AI Full Stack Engineer').split(',').map(s => s.trim()).filter(Boolean);
const MAX_PAGES = Number(process.env.LINKEDIN_MAX_PAGES || 5);

function nowIso() {
  const d = new Date();
  const p = n => String(n).padStart(2, '0');
  const off = -d.getTimezoneOffset();
  const sign = off >= 0 ? '+' : '-';
  const abs = Math.abs(off);
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}${sign}${p(Math.floor(abs / 60))}:${p(abs % 60)}`;
}

function isAnonymousCompany(name) {
  const n = String(name || '').trim();
  return !n || ['某公司', '某', '匿名', '某企业'].includes(n) || n.startsWith('某') || n.includes('匿名');
}

function toK(num, unit) {
  let v = parseFloat(String(num).replace(/,/g, ''));
  if (!Number.isFinite(v)) return NaN;
  if (!unit) return v >= 1000 ? v / 1000 : v;
  if (unit === '万') return v * 10;
  return v; // K / 千
}

function normalizeSalary(raw) {
  let s = String(raw || '').trim();
  if (!s) return '';
  // ¥15K/月 - ¥30K/月 / ¥8,000/月 - ¥10K/月 / ¥25K/月
  let m = s.match(/^¥\s*([\d.,]+)\s*(K|千|万)?\s*\/月\s*(?:[-–—]\s*¥?\s*([\d.,]+)\s*(K|千|万)?\s*\/月)?$/i);
  if (m) {
    const loUnit = m[2] ? m[2].toUpperCase() : '';
    const hiUnit = m[4] ? m[4].toUpperCase() : '';
    // LinkedIn 部分实习生卡片把日薪标成“¥120/月 - ¥200/月”：没有 K/万 且金额小于 1000，按日薪保留为不可计入月薪的样本。
    if (!loUnit && (!m[3] || !hiUnit)) {
      const loN = parseFloat(m[1].replace(/,/g, ''));
      const hiN = m[3] ? parseFloat(m[3].replace(/,/g, '')) : loN;
      if (Number.isFinite(loN) && Number.isFinite(hiN) && hiN < 1000) {
        return m[3] ? `${loN}-${hiN}元/天` : `${loN}元/天`;
      }
    }
    const lo = toK(m[1], loUnit);
    const hi = m[3] ? toK(m[3], hiUnit) : lo;
    if (Number.isFinite(lo) && Number.isFinite(hi)) {
      const f = v => { const t = (Math.round(v * 100) / 100).toString(); return t; };
      return `${f(lo)}-${f(hi)}K`;
    }
  }
  // 年薪/外币（如 13.5M JPY/年）：本产品月薪统计不混入，保留原文，后续会归为不可解析。
  return s;
}

function stripVerified(s) {
  return String(s || '').replace(/\s*[（(]已通过验证的职位[）)]\s*$/, '').trim();
}

function parseCard(id, text) {
  const lines = String(text || '').split('\n').map(x => x.trim()).filter(Boolean);
  if (!lines.length) return null;
  let title = stripVerified(lines[0]);
  let rest = lines.slice(1);
  if (rest.length && stripVerified(rest[0]) === title) rest = rest.slice(1);
  let company = '', location = '', workplaceType = '', salary = '', postedText = '';
  for (const line of rest) {
    if (!postedText && /^已发布的时间[:：]/.test(line)) { postedText = line.replace(/^已发布的时间[:：]?\s*/, '').trim(); continue; }
    if (/^的时间[:：]/.test(line) || line === '·' || /抢先申请|快速申请/.test(line) || /^已通过验证的职位$/.test(line)) continue;
    if (!salary && /^(?:¥|面议|US\$|HK\$|SGD|EUR|GBP|JPY|[\d.,]+\s*(?:K|M)\b)/i.test(line) && /(?:\/月|\/年|¥|面议|JPY|USD|HKD)/i.test(line)) { salary = line; continue; }
    if (!company) { company = stripVerified(line); continue; }
    if (!location) {
      const mm = line.match(/^(.*?)\s*[（(](混合办公|远程办公|现场办公)[）)]\s*$/);
      if (mm) { location = mm[1].trim(); workplaceType = mm[2]; } else location = line;
      continue;
    }
  }
  return {
    source: 'linkedin', externalId: id, title, company, salary: normalizeSalary(salary), salaryText: salary,
    location, workplaceType, experience: '未注明', degree: '未注明', companyScale: '未注明', companyStage: '未注明',
    industry: '未注明', skills: [], welfare: [], description: '', sourceUrl: `https://www.linkedin.com/jobs/view/${id}/`,
    postedText, companyAnonymous: isAnonymousCompany(company), detailLevel: 'list',
  };
}

async function extractPage(page) {
  const raw = await page.evaluate(() => {
    const keys = [...new Set(Array.from(document.querySelectorAll('[componentkey^="job-card-component-ref-"]')).map(e => e.getAttribute('componentkey')))];
    return keys.map(k => {
      const el = document.querySelector('[role="button"][componentkey="' + k + '"]') || document.querySelector('[componentkey="' + k + '"]');
      return { key: k, text: el ? el.innerText : '' };
    });
  });
  return raw.map(x => parseCard(x.key.replace('job-card-component-ref-', ''), x.text)).filter(Boolean);
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.connectOverCDP(CDP);
  const ctx = browser.contexts()[0];
  if (!ctx) throw new Error('CDP 上下文不存在');
  let page = ctx.pages().find(p => p.url().includes('linkedin.com/jobs'));
  if (!page) page = await ctx.newPage();
  const fetched = nowIso();
  const allJobs = [];
  const seen = new Map();
  const meta = { fetched_at: fetched, geoId: GEO_ID, mode: 'list-level', queries: [] };

  for (const keyword of QUERIES) {
    const qinfo = { keyword, pages: [], jobs_added: 0, reportedCount: null };
    for (let pageIdx = 0; pageIdx < MAX_PAGES; pageIdx++) {
      const start = pageIdx * 25;
      const url = `https://www.linkedin.com/jobs/search-results/?keywords=${encodeURIComponent(keyword)}&geoId=${GEO_ID}` + (start ? `&start=${start}` : '');
      let status = 'ok';
      try {
        await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 50000 });
        await page.waitForSelector('[componentkey^="job-card-component-ref-"]', { timeout: 15000 }).catch(() => {});
        await page.waitForTimeout(1800);
      } catch (e) { status = 'goto-error: ' + String(e.message || e).slice(0, 100); }
      let jobs = [];
      try { jobs = await extractPage(page); } catch (e) { status = 'extract-error'; }
      let body = '';
      try { body = await page.locator('body').innerText({ timeout: 6000 }); } catch (e) {}
      const cm = body.match(/([\d,]+)\s*个结果/);
      if (cm) qinfo.reportedCount = cm[1];
      const now = fetched;
      let added = 0;
      for (const j of jobs) {
        if (!j.title || !j.company) continue;
        const existing = seen.get(j.source + ':' + j.externalId);
        if (existing) {
          if (!existing.searchKeywords.includes(keyword)) existing.searchKeywords.push(keyword);
          continue;
        }
        j.searchKeywords = [keyword];
        j.firstSeen = now; j.lastSeen = now; j.isNew = true;
        seen.set(j.source + ':' + j.externalId, j);
        allJobs.push(j); added++;
      }
      qinfo.jobs_added += added;
      qinfo.pages.push({ page: pageIdx + 1, start, cards: jobs.length, added, status, url });
      console.log(`linkedin ${keyword} page ${pageIdx + 1} start=${start}: cards=${jobs.length} added=${added} count=${qinfo.reportedCount || '?'}`);
      if (!jobs.length || status !== 'ok') break;
      await page.waitForTimeout(1000);
    }
    meta.queries.push(qinfo);
  }
  await browser.close();

  const named = allJobs.filter(j => !j.companyAnonymous);
  meta.total_jobs = allJobs.length;
  meta.named_company_jobs = named.length;
  meta.anonymous_jobs = allJobs.length - named.length;
  fs.writeFileSync(path.join(OUT_DIR, 'linkedin_raw.json'), JSON.stringify(allJobs, null, 2), 'utf8');
  fs.writeFileSync(path.join(OUT_DIR, 'collection_meta_linkedin.json'), JSON.stringify(meta, null, 2), 'utf8');
  console.log(JSON.stringify({ total_jobs: meta.total_jobs, named: meta.named_company_jobs, anonymous: meta.anonymous_jobs, queries: meta.queries.map(q => ({ keyword: q.keyword, reportedCount: q.reportedCount, pages: q.pages.length, added: q.jobs_added })) }, null, 2));
}

main().catch(e => { console.error('ERR', e && e.message ? e.message : e); process.exit(1); });
