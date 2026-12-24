/* 岗位调研台 JobScope — 无构建步骤的本地单页应用。 */
(() => {
  'use strict';

  // ---------------------------------------------------------------------------
  // 图标
  // ---------------------------------------------------------------------------
  const S = (d, extra = '') => `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}${extra}</svg>`;
  const ICONS = {
    dashboard: S('<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>'),
    briefcase: S('<rect x="3" y="7" width="18" height="13" rx="2.2"/><path d="M8 7V5.4A1.4 1.4 0 0 1 9.4 4h5.2A1.4 1.4 0 0 1 16 5.4V7"/><path d="M3 12.5c5.5 2.3 12.5 2.3 18 0"/><path d="M10.5 13.2h3"/>'),
    building: S('<path d="M4 21V5.5L12 3v18"/><path d="M12 9h8v12"/><path d="M2.5 21h19"/><path d="M7.5 7.2h1.2M7.5 11h1.2M7.5 14.8h1.2M15 12.3h2M15 15.6h2"/>'),
    globe: S('<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/>'),
    upload: S('<path d="M12 15V4"/><path d="m7.5 8.5 4.5-4.5 4.5 4.5"/><path d="M4 15v3.2A1.8 1.8 0 0 0 5.8 20h12.4a1.8 1.8 0 0 0 1.8-1.8V15"/>'),
    download: S('<path d="M12 4v11"/><path d="m7.5 10.5 4.5 4.5 4.5-4.5"/><path d="M4 15v3.2A1.800 1.800 0 0 0 5.8 20h12.4a1.8 1.8 0 0 0 1.8-1.8V15"/>'),
    refresh: S('<path d="M20 11a8 8 0 0 0-14.7-3.6L4 9"/><path d="M4 4v5h5"/><path d="M4 13a8 8 0 0 0 14.7 3.6L20 15"/><path d="M20 20v-5h-5"/>'),
    plus: S('<path d="M12 5v14M5 12h14"/>'),
    x: S('<path d="m6 6 12 12M18 6 6 18"/>'),
    search: S('<circle cx="11" cy="11" r="6.6"/><path d="m16 16 4.3 4.3"/>'),
    external: S('<path d="M14 4h6v6"/><path d="M20 4 11 13"/><path d="M9 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-3"/>'),
    arrowRight: S('<path d="M5 12h14M13 6l6 6-6 6"/>'),
    spark: S('<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/>'),
    alert: S('<path d="M12 4 2.8 20h18.4z"/><path d="M12 10v4.6"/><circle cx="12" cy="17.2" r=".6" fill="currentColor" stroke="none"/>'),
    info: S('<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r=".7" fill="currentColor" stroke="none"/>'),
    check: S('<path d="m5 12.5 4.2 4.2L19 6.8"/>'),
    file: S('<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v5h4"/><path d="M9 13h6M9 17h6"/>'),
    chevronLeft: S('<path d="m14.5 6-6 6 6 6"/>'),
    chevronRight: S('<path d="m9.5 6 6 6-6 6"/>'),
    pin: S('<path d="M12 21s6.5-5.6 6.5-11a6.5 6.5 0 1 0-13 0c0 5.4 6.5 11 6.5 11z"/><circle cx="12" cy="10" r="2.2"/>'),
    shield: S('<path d="M12 3 4.5 6v5.3c0 4.6 3.2 8 7.5 9.7 4.3-1.7 7.5-5.1 7.5-9.7V6z"/><path d="m9 12 2.1 2.1L15.2 10"/>'),
    compass: S('<circle cx="12" cy="12" r="9"/><path d="m15.8 8.2-2.1 5.5-5.5 2.1 2.1-5.5z"/>'),
    target: S('<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none"/>'),
  };
  function hydrateIcons(root = document) {
    root.querySelectorAll('[data-icon]').forEach((el) => {
      const svg = ICONS[el.dataset.icon];
      if (svg) el.innerHTML = svg;
    });
  }
  function icon(name) { return `<span class="icon" data-icon="${name}" aria-hidden="true"></span>`; }

  // ---------------------------------------------------------------------------
  // 基础工具
  // ---------------------------------------------------------------------------
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ESC_MAP[c]);
  function safeUrl(raw) {
    if (!raw) return '';
    try { const u = new URL(raw, window.location.origin); return ['http:', 'https:'].includes(u.protocol) ? u.href : ''; } catch { return ''; }
  }
  function fmtNum(v, digits = 1) {
    if (v === null || v === undefined || v === '' || Number.isNaN(Number(v))) return '—';
    const n = Number(v);
    return digits === 0 ? String(Math.round(n)) : n.toFixed(digits).replace(/(\.\d*?[1-9])0+$/, '$1').replace(/\.0+$/, '');
  }
  // 与后端报告保持同一精度：保留最多 2 位小数，去掉尾部 0（如 23.75K / 24K）。
  function fmtK(v) { return v === null || v === undefined || v === '' ? '—' : `${fmtNum(v, 2)}K`; }
  function fmtPct(v) { return v === null || v === undefined ? '—' : `${fmtNum(v, 1)}%`; }
  function fmtDateTime(raw) {
    if (!raw) return '—';
    const d = new Date(raw);
    if (Number.isNaN(d.getTime())) return String(raw);
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  function fmtDate(raw) {
    if (!raw) return '—';
    const d = new Date(raw);
    if (Number.isNaN(d.getTime())) return String(raw);
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  }
  function debounce(fn, ms = 320) {
    let t = null;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
  }
  function snippet(text, max = 150) {
    const s = String(text || '').replace(/\s+/g, ' ').trim();
    return s.length > max ? s.slice(0, max - 1) + '…' : s;
  }
  async function api(path, options = {}) {
    const opts = { method: 'GET', headers: { Accept: 'application/json' }, ...options };
    if (opts.body && typeof opts.body !== 'string') {
      opts.headers = { ...opts.headers, 'Content-Type': 'application/json' };
      opts.body = JSON.stringify(opts.body);
    }
    let resp;
    try { resp = await fetch(path, opts); } catch (e) { throw new Error('无法连接本地服务，请确认终端里的服务仍在运行。'); }
    let data = null;
    try { data = await resp.json(); } catch (e) { /* ignore */ }
    if (!resp.ok) throw new Error((data && data.error) || `请求失败（HTTP ${resp.status}）`);
    return data;
  }

  // ---------------------------------------------------------------------------
  // 状态
  // ---------------------------------------------------------------------------
  const state = {
    meta: null,
    activeProjectId: null,
    view: 'overview',
    overview: null,
    overviewPid: null,
    jobs: { filters: { q: '', company: '', role: '', hit: '', experience: '', degree: '', salary_band: '' }, offset: 0, limit: 12, sort: 'recent', total: 0, items: [], requestId: 0, loading: false },
    companies: null,
    companyJobs: null,
    companyQuery: '',
    companyFilter: 'all',
    selectedCompany: null,
    official: null,
    officialFilter: 'all',
    assistantQuery: '',
    assistantResult: null,
    assistantError: '',
    assistantLoading: false,
    pendingImport: null,
    modalOpen: false,
    viewToken: 0,
    exporting: false,
  };
  const STATUS = {
    readable: '已读取 · 有匹配', no_match: '可读取 · 暂无匹配', entry_found: '已确认入口 · 待适配',
    pending: '已登记 · 待读取', error: '读取失败', unregistered: '未登记官方入口',
  };
  const HIT = { core: '核心命中', related: '相关命中' };
  const SOURCE_LABELS = { boss: 'BOSS直聘', liepin: '猎聘', maimai: '脉脉', linkedin: '领英', other: '其他渠道' };
  const VIEWS = [
    { key: 'overview', label: '总览', icon: 'dashboard' },
    { key: 'assistant', label: 'AI 调研助手', icon: 'compass' },
    { key: 'jobs', label: '岗位样本', icon: 'briefcase' },
    { key: 'companies', label: '公司分析', icon: 'building' },
    { key: 'official', label: '官网核验', icon: 'globe' },
  ];

  function activeProject() {
    if (!state.meta || !state.meta.projects) return null;
    return state.meta.projects.find((p) => p.id === state.activeProjectId) || null;
  }
  function invalidateData() { state.overview = null; state.overviewPid = null; state.companies = null; state.official = null; state.companyJobs = null; }
  function resetJobState() {
    state.jobs.filters = { q: '', company: '', role: '', hit: '', experience: '', degree: '', salary_band: '' };
    state.jobs.offset = 0; state.jobs.total = 0; state.jobs.items = []; state.jobs.requestId += 1;
  }
  function setContent(html) { $('#content').innerHTML = html; hydrateIcons($('#content')); }
  function loadingPanel(text = '正在读取本地数据…') { return `<div class="loading-panel"><span class="spinner dark"></span><span>${esc(text)}</span></div>`; }

  // ---------------------------------------------------------------------------
  // Toast
  // ---------------------------------------------------------------------------
  function showToast(message, type = 'info', ms = 4200) {
    const box = $('#toastContainer');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    const ic = { success: 'check', error: 'alert', warn: 'alert', info: 'info' }[type] || 'info';
    el.innerHTML = `${icon(ic)}<div></div>`;
    el.querySelector('div').textContent = message;
    hydrateIcons(el);
    box.appendChild(el);
    const kill = () => { if (el.parentNode) el.parentNode.removeChild(el); };
    el.addEventListener('click', kill);
    setTimeout(kill, ms);
  }

  // ---------------------------------------------------------------------------
  // 顶栏 / 导航
  // ---------------------------------------------------------------------------
  function updateTopbar() {
    const projects = (state.meta && state.meta.projects) || [];
    const sel = $('#projectSelect');
    if (!projects.length) {
      sel.innerHTML = '<option value="">尚未开始调研</option>';
      sel.disabled = true;
    } else {
      sel.disabled = false;
      sel.innerHTML = projects.map((p) => `<option value="${esc(p.id)}" ${p.id === state.activeProjectId ? 'selected' : ''}>${esc(p.name)}${p.is_demo ? ' · 示例' : ''}</option>`).join('');
    }
    const p = activeProject();
    $('#sideScope').innerHTML = p
      ? `<span class="scope-k">当前调研范围</span><span class="scope-title">${esc(p.keyword)} · ${esc(p.city)}</span>`
            : '<span class="scope-k">本地岗位调研</span><span class="scope-title">从一份岗位数据开始</span>';
  }
  function updateNav() {
    const o = state.overview;
    const counts = {};
    if (state.activeProjectId && o) {
      counts.jobs = o.sample.jobs;
      counts.companies = o.sample.companies;
      counts.official = o.official_summary.matched_jobs_total;
    }
    $('#nav').innerHTML = VIEWS.map((v) => {
      const n = counts[v.key];
      return `<button type="button" class="nav-item ${state.view === v.key ? 'active' : ''}" data-nav="${v.key}">
        ${icon(v.icon)}<span class="nav-label">${v.label}</span>${n !== undefined && Number(n) > 0 ? `<span class="nav-count">${n}</span>` : ''}
      </button>`;
    }).join('');
    hydrateIcons($('#nav'));
  }
  async function reloadMeta(activeId = null) {
    const meta = await api('/api/meta');
    state.meta = meta;
    state.activeProjectId = activeId || meta.active_project_id || (meta.projects[0] && meta.projects[0].id) || null;
    updateTopbar();
  }
  async function activateProject(id) {
    if (!id || id === state.activeProjectId) return;
    await api(`/api/projects/${encodeURIComponent(id)}/activate`, { method: 'POST', body: {} });
    state.activeProjectId = id;
    await reloadMeta(id);
    invalidateData(); resetJobState(); state.selectedCompany = null; state.companies = null; state.official = null; state.officialFilter = 'all';
    await showView(state.view);
  }

  // ---------------------------------------------------------------------------
  // 路由
  // ---------------------------------------------------------------------------
  function viewFromHash() {
    const h = (window.location.hash || '').replace(/^#\/?/, '');
    return VIEWS.some((v) => v.key === h) ? h : 'overview';
  }
  function navigate(view) {
    if (!VIEWS.some((v) => v.key === view)) view = 'overview';
    const target = `#/${view}`;
    if (window.location.hash !== target) window.location.hash = target;
    else void showView(view);
  }
  async function showView(view) {
    state.view = view;
    const token = ++state.viewToken;
    updateNav();
    if (!state.activeProjectId && view !== 'assistant') { renderOnboarding(); return; }
    try {
      if (view === 'assistant') { renderAssistantView(); return; }
      // 页面导航数字（岗位数、公司数、官网匹配数）都来自同一份总览；直接打开深链时也先补齐。
      if (!state.overview || state.overviewPid !== state.activeProjectId) await ensureOverview();
      if (token !== state.viewToken) return;
      if (view === 'overview') {
        setContent(loadingPanel());
        const data = await ensureOverview();
        if (token !== state.viewToken) return;
        renderOverview(data);
      } else if (view === 'jobs') {
        setContent(loadingPanel('正在读取岗位样本…'));
        await ensureOverview();
        if (token !== state.viewToken) return;
        await showJobsView(token);
      } else if (view === 'companies') {
        setContent(loadingPanel('正在整理公司画像…'));
        await showCompaniesToken(token);
      } else if (view === 'official') {
        setContent(loadingPanel('正在读取官网核验结果…'));
        await showOfficialToken(token);
      }
    } catch (e) {
      if (token === state.viewToken) renderError(e.message || '加载失败');
    }
  }
  function renderError(message) {
    setContent(`<div class="empty-page"><div class="project-empty"><div class="pe-art">${ICONS.alert}</div><h2>这一页没有加载成功</h2><p>${esc(message)}</p><div class="empty-actions"><button type="button" class="btn btn-primary" data-action="reload-view">再试一次</button></div></div></div>`);
  }
  async function ensureOverview(force = false) {
    const pid = state.activeProjectId;
    if (!force && state.overview && state.overviewPid === pid) return state.overview;
    const data = await api(`/api/projects/${encodeURIComponent(pid)}/overview`);
    state.overview = data; state.overviewPid = pid;
    updateNav();
    return data;
  }

  // ---------------------------------------------------------------------------
  // 首次使用 / 空项目
  // ---------------------------------------------------------------------------
  function renderOnboarding() {
    updateNav();
    setContent(`<section class="view">
      <div class="empty-page">
        <div class="empty-hero">
          <div class="empty-kicker">JOB MARKET RESEARCH · LOCAL FIRST</div>
          <h1 class="empty-title">把多平台岗位样本，<br>做成一份可核验的岗位调研。</h1>
          <div class="empty-desc">用求职舱导出 BOSS 岗位 JSON，或导入猎聘、脉脉、领英的岗位列表 JSON，再交给岗位调研台：自动整理岗位数量、细分方向、薪资与能力要求，补上公司官网招聘核验和公司画像，最后导出一份可以逐项回查的报告。</div>
          <div class="empty-actions">
            <button type="button" class="btn btn-primary btn-lg" data-action="open-import">${icon('upload')}导入岗位 JSON</button>
            <button type="button" class="btn btn-ghost btn-lg" data-action="load-sample">${icon('spark')}先看示例数据</button>
          </div>
        </div>
        <div class="steps">
          <div class="step-card"><div class="step-num">01</div><div class="step-title">在平台采集</div><div class="step-desc">BOSS 可由你本人用求职舱采集并导出；猎聘、脉脉、领英可由你在专用浏览器登录后，用列表采集脚本导出 JSON。分析过程本身不需要登录。</div></div>
          <div class="step-card"><div class="step-num">02</div><div class="step-title">导入岗位 JSON</div><div class="step-desc">我们只读取公开招聘字段，忽略简历、AI 匹配、投递与招聘者个人信息；自动去重并归类细分方向。</div></div>
          <div class="step-card"><div class="step-num">03</div><div class="step-title">刷新官网并生成报告</div><div class="step-desc">核验公司官网招聘入口，读取已适配渠道的公开在招岗位，生成 Markdown、Excel、CSV、JSON 四种产出。</div></div>
        </div>
        <div class="empty-footnote">岗位数据由你授权的采集工具导入；官网核验只读取公开、匿名可访问的招聘页面/接口。所有样本只代表本次导入范围。</div>
      </div>
    </section>`);
  }
  function projectEmptyHtml(project) {
    return `<section class="view">
      <div class="view-head"><div><div class="eyebrow">岗位调研 · ${esc(project.keyword)} · ${esc(project.city)}</div><h1 class="view-title">${esc(project.name)}</h1><p class="view-sub">项目已创建，但还没有岗位样本。完成下面的导入后，这里会出现岗位数量、方向、公司与官网核验。</p></div></div>
      <div class="project-empty">
        <div class="pe-art">${ICONS.briefcase}</div>
        <h2>先导入一份岗位 JSON</h2>
        <p>可以用求职舱导出 BOSS 岗位 JSON，也可以导入猎聘、脉脉、领英的列表/导出 JSON。或直接用带明确标识的示例数据体验完整流程。</p>
        <div class="empty-actions">
          <button type="button" class="btn btn-primary" data-action="open-import">${icon('upload')}导入岗位 JSON</button>
          <button type="button" class="btn btn-ghost" data-action="load-sample">${icon('spark')}载入示例数据看看</button>
        </div>
        <p class="empty-footnote">示例数据仅用于展示产品功能，不代表真实招聘市场；导入后会持续以“示例”标识。</p>
      </div>
    </section>`;
  }

  // ---------------------------------------------------------------------------
  // 总览视图
  // ---------------------------------------------------------------------------
  function barsHtml(items, { compact = false, roleFilter = false, maxCount = null, limit = null } = {}) {
    const list = limit ? items.slice(0, limit) : items;
    if (!list.length) return '<div class="small-muted">暂无可统计的样本。</div>';
    const max = maxCount || Math.max(...list.map((x) => x.count), 1);
    return `<div class="bars ${compact ? 'bar-compact' : ''}">` + list.map((x) => {
      const width = Math.max(3, Math.round((x.count / max) * 100));
      const label = String(x.label ?? '');
      const inner = `<span class="bar-label" title="${esc(label)}">${esc(label)}</span><span class="bar-track"><span class="bar-fill" style="width:${width}%"></span></span><span class="bar-count"><b>${fmtNum(x.count, 0)}</b>${x.percentage !== undefined ? ` · ${fmtPct(x.percentage)}` : ''}</span>`;
      return roleFilter
        ? `<button type="button" class="bar-row" data-action="filter-role" data-role="${esc(label)}">${inner}</button>`
        : `<div class="bar-row">${inner}</div>`;
    }).join('') + '</div>';
  }
  function skillCloudHtml(skills, limit = 16) {
    if (!skills || !skills.length) return '<div class="small-muted">导入岗位暂无技能标签。</div>';
    return `<div class="skill-cloud">${skills.slice(0, limit).map((s) => `<button type="button" class="skill-chip" data-action="search-jobs" data-q="${esc(s.label)}" title="在岗位样本中搜索相关岗位"><span>${esc(s.label)}</span><b>${fmtNum(s.count, 0)}</b></button>`).join('')}</div>`;
  }
  function companyMiniListHtml(companies) {
    if (!companies || !companies.length) return '<div class="small-muted">暂无公司样本。</div>';
    const max = Math.max(...companies.map((c) => c.job_count), 1);
    return `<div class="company-mini-list">${companies.map((c) => {
      const roles = (c.top_roles || []).map((r) => `${r.label} ${r.count}`).join(' · ');
      const official = c.official_status === 'readable' ? `官网匹配 ${c.official_matched_count ?? 0}` : (c.official_status === 'entry_found' ? '官网入口待适配' : '');
      return `<button type="button" class="company-mini" data-action="open-company" data-company-norm="${esc(c.company_norm)}">
        <span class="company-rank">${c.rank}</span>
        <span style="min-width:0"><span class="company-mini-name">${esc(c.company)}</span><span class="company-mini-meta" style="display:block">${esc(roles || official)}${roles && official ? ' · ' + esc(official) : ''}</span></span>
        <span class="mini-track"><span class="mini-fill" style="width:${Math.max(4, Math.round(c.job_count / max * 100))}%"></span></span>
        <span class="company-mini-count">${c.job_count}<span> 条</span></span>
      </button>`;
    }).join('')}</div>`;
  }
  function warningsBannerHtml(overview) {
    const ws = overview.warnings || [];
    const demo = overview.project.is_demo || overview.sample.demo_jobs > 0;
    const out = [];
    if (demo) out.push(`<div class="banner warn">${icon('alert')}<div><strong>示例数据提示：</strong>当前项目包含示例/演示岗位，仅用于展示产品功能，不代表真实招聘市场，请勿据此投递或做判断。导入你的真实求职舱导出后会使用独立项目。</div></div>`);
    const others = ws.filter((w) => !String(w.text).includes('示例/演示数据'));
    if (others.length) out.push(`<div class="banner info">${icon('info')}<div>${others.slice(0, 2).map((w) => esc(w.text)).join('<br>')}</div></div>`);
    return out.join('');
  }
  function renderOverview(data) {
    const p = data.project, s = data.sample, sal = data.salary, os = data.official_summary;
    if (s.jobs === 0) { setContent(projectEmptyHtml(p)); return; }
    const rules = data.rules || {};
    const otherWarnings = (data.warnings || []).filter((w) => !String(w.text).includes('示例/演示数据'));
    const html = `<section class="view">
      <div class="view-head">
        <div>
          <div class="eyebrow">岗位调研 · 总览</div>
          <h1 class="view-title">${esc(p.name)}</h1>
          <p class="view-sub">把分散的岗位样本和公司官网放在同一张调研桌上。当前范围：<b>${esc(p.keyword)} · ${esc(p.city)}</b>，岗位数据来源：${esc(s.source || '岗位导入')}。</p>
        </div>
        <div class="head-actions">
          <button type="button" class="btn btn-ghost btn-sm" data-action="reload-overview">${icon('refresh')}刷新数据</button>
        </div>
      </div>
      ${warningsBannerHtml(data)}
      <div class="kpi-grid">
        <div class="kpi-card primary">
          <div class="kpi-label">${icon('briefcase')}去重岗位样本</div>
          <div class="kpi-value">${fmtNum(s.jobs, 0)}<span class="kpi-unit">条</span></div>
          <div class="kpi-foot">核心命中 <b>${fmtNum(s.core, 0)}</b> 条 · 相关命中 <b>${fmtNum(s.related, 0)}</b> 条</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${icon('building')}招聘公司</div>
          <div class="kpi-value">${fmtNum(s.companies, 0)}<span class="kpi-unit">家</span></div>
          <div class="kpi-foot">${s.anonymous_jobs ? `已披露雇主的公司 · 另有 ${fmtNum(s.anonymous_jobs, 0)} 条匿名/猎头岗位` : '按归一化公司名归并 · 仅限本次样本'}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${icon('target')}月薪中点中位数</div>
          <div class="kpi-value">${sal.median_k !== null && sal.median_k !== undefined ? fmtNum(sal.median_k, 2) : '—'}<span class="kpi-unit">K</span></div>
          <div class="kpi-foot">有效样本 <b>n=${fmtNum(sal.n, 0)}</b> · 覆盖率 ${fmtPct(sal.coverage)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${icon('globe')}官网相关在招岗位</div>
          <div class="kpi-value">${fmtNum(os.matched_jobs_total, 0)}<span class="kpi-unit">条</span></div>
          <div class="kpi-foot">已读取 <b>${os.readable + os.no_match}</b> 家官网 · 其中 <b>${os.readable}</b> 家有匹配</div>
        </div>
      </div>
      <div class="grid">
        <div class="span-7">
          <div class="card">
            <div class="card-head"><div><div class="card-title">细分方向分布</div><div class="card-sub">按岗位标题归类。点击任一方向，查看对应岗位样本。</div></div><button class="card-link" type="button" data-nav="jobs">查看全部岗位 →</button></div>
            ${barsHtml(data.roles, { roleFilter: true })}
          </div>
        </div>
        <div class="span-5 stack">
          <div class="card">
            <div class="card-head"><div><div class="card-title">高频技能</div><div class="card-sub">来自岗位技能标签；点击一个技能可检索相关岗位。</div></div></div>
            ${skillCloudHtml(data.skills, 15)}
            <div class="legend-note">技能计数为“至少一个字段提及该技能”的岗位数，同一岗位不重复计权；占总样本 ${fmtNum(s.skills_coverage, 1)}%。</div>
          </div>
          <div class="card">
        <div class="card-head"><div><div class="card-title">官网招聘核验</div><div class="card-sub">公司官网与官方招聘系统的公开在招信息，独立于岗位样本。</div></div><button class="card-link" type="button" data-nav="official">查看核验明细 →</button></div>
            <div class="official-overview">
              <div class="mini-stat"><div class="num green">${os.readable + os.no_match}</div><div class="lbl">官网已读取公司</div></div>
              <div class="mini-stat"><div class="num green">${os.readable}</div><div class="lbl">匹配到相关在招</div></div>
              <div class="mini-stat"><div class="num">${os.entry_found}</div><div class="lbl">入口已确认 · 待适配</div></div>
              <div class="mini-stat"><div class="num">${os.unregistered}</div><div class="lbl">未登记入口</div></div>
            </div>
            <div class="info-list">
              <div class="info-row"><span class="dot"></span><span>已适配：腾讯招聘官方公开接口、Moka 官方招聘系统（极米科技等）。</span></div>
              <div class="info-row"><span class="dot"></span><span>官网岗位数只计目标城市、软件研发相关方向；未适配入口不生成岗位数。</span></div>
            </div>
          </div>
        </div>
        <div class="span-6">
          <div class="card">
            <div class="card-head"><div><div class="card-title">薪资区间分布</div><div class="card-sub">按可可靠解析的月薪区间中点分组；面议与无法解析样本不计入。</div></div></div>
            ${barsHtml(data.salary_distribution.bands.map((b) => ({ ...b, percentage: b.percentage })), { compact: false })}
            <div class="legend-note">可解析月薪样本 ${data.salary_distribution.known} 条；另有 ${data.salary_distribution.unknown} 条未提供、面议或无法可靠换算。${sal.p25_k !== null ? `P25–P75：${fmtK(sal.p25_k)} – ${fmtK(sal.p75_k)}。` : ''}</div>
          </div>
        </div>
        <div class="span-6">
          <div class="card">
            <div class="card-head"><div><div class="card-title">经验与学历门槛</div><div class="card-sub">这些是岗位公开写出的要求；缺失值归入“未注明”。</div></div></div>
            <div class="detail-two-col">
              <div><div class="detail-sub-title">经验要求</div>${barsHtml(data.experiences.slice(0, 6), { compact: true })}</div>
              <div><div class="detail-sub-title">学历要求</div>${barsHtml(data.degrees.slice(0, 6), { compact: true })}</div>
            </div>
          </div>
        </div>
        <div class="span-12">
          <div class="card">
            <div class="card-head"><div><div class="card-title">招聘公司 Top ${Math.min(8, data.top_companies.length)}</div><div class="card-sub">按本次样本内的岗位数排序，点击公司查看公司画像与官网核验。</div></div><button class="card-link" type="button" data-nav="companies">查看全部公司 →</button></div>
            ${companyMiniListHtml(data.top_companies)}
          </div>
        </div>
        <div class="span-12">
          <div class="card">
            <div class="card-head"><div><div class="card-title">口径与提醒</div><div class="card-sub">读数字前，先读口径。这是一份样本调研，不是平台全量数据。</div></div></div>
            <div class="detail-two-col">
              <div>
                <div class="detail-sub-title">四个固定口径</div>
                <div class="info-list" style="margin-top:0">
                  <div class="info-row"><span class="dot"></span><span>${esc(rules.count || '')}</span></div>
                  <div class="info-row"><span class="dot"></span><span>${esc(rules.core || '')}</span></div>
                  <div class="info-row"><span class="dot"></span><span>${esc(rules.salary || '')}</span></div>
                  <div class="info-row"><span class="dot"></span><span>${esc(rules.official || '')}</span></div>
                </div>
              </div>
              <div>
                <div class="detail-sub-title">当前样本提醒</div>
                ${otherWarnings.length ? `<div class="info-list" style="margin-top:0">${otherWarnings.map((w) => `<div class="info-row"><span class="dot"></span><span>${esc(w.text)}</span></div>`).join('')}</div>` : '<div class="small-muted">暂无明显数据质量警告。</div>'}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>`;
    setContent(html);
  }

  // ---------------------------------------------------------------------------
  // 岗位样本视图
  // ---------------------------------------------------------------------------
  function filterOptions(list, current, allLabel = '全部') {
    return `<option value="">${allLabel}</option>` + list.map((x) => `<option value="${esc(x.value ?? x.label ?? x)}" ${String(current) === String(x.value ?? x.label ?? x) ? 'selected' : ''}>${esc(x.label ?? x)}${x.count !== undefined ? `（${x.count}）` : ''}</option>`).join('');
  }
  function renderJobsViewShell(o) {
    const f = state.jobs.filters;
    const facets = o.facets;
    const html = `<section class="view">
      <div class="view-head">
        <div><div class="eyebrow">岗位样本 · ${esc(o.project.keyword)} · ${esc(o.project.city)}</div><h1 class="view-title">岗位样本</h1><p class="view-sub">共导入 <b>${fmtNum(o.sample.jobs, 0)}</b> 条去重岗位。可按关键词、公司、细分方向、命中类型、经验、学历和薪资区间组合筛选；每条都保留原始岗位链接。</p></div>
        <div class="head-actions"><button type="button" class="btn btn-ghost btn-sm" data-action="open-import">${icon('upload')}再导入</button></div>
      </div>
      <div class="card filter-card">
        <div class="filter-grid">
          <div class="field"><label for="jobSearchInput">搜索岗位 / 公司 / 技能</label><input id="jobSearchInput" class="input" type="search" placeholder="例如：Java、测试、产品……" value="${esc(f.q)}" autocomplete="off"></div>
          <div class="field"><label for="filterCompany">公司</label><select id="filterCompany" class="select" data-job-filter="company">${filterOptions(facets.companies, f.company, '全部公司')}</select></div>
          <div class="field"><label for="filterRole">细分方向</label><select id="filterRole" class="select" data-job-filter="role">${filterOptions(facets.roles, f.role, '全部方向')}</select></div>
          <div class="field"><label for="filterHit">命中类型</label><select id="filterHit" class="select" data-job-filter="hit"><option value="">全部</option><option value="core" ${f.hit === 'core' ? 'selected' : ''}>核心命中（${facets.hits.core}）</option><option value="related" ${f.hit === 'related' ? 'selected' : ''}>相关命中（${facets.hits.related}）</option></select></div>
          <div class="field"><label for="filterExperience">经验要求</label><select id="filterExperience" class="select" data-job-filter="experience">${filterOptions(facets.experiences, f.experience, '全部经验')}</select></div>
          <div class="field"><label for="filterDegree">学历要求</label><select id="filterDegree" class="select" data-job-filter="degree">${filterOptions(facets.degrees, f.degree, '全部学历')}</select></div>
          <div class="field"><label for="filterSalary">月薪区间（中点）</label><select id="filterSalary" class="select" data-job-filter="salary_band">${filterOptions(facets.salary_bands.map((b) => ({ value: b, label: b })), f.salary_band, '全部薪资')}</select></div>
        </div>
        <div class="filter-actions"><div class="active-filters" id="activeFilters"></div><button type="button" class="btn btn-ghost btn-sm" data-action="jobs-clear">${icon('x')}清空筛选</button></div>
      </div>
      <div id="jobsResults"></div>
    </section>`;
    setContent(html);
    bindJobFilters();
  }
  function bindJobFilters() {
    const q = $('#jobSearchInput');
    if (q) {
      const run = debounce((val) => { state.jobs.filters.q = val; state.jobs.offset = 0; void loadJobs(); }, 320);
      q.addEventListener('input', (e) => run(e.target.value));
    }
    $$('[data-job-filter]').forEach((el) => {
      el.addEventListener('change', () => { state.jobs.filters[el.dataset.jobFilter] = el.value; state.jobs.offset = 0; void loadJobs(); });
    });
  }
  async function showJobsView(token) {
    const o = await ensureOverview();
    if (token !== state.viewToken) return;
    renderJobsViewShell(o);
    await loadJobs();
  }
  async function loadJobs() {
    if (!state.activeProjectId) return;
    const reqId = ++state.jobs.requestId;
    state.jobs.loading = true;
    updateActiveFilters();
    const params = new URLSearchParams();
    Object.entries(state.jobs.filters).forEach(([k, v]) => { if (v) params.set(k, v); });
    params.set('limit', String(state.jobs.limit)); params.set('offset', String(state.jobs.offset)); params.set('sort', state.jobs.sort);
    try {
      const res = await api(`/api/projects/${encodeURIComponent(state.activeProjectId)}/jobs?${params.toString()}`);
      if (reqId !== state.jobs.requestId) return;
      state.jobs.items = res.items; state.jobs.total = res.total; state.jobs.offset = res.offset; state.jobs.loading = false;
      updateJobsResults();
    } catch (e) {
      if (reqId !== state.jobs.requestId) return;
      state.jobs.loading = false;
      const el = $('#jobsResults'); if (el) el.innerHTML = `<div class="result-empty"><strong>岗位读取失败</strong>${esc(e.message)}</div>`;
    }
  }
  function filterLabelFor(key, value) {
    if (key === 'company') { const c = state.overview?.facets?.companies?.find((x) => x.value === value); return `公司：${c ? c.label : value}`; }
    const names = { q: '搜索', role: '方向', hit: '命中', experience: '经验', degree: '学历', salary_band: '月薪' };
    if (key === 'hit') return `命中：${HIT[value] || value}`;
    return `${names[key] || key}：${value}`;
  }
  function updateActiveFilters() {
    const box = $('#activeFilters');
    if (!box) return;
    const entries = Object.entries(state.jobs.filters).filter(([, v]) => v);
    box.innerHTML = entries.length
      ? entries.map(([k, v]) => `<button type="button" class="filter-chip" data-action="remove-job-filter" data-key="${esc(k)}">${esc(filterLabelFor(k, v))}<span class="x">×</span></button>`).join('')
      : '<span class="small-muted">还没有筛选条件；可点击上方下拉框或直接搜索。</span>';
  }
  function jobCardHtml(j) {
    const sal = j.salary_raw || '薪资未注明';
    const desc = snippet(j.description, 190);
    const skills = j.skills || [];
    const extraSkills = skills.length > 8 ? `<span class="job-skill">+${skills.length - 8}</span>` : '';
    const url = safeUrl(j.source_url);
    const origin = j.is_demo
      ? `<span class="job-origin disabled">示例链接</span>`
      : (url ? `<a class="job-origin" href="${esc(url)}" target="_blank" rel="noopener noreferrer">查看原文 ${icon('external')}</a>` : '<span class="job-origin disabled">原文链接未提供</span>');
    const canExpand = (j.description || '').length > 140;
    return `<article class="job-card" data-job-card="${esc(j.id)}">
      <div class="job-head">
        <div class="job-title-wrap">
          <h3 class="job-title">${esc(j.title)}</h3>
          <div class="job-company-line"><span>${esc(j.company)}</span>${j.industry && j.industry !== '未注明' ? `<span class="sep">·</span><span>${esc(j.industry)}</span>` : ''}${j.company_scale && j.company_scale !== '未注明' ? `<span class="sep">·</span><span>${esc(j.company_scale)}</span>` : ''}</div>
        </div>
        <div class="job-salary">${esc(sal)}${j.salary_mid_k !== null && j.salary_mid_k !== undefined ? `<small>月薪中点约 ${fmtK(j.salary_mid_k)}</small>` : ''}</div>
      </div>
      <div class="job-tags">
        <span class="status-badge ${j.hit_type === 'core' ? 'core' : 'related'}">${HIT[j.hit_type] || '岗位'}</span>
        ${j.is_demo ? '<span class="status-badge demo">示例</span>' : ''}
        <span class="chip outline">${esc(SOURCE_LABELS[j.source] || j.source || '渠道未注明')}</span>
        <span class="chip soft">${esc(j.role || '未分类')}</span>
        <span class="chip outline">${esc(j.experience || '经验未注明')}</span>
        <span class="chip outline">${esc(j.degree || '学历未注明')}</span>
        <span class="chip outline">${esc(j.location || j.city || '地点未注明')}</span>
      </div>
      <p class="job-desc clamped">${esc(desc || '暂无职位描述。')}</p>
      <div class="job-desc-full" hidden>${esc(j.description || '暂无职位描述。')}${(j.welfare && j.welfare.length) ? `\n\n福利标签：${esc(j.welfare.join('、'))}` : ''}</div>
      <div class="job-foot">
        <div class="job-skills">${skills.slice(0, 8).map((s) => `<span class="job-skill">${esc(s)}</span>`).join('')}${extraSkills}</div>
        <div class="job-links">
          ${canExpand ? `<button type="button" class="job-link-btn" data-action="toggle-job-desc" data-job-id="${esc(j.id)}">展开描述</button>` : ''}
          ${origin}
          <span class="small-muted" title="求职舱数据中的最近可见时间">最近见 ${fmtDate(j.source_last_seen)}</span>
        </div>
      </div>
    </article>`;
  }
  function updateJobsResults() {
    const wrap = $('#jobsResults');
    if (!wrap) return;
    const total = state.jobs.total, offset = state.jobs.offset, limit = state.jobs.limit;
    const active = Object.values(state.jobs.filters).filter(Boolean).length;
    const summary = active ? `筛选后 <b>${fmtNum(total, 0)}</b> 条岗位` : `全部 <b>${fmtNum(total, 0)}</b> 条岗位样本`;
    let inner = `<div class="results-top"><div class="results-count">${summary}${state.jobs.loading ? ' · 正在更新…' : ''}</div><div class="small-muted">排序：最近可见优先</div></div>`;
    if (!state.jobs.items.length) {
      inner += `<div class="result-empty"><strong>没有符合条件的岗位</strong>试试放宽筛选条件，或清空筛选重新查看全部样本。</div>`;
    } else {
      inner += `<div class="jobs-list">${state.jobs.items.map(jobCardHtml).join('')}</div>`;
      const totalPages = Math.max(1, Math.ceil(total / limit));
      const page = Math.floor(offset / limit) + 1;
      if (total > limit) {
        inner += `<div class="pagination">
          <button type="button" class="page-btn" data-action="jobs-page" data-offset="${Math.max(0, offset - limit)}" ${offset <= 0 ? 'disabled' : ''}>${icon('chevronLeft')}上一页</button>
          <span class="page-info">${page} / ${totalPages}</span>
          <button type="button" class="page-btn" data-action="jobs-page" data-offset="${offset + limit}" ${offset + limit >= total ? 'disabled' : ''}>下一页${icon('chevronRight')}</button>
        </div>`;
      }
    }
    wrap.innerHTML = inner;
    hydrateIcons(wrap);
    updateActiveFilters();
  }

  // ---------------------------------------------------------------------------
  // AI 调研助手：自然语言 → 拆词 → 各平台中英文搜索计划
  // ---------------------------------------------------------------------------
  const ASSISTANT_EXAMPLES = [
    '帮我在成都找 20K 以上的 AI 全栈岗位，最好外企或官网直招',
    'Java 后端，3-5 年，成都，本科',
    'AI Agent 开发，中英文岗位都想看',
    '成都前端开发，20K以上',
    '测试开发，成都',
  ];
  function assistantResultHtml(r) {
    const intent = r.intent || {};
    const tokensHtml = (r.tokens || []).map((t) => `<span class="chip core">${esc(t)}</span>`).join('');
    const matchedHtml = (r.matched || []).map((c) => `<div class="card" style="padding:12px;box-shadow:none;border:1px solid #e3e8e6">
        <strong>${esc(c.label)}</strong> <span class="small-muted">${esc(c.role_family || '')}</span>
        <div class="small-muted" style="margin-top:6px">${esc(c.note || '')}</div>
      </div>`).join('');
    const platformsHtml = (r.platforms || []).map((p) => `<div class="card" style="padding:14px;box-shadow:none;border:1px solid #e3e8e6">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><strong>${esc(p.label)}</strong><span class="chip outline">${p.language === 'zh' ? '中文搜索词' : '英文搜索词'}</span></div>
        <div class="chips" style="gap:6px">${(p.queries || []).map((q) => `<span class="chip soft">${esc(q)}</span>`).join('')}</div>
        <div class="small-muted" style="margin-top:8px">${esc(p.note || '')}</div>
      </div>`).join('');
    const includeChips = (r.include_signals || []).map((t) => `<span class="chip green">${esc(t)}</span>`).join('');
    const excludeChips = (r.exclude_signals || []).map((t) => `<span class="chip outline">${esc(t)}</span>`).join('');
    const stepsHtml = (r.steps || []).map((s) => `<li style="margin-bottom:6px"><strong>${esc(s.title)}</strong>：${esc(s.detail)}</li>`).join('');
    const notesHtml = (r.notes || []).map((n) => `<li>${esc(n)}</li>`).join('');
    const intentChips = [
      intent.city ? `<span class="chip green">城市：${esc(intent.city)}</span>` : '',
      intent.salary_floor_k !== null && intent.salary_floor_k !== undefined ? `<span class="chip green">薪资下限：${esc(intent.salary_floor_k)}K</span>` : '',
      ...(intent.preferences || []).map((p) => `<span class="chip soft">${esc(p)}</span>`),
      ...(intent.seniority || []).map((p) => `<span class="chip outline">${esc(p)}</span>`),
    ].filter(Boolean).join('');
    return `<div class="card" style="padding:20px;margin-bottom:16px">
      <div style="display:flex;justify-content:space-between;gap:14px;align-items:flex-start;flex-wrap:wrap">
        <div><div class="eyebrow">AI 调研计划</div><div style="font-size:15px;line-height:1.7;margin-top:4px">${esc(r.summary || '')}</div></div>
        <div><span class="chip outline">${esc(r.provider_label || '本地规划器')}</span><span class="chip outline">${esc(r.coverage_label || '')}</span></div>
      </div>
      ${intentChips ? `<div class="chips" style="gap:6px;margin-top:12px">${intentChips}</div>` : ''}
      <div class="detail-section-title" style="margin-top:18px">拆出的关键词</div>
      <div class="chips" style="gap:6px">${tokensHtml || '<span class="small-muted">无</span>'}</div>
      <div class="detail-section-title" style="margin-top:16px">识别到的岗位方向</div>
      ${matchedHtml ? `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px">${matchedHtml}</div>` : '<div class="small-muted">词典尚未覆盖这个关键词，当前按原词搜索，未自动翻译或扩展。</div>'}
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-top:18px">
        <div class="detail-section-title" style="margin:0">各平台建议搜索词</div>
        <button type="button" class="btn btn-ghost btn-sm" id="assistantCopyBtn">${icon('file')}复制全部搜索词</button>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px;margin-top:10px">${platformsHtml}</div>
      <div class="detail-section-title" style="margin-top:18px">标题过滤建议</div>
      <div class="small-muted" style="margin-bottom:5px">建议保留的信号（人工核对标题）：</div>
      <div class="chips" style="gap:6px">${includeChips || '<span class="small-muted">未提供</span>'}</div>
      ${excludeChips ? `<div class="small-muted" style="margin:10px 0 5px">建议排除的噪声：</div><div class="chips" style="gap:6px">${excludeChips}</div>` : ''}
      <div class="detail-section-title" style="margin-top:18px">下一步执行步骤</div>
      <ol style="padding-left:20px;margin:0;line-height:1.7">${stepsHtml}</ol>
      <div class="small-muted" style="margin-top:14px;line-height:1.65"><strong>说明：</strong><ul style="margin:4px 0 0;padding-left:18px">${notesHtml}</ul></div>
    </div>`;
  }
  function renderAssistantView() {
    const r = state.assistantResult;
    const examplesHtml = ASSISTANT_EXAMPLES.map((q) => `<button type="button" class="chip outline" style="cursor:pointer;border:1px solid #d9e3df;margin:0 6px 6px 0" data-assistant-example="${esc(q)}">${esc(q)}</button>`).join('');
    const errorHtml = state.assistantError ? `<div class="banner warn" style="margin-bottom:12px">${icon('alert')}<div>${esc(state.assistantError)}</div></div>` : '';
    let body = '';
    if (state.assistantLoading) body = loadingPanel('AI 正在拆词并生成中英文检索计划…');
    else if (r) body = assistantResultHtml(r);
    else body = `<div class="card" style="padding:18px;box-shadow:none;border:1px dashed #cfdcd6"><div class="detail-section-title">你可以这样问</div><div class="chips" style="gap:4px">${examplesHtml}</div></div>`;
    setContent(`<section class="view">
      <div class="view-head">
        <div><div class="eyebrow">AI Job Research Copilot · 本地优先</div><h1 class="view-title">AI 调研助手</h1>
          <p class="view-sub">说一句你的岗位需求：城市、方向、薪资、偏好不限。助手会把需求拆成关键词，给出 <b>BOSS / 猎聘 / 脉脉中文搜索词</b> 与 <b>领英英文搜索词</b>，并规划后续导入、分析与报告步骤。</p></div>
      </div>
      <div class="card" style="padding:18px;margin-bottom:16px">
        <form id="assistantForm" style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
          <input id="assistantInput" class="input" type="text" maxlength="300" style="flex:1;min-width:260px" placeholder="例如：帮我在成都找 20K 以上的 AI 全栈岗位，最好外企或官网直招" value="${esc(state.assistantQuery)}" autocomplete="off">
          <button type="submit" class="btn btn-primary">${icon('spark')}生成调研计划</button>
        </form>
        <div class="small-muted" style="margin-top:10px">默认使用本地词典/规则规划，不联网、不需要 API Key；管理员配置 OpenAI 兼容模型后可自动增强。助手只做规划，不会自动投递或绕过平台登录/验证码。</div>
        <div class="chips" style="gap:4px;margin-top:10px">${examplesHtml}</div>
      </div>
      ${errorHtml}
      <div id="assistantResult">${body}</div>
    </section>`);
    const form = $('#assistantForm');
    if (form) form.addEventListener('submit', (e) => {
      e.preventDefault();
      const q = ($('#assistantInput') && $('#assistantInput').value) || '';
      void runAssistantPlan(q);
    });
    $$('[data-assistant-example]').forEach((el) => el.addEventListener('click', () => {
      const q = el.dataset.assistantExample || '';
      const input = $('#assistantInput'); if (input) input.value = q;
      void runAssistantPlan(q);
    }));
    const copyBtn = $('#assistantCopyBtn');
    if (copyBtn && r) copyBtn.addEventListener('click', async () => {
      const text = (r.platforms || []).map((p) => `${p.label}：${(p.queries || []).join('；')}`).join('\n');
      try { await navigator.clipboard.writeText(text); showToast('搜索词已复制到剪贴板。', 'success', 2400); }
      catch (e) { showToast('复制失败，请手动选择搜索词。', 'error', 2400); }
    });
  }
  async function runAssistantPlan(q) {
    q = (q || '').trim(); state.assistantQuery = q;
    if (!q) { state.assistantError = '请先输入你的岗位需求。'; state.assistantResult = null; renderAssistantView(); return; }
    state.assistantLoading = true; state.assistantError = '';
    renderAssistantView();
    try {
      state.assistantResult = await api(`/api/assistant/plan?q=${encodeURIComponent(q)}`);
    } catch (e) {
      state.assistantError = e.message || '规划失败，请稍后再试。';
      state.assistantResult = null;
    }
    state.assistantLoading = false;
    renderAssistantView();
  }

  // ---------------------------------------------------------------------------
  // 公司分析视图
  // ---------------------------------------------------------------------------
  function findOfficialSource(norm) {
    return (state.official && state.official.sources || []).find((s) => s.company_norm === norm) || null;
  }
  async function showCompaniesToken(token) {
    const pid = state.activeProjectId;
    const [comp, off] = await Promise.all([
      api(`/api/projects/${encodeURIComponent(pid)}/companies`),
      api(`/api/projects/${encodeURIComponent(pid)}/official`),
    ]);
    if (token !== state.viewToken) return;
    state.companies = comp.items || []; state.official = off;
    if (!state.companies.length) { setContent(projectEmptyHtml(state.overview?.project || activeProject())); return; }
    if (!state.selectedCompany || !state.companies.some((c) => c.company_norm === state.selectedCompany)) state.selectedCompany = state.companies[0].company_norm;
    let jobsRes = null;
    try { jobsRes = await api(`/api/projects/${encodeURIComponent(pid)}/jobs?company=${encodeURIComponent(state.selectedCompany)}&limit=8&sort=recent`); } catch (e) { jobsRes = { items: [], total: 0 }; }
    if (token !== state.viewToken) return;
    state.companyJobs = jobsRes;
    renderCompaniesView();
  }
  function filteredCompanies() {
    const q = state.companyQuery.trim().toLowerCase();
    return (state.companies || []).filter((c) => {
      const f = state.companyFilter || 'all';
      if (f === 'foreign' && !c.is_foreign_related) return false;
      if (f === 'domestic' && c.ownership_group !== 'domestic') return false;
      if (f === 'unknown' && c.ownership_group !== 'unknown') return false;
      if (f === 'official' && !c.careers_url) return false;
      if (f === 'reviewed' && !(c.review_summary || '').trim()) return false;
      if (!q) return true;
      return c.company.toLowerCase().includes(q) || (c.industries || []).some((i) => i.toLowerCase().includes(q)) || (c.top_roles || []).some((r) => r.label.toLowerCase().includes(q)) || (c.ownership_label || '').toLowerCase().includes(q);
    });
  }
  function companyFilterButtonsHtml() {
    const list = state.companies || [];
    const defs = [
      ['all', '全部', list.length],
      ['foreign', '外企/合资', list.filter((c) => c.is_foreign_related).length],
      ['domestic', '国内企业', list.filter((c) => c.ownership_group === 'domestic').length],
      ['unknown', '待核实', list.filter((c) => c.ownership_group === 'unknown').length],
      ['official', '有官网入口', list.filter((c) => c.careers_url).length],
      ['reviewed', '有网评摘要', list.filter((c) => (c.review_summary || '').trim()).length],
    ];
    return defs.map(([k, label, n]) => `<button type="button" class="chip ${state.companyFilter === k ? 'core' : 'outline'}" data-action="company-filter" data-filter="${k}" style="cursor:pointer;border:1px solid transparent">${label} ${n}</button>`).join('');
  }
  function companyListItemsHtml() {
    const list = filteredCompanies();
    if (!list.length) return '<div class="small-muted" style="padding:16px 8px">没有匹配的公司。</div>';
    return list.map((c) => `<button type="button" class="company-list-item ${c.company_norm === state.selectedCompany ? 'active' : ''}" data-action="company-select" data-company-norm="${esc(c.company_norm)}">
      <span class="company-rank">${c.rank}</span>
      <span class="company-list-info"><span class="company-list-name">${esc(c.company)} <span class="chip outline" style="font-size:10px;padding:1px 5px;vertical-align:middle">${esc(c.ownership_label || '待核实')}</span></span><span class="company-list-sub">${esc(c.experience_top)} · ${esc(c.degree_top)} · ${esc((c.top_roles[0] || {}).label || '暂无方向')}${c.careers_url ? ' · 官网入口' : ''}${(c.review_summary || '').trim() ? ' · 有网评' : ''}</span></span>
      <span class="company-list-count">${c.job_count} 条</span>
    </button>`).join('');
  }
  function renderCompaniesView() {
    const list = state.companies || [];
    const filtered = filteredCompanies();
    if (!filtered.some((c) => c.company_norm === state.selectedCompany)) state.selectedCompany = filtered.length ? filtered[0].company_norm : null;
    if (!state.companyJobs || state.companyJobs._norm !== state.selectedCompany) state.companyJobs = null;
    const html = `<section class="view">
      <div class="view-head">
        <div><div class="eyebrow">公司分析 · 从岗位样本看雇主</div><h1 class="view-title">招聘公司画像</h1><p class="view-sub">样本内共 <b>${list.length}</b> 家招聘公司。公司榜按样本岗位数排序；点击任意公司查看方向、薪资、技能、经验要求与官网核验。这里只做“发布岗位的公司”，不扩展母子公司或行业关系图谱。</p></div>
      </div>
      <div class="company-layout">
        <div class="card company-list-card">
          <div class="company-search-wrap"><input id="companySearchInput" class="input" type="search" placeholder="搜索公司、行业或方向…" value="${esc(state.companyQuery)}" autocomplete="off"></div>
          <div class="chips" style="padding:0 14px 12px;gap:6px">${companyFilterButtonsHtml()}</div>
          <div class="company-list" id="companyList">${companyListItemsHtml()}</div>
        </div>
        <div class="company-detail" id="companyDetail">${renderCompanyDetailHtml()}</div>
      </div>
    </section>`;
    setContent(html);
    const input = $('#companySearchInput');
    if (input) input.addEventListener('input', (e) => {
      state.companyQuery = e.target.value;
      const listEl = $('#companyList'); if (listEl) listEl.innerHTML = companyListItemsHtml();
    });
  }
  function officialBadgeHtml(status) { return `<span class="status-badge ${esc(status || 'unregistered')}">${esc(STATUS[status] || '未登记官方入口')}</span>`; }
  function renderCompanyDetailHtml() {
    const c = (state.companies || []).find((x) => x.company_norm === state.selectedCompany);
    if (!c) return '<div class="card"><div class="small-muted">请选择左侧公司。</div></div>';
    const source = findOfficialSource(c.company_norm);
    const jobsRes = state.companyJobs && state.companyJobs._norm === c.company_norm ? state.companyJobs : (state.companyJobs || { items: [], total: c.job_count });
    const sal = c.salary || {};
    const officialJobs = (source && source.official_jobs_matched) || [];
    const careers = safeUrl(c.careers_url);
    const site = safeUrl(c.official_site);
    const maxRole = Math.max(...(c.top_roles || []).map((r) => r.count), 1);
    const roleBars = (c.top_roles || []).length
      ? `<div class="bars">${c.top_roles.map((r) => `<div class="bar-row"><span class="bar-label">${esc(r.label)}</span><span class="bar-track"><span class="bar-fill" style="width:${Math.max(6, Math.round(r.count / maxRole * 100))}%"></span></span><span class="bar-count"><b>${r.count}</b> 条</span></div>`).join('')}</div>`
      : '<div class="small-muted">暂无方向数据。</div>';
    const officialInlineJobs = officialJobs.slice(0, 5).map((j) => {
      const u = safeUrl(j.source_url);
      return `<div class="official-job-inline"><div><div class="jobtitle">${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(j.title)}</a>` : esc(j.title)}</div><div class="jobmeta">${esc(j.location || '')}${j.published_at ? ' · 发布 ' + esc(String(j.published_at).slice(0, 10)) : ''}${j.department ? ' · ' + esc(j.department) : ''}</div></div><span class="chip green">官网匹配</span></div>`;
    }).join('');
    let officialCopy = '';
    if (source) {
      officialCopy = `<div class="official-strip-desc">${esc(source.status_detail || c.official_status_detail || '')}</div>
        ${source.query_note ? `<div class="official-query-note">检索口径：${esc(source.query_note)}${source.last_checked_at ? ' · 最近核验 ' + fmtDateTime(source.last_checked_at) : ''}</div>` : ''}
        ${officialInlineJobs}`;
    } else {
      officialCopy = `<div class="official-strip-desc">${esc(c.official_status_detail || '尚未同步官网来源。')}</div>`;
    }
    const jobRows = (jobsRes.items || []).map((j) => {
      const u = safeUrl(j.source_url);
      return `<div class="detail-job-row"><div class="detail-job-main"><div class="detail-job-title">${j.is_demo ? '' : (u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(j.title)}</a>` : esc(j.title))}${j.is_demo ? esc(j.title) : ''}</div><div class="detail-job-meta">${esc(j.role || '')} · ${esc(j.experience || '经验未注明')} · ${esc(j.degree || '学历未注明')} · 最近见 ${fmtDate(j.source_last_seen)}</div></div><div class="detail-job-salary">${esc(j.salary_raw || '薪资未注明')}</div></div>`;
    }).join('');
    const ownerClass = c.is_foreign_related ? 'green' : (c.ownership_group === 'domestic' ? 'soft' : 'outline');
    const reviewLinksHtml = (c.review_sources || []).map((s) => {
      const u = safeUrl(s.url);
      return u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(s.platform || s.title || '来源')}</a>` : '';
    }).filter(Boolean).join(' · ');
    return `<div class="card detail-hero">
        <div class="detail-head-row">
          <div><div class="section-kicker">公司画像 · 样本第 ${c.rank} 位</div><h2 class="detail-company">${esc(c.company)}</h2><div class="detail-head-meta">
            ${(c.industries || []).map((x) => `<span class="chip soft">${esc(x)}</span>`).join('')}
            ${(c.company_scales || []).map((x) => `<span class="chip outline">${esc(x)}</span>`).join('')}
            ${c.demo_count > 0 ? '<span class="chip demo">含示例数据</span>' : ''}
          </div></div>
          <div class="detail-actions">${officialBadgeHtml(c.official_status)}${careers ? `<a class="btn btn-soft btn-sm" href="${esc(careers)}" target="_blank" rel="noopener noreferrer">官方招聘入口 ${icon('external')}</a>` : ''}</div>
        </div>
        <div class="mini-kpis">
          <div class="mini-kpi"><div class="v">${fmtNum(c.job_count, 0)}</div><div class="k">样本岗位数</div></div>
          <div class="mini-kpi"><div class="v">${fmtNum(c.core_count, 0)}</div><div class="k">核心命中（标题含${esc(state.overview?.project?.keyword || '目标关键词')}）</div></div>
          <div class="mini-kpi"><div class="v">${sal.median_k !== null && sal.median_k !== undefined ? fmtNum(sal.median_k, 2) : '—'}<small>K</small></div><div class="k">月薪中点中位（n=${fmtNum(sal.n, 0)}）</div></div>
          <div class="mini-kpi"><div class="v">${c.official_matched_count !== null && c.official_matched_count !== undefined ? fmtNum(c.official_matched_count, 0) : '—'}</div><div class="k">官网相关匹配岗位</div></div>
        </div>
      </div>
      <div class="detail-section">
        <div class="detail-section-title">企业性质与公开网评</div>
        <div class="chips" style="margin-bottom:8px">
          <span class="chip ${ownerClass}">${esc(c.ownership_label || '待核实')}</span>
          ${c.ownership_group ? `<span class="chip outline">性质大类：${esc(c.ownership_group_label || '待核实')}</span>` : ''}
        </div>
        <div class="official-query-note" style="margin-bottom:14px">${esc(c.ownership_basis || '暂无企业性质依据')}${c.ownership_confidence ? `（${esc(c.ownership_confidence)}）` : ''}</div>
        <div class="detail-sub-title">公开网评摘要（主观、自选择样本，未独立核实）</div>
        <div class="official-strip-desc" style="margin-bottom:8px">${c.review_summary ? esc(c.review_summary) : '本次尚未收录该公司的公开网评摘要；不代表没有评价。'}</div>
        ${reviewLinksHtml ? `<div class="official-query-note">网评来源（点击查看原始页面）：${reviewLinksHtml}</div>` : ''}
      </div>
      <div class="detail-section">
        <div class="detail-section-title">方向、薪资与能力要求</div>
        <div class="detail-two-col">
          <div><div class="detail-sub-title">主要招聘方向</div>${roleBars}</div>
          <div>
            <div class="detail-sub-title">薪资与门槛</div>
            <div class="chips" style="margin-bottom:9px">
              <span class="chip green">月薪中位 ${fmtK(sal.median_k)}</span>
              ${sal.p25_k !== null ? `<span class="chip outline">P25–P75 ${fmtK(sal.p25_k)}–${fmtK(sal.p75_k)}</span>` : ''}
              <span class="chip outline">主要经验 ${esc(c.experience_top)}</span>
              <span class="chip outline">主要学历 ${esc(c.degree_top)}</span>
            </div>
            <div class="detail-sub-title">高频技能</div>
            <div class="chips">${(c.top_skills || []).length ? c.top_skills.map((s) => `<span class="chip soft">${esc(s.label)}（${s.count}）</span>`).join('') : '<span class="small-muted">暂无技能标签。</span>'}</div>
          </div>
        </div>
      </div>
      <div class="detail-section">
        <div class="official-strip">
          <div class="official-strip-main">
            <div class="detail-section-title" style="margin-bottom:6px">公司官网招聘核验</div>
            ${officialCopy}
          </div>
          <div class="inline-actions">
            ${careers ? `<a class="btn btn-soft btn-sm" href="${esc(careers)}" target="_blank" rel="noopener noreferrer">打开招聘入口 ${icon('external')}</a>` : ''}
            ${site ? `<a class="btn btn-ghost btn-sm" href="${esc(site)}" target="_blank" rel="noopener noreferrer">公司官网 ${icon('external')}</a>` : ''}
          </div>
        </div>
      </div>
      <div class="detail-section">
          <div class="card-head" style="margin-bottom:10px"><div><div class="detail-section-title" style="margin-bottom:2px">该公司在本次岗位样本中的岗位</div><div class="card-sub">来自各平台列表/导出的公开招聘字段；官网岗位另行列示，不混在一起。</div></div><button type="button" class="card-link" data-action="browse-company-jobs" data-company-norm="${esc(c.company_norm)}">在岗位样本中查看全部 →</button></div>
        ${jobRows ? `<div class="detail-job-list">${jobRows}</div>` : '<div class="small-muted">暂无岗位明细。</div>'}
      </div>`;
  }
  async function selectCompany(norm) {
    if (!norm || norm === state.selectedCompany) return;
    const c = (state.companies || []).find((x) => x.company_norm === norm);
    if (!c) return;
    state.selectedCompany = norm;
    $$('.company-list-item').forEach((el) => el.classList.toggle('active', el.dataset.companyNorm === norm));
    const detail = $('#companyDetail');
    if (detail) detail.innerHTML = loadingPanel('正在整理公司画像…');
    try {
      const res = await api(`/api/projects/${encodeURIComponent(state.activeProjectId)}/jobs?company=${encodeURIComponent(norm)}&limit=8&sort=recent`);
      if (state.selectedCompany !== norm) return;
      state.companyJobs = { ...res, _norm: norm };
      if (detail) { detail.innerHTML = renderCompanyDetailHtml(); hydrateIcons(detail); }
    } catch (e) {
      if (detail) detail.innerHTML = `<div class="result-empty"><strong>公司岗位读取失败</strong>${esc(e.message)}</div>`;
    }
  }

  // ---------------------------------------------------------------------------
  // 官网核验视图
  // ---------------------------------------------------------------------------
  async function showOfficialToken(token) {
    const pid = state.activeProjectId;
    const off = await api(`/api/projects/${encodeURIComponent(pid)}/official`);
    if (token !== state.viewToken) return;
    state.official = off;
    renderOfficialView();
  }
  function officialFilterCounts(summary) {
    return { all: summary.total_companies, readable: summary.readable, no_match: summary.no_match, pending: summary.pending, entry_found: summary.entry_found, error: summary.error, unregistered: summary.unregistered };
  }
  function renderOfficialView() {
    const off = state.official;
    if (!off) return;
    const s = off.summary;
    const tabs = [
      ['all', '全部'], ['readable', '有官网匹配'], ['no_match', '可读 · 暂无匹配'], ['pending', '待读取'],
      ['entry_found', '入口待适配'], ['error', '读取失败'], ['unregistered', '未登记'],
    ];
    const counts = officialFilterCounts(s);
    setContent(`<section class="view">
      <div class="view-head">
        <div><div class="eyebrow">官网核验 · 第一方招聘信息</div><h1 class="view-title">公司官网招聘核验</h1><p class="view-sub">对样本中出现的公司，核对官方招聘入口与公开在招信息。已适配的渠道会读取官方公开页面/接口；未适配的公司只登记入口，<b>不生成官网岗位数</b>。</p></div>
        <div class="head-actions"><button type="button" class="btn btn-primary" data-action="refresh-official" id="refreshOfficialBtn">${icon('refresh')}刷新官网数据</button></div>
      </div>
      <div class="official-summary">
        <div class="os-card"><div class="os-icon">${ICONS.globe}</div><div class="os-copy"><div class="os-num">${s.readable + s.no_match}</div><div class="os-lbl">已读取官网公司</div></div></div>
        <div class="os-card"><div class="os-icon">${ICONS.check}</div><div class="os-copy"><div class="os-num">${s.readable}</div><div class="os-lbl">匹配到相关在招</div></div></div>
        <div class="os-card"><div class="os-icon amber">${ICONS.link || ICONS.external}</div><div class="os-copy"><div class="os-num">${s.entry_found + s.pending}</div><div class="os-lbl">已确认入口 · 待读取/待适配</div></div></div>
        <div class="os-card"><div class="os-icon ${s.error ? 'red' : 'muted'}">${ICONS.alert}</div><div class="os-copy"><div class="os-num">${s.unregistered + s.error}</div><div class="os-lbl">未登记 / 读取失败</div></div></div>
      </div>
      <div class="banner neutral">${icon('shield')}<div>只读公开、可匿名访问的招聘页面/接口；不登录招聘系统、不投递、不绕过验证。${s.last_checked_at ? `最近成功读取官网：<b>${fmtDateTime(s.last_checked_at)}</b>。` : '尚未读取任何官网；点击右上角「刷新官网数据」开始核验。'}</div></div>
      <div class="official-toolbar">
        <div class="official-tabs">${tabs.map(([key, label]) => `<button type="button" class="tab-btn ${state.officialFilter === key ? 'active' : ''}" data-action="official-tab" data-status="${key}">${label}<span class="n">${counts[key] ?? 0}</span></button>`).join('')}</div>
        <span class="small-muted">共 ${off.sources.length} 家公司 · 单独列示，不与岗位样本相加</span>
      </div>
      <div id="officialList" class="official-list">${officialListHtml()}</div>
    </section>`);
  }
  function officialListHtml() {
    const off = state.official;
    if (!off) return '';
    const list = state.officialFilter === 'all' ? off.sources : off.sources.filter((s) => s.status === state.officialFilter);
    if (!list.length) return `<div class="result-empty"><strong>这个筛选下没有公司</strong>试试切换到“全部”。</div>`;
    return list.map((s) => {
      const meta = (s.meta && typeof s.meta === 'object') ? s.meta : {};
      const careers = safeUrl(s.careers_url), site = safeUrl(s.official_site);
      const adapterLabel = s.adapter === 'tencent' ? '腾讯招聘 · 官方公开检索接口' : (s.adapter === 'moka' ? 'Moka · 官方招聘系统' : (s.adapter ? s.adapter : '仅登记入口 · 不自动读取'));
      const hasCounts = ['readable', 'no_match'].includes(s.status) && s.reported_total !== null && s.reported_total !== undefined;
      const stats = hasCounts ? `<div class="official-stats">
          <span class="stat-pill"><b>${fmtNum(s.reported_total, 0)}</b>${meta.query_mode === 'full_board' ? '官网在招总数' : '官网检索总数'}</span>
          <span class="stat-pill"><b>${fmtNum(s.city_count, 0)}</b>${esc(off.project.city)}岗位</span>
          <span class="stat-pill"><b>${fmtNum(s.matched_count, 0)}</b>相关匹配</span>
          ${s.fetched_count !== null && s.fetched_count !== undefined ? `<span class="stat-pill"><b>${fmtNum(s.fetched_count, 0)}</b>读取条目</span>` : ''}
        </div>` : '';
      const jobs = (s.official_jobs_matched || []).map((j) => {
        const u = safeUrl(j.source_url);
        const details = [j.department, j.job_category, j.employment_type, j.published_at ? '发布 ' + String(j.published_at).slice(0, 10) : ''].filter(Boolean).join(' · ');
        return `<div class="official-job-row"><div><a class="job-title-link" ${u ? `href="${esc(u)}" target="_blank" rel="noopener noreferrer"` : ''}>${esc(j.title)} ${u ? icon('external') : ''}</a><div class="job-meta">${esc(j.location || '')}${details ? ' · ' + esc(details) : ''}${j.match_reason ? ' · 匹配：' + esc(j.match_reason) : ''}</div></div><div class="job-side">${u ? '查看官网岗位 →' : ''}</div></div>`;
      }).join('');
      let body = '';
      if (s.status === 'entry_found') body = `<div class="official-desc">${esc(s.status_detail || '已确认官方招聘入口，自动读取待适配。')} 当前只保留入口链接，不生成官网岗位数。</div>`;
      else if (s.status === 'unregistered') body = `<div class="official-desc">${esc(s.status_detail || '未登记官方招聘入口。')} 不代表公司不招；建议直接搜索公司官网的“加入我们 / 招聘”页面核对。</div>`;
      else if (s.status === 'pending') body = `<div class="official-desc">${esc(s.status_detail || '已登记公开适配器，尚未读取。')} 点击右上角「刷新官网数据」后读取；若接口变化会标为读取失败，不会猜测数据。</div>`;
      else if (s.status === 'error') body = `<div class="official-desc">已登记入口，但本次自动读取未成功。仍可打开官方招聘入口人工查看；本次不给出官网岗位数。</div><div class="official-error-line">${esc(s.error || '读取失败')}</div>`;
      else body = `<div class="official-desc">${esc(s.status_detail || '')}</div>${stats}${jobs ? `<div class="official-job-list">${jobs}</div>` : (s.status === 'no_match' ? '<div class="official-query-note">本次未检索到目标城市的软件研发相关在招岗位；请直接打开官方入口核对最新岗位。</div>' : '')}`;
      return `<article class="official-card">
        <div class="official-card-head">
          <div><h3 class="official-company">${esc(s.company_name)}</h3><div class="official-head-meta">${officialBadgeHtml(s.status)}<span class="chip outline">${esc(adapterLabel)}</span>${s.last_checked_at ? `<span class="small-muted">核验于 ${fmtDateTime(s.last_checked_at)}</span>` : ''}</div></div>
          <div class="inline-actions">${careers ? `<a class="btn btn-soft btn-sm" href="${esc(careers)}" target="_blank" rel="noopener noreferrer">官方招聘入口 ${icon('external')}</a>` : ''}${site ? `<a class="btn btn-ghost btn-sm" href="${esc(site)}" target="_blank" rel="noopener noreferrer">公司官网 ${icon('external')}</a>` : ''}</div>
        </div>
        ${body}
        ${s.query_note ? `<div class="official-query-note">检索口径：${esc(s.query_note)}</div>` : ''}
      </article>`;
    }).join('');
  }
  async function refreshOfficial(btn) {
    if (!state.activeProjectId) return;
    if (btn) { btn.disabled = true; btn.dataset.original = btn.innerHTML; btn.innerHTML = `<span class="spinner light"></span>正在读取公开官网…`; }
    try {
      const res = await api(`/api/projects/${encodeURIComponent(state.activeProjectId)}/official/refresh`, { method: 'POST', body: {} });
      const good = (res.summary && (res.summary.readable || 0) + (res.summary.no_match || 0)) || 0;
      const errs = (res.summary && res.summary.error) || 0;
      if (!res.attempts) showToast('当前项目没有已适配的官网来源。先确认公司名匹配到腾讯或极米等已登记入口。', 'info', 5500);
      else showToast(`官网刷新完成：${good} 家成功读取${errs ? `，${errs} 家读取失败` : ''}。`, errs ? 'warn' : 'success', 5000);
      invalidateData(); resetJobState();
      state.view = 'official';
      await showView('official');
      if (good === 0 && res.attempts && btn) showToast('如果官网接口拒绝访问或页面改版，会如实标记为读取失败，不会猜测数字。', 'info', 5000);
    } catch (e) {
      showToast(e.message || '刷新官网失败', 'error', 5200);
      if (btn) { btn.disabled = false; btn.innerHTML = btn.dataset.original || `${icon('refresh')}刷新官网数据`; hydrateIcons(btn); }
    }
  }

  // ---------------------------------------------------------------------------
  // 导入 / 项目 / 导出 模态框
  // ---------------------------------------------------------------------------
  function openModal(html) {
    const root = $('#modalRoot');
    root.innerHTML = `<div class="modal-backdrop"><div class="modal" role="dialog" aria-modal="true">${html}</div></div>`;
    document.body.style.overflow = 'hidden';
    state.modalOpen = true;
    hydrateIcons(root);
  }
  function closeModal() {
    $('#modalRoot').innerHTML = '';
    document.body.style.overflow = '';
    state.modalOpen = false; state.pendingImport = null;
  }
  function importDropzoneHtml() {
    const pi = state.pendingImport;
    if (!pi) {
      return `<label class="dropzone" id="dropzone" for="importFileInput">
        <input id="importFileInput" type="file" accept=".json,application/json">
        <div class="dropzone-icon">${ICONS.upload}</div>
        <div class="dropzone-title">点击选择，或把岗位 JSON（求职舱/多平台导出）拖到这里</div>
        <div class="dropzone-sub">只读取公开招聘字段；忽略简历、AI 匹配、投递记录与招聘者个人信息。文件仅在本机处理。</div>
      </label>`;
    }
    return `<div class="dropzone has-file" id="dropzone">
      <input id="importFileInput" type="file" accept=".json,application/json" hidden>
      <div class="dropzone-icon">${ICONS.file}</div>
      <div style="min-width:0;flex:1"><div class="file-name">${esc(pi.filename)}</div><div class="file-sub">${(pi.size / 1024).toFixed(1)} KB · 已读取，等待导入</div></div>
      <button type="button" class="file-clear" id="clearFileBtn" title="移除已选文件">${ICONS.x}</button>
    </div>`;
  }
  function openImportModal() {
    state.pendingImport = null;
    const projects = (state.meta && state.meta.projects) || [];
    const active = projects.find((p) => p.id === state.activeProjectId);
    const forceNew = !projects.length || (active && active.is_demo);
    const selected = forceNew ? '__new__' : (active ? active.id : '__new__');
    const options = projects.map((p) => `<option value="${esc(p.id)}" ${p.id === selected ? 'selected' : ''}>${esc(p.name)}${p.is_demo ? ' · 示例' : ''}</option>`).join('') + `<option value="__new__" ${selected === '__new__' ? 'selected' : ''}>＋ 新建调研项目…</option>`;
    openModal(`<form id="importForm" novalidate>
      <div class="modal-head"><div><div class="modal-kicker">IMPORT · 岗位 JSON</div><div class="modal-title">导入岗位样本</div></div><button type="button" class="modal-close" data-action="close-modal" aria-label="关闭">${ICONS.x}</button></div>
      <div class="modal-body">
        <div class="import-guide"><span class="n">i</span><div>选择由<b>求职舱</b>导出的 BOSS 岗位 JSON，或由平台列表采集脚本导出的<b>猎聘 / 脉脉 / 领英</b>岗位 JSON。我们只读取岗位标题、公司、薪资、地点、要求、技能、福利、描述、原文链接与时间等公开字段。</div></div>
        <div class="field"><label for="importTarget">导入到哪个调研项目</label><select id="importTarget" class="select" style="width:100%">${options}</select></div>
        <div id="newProjectFields" class="creation-fields" ${selected !== '__new__' ? 'hidden' : ''}>
          <div class="form-grid">
            <div class="field full"><label for="importName">项目名称（可选）</label><input id="importName" class="input" type="text" placeholder="默认：软件开发 · 成都" value=""></div>
            <div class="field"><label for="importKeyword">调研关键词</label><input id="importKeyword" class="input" type="text" placeholder="例如：软件开发" value="软件开发"></div>
            <div class="field"><label for="importCity">目标城市</label><input id="importCity" class="input" type="text" placeholder="例如：成都" value="成都"></div>
          </div>
          <label class="radio-card" style="margin-top:10px;display:inline-flex"><input type="checkbox" id="importAsDemo"> 这是示例/演示数据（仅用于展示，不要当作真实招聘数据）</label>
        </div>
        <div class="modal-section"><div class="modal-section-title">求职舱导出的 JSON 文件</div><div id="dropzoneArea">${importDropzoneHtml()}</div></div>
        <div class="form-error" id="importError" style="margin-top:12px"></div>
        <div class="sample-callout"><p>还没有真实导出？可以先载入一份带明确“示例数据”标识的演示样本，体验看板与报告。</p><button type="button" data-action="load-sample">载入示例数据 →</button></div>
      </div>
      <div class="modal-foot"><span class="left-note">岗位 JSON 不会上传到任何服务器；只写入本机 SQLite。</span><button type="button" class="btn btn-ghost" data-action="close-modal">取消</button><button type="submit" class="btn btn-primary" id="importSubmitBtn">${icon('upload')}开始导入</button></div>
    </form>`);
    bindImportModal();
  }
  function showImportError(msg) {
    const el = $('#importError'); if (!el) { showToast(msg, 'error'); return; }
    el.textContent = msg; el.classList.add('show');
  }
  function bindDropzone() {
    const area = $('#dropzoneArea'); if (!area) return;
    const input = $('#importFileInput');
    if (input) input.addEventListener('change', () => { if (input.files && input.files[0]) readImportFile(input.files[0]); });
    const dz = $('#dropzone');
    if (dz) {
      ['dragenter', 'dragover'].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); e.stopPropagation(); dz.classList.add('dragging'); }));
      ['dragleave', 'drop'].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); e.stopPropagation(); dz.classList.remove('dragging'); }));
      dz.addEventListener('drop', (e) => { const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; if (f) readImportFile(f); });
    }
    const clear = $('#clearFileBtn');
    if (clear) clear.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); state.pendingImport = null; renderDropzoneArea(); });
  }
  function renderDropzoneArea() {
    const area = $('#dropzoneArea'); if (!area) return;
    area.innerHTML = importDropzoneHtml(); hydrateIcons(area); bindDropzone();
  }
  function readImportFile(file) {
    const err = $('#importError'); if (err) err.classList.remove('show');
    if (!/\.json$/i.test(file.name) && !/json/i.test(file.type)) { showImportError('请选择 .json 文件（求职舱「导出当前结果」保存的文件）。'); return; }
    if (file.size > 20 * 1024 * 1024) { showImportError('文件超过 20 MB。请只导出当前项目需要的岗位后再导入。'); return; }
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const payload = JSON.parse(String(reader.result || '').replace(/^\uFEFF/, ''));
        state.pendingImport = { filename: file.name, size: file.size, payload };
        renderDropzoneArea();
      } catch (e) { showImportError('这个文件不是有效的 JSON，请重新从求职舱导出。'); }
    };
    reader.onerror = () => showImportError('读取文件失败，请确认文件没有被其他程序占用。');
    reader.readAsText(file, 'utf-8');
  }
  function bindImportModal() {
    const sel = $('#importTarget');
    const fields = $('#newProjectFields');
    if (sel && fields) {
      const sync = () => { fields.hidden = sel.value !== '__new__'; };
      sel.addEventListener('change', sync); sync();
    }
    bindDropzone();
  }
  async function submitImportForm(e) {
    e.preventDefault();
    const err = $('#importError'); if (err) err.classList.remove('show');
    const target = $('#importTarget')?.value || '__new__';
    if (!state.pendingImport) { showImportError('请先选择求职舱导出的 JSON 文件。'); return; }
    const body = { filename: state.pendingImport.filename, payload: state.pendingImport.payload };
    if (target === '__new__') {
      const keyword = ($('#importKeyword')?.value || '').trim();
      const city = ($('#importCity')?.value || '').trim();
      const name = ($('#importName')?.value || '').trim();
      const isDemo = !!$('#importAsDemo')?.checked;
      if (!keyword || !city) { showImportError('请填写调研关键词与目标城市，例如：软件开发 / 成都。'); return; }
      Object.assign(body, { keyword, city, project_name: name || `${keyword} · ${city}`, is_demo: isDemo });
    } else {
      body.project_id = target;
      body.is_demo = false;
    }
    const btn = $('#importSubmitBtn'); const orig = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner light"></span>正在导入…'; }
    try {
      const res = await api('/api/import', { method: 'POST', body });
      const imp = res.import || {};
      closeModal();
      invalidateData(); resetJobState(); state.selectedCompany = null; state.officialFilter = 'all';
      await reloadMeta(res.project.id);
      state.view = 'overview';
      if (window.location.hash !== '#/overview') { window.location.hash = '#/overview'; } else { await showView('overview'); }
      showToast(`已导入 ${imp.accepted ?? imp.total ?? 0} 条岗位（新增 ${imp.added ?? 0}，更新 ${imp.updated ?? 0}${imp.skipped ? `，跳过 ${imp.skipped}` : ''}）。`, 'success', 5200);
      if ((imp.skipped || 0) > 0) showToast(`有 ${imp.skipped} 行被跳过：${(imp.skipped_issues && imp.skipped_issues[0] && imp.skipped_issues[0].reason) || '格式不符合'}。`, 'warn', 5200);
    } catch (ex) {
      showImportError(ex.message || '导入失败');
      if (btn) { btn.disabled = false; btn.innerHTML = orig; hydrateIcons(btn); }
    }
  }
  function openProjectModal() {
    openModal(`<form id="projectForm" novalidate>
      <div class="modal-head"><div><div class="modal-kicker">NEW PROJECT · 新调研项目</div><div class="modal-title">新建一个岗位调研</div></div><button type="button" class="modal-close" data-action="close-modal" aria-label="关闭">${ICONS.x}</button></div>
      <div class="modal-body">
        <p class="hint" style="margin-bottom:14px">每个项目保存自己的关键词、城市、岗位样本和官网核验结果。建议先用「软件开发 · 成都」跑通；以后可以按相同方式调研其他方向。</p>
        <div class="form-grid">
          <div class="field full"><label for="projectName">项目名称（可选）</label><input id="projectName" class="input" type="text" placeholder="默认：关键词 · 城市"></div>
          <div class="field"><label for="projectKeyword">调研关键词</label><input id="projectKeyword" class="input" type="text" placeholder="例如：软件开发" value="软件开发"></div>
          <div class="field"><label for="projectCity">目标城市</label><input id="projectCity" class="input" type="text" placeholder="例如：成都" value="成都"></div>
        </div>
        <div class="form-error" id="projectError" style="margin-top:12px"></div>
      </div>
      <div class="modal-foot"><span class="left-note">创建后进入空项目，再导入求职舱导出的 JSON。</span><button type="button" class="btn btn-ghost" data-action="close-modal">取消</button><button type="submit" class="btn btn-primary" id="projectSubmitBtn">${icon('plus')}创建项目</button></div>
    </form>`);
  }
  async function submitProjectForm(e) {
    e.preventDefault();
    const err = $('#projectError'); if (err) err.classList.remove('show');
    const keyword = ($('#projectKeyword')?.value || '').trim(), city = ($('#projectCity')?.value || '').trim(), name = ($('#projectName')?.value || '').trim();
    if (!keyword || !city) { if (err) { err.textContent = '请填写调研关键词与目标城市。'; err.classList.add('show'); } return; }
    const btn = $('#projectSubmitBtn'); const orig = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner light"></span>正在创建…'; }
    try {
      const res = await api('/api/projects', { method: 'POST', body: { name: name || `${keyword} · ${city}`, keyword, city } });
      closeModal();
      invalidateData(); resetJobState(); state.selectedCompany = null; state.officialFilter = 'all';
      await reloadMeta(res.project.id);
      state.view = 'overview';
      if (window.location.hash !== '#/overview') window.location.hash = '#/overview'; else await showView('overview');
      showToast('项目已创建，接着导入求职舱岗位 JSON。', 'success');
    } catch (ex) { if (err) { err.textContent = ex.message || '创建失败'; err.classList.add('show'); } if (btn) { btn.disabled = false; btn.innerHTML = orig; hydrateIcons(btn); } }
  }
  async function runSampleImport() {
    if (state._sampleBusy) return;
    state._sampleBusy = true;
    const existing = ((state.meta && state.meta.projects) || []).find((p) => p.is_demo && p.keyword === '软件开发' && p.city === '成都');
    try {
      if (existing) {
        closeModal();
        if (existing.id !== state.activeProjectId) await activateProject(existing.id);
        else await showView('overview');
        showToast('已打开示例项目。示例数据仅用于展示，不代表真实招聘市场。', 'info', 5000);
        return;
      }
      showToast('正在载入示例数据并生成示例项目…', 'info', 2600);
      const payload = await api('/api/import/sample');
      const res = await api('/api/import', { method: 'POST', body: { project_name: '软件开发 · 成都（示例数据）', keyword: '软件开发', city: '成都', filename: 'aijob_export_sample.json', payload, is_demo: true } });
      closeModal();
      invalidateData(); resetJobState(); state.selectedCompany = null; state.officialFilter = 'all';
      await reloadMeta(res.project.id);
      state.view = 'overview';
      if (window.location.hash !== '#/overview') window.location.hash = '#/overview'; else await showView('overview');
      showToast('示例项目已准备好（示例数据，仅用于展示）。可以去「官网核验」点击刷新，读取真实的腾讯与极米官网在招信息。', 'success', 6200);
    } catch (e) { showToast(e.message || '载入示例失败', 'error', 5000); }
    finally { state._sampleBusy = false; }
  }
  function openExportModal() {
    const p = activeProject();
    if (!p) { showToast('请先导入岗位数据，再生成报告。', 'info'); return; }
    if (!p.job_count) { showToast('当前项目还没有岗位样本，请先导入求职舱 JSON。', 'info'); return; }
    openModal(`<form id="exportForm" novalidate>
      <div class="modal-head"><div><div class="modal-kicker">EXPORT · 调研产出</div><div class="modal-title">生成调研报告与明细</div></div><button type="button" class="modal-close" data-action="close-modal" aria-label="关闭">${ICONS.x}</button></div>
      <div class="modal-body">
        <div class="import-guide"><span class="n">i</span><div>为 <b>${esc(p.name)}</b> 生成一套可离线阅读、可筛选核算、可复核来源的调研产出。报告会记录本次样本口径与数据限制；导出文件只保存在本机。</div></div>
        <div class="export-formats">
          <div class="format-card"><div class="format-badge">MD</div><div><div class="format-title">Markdown 调研报告</div><div class="format-desc">核心结论、结构分析、公司榜、官网核验与限制说明，适合阅读和分享。</div></div></div>
          <div class="format-card"><div class="format-badge amber">XLSX</div><div><div class="format-title">Excel 多工作表</div><div class="format-desc">总览、公司分析、岗位样本、官网核验、官网岗位、口径说明，可自行筛选。</div></div></div>
          <div class="format-card"><div class="format-badge blue">CSV</div><div><div class="format-title">岗位明细 CSV</div><div class="format-desc">给其他程序或表格工具用的纯岗位数据，UTF-8 带 BOM。</div></div></div>
          <div class="format-card"><div class="format-badge plum">JSON</div><div><div class="format-title">全量调研 JSON</div><div class="format-desc">包含概览、公司聚合、官网来源与岗位、原始规范化明细，便于二次分析。</div></div></div>
        </div>
        <div class="form-error" id="exportError" style="margin-top:12px"></div>
        <div id="exportResults"></div>
      </div>
      <div class="modal-foot"><span class="left-note">同源生成，数字与看板一致；报告口径随文件保存。</span><button type="button" class="btn btn-ghost" data-action="close-modal">关闭</button><button type="submit" class="btn btn-primary" id="exportSubmitBtn">${icon('download')}生成全部报告</button></div>
    </form>`);
  }
  async function submitExportForm(e) {
    e.preventDefault();
    if (!state.activeProjectId) return;
    const err = $('#exportError'); if (err) err.classList.remove('show');
    const btn = $('#exportSubmitBtn'); const orig = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner light"></span>正在生成报告与表格…'; }
    try {
      const res = await api(`/api/projects/${encodeURIComponent(state.activeProjectId)}/export`, { method: 'POST', body: {} });
      const files = res.files || {};
      const labels = { markdown: ['MD', 'Markdown 调研报告'], excel: ['XLSX', 'Excel 多工作表'], csv: ['CSV', '岗位明细 CSV'], json: ['JSON', '全量调研 JSON'] };
      const order = ['markdown', 'excel', 'csv', 'json'];
      const downloads = order.filter((k) => files[k]).map((k) => {
        const f = files[k]; const size = f.bytes >= 1024 ? `${(f.bytes / 1024).toFixed(1)} KB` : `${f.bytes} B`;
        return `<div class="download-item"><span class="format-badge ${k === 'excel' ? 'amber' : k === 'csv' ? 'blue' : k === 'json' ? 'plum' : ''}">${labels[k][0]}</span><div class="file-name">${esc(f.name)}<div class="file-sub">${labels[k][1]} · ${size}</div></div><a class="download-link" href="${esc(f.download_url)}" download>${icon('download')}下载</a></div>`;
      }).join('');
      const box = $('#exportResults');
      if (box) { box.innerHTML = `<div class="form-success" style="margin-top:14px">${icon('check')} 已生成 ${order.filter((k) => files[k]).length} 个文件，可在下方逐个下载。</div><div class="downloads">${downloads}</div>`; hydrateIcons(box); box.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }
      showToast('报告与明细已生成，可逐个下载。', 'success', 4200);
      if (btn) { btn.disabled = false; btn.innerHTML = `${icon('refresh')}重新生成`; hydrateIcons(btn); }
    } catch (ex) {
      if (err) { err.textContent = ex.message || '生成报告失败'; err.classList.add('show'); }
      if (btn) { btn.disabled = false; btn.innerHTML = orig; hydrateIcons(btn); }
    }
  }

  // ---------------------------------------------------------------------------
  // 事件委托
  // ---------------------------------------------------------------------------
  async function handleAction(action, el, e) {
    switch (action) {
      case 'open-import': e.preventDefault(); openImportModal(); return true;
      case 'load-sample': e.preventDefault(); await runSampleImport(); return true;
      case 'open-export': e.preventDefault(); openExportModal(); return true;
      case 'new-project': e.preventDefault(); openProjectModal(); return true;
      case 'close-modal': e.preventDefault(); closeModal(); return true;
      case 'reload-overview': e.preventDefault(); invalidateData(); state.overview = null; await showView('overview'); showToast('已重新读取本地数据。', 'success', 2200); return true;
      case 'reload-view': e.preventDefault(); await showView(state.view); return true;
      case 'filter-role': {
        e.preventDefault();
        const role = el.dataset.role || '';
        state.jobs.filters = { q: '', company: '', role, hit: '', experience: '', degree: '', salary_band: '' };
        state.jobs.offset = 0; navigate('jobs'); return true;
      }
      case 'search-jobs': {
        e.preventDefault();
        const q = el.dataset.q || '';
        state.jobs.filters = { q, company: '', role: '', hit: '', experience: '', degree: '', salary_band: '' };
        state.jobs.offset = 0; navigate('jobs'); return true;
      }
      case 'open-company': {
        e.preventDefault();
        state.selectedCompany = el.dataset.companyNorm || null;
        navigate('companies'); return true;
      }
      case 'browse-company-jobs': {
        e.preventDefault();
        const company = el.dataset.companyNorm || '';
        state.jobs.filters = { q: '', company, role: '', hit: '', experience: '', degree: '', salary_band: '' };
        state.jobs.offset = 0; navigate('jobs'); return true;
      }
      case 'jobs-clear': e.preventDefault(); state.jobs.filters = { q: '', company: '', role: '', hit: '', experience: '', degree: '', salary_band: '' }; state.jobs.offset = 0; await showView('jobs'); return true;
      case 'remove-job-filter': e.preventDefault(); { const k = el.dataset.key; if (k && k in state.jobs.filters) { state.jobs.filters[k] = ''; state.jobs.offset = 0; await showView('jobs'); } return true; }
      case 'jobs-page': e.preventDefault(); { const off = Number(el.dataset.offset || 0); state.jobs.offset = Math.max(0, off); await loadJobs(); const top = $('#jobsResults'); if (top) top.scrollIntoView({ behavior: 'smooth', block: 'start' }); return true; }
      case 'toggle-job-desc': e.preventDefault(); {
        const card = el.closest('[data-job-card]'); if (!card) return true;
        const full = $('.job-desc-full', card), short = $('.job-desc.clamped', card); if (!full) return true;
        const hidden = full.hasAttribute('hidden'); if (hidden) { full.removeAttribute('hidden'); if (short) short.style.display = 'none'; el.textContent = '收起描述'; } else { full.setAttribute('hidden', ''); if (short) short.style.display = ''; el.textContent = '展开描述'; }
        return true;
      }
        case 'company-filter': e.preventDefault(); state.companyFilter = el.dataset.filter || 'all'; renderCompaniesView(); return true;
        case 'company-select': e.preventDefault(); await selectCompany(el.dataset.companyNorm || ''); return true;
      case 'official-tab': e.preventDefault(); state.officialFilter = el.dataset.status || 'all'; $$('.tab-btn').forEach((b) => b.classList.toggle('active', b.dataset.status === state.officialFilter)); { const list = $('#officialList'); if (list) { list.innerHTML = officialListHtml(); hydrateIcons(list); } } return true;
      case 'refresh-official': e.preventDefault(); await refreshOfficial(el); return true;
      default: return false;
    }
  }
  document.addEventListener('click', (e) => {
    const nav = e.target.closest('[data-nav]');
    if (nav) { e.preventDefault(); navigate(nav.dataset.nav); return; }
    const actionEl = e.target.closest('[data-action]');
    if (actionEl) { void handleAction(actionEl.dataset.action, actionEl, e); return; }
    if (e.target.classList && e.target.classList.contains('modal-backdrop')) closeModal();
  });
  document.addEventListener('submit', (e) => {
    const form = e.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (form.id === 'importForm') void submitImportForm(e);
    else if (form.id === 'projectForm') void submitProjectForm(e);
    else if (form.id === 'exportForm') void submitExportForm(e);
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && state.modalOpen) closeModal(); });

  // ---------------------------------------------------------------------------
  // 启动
  // ---------------------------------------------------------------------------
  async function init() {
    hydrateIcons(document);
    $('#projectSelect').addEventListener('change', (e) => { void activateProject(e.target.value); });
    $('#projectAddBtn').addEventListener('click', () => openProjectModal());
    $('#openImportBtn').addEventListener('click', () => openImportModal());
    $('#openExportBtn').addEventListener('click', () => openExportModal());
    window.addEventListener('hashchange', () => { const v = viewFromHash(); if (state.activeProjectId || v === 'overview' || v === 'assistant') void showView(v); });
    try {
      await reloadMeta();
      state.view = viewFromHash();
      if (!window.location.hash) history.replaceState(null, '', '#/overview');
      await showView(state.view);
    } catch (e) {
      setContent(`<div class="empty-page"><div class="project-empty"><div class="pe-art">${ICONS.alert}</div><h2>无法连接本地服务</h2><p>${esc(e.message || '请确认服务正在运行，然后重试。')}</p><div class="empty-actions"><button type="button" class="btn btn-primary" data-action="reload-view">重试</button></div></div></div>`);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => void init());
  else void init();
})();
