/**
 * 小红书采集工作台前端主脚本
 * 布局架构对齐「小红书商品监控」：顶部导航 + 4 格图标 KPI + 一体化表格与分页 + 底部主从联动 Dock + 弹窗收口。
 */
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

const ICON = {
  refresh:
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>',
  search:
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
  export:
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
  plus:
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
  settings:
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
  external:
    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>',
  copy:
    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>',
  kpiMonitor:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 9h8"/><path d="M8 13h5"/></svg>',
  kpiBar:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
  kpiClock:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 15"/></svg>',
  kpiAlert:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
  kpiUsers:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
  kpiSpark:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
};

const state = {
  view: 'notes',
  status: null,
  statusError: '',
  loginOk: false,
  collectionEnabled: false,
  autoRefreshMinutes: Number(document.body?.dataset?.autoRefreshMinutes || 60),
  activeSearchJob: null,

  notes: {
    items: [],
    query: '',
    sort: 'default',
    filter: 'all',
    pageSize: 30,
    page: 1,
    selectedId: null,
    checkedIds: new Set(),
    trendMetric: 'liked',
    trendRange: '7d',
    trendCache: {},
  },

  accounts: {
    items: [],
    query: '',
    sort: 'default',
    filter: 'all',
    pageSize: 30,
    page: 1,
    selectedId: null,
    checkedIds: new Set(),
  },

  search: {
    keywords: [],
    currentKeyword: '',
    scope: '7d',
    meta: null,
    items: [],
    query: '',
    sort: 'liked_desc',
    filter: 'all',
    pageSize: 30,
    page: 1,
    selectedId: null,
    checkedIds: new Set(),
  },
};

let noticeTimer = null;
let loginPollTimer = null;
let searchJobTimer = null;
let updatePollTimer = null;
let latestUpdateReleaseUrl = '';

function esc(raw) {
  return String(raw ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#039;',
  }[ch]));
}

function fmt(n) {
  return Number(n || 0).toLocaleString('zh-CN');
}

function fmtCount(v, rawText = '') {
  const raw = String(rawText || '').trim();
  if (raw) {
    const norm = raw.replace(/[wW]/g, '万');
    if (/[万亿+]/.test(norm)) return norm;
  }
  const n = Number(v || 0);
  if (!Number.isFinite(n)) return '0';
  if (n >= 100000000) return `${(n / 100000000).toFixed(1).replace(/\.0$/, '')}亿`;
  if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, '')}万`;
  return fmt(n);
}

function fmtSigned(v) {
  const n = Number(v || 0);
  if (!n) return '0';
  return `${n > 0 ? '+' : ''}${fmt(n)}`;
}

function fmtRate(v) {
  const n = Number(v || 0);
  return `${n > 0 ? '+' : ''}${n.toLocaleString('zh-CN', { maximumFractionDigits: 1 })}`;
}

function splitTimeLines(ts) {
  const text = String(ts || '').trim();
  if (!text) return '—';
  const parts = text.split(' ');
  if (parts.length >= 2) {
    return `${esc(parts[0])}<span class="metric-hint">${esc(parts[1].slice(0, 5))}</span>`;
  }
  return esc(text);
}

async function api(url, opt = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...opt,
  });
  const data = await res.json();
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || '请求失败');
  }
  return data;
}

function showNotice(msg, kind = 'info', autoHideMs = 4200) {
  const el = $('#notice');
  if (!el) return;
  el.className = `notice${kind === 'success' ? ' success' : kind === 'error' ? ' error' : ''}`;
  el.innerHTML = `<span>${esc(msg)}</span><button type="button" class="action-close" style="width:20px;height:20px;font-size:14px" aria-label="关闭">×</button>`;
  el.hidden = false;
  el.querySelector('button').onclick = () => {
    el.hidden = true;
  };
  if (noticeTimer) clearTimeout(noticeTimer);
  if (autoHideMs > 0) {
    noticeTimer = setTimeout(() => {
      el.hidden = true;
    }, autoHideMs);
  }
}

async function copyText(text, successMsg = '链接已复制到剪贴板') {
  if (!text) return showNotice('暂无可复制的链接', 'error');
  try {
    await navigator.clipboard.writeText(text);
    showNotice(successMsg, 'success');
  } catch (_e) {
    showNotice('复制失败，请手动打开页面复制', 'error');
  }
}

function confirmDialog({ title = '确认操作', message, confirmText = '确认', danger = true }) {
  return new Promise((resolve) => {
    const overlay = $('#confirmOverlay');
    $('#confirmTitle').textContent = title;
    $('#confirmMessage').textContent = message;
    const okBtn = $('#confirmOk');
    okBtn.textContent = confirmText;
    okBtn.className = danger ? 'btn primary' : 'btn primary';
    overlay.hidden = false;

    const cleanup = (result) => {
      overlay.hidden = true;
      okBtn.onclick = null;
      $('#confirmCancel').onclick = null;
      $('#confirmClose').onclick = null;
      overlay.onclick = null;
      resolve(result);
    };

    okBtn.onclick = () => cleanup(true);
    $('#confirmCancel').onclick = () => cleanup(false);
    $('#confirmClose').onclick = () => cleanup(false);
    overlay.onclick = (e) => {
      if (e.target === overlay) cleanup(false);
    };
  });
}

/* ==========================================================================
   顶部状态、全局设置与扫码登录
   ========================================================================== */

function renderNavStatus() {
  const pill = $('#navStatusPill');
  const textEl = $('#navStatusText');
  if (state.statusError) {
    pill.className = 'nav-status-pill is-warn';
    textEl.textContent = 'MCP 未连接';
    pill.title = state.statusError;
    return;
  }
  if (!state.status) {
    pill.className = 'nav-status-pill';
    textEl.textContent = '检查服务中…';
    return;
  }
  if (state.loginOk) {
    const name = state.status.login?.username || '小红书账号';
    const autoTag = state.collectionEnabled ? ' · 自动采集中' : '';
    pill.className = 'nav-status-pill is-ok';
    textEl.textContent = `${name}${autoTag}`;
    pill.title = '点击管理账号与自动采集设置';
  } else {
    pill.className = 'nav-status-pill is-warn';
    textEl.textContent = '未登录 · 点击扫码';
    pill.title = '点击扫码登录小红书账号';
  }
}

function renderSettingsModalState() {
  const loginDesc = $('#settingsLoginDesc');
  const loginBtn = $('#settingsLoginBtn');
  const logoutBtn = $('#settingsLogoutBtn');
  const autoBtn = $('#settingsToggleAutoBtn');
  const runtimeEl = $('#settingsRuntime');

  if (state.statusError) {
    loginDesc.textContent = '未检测到本地采集引擎（18060），请确认 MCP 服务已启动。';
    loginBtn.style.display = 'none';
    logoutBtn.style.display = 'none';
    autoBtn.disabled = true;
    autoBtn.textContent = '不可用';
    runtimeEl.textContent = `引擎状态：连接异常（${state.statusError.slice(0, 120)}）`;
    return;
  }

  const d = state.status || {};
  const c = d.collection || {};
  const mins = Math.round((c.interval_seconds || d.auto_refresh_seconds || 3600) / 60);
  state.autoRefreshMinutes = mins;

  if (state.loginOk) {
    loginDesc.textContent = `已登录账号：${d.login?.username || '小红书用户'}`;
    loginBtn.style.display = 'none';
    logoutBtn.style.display = 'inline-flex';
  } else {
    loginDesc.textContent = '当前未登录小红书账号，登录后可执行关键词采集与自动巡检。';
    loginBtn.style.display = 'inline-flex';
    logoutBtn.style.display = 'none';
  }

  autoBtn.disabled = !state.loginOk;
  autoBtn.className = state.collectionEnabled ? 'btn danger' : 'btn primary';
  autoBtn.textContent = state.collectionEnabled ? '暂停自动采集' : '开启自动采集';

  let runLine = state.collectionEnabled
    ? `运行中（每 ${mins} 分钟自动巡检一轮）`
    : '已暂停（仅手动刷新）';
  if (c.active_task) runLine = `正在执行：${c.active_task}…`;
  else if (c.running) runLine = '正在执行本轮账号 / 笔记采集…';
  if (c.last_error) runLine += ` · 最近异常：${c.last_error}`;

  runtimeEl.textContent = `MCP 版本：${d.mcp?.version || '-'} ｜ 后台调度：${runLine}`;
}

async function checkStatus(force = false) {
  try {
    const d = await api(force ? '/api/status?force=1' : '/api/status');
    state.status = d;
    state.statusError = '';
    state.loginOk = !!d.login?.is_logged_in;
    state.collectionEnabled = !!d.collection?.enabled;
    const mins = Math.round(
      (d.collection?.interval_seconds || d.auto_refresh_seconds || 3600) / 60
    );
    state.autoRefreshMinutes = mins;
  } catch (e) {
    state.status = null;
    state.statusError = String(e.message || 'MCP 连接异常');
    state.loginOk = false;
    state.collectionEnabled = false;
  }
  renderNavStatus();
  renderSettingsModalState();
  renderCurrentViewHeaderOnly();
}

function closeLoginOverlay() {
  $('#loginOverlay').hidden = true;
  if (loginPollTimer) {
    clearInterval(loginPollTimer);
    loginPollTimer = null;
  }
}

async function pollLogin() {
  try {
    const d = await api('/api/status?force=1');
    if (d.login?.is_logged_in) {
      closeLoginOverlay();
      await checkStatus(true);
      showNotice(`登录成功：${d.login.username || '小红书账号'}`, 'success');
    }
  } catch (_e) {
    // 忽略轮询瞬态错误
  }
}

async function openLoginModal() {
  $('#settingsOverlay').hidden = true;
  const overlay = $('#loginOverlay');
  overlay.hidden = false;
  $('#loginQr').style.display = 'none';
  $('#loginQr').removeAttribute('src');
  $('#qrLoading').style.display = 'block';
  $('#qrLoading').textContent = '正在生成登录二维码…';
  $('#loginHint').textContent = '使用小红书 App 扫码，登录成功后工作台会自动更新状态。';
  if (loginPollTimer) {
    clearInterval(loginPollTimer);
    loginPollTimer = null;
  }
  try {
    const d = await api('/api/login/qrcode');
    if (d.is_logged_in) {
      closeLoginOverlay();
      await checkStatus(true);
      return;
    }
    if (!d.img) throw new Error('MCP 未返回登录二维码');
    $('#loginQr').src = d.img;
    $('#loginQr').style.display = 'block';
    $('#qrLoading').style.display = 'none';
    $('#loginHint').textContent = `二维码有效期约 ${d.timeout || '4分钟'}，系统每 20 秒自动检测登录状态。`;
    loginPollTimer = setInterval(pollLogin, 20000);
  } catch (e) {
    $('#qrLoading').textContent = `二维码获取失败：${e.message}`;
    $('#loginHint').textContent = '关闭后可稍后重试。';
  }
}

async function logoutAccount() {
  const ok = await confirmDialog({
    title: '退出当前小红书账号',
    message: '退出后后台自动采集将同步暂停，需重新扫码登录。确定继续吗？',
    confirmText: '确认退出',
  });
  if (!ok) return;
  try {
    await api('/api/logout', { method: 'POST' });
    showNotice('已退出登录，自动采集已暂停', 'success');
    await checkStatus(true);
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function toggleCollection() {
  const target = !state.collectionEnabled;
  if (target && !state.loginOk) {
    return showNotice('请先扫码登录小红书账号', 'error');
  }
  try {
    await api('/api/collection/control', {
      method: 'POST',
      body: JSON.stringify({ enabled: target }),
    });
    showNotice(
      target
        ? `已开启自动采集：立即执行本轮任务，之后每 ${state.autoRefreshMinutes} 分钟巡检一次`
        : '已暂停自动采集',
      'success'
    );
    await checkStatus();
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

/* ==========================================================================
   通用分页渲染
   ========================================================================== */

function buildPagerHtml(total, checkedCount, page, pageSize) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const pages = [];
  for (let p = 1; p <= totalPages; p += 1) {
    if (p === 1 || p === totalPages || Math.abs(p - safePage) <= 1) {
      pages.push(p);
    } else if (pages[pages.length - 1] !== '...') {
      pages.push('...');
    }
  }

  return `<div class="pager">
    <div class="pager-left">共 ${fmt(total)} 条数据，已选择 ${fmt(checkedCount)} 条</div>
    <div class="pager-right">
      <button class="page-btn" type="button" data-page="${safePage - 1}" ${safePage <= 1 ? 'disabled' : ''}>‹</button>
      ${pages
        .map((p) =>
          p === '...'
            ? '<span class="pager-ellipsis">…</span>'
            : `<button class="page-btn ${p === safePage ? 'active' : ''}" type="button" data-page="${p}">${p}</button>`
        )
        .join('')}
      <button class="page-btn" type="button" data-page="${safePage + 1}" ${safePage >= totalPages ? 'disabled' : ''}>›</button>
      <div class="pager-goto">
        <span>前往</span>
        <input class="pager-goto-input" id="pagerGotoInput" type="number" min="1" max="${totalPages}" value="${safePage}" />
        <span>页</span>
      </div>
    </div>
  </div>`;
}

function bindPagerEvents(viewState, rerender) {
  $$('.page-btn[data-page]').forEach((btn) => {
    btn.onclick = () => {
      if (btn.disabled) return;
      viewState.page = Number(btn.dataset.page);
      rerender();
    };
  });
  const gotoInput = $('#pagerGotoInput');
  if (gotoInput) {
    gotoInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const target = Number(gotoInput.value);
        if (Number.isFinite(target) && target >= 1) {
          viewState.page = target;
          rerender();
        }
      }
    });
  }
}

/* ==========================================================================
   视图切换总控
   ========================================================================== */

function switchView(view) {
  if (!['notes', 'accounts', 'search'].includes(view)) return;
  state.view = view;
  $$('.workspace-tab').forEach((tab) => {
    const active = tab.dataset.view === view;
    tab.classList.toggle('active', active);
    tab.setAttribute('aria-selected', active ? 'true' : 'false');
  });

  if (view === 'notes') {
    loadNotes();
  } else if (view === 'accounts') {
    loadAccounts();
  } else {
    renderSearchView();
    if (!state.search.keywords.length && !state.search.items.length) {
      loadLatestSearch();
    }
  }
}

function renderCurrentViewHeaderOnly() {
  if (state.view === 'notes') renderNotesHead();
  else if (state.view === 'accounts') renderAccountsHead();
  else renderSearchHead();
}

/* ==========================================================================
   视图一：笔记监控（对标「单品监控」）
   ========================================================================== */

function getFilteredNotes() {
  const st = state.notes;
  const q = st.query.trim().toLowerCase();
  let list = st.items.filter((n) => {
    if (st.filter === 'growing' && !(Number(n.delta?.liked || 0) > 0 || Number(n.speed?.liked || 0) > 0)) {
      return false;
    }
    if (st.filter === 'error' && !n.last_error) return false;
    if (!q) return true;
    return (
      String(n.title || '').toLowerCase().includes(q) ||
      String(n.author || '').toLowerCase().includes(q) ||
      String(n.feed_id || '').toLowerCase().includes(q)
    );
  });

  if (st.sort === 'liked_desc') {
    list = [...list].sort((a, b) => Number(b.latest?.liked || 0) - Number(a.latest?.liked || 0));
  } else if (st.sort === 'delta_desc') {
    list = [...list].sort((a, b) => Number(b.delta?.liked || 0) - Number(a.delta?.liked || 0));
  } else if (st.sort === 'speed_desc') {
    list = [...list].sort((a, b) => Number(b.speed?.liked || -1) - Number(a.speed?.liked || -1));
  } else if (st.sort === 'updated_desc') {
    list = [...list].sort((a, b) => String(b.updated_at || '').localeCompare(String(a.updated_at || '')));
  }
  return list;
}

function renderNotesHead() {
  const items = state.notes.items;
  const total = items.length;
  const growingCount = items.filter((n) => Number(n.delta?.liked || 0) > 0).length;
  const totalDeltaLikes = items.reduce((acc, n) => acc + Math.max(0, Number(n.delta?.liked || 0)), 0);
  const errorCount = items.filter((n) => !!n.last_error).length;
  const runningBadge =
    state.status?.collection?.running || state.status?.collection?.active_task
      ? `<span class="badge-collecting"><span class="badge-collecting-dot"></span><span>${esc(
          state.status.collection.active_task || '后台采集中'
        )}</span></span>`
      : '';

  $('#pageHead').innerHTML = `
    <div class="page-title-row">
      <div class="page-title-left">
        <h1>笔记监控</h1>
        <div class="subtitle">仅展示你主动加入监控的单篇小红书笔记；点赞 / 收藏 / 评论增速按最近两次快照折算。</div>
      </div>
      <div class="page-title-actions">
        ${runningBadge}
        <button class="btn-page-primary" id="headPrimaryAction" type="button">${ICON.refresh}<span>立即采集</span></button>
      </div>
    </div>
    <div class="metrics-grid">
      <div class="metric-card clickable-card" data-note-kpi="all">
        <div class="metric-icon-box icon-box-red">${ICON.kpiMonitor}</div>
        <div class="metric-content">
          <div class="label">监控中</div>
          <div class="val">${fmt(total)}</div>
        </div>
      </div>
      <div class="metric-card clickable-card" data-note-kpi="growing">
        <div class="metric-icon-box icon-box-blue">${ICON.kpiBar}</div>
        <div class="metric-content">
          <div class="label">本轮有增长</div>
          <div class="val">${fmt(growingCount)}</div>
        </div>
      </div>
      <div class="metric-card">
        <div class="metric-icon-box icon-box-blue">${ICON.kpiClock}</div>
        <div class="metric-content">
          <div class="label">本轮净增点赞</div>
          <div class="val">${totalDeltaLikes > 0 ? `+${fmt(totalDeltaLikes)}` : '0'}</div>
        </div>
      </div>
      <div class="metric-card clickable-card" data-note-kpi="error">
        <div class="metric-icon-box icon-box-red">${ICON.kpiAlert}</div>
        <div class="metric-content">
          <div class="label">异常笔记</div>
          <div class="val">${fmt(errorCount)}</div>
        </div>
      </div>
    </div>`;

  $('#headPrimaryAction').onclick = () => refreshAllNotes();
  $$('[data-note-kpi]').forEach((card) => {
    card.onclick = () => {
      state.notes.filter = card.dataset.noteKpi;
      state.notes.page = 1;
      renderNotesView();
    };
  });
}

function renderNotesToolbar() {
  const st = state.notes;
  $('#kwStrip').hidden = true;
  $('#toolbar').innerHTML = `
    <div class="searchbox">
      ${ICON.search}
      <input id="tbSearchInput" value="${esc(st.query)}" placeholder="搜索笔记标题 / 作者 / ID" />
    </div>
    <select class="selectbox" id="tbSortSelect">
      <option value="default" ${st.sort === 'default' ? 'selected' : ''}>排序：默认顺序</option>
      <option value="liked_desc" ${st.sort === 'liked_desc' ? 'selected' : ''}>排序：点赞从高到低</option>
      <option value="delta_desc" ${st.sort === 'delta_desc' ? 'selected' : ''}>排序：本轮增量 ↓</option>
      <option value="speed_desc" ${st.sort === 'speed_desc' ? 'selected' : ''}>排序：每小时增速 ↓</option>
      <option value="updated_desc" ${st.sort === 'updated_desc' ? 'selected' : ''}>排序：最近更新 ↓</option>
    </select>
    <select class="selectbox" id="tbFilterSelect">
      <option value="all" ${st.filter === 'all' ? 'selected' : ''}>状态：全部</option>
      <option value="growing" ${st.filter === 'growing' ? 'selected' : ''}>状态：有增长</option>
      <option value="error" ${st.filter === 'error' ? 'selected' : ''}>状态：刷新异常</option>
    </select>
    <select class="selectbox" id="tbPageSizeSelect">
      <option value="15" ${st.pageSize === 15 ? 'selected' : ''}>每页：15</option>
      <option value="30" ${st.pageSize === 30 ? 'selected' : ''}>每页：30</option>
      <option value="50" ${st.pageSize === 50 ? 'selected' : ''}>每页：50</option>
    </select>
    <div class="grow"></div>
    <button class="btn-tool" id="tbExportBtn" type="button">${ICON.export}<span>导出</span></button>
    <button class="btn-tool danger" id="tbBatchDelBtn" type="button" ${st.checkedIds.size ? '' : 'disabled'}>删除${
      st.checkedIds.size ? ` (${st.checkedIds.size})` : ''
    }</button>
    <button class="btn-tool" id="tbAddBtn" type="button">${ICON.plus}<span>添加笔记</span></button>
    <button class="btn-tool" id="tbSettingsBtn" type="button">${ICON.settings}<span>设置</span></button>
    <button class="btn-tool" id="tbRefreshBtn" type="button">${ICON.refresh}<span>刷新</span></button>`;

  $('#tbSearchInput').oninput = (e) => {
    st.query = e.target.value;
    st.page = 1;
    renderNotesTable();
  };
  $('#tbSortSelect').onchange = (e) => {
    st.sort = e.target.value;
    st.page = 1;
    renderNotesTable();
  };
  $('#tbFilterSelect').onchange = (e) => {
    st.filter = e.target.value;
    st.page = 1;
    renderNotesTable();
  };
  $('#tbPageSizeSelect').onchange = (e) => {
    st.pageSize = Number(e.target.value);
    st.page = 1;
    renderNotesTable();
  };
  $('#tbExportBtn').onclick = () => openExportModal('notes');
  $('#tbBatchDelBtn').onclick = () => batchDeleteNotes();
  $('#tbAddBtn').onclick = () => openAddNoteModal();
  $('#tbSettingsBtn').onclick = () => openSettingsModal();
  $('#tbRefreshBtn').onclick = () => loadNotes(true);
}

function renderNotesTable() {
  const st = state.notes;
  const filtered = getFilteredNotes();
  const total = filtered.length;
  const totalPages = Math.max(1, Math.ceil(total / st.pageSize));
  if (st.page > totalPages) st.page = totalPages;
  const start = (st.page - 1) * st.pageSize;
  const pageItems = filtered.slice(start, start + st.pageSize);

  if (pageItems.length && !filtered.some((x) => Number(x.id) === Number(st.selectedId))) {
    st.selectedId = pageItems[0].id;
  }
  if (!filtered.length) {
    st.selectedId = null;
  }

  const allPageChecked =
    pageItems.length > 0 && pageItems.every((item) => st.checkedIds.has(item.id));

  const rowsHtml = pageItems.length
    ? pageItems
        .map((n) => {
          const s = n.latest || {};
          const d = n.delta || {};
          const sp = n.speed || {};
          const rc = n.raw_counts || {};
          const selected = Number(st.selectedId) === Number(n.id);
          const checked = st.checkedIds.has(n.id);
          const likeDelta = Number(d.liked || 0);
          const speedLabel = n.speed_too_short
            ? '<span class="metric-hint">间隔过短</span>'
            : sp.liked !== null && sp.liked !== undefined
            ? `<span class="metric-value ${Number(sp.liked) > 0 ? 'positive' : ''}">${fmtRate(
                sp.liked
              )}/h</span><span class="metric-hint">${
                n.speed_window_minutes ? `${n.speed_window_minutes}分钟窗口` : '每小时增速'
              }</span>`
            : '<span class="metric-hint">等待对比</span>';

          const statusHtml = n.last_error
            ? `<span class="status-badge danger" title="${esc(n.last_error)}">刷新异常</span>`
            : '<span class="status-badge success">数据已更新</span>';

          return `<tr class="data-row ${selected ? 'selected-row' : ''}" data-note-id="${n.id}">
            <td><input type="checkbox" class="row-check" data-check-id="${n.id}" ${
              checked ? 'checked' : ''
            } /></td>
            <td class="align-left">
              <div class="item-cell">
                ${
                  n.cover
                    ? `<img class="item-thumb" src="${esc(
                        n.cover
                      )}" referrerpolicy="no-referrer" alt="" />`
                    : '<div class="item-thumb" style="display:grid;place-items:center;color:#aaa">图</div>'
                }
                <div class="item-copy">
                  <a class="item-title-link" href="${esc(
                    n.note_url
                  )}" target="_blank" rel="noopener noreferrer" title="${esc(
            n.title || n.feed_id
          )}">${esc(n.title || n.feed_id)}</a>
                  <span class="item-sub ${n.last_error ? 'accent' : ''}">${
                    n.last_error
                      ? esc(n.last_error)
                      : `ID: ${esc(n.feed_id)}`
                  }</span>
                </div>
              </div>
            </td>
            <td class="align-left">
              ${
                n.profile_url
                  ? `<a class="author-link" href="${esc(
                      n.profile_url
                    )}" target="_blank" rel="noopener noreferrer"><span>${esc(
                      n.author || n.user_id || '—'
                    )}</span></a>`
                  : `<span class="author-link"><span>${esc(n.author || '—')}</span></span>`
              }
            </td>
            <td class="num">${esc(fmtCount(s.liked, rc.liked))}</td>
            <td class="num">${esc(fmtCount(s.collected, rc.collected))}</td>
            <td class="num">${esc(fmtCount(s.comments, rc.comments))}</td>
            <td class="num">${
              likeDelta !== 0
                ? `<span class="metric-value ${likeDelta > 0 ? 'positive' : 'negative'}">${fmtSigned(
                    likeDelta
                  )}</span>`
                : '<span class="metric-hint">0</span>'
            }</td>
            <td class="num">${speedLabel}</td>
            <td>${splitTimeLines(n.updated_at)}</td>
            <td>${statusHtml}</td>
            <td><button class="more-btn" type="button" data-note-more="${n.id}" title="更多操作">…</button></td>
          </tr>`;
        })
        .join('')
    : `<tr><td colspan="11" class="empty-cell">暂无符合条件的监控笔记，点击右上角「+ 添加笔记」加入监控</td></tr>`;

  $('#content').innerHTML = `
    <div class="tablewrap">
      <table>
        <colgroup>
          <col style="width:42px" />
          <col style="width:28%" />
          <col style="width:11%" />
          <col style="width:8%" />
          <col style="width:8%" />
          <col style="width:7%" />
          <col style="width:8%" />
          <col style="width:10%" />
          <col style="width:10%" />
          <col style="width:94px" />
          <col style="width:54px" />
        </colgroup>
        <thead>
          <tr>
            <th><input type="checkbox" id="checkAllPage" ${allPageChecked ? 'checked' : ''} /></th>
            <th class="align-left">笔记</th>
            <th class="align-left">作者</th>
            <th>点赞</th>
            <th>收藏</th>
            <th>评论</th>
            <th>本轮增赞</th>
            <th>增长速度</th>
            <th>最近更新时间</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>
    ${buildPagerHtml(total, st.checkedIds.size, st.page, st.pageSize)}`;

  bindPagerEvents(st, renderNotesTable);

  $('#checkAllPage')?.addEventListener('change', (e) => {
    pageItems.forEach((item) => {
      if (e.target.checked) st.checkedIds.add(item.id);
      else st.checkedIds.delete(item.id);
    });
    renderNotesToolbar();
    renderNotesTable();
  });

  $$('.row-check').forEach((cb) => {
    cb.onclick = (e) => e.stopPropagation();
    cb.onchange = (e) => {
      const id = Number(cb.dataset.checkId);
      if (e.target.checked) st.checkedIds.add(id);
      else st.checkedIds.delete(id);
      renderNotesToolbar();
      renderNotesTable();
    };
  });

  $$('tr.data-row[data-note-id]').forEach((tr) => {
    tr.onclick = (e) => {
      if (e.target.closest('a,button,input')) return;
      st.selectedId = Number(tr.dataset.noteId);
      $$('tr.data-row').forEach((r) => r.classList.remove('selected-row'));
      tr.classList.add('selected-row');
      const selectedNote = st.items.find((x) => Number(x.id) === Number(st.selectedId));
      renderNoteDock(selectedNote);
    };
  });

  $$('[data-note-more]').forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      const note = st.items.find((x) => Number(x.id) === Number(btn.dataset.noteMore));
      if (note) openNoteActionModal(note);
    };
  });

  const selectedNote = st.items.find((x) => Number(x.id) === Number(st.selectedId));
  renderNoteDock(selectedNote);
}

function renderNoteDock(note) {
  const dock = $('#dockCard');
  if (!note) {
    dock.hidden = true;
    return;
  }
  dock.hidden = false;
  const s = note.latest || {};
  const rc = note.raw_counts || {};
  const sp = note.speed || {};
  const speedText =
    sp.liked !== null && sp.liked !== undefined && !note.speed_too_short
      ? `${fmtRate(sp.liked)}/h`
      : '—';

  const imgHtml = note.cover
    ? `<img src="${esc(note.cover)}" alt="" referrerpolicy="no-referrer" class="dock-thumb" />`
    : '<div class="dock-thumb" style="display:grid;place-items:center;color:#aaa">图</div>';

  const metric = state.notes.trendMetric;
  const range = state.notes.trendRange;

  dock.innerHTML = `
    <div class="dock-detail">
      <div>
        <div class="dock-title-line">笔记详情（已选择 1 篇笔记）</div>
        <div class="dock-detail-body">
          ${imgHtml}
          <div class="dock-info">
            <div class="dock-product-title" title="${esc(note.title || note.feed_id)}">${esc(
              note.title || note.feed_id
            )}</div>
            <div class="dock-shop-row">
              <span style="font-weight:500;color:var(--ink)">${esc(
                note.author || note.user_id || '未知作者'
              )}</span>
              <span>|</span>
              <span>更新于 ${esc(note.updated_at || '—')}</span>
            </div>
            <div class="dock-metrics-grid">
              <div class="dock-metric-box"><small>当前点赞</small><b class="red">${esc(
                fmtCount(s.liked, rc.liked)
              )}</b></div>
              <div class="dock-metric-box"><small>当前收藏</small><b>${esc(
                fmtCount(s.collected, rc.collected)
              )}</b></div>
              <div class="dock-metric-box"><small>当前评论</small><b>${esc(
                fmtCount(s.comments, rc.comments)
              )}</b></div>
              <div class="dock-metric-box"><small>点赞时速</small><b class="red">${esc(
                speedText
              )}</b></div>
            </div>
          </div>
        </div>
      </div>
      <div class="dock-links-row">
        <a href="${esc(
          note.note_url
        )}" target="_blank" rel="noopener noreferrer" class="dock-link-btn">${ICON.external}<span>查看详情</span></a>
        <button id="dockCopyBtn" type="button" class="dock-link-btn">${ICON.copy}<span>复制链接</span></button>
        <button id="dockRefreshBtn" type="button" class="dock-link-btn">${ICON.refresh}<span>刷新此篇</span></button>
      </div>
    </div>
    <div class="dock-trend">
      <div class="trend-head">
        <div class="trend-head-left">
          <span class="trend-title">互动趋势</span>
          <div class="trend-mode-switch">
            ${[
              ['liked', '点赞'],
              ['collected', '收藏'],
              ['comments', '评论'],
            ]
              .map(
                ([k, lbl]) =>
                  `<button class="trend-mode-btn ${
                    metric === k ? 'active' : ''
                  }" type="button" data-trend-metric="${k}">${lbl}</button>`
              )
              .join('')}
          </div>
        </div>
        <div class="trend-head-right">
          <div class="trend-range-switch">
            ${[
              ['24h', '24h'],
              ['7d', '7天'],
              ['30d', '30天'],
              ['all', '全部'],
            ]
              .map(
                ([k, lbl]) =>
                  `<button class="trend-range-btn ${
                    range === k ? 'active' : ''
                  }" type="button" data-trend-range="${k}">${lbl}</button>`
              )
              .join('')}
          </div>
        </div>
      </div>
      <div class="trend-svg-container" id="dockTrendSvgWrap">
        <div style="height:100%;display:grid;place-items:center;color:var(--ink3);font-size:12px">正在加载走势图…</div>
      </div>
      <div class="trend-foot">
        <span class="trend-note" id="dockTrendNote">悬停节点查看精确读数</span>
        <span class="trend-summary-text" id="dockTrendSummary">加载趋势中…</span>
      </div>
    </div>`;

  $('#dockCopyBtn').onclick = () => copyText(note.note_url, '笔记链接已复制到剪贴板');
  $('#dockRefreshBtn').onclick = () => refreshSingleNote(note.id);

  $$('[data-trend-metric]').forEach((btn) => {
    btn.onclick = () => {
      state.notes.trendMetric = btn.dataset.trendMetric;
      renderNoteDock(note);
    };
  });
  $$('[data-trend-range]').forEach((btn) => {
    btn.onclick = () => {
      state.notes.trendRange = btn.dataset.trendRange;
      renderNoteDock(note);
    };
  });

  loadAndDrawNoteTrend(note);
}

async function loadAndDrawNoteTrend(note) {
  const range = state.notes.trendRange;
  const metric = state.notes.trendMetric;
  const cacheKey = `${note.id}:${range}`;
  let items = state.notes.trendCache[cacheKey];

  if (!items) {
    try {
      const d = await api(`/api/notes/${note.id}/history?range=${encodeURIComponent(range)}`);
      items = d.items || [];
      state.notes.trendCache[cacheKey] = items;
    } catch (e) {
      const wrap = $('#dockTrendSvgWrap');
      if (wrap) {
        wrap.innerHTML = `<div style="height:100%;display:grid;place-items:center;color:var(--danger);font-size:12px">${esc(
          e.message
        )}</div>`;
      }
      return;
    }
  }

  if (state.view !== 'notes' || Number(state.notes.selectedId) !== Number(note.id)) return;
  drawAreaTrendChart(items, metric);
}

/**
 * 复刻参考项目的干净面积折线图（红线 + 淡红面积填充 + 空心白底圆点）
 */
function drawAreaTrendChart(items, metricKey) {
  const container = $('#dockTrendSvgWrap');
  const summaryEl = $('#dockTrendSummary');
  if (!container) return;

  if (!items.length) {
    if (summaryEl) summaryEl.textContent = '暂无快照数据';
    container.innerHTML =
      '<div style="height:100%;display:grid;place-items:center;color:var(--ink3);font-size:12px">当前时间区间内暂无采集快照，等待下一轮刷新后生成趋势。</div>';
    return;
  }

  const labelMap = { liked: '点赞', collected: '收藏', comments: '评论' };
  const values = items.map((it) => Number(it[metricKey] || 0));
  const minVal = Math.min(...values);
  const maxVal = Math.max(...values);
  const latestVal = values[values.length - 1];
  const firstVal = values[0];
  const diff = latestVal - firstVal;

  if (summaryEl) {
    summaryEl.textContent = `有效点 ${items.length} 个 · 最近 ${fmtCount(latestVal)} · 区间变化 ${fmtSigned(
      diff
    )} · 最高 ${fmtCount(maxVal)}`;
  }

  const width = 560;
  const height = 140;
  const left = 52;
  const right = 18;
  const top = 14;
  const bottom = 24;
  const innerWidth = width - left - right;
  const innerHeight = height - top - bottom;

  // 若区间数值无变化或极小，保持合理上下留白且步长至少为 1
  let yMin = minVal;
  let yMax = maxVal;
  if (yMin === yMax) {
    const pad = Math.max(3, Math.ceil(Math.abs(yMax) * 0.05));
    yMin = Math.max(0, yMin - pad);
    yMax += pad;
  } else {
    const pad = Math.max(1, Math.ceil((yMax - yMin) * 0.12));
    yMin = Math.max(0, yMin - pad);
    yMax += pad;
  }
  const span = Math.max(3, yMax - yMin);

  const xAt = (i) =>
    items.length === 1 ? left + innerWidth / 2 : left + (innerWidth * i) / (items.length - 1);
  const yAt = (v) => top + innerHeight - ((v - yMin) / span) * innerHeight;

  const coords = items.map((it, i) => ({
    x: xAt(i),
    y: yAt(Number(it[metricKey] || 0)),
    val: Number(it[metricKey] || 0),
    time: it.captured_at || '',
  }));

  const grid = Array.from({ length: 4 }, (_, i) => {
    const ratio = (3 - i) / 3;
    const v = Math.round(yMin + span * ratio);
    const y = top + (innerHeight * i) / 3;
    return `<line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}" class="trend-grid"/>
      <text x="${left - 8}" y="${y + 3}" text-anchor="end" class="trend-axis">${esc(
      fmtCount(v)
    )}</text>`;
  }).join('');

  const labelIdxSet = [
    ...new Set([
      0,
      Math.round((items.length - 1) / 3),
      Math.round(((items.length - 1) * 2) / 3),
      items.length - 1,
    ]),
  ];
  const sameDay = (() => {
    const first = String(items[0]?.captured_at || '').slice(0, 10);
    const last = String(items[items.length - 1]?.captured_at || '').slice(0, 10);
    return !!first && first === last;
  })();
  const shortTime = (ts) => {
    const m = String(ts || '').match(/\d{4}-(\d{2}-\d{2})[ T](\d{2}:\d{2})/);
    if (!m) return String(ts || '').slice(5, 16);
    return state.notes.trendRange === '24h' || sameDay ? m[2] : m[1];
  };
  const xLabels = labelIdxSet
    .map(
      (idx) =>
        `<text x="${xAt(idx)}" y="${height - 5}" text-anchor="middle" class="trend-axis">${esc(
          shortTime(items[idx]?.captured_at)
        )}</text>`
    )
    .join('');

  const linePts = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' ');
  const areaHtml =
    coords.length > 1
      ? `<polygon points="${coords[0].x.toFixed(1)},${(top + innerHeight).toFixed(
          1
        )} ${linePts} ${coords[coords.length - 1].x.toFixed(1)},${(top + innerHeight).toFixed(
          1
        )}" class="trend-area"/>`
      : '';
  const lineHtml =
    coords.length > 1 ? `<polyline points="${linePts}" class="trend-line"/>` : '';
  const pointsHtml = coords
    .map(
      (c) =>
        `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(
          1
        )}" r="3.5" class="trend-point"><title>${esc(
          `${c.time} ｜ ${labelMap[metricKey]}：${fmt(c.val)}`
        )}</title></circle>`
    )
    .join('');

  container.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(
    labelMap[metricKey]
  )}趋势图">${grid}${xLabels}${areaHtml}${lineHtml}${pointsHtml}</svg>`;
}

function renderNotesView() {
  renderNotesHead();
  renderNotesToolbar();
  renderNotesTable();
}

async function loadNotes(showToast = false) {
  try {
    const d = await api('/api/notes');
    state.notes.items = d.items || [];
    state.notes.trendCache = {};
    // 清理已不存在的勾选 ID
    const validIds = new Set(state.notes.items.map((x) => x.id));
    state.notes.checkedIds = new Set([...state.notes.checkedIds].filter((id) => validIds.has(id)));
    if (state.view === 'notes') renderNotesView();
    if (showToast) showNotice('笔记监控列表已刷新', 'success');
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function refreshSingleNote(id) {
  try {
    await api(`/api/notes/${id}/refresh`, { method: 'POST' });
    showNotice('笔记最新数据已采集更新', 'success');
    await loadNotes();
  } catch (e) {
    showNotice(e.message, 'error');
    await loadNotes();
  }
}

async function refreshAllNotes() {
  const btn = $('#headPrimaryAction');
  if (btn) btn.disabled = true;
  try {
    const d = await api('/api/notes/refresh-all', { method: 'POST' });
    showNotice(
      d.errors?.length ? `采集完成，其中 ${d.errors.length} 篇出现异常` : '全部监控笔记采集完成',
      d.errors?.length ? 'error' : 'success'
    );
  } catch (e) {
    showNotice(e.message, 'error');
  } finally {
    if (btn) btn.disabled = false;
    await loadNotes();
  }
}

async function deleteSingleNote(id) {
  const ok = await confirmDialog({
    title: '移出笔记监控',
    message: '删除后将清除该笔记的历史监控快照与趋势记录，确定继续吗？',
    confirmText: '确认删除',
  });
  if (!ok) return;
  try {
    await api(`/api/notes/${id}`, { method: 'DELETE' });
    state.notes.checkedIds.delete(id);
    showNotice('已移出笔记监控', 'success');
    await loadNotes();
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function batchDeleteNotes() {
  const ids = [...state.notes.checkedIds];
  if (!ids.length) return;
  const ok = await confirmDialog({
    title: `批量删除 ${ids.length} 篇监控笔记`,
    message: '删除后将同时清除所选笔记的历史趋势快照，确定继续吗？',
    confirmText: '确认删除',
  });
  if (!ok) return;
  let failed = 0;
  for (const id of ids) {
    try {
      await api(`/api/notes/${id}`, { method: 'DELETE' });
    } catch (_e) {
      failed += 1;
    }
  }
  state.notes.checkedIds.clear();
  showNotice(
    failed ? `批量删除完成，${failed} 篇失败` : `已删除 ${ids.length} 篇笔记监控`,
    failed ? 'error' : 'success'
  );
  await loadNotes();
}

/* ==========================================================================
   视图二：账号监控（对标「店铺监控」）
   ========================================================================== */

function getFilteredAccounts() {
  const st = state.accounts;
  const q = st.query.trim().toLowerCase();
  let list = st.items.filter((a) => {
    if (st.filter === 'new' && !(a.new_notes || []).length) return false;
    if (st.filter === 'error' && !a.last_error) return false;
    if (!q) return true;
    return (
      String(a.nickname || '').toLowerCase().includes(q) ||
      String(a.user_id || '').toLowerCase().includes(q)
    );
  });

  if (st.sort === 'followers_desc') {
    list = [...list].sort(
      (a, b) => Number(b.latest?.followers || 0) - Number(a.latest?.followers || 0)
    );
  } else if (st.sort === 'interactions_desc') {
    list = [...list].sort(
      (a, b) => Number(b.latest?.interactions || 0) - Number(a.latest?.interactions || 0)
    );
  } else if (st.sort === 'new_desc') {
    list = [...list].sort((a, b) => (b.new_notes || []).length - (a.new_notes || []).length);
  }
  return list;
}

function renderAccountsHead() {
  const items = state.accounts.items;
  const total = items.length;
  const totalFollowers = items.reduce((acc, a) => acc + Number(a.latest?.followers || 0), 0);
  const totalNewNotes = items.reduce((acc, a) => acc + (a.new_notes || []).length, 0);
  const errorCount = items.filter((a) => !!a.last_error).length;

  $('#pageHead').innerHTML = `
    <div class="page-title-row">
      <div class="page-title-left">
        <h1>账号监控</h1>
        <div class="subtitle">持续跟踪对标博主粉丝、获赞收藏及主页首屏新发布笔记动态。</div>
      </div>
      <div class="page-title-actions">
        <button class="btn-page-primary" id="headPrimaryAction" type="button">${ICON.refresh}<span>立即采集</span></button>
      </div>
    </div>
    <div class="metrics-grid">
      <div class="metric-card clickable-card" data-acc-kpi="all">
        <div class="metric-icon-box icon-box-red">${ICON.kpiUsers}</div>
        <div class="metric-content">
          <div class="label">监控账号</div>
          <div class="val">${fmt(total)}</div>
        </div>
      </div>
      <div class="metric-card">
        <div class="metric-icon-box icon-box-blue">${ICON.kpiBar}</div>
        <div class="metric-content">
          <div class="label">覆盖粉丝总量</div>
          <div class="val">${esc(fmtCount(totalFollowers))}</div>
        </div>
      </div>
      <div class="metric-card clickable-card" data-acc-kpi="new">
        <div class="metric-icon-box icon-box-blue">${ICON.kpiSpark}</div>
        <div class="metric-content">
          <div class="label">发现新增笔记</div>
          <div class="val">${totalNewNotes > 0 ? `+${fmt(totalNewNotes)}` : '0'}</div>
        </div>
      </div>
      <div class="metric-card clickable-card" data-acc-kpi="error">
        <div class="metric-icon-box icon-box-red">${ICON.kpiAlert}</div>
        <div class="metric-content">
          <div class="label">异常账号</div>
          <div class="val">${fmt(errorCount)}</div>
        </div>
      </div>
    </div>`;

  $('#headPrimaryAction').onclick = () => refreshAllAccounts();
  $$('[data-acc-kpi]').forEach((card) => {
    card.onclick = () => {
      state.accounts.filter = card.dataset.accKpi;
      state.accounts.page = 1;
      renderAccountsView();
    };
  });
}

function renderAccountsToolbar() {
  const st = state.accounts;
  $('#kwStrip').hidden = true;
  $('#toolbar').innerHTML = `
    <div class="searchbox">
      ${ICON.search}
      <input id="tbSearchInput" value="${esc(st.query)}" placeholder="搜索账号昵称 / user_id" />
    </div>
    <select class="selectbox" id="tbSortSelect">
      <option value="default" ${st.sort === 'default' ? 'selected' : ''}>排序：默认顺序</option>
      <option value="followers_desc" ${st.sort === 'followers_desc' ? 'selected' : ''}>排序：粉丝从高到低</option>
      <option value="interactions_desc" ${st.sort === 'interactions_desc' ? 'selected' : ''}>排序：获赞收藏 ↓</option>
      <option value="new_desc" ${st.sort === 'new_desc' ? 'selected' : ''}>排序：新增笔记多→少</option>
    </select>
    <select class="selectbox" id="tbFilterSelect">
      <option value="all" ${st.filter === 'all' ? 'selected' : ''}>状态：全部</option>
      <option value="new" ${st.filter === 'new' ? 'selected' : ''}>状态：有新增笔记</option>
      <option value="error" ${st.filter === 'error' ? 'selected' : ''}>状态：刷新异常</option>
    </select>
    <select class="selectbox" id="tbPageSizeSelect">
      <option value="15" ${st.pageSize === 15 ? 'selected' : ''}>每页：15</option>
      <option value="30" ${st.pageSize === 30 ? 'selected' : ''}>每页：30</option>
      <option value="50" ${st.pageSize === 50 ? 'selected' : ''}>每页：50</option>
    </select>
    <div class="grow"></div>
    <button class="btn-tool" id="tbExportBtn" type="button">${ICON.export}<span>导出</span></button>
    <button class="btn-tool danger" id="tbBatchDelBtn" type="button" ${st.checkedIds.size ? '' : 'disabled'}>删除${
      st.checkedIds.size ? ` (${st.checkedIds.size})` : ''
    }</button>
    <button class="btn-tool" id="tbAddBtn" type="button">${ICON.plus}<span>添加账号</span></button>
    <button class="btn-tool" id="tbSettingsBtn" type="button">${ICON.settings}<span>设置</span></button>
    <button class="btn-tool" id="tbRefreshBtn" type="button">${ICON.refresh}<span>刷新</span></button>`;

  $('#tbSearchInput').oninput = (e) => {
    st.query = e.target.value;
    st.page = 1;
    renderAccountsTable();
  };
  $('#tbSortSelect').onchange = (e) => {
    st.sort = e.target.value;
    st.page = 1;
    renderAccountsTable();
  };
  $('#tbFilterSelect').onchange = (e) => {
    st.filter = e.target.value;
    st.page = 1;
    renderAccountsTable();
  };
  $('#tbPageSizeSelect').onchange = (e) => {
    st.pageSize = Number(e.target.value);
    st.page = 1;
    renderAccountsTable();
  };
  $('#tbExportBtn').onclick = () => openExportModal('accounts');
  $('#tbBatchDelBtn').onclick = () => batchDeleteAccounts();
  $('#tbAddBtn').onclick = () => openAddAccountModal();
  $('#tbSettingsBtn').onclick = () => openSettingsModal();
  $('#tbRefreshBtn').onclick = () => loadAccounts(true);
}

function renderAccountsTable() {
  const st = state.accounts;
  const filtered = getFilteredAccounts();
  const total = filtered.length;
  const totalPages = Math.max(1, Math.ceil(total / st.pageSize));
  if (st.page > totalPages) st.page = totalPages;
  const start = (st.page - 1) * st.pageSize;
  const pageItems = filtered.slice(start, start + st.pageSize);

  if (pageItems.length && !filtered.some((x) => Number(x.id) === Number(st.selectedId))) {
    st.selectedId = pageItems[0].id;
  }
  if (!filtered.length) st.selectedId = null;

  const allPageChecked =
    pageItems.length > 0 && pageItems.every((item) => st.checkedIds.has(item.id));

  const rowsHtml = pageItems.length
    ? pageItems
        .map((a) => {
          const s = a.latest || {};
          const d = a.delta || {};
          const rc = a.raw_counts || {};
          const nn = a.new_notes || [];
          const selected = Number(st.selectedId) === Number(a.id);
          const checked = st.checkedIds.has(a.id);
          const fDelta = Number(d.followers || 0);
          const iDelta = Number(d.interactions || 0);
          const statusHtml = a.last_error
            ? `<span class="status-badge danger" title="${esc(a.last_error)}">刷新异常</span>`
            : '<span class="status-badge success">数据已更新</span>';

          return `<tr class="data-row ${selected ? 'selected-row' : ''}" data-acc-id="${a.id}">
            <td><input type="checkbox" class="row-check" data-check-id="${a.id}" ${
              checked ? 'checked' : ''
            } /></td>
            <td class="align-left">
              <div class="item-cell">
                ${
                  a.avatar
                    ? `<img class="item-avatar" src="${esc(
                        a.avatar
                      )}" referrerpolicy="no-referrer" alt="" />`
                    : `<div class="item-avatar-fallback">${esc((a.nickname || '账').slice(0, 1))}</div>`
                }
                <div class="item-copy">
                  <a class="item-title-link" href="${esc(
                    a.profile_url
                  )}" target="_blank" rel="noopener noreferrer">${esc(a.nickname || a.user_id)}</a>
                  <span class="item-sub ${a.last_error ? 'accent' : ''}">${
                    a.last_error ? esc(a.last_error) : `ID: ${esc(a.user_id)}`
                  }</span>
                </div>
              </div>
            </td>
            <td class="num">
              <span class="metric-value">${esc(fmtCount(s.followers, rc.followers))}</span>
              ${
                fDelta !== 0
                  ? `<span class="metric-hint" style="color:${fDelta > 0 ? 'var(--red)' : 'var(--green)'}">${fmtSigned(
                      fDelta
                    )}</span>`
                  : ''
              }
            </td>
            <td class="num">${esc(fmtCount(s.following, rc.following))}</td>
            <td class="num">
              <span class="metric-value">${esc(fmtCount(s.interactions, rc.interactions))}</span>
              ${
                iDelta !== 0
                  ? `<span class="metric-hint" style="color:${iDelta > 0 ? 'var(--red)' : 'var(--green)'}">${fmtSigned(
                      iDelta
                    )}</span>`
                  : ''
              }
            </td>
            <td class="num">${fmt(s.note_count)}</td>
            <td class="num">${
              nn.length
                ? `<span class="metric-value positive">+${nn.length} 篇</span>`
                : '<span class="metric-hint">0</span>'
            }</td>
            <td>${splitTimeLines(a.updated_at)}</td>
            <td>${statusHtml}</td>
            <td><button class="more-btn" type="button" data-acc-more="${a.id}" title="更多操作">…</button></td>
          </tr>`;
        })
        .join('')
    : `<tr><td colspan="10" class="empty-cell">暂无监控中的账号，点击右上角「+ 添加账号」粘贴主页分享口令</td></tr>`;

  $('#content').innerHTML = `
    <div class="tablewrap">
      <table>
        <colgroup>
          <col style="width:42px" />
          <col style="width:27%" />
          <col style="width:11%" />
          <col style="width:8%" />
          <col style="width:12%" />
          <col style="width:9%" />
          <col style="width:9%" />
          <col style="width:11%" />
          <col style="width:94px" />
          <col style="width:54px" />
        </colgroup>
        <thead>
          <tr>
            <th><input type="checkbox" id="checkAllPage" ${allPageChecked ? 'checked' : ''} /></th>
            <th class="align-left">账号</th>
            <th>粉丝</th>
            <th>关注</th>
            <th>获赞与收藏</th>
            <th title="仅统计主页首屏可见笔记条数">首屏笔记</th>
            <th>新增笔记</th>
            <th>最近更新时间</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>
    ${buildPagerHtml(total, st.checkedIds.size, st.page, st.pageSize)}`;

  bindPagerEvents(st, renderAccountsTable);

  $('#checkAllPage')?.addEventListener('change', (e) => {
    pageItems.forEach((item) => {
      if (e.target.checked) st.checkedIds.add(item.id);
      else st.checkedIds.delete(item.id);
    });
    renderAccountsToolbar();
    renderAccountsTable();
  });

  $$('.row-check').forEach((cb) => {
    cb.onclick = (e) => e.stopPropagation();
    cb.onchange = (e) => {
      const id = Number(cb.dataset.checkId);
      if (e.target.checked) st.checkedIds.add(id);
      else st.checkedIds.delete(id);
      renderAccountsToolbar();
      renderAccountsTable();
    };
  });

  $$('tr.data-row[data-acc-id]').forEach((tr) => {
    tr.onclick = (e) => {
      if (e.target.closest('a,button,input')) return;
      st.selectedId = Number(tr.dataset.accId);
      $$('tr.data-row').forEach((r) => r.classList.remove('selected-row'));
      tr.classList.add('selected-row');
      const acc = st.items.find((x) => Number(x.id) === Number(st.selectedId));
      renderAccountDock(acc);
    };
  });

  $$('[data-acc-more]').forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      const acc = st.items.find((x) => Number(x.id) === Number(btn.dataset.accMore));
      if (acc) openAccountActionModal(acc);
    };
  });

  const selectedAcc = st.items.find((x) => Number(x.id) === Number(st.selectedId));
  renderAccountDock(selectedAcc);
}

function renderAccountDock(acc) {
  const dock = $('#dockCard');
  if (!acc) {
    dock.hidden = true;
    return;
  }
  dock.hidden = false;
  const s = acc.latest || {};
  const rc = acc.raw_counts || {};
  const nn = acc.new_notes || [];

  const avatarHtml = acc.avatar
    ? `<img src="${esc(acc.avatar)}" alt="" referrerpolicy="no-referrer" class="dock-thumb circle" />`
    : `<div class="dock-thumb circle" style="display:grid;place-items:center;background:var(--red-soft);color:var(--red);font-size:32px;font-weight:600">${esc(
        (acc.nickname || '账').slice(0, 1)
      )}</div>`;

  const newNotesHtml = nn.length
    ? `<div class="dock-new-notes-list">${nn
        .map(
          (n) => `<a class="dock-new-note-item" href="${esc(
            n.note_url
          )}" target="_blank" rel="noopener noreferrer">
            ${n.cover ? `<img src="${esc(n.cover)}" referrerpolicy="no-referrer" alt="" />` : ''}
            <div style="min-width:0;flex:1">
              <div class="dock-new-note-title">${esc(n.title || '无标题笔记')}</div>
              <div class="dock-new-note-meta">点赞 ${esc(fmtCount(n.liked))}</div>
            </div>
          </a>`
        )
        .join('')}</div>`
    : '<div style="height:142px;display:grid;place-items:center;color:var(--ink3);font-size:12px">本轮监测暂未发现该博主新发布的笔记</div>';

  dock.innerHTML = `
    <div class="dock-detail">
      <div>
        <div class="dock-title-line">账号详情（已选择 1 个账号）</div>
        <div class="dock-detail-body">
          ${avatarHtml}
          <div class="dock-info">
            <div class="dock-product-title">${esc(acc.nickname || acc.user_id)}</div>
            <div class="dock-shop-row">
              <span>ID: ${esc(acc.user_id)}</span>
              <span>|</span>
              <span>更新于 ${esc(acc.updated_at || '—')}</span>
            </div>
            <div class="dock-metrics-grid">
              <div class="dock-metric-box"><small>粉丝数</small><b class="red">${esc(
                fmtCount(s.followers, rc.followers)
              )}</b></div>
              <div class="dock-metric-box"><small>关注数</small><b>${esc(
                fmtCount(s.following, rc.following)
              )}</b></div>
              <div class="dock-metric-box"><small>获赞与收藏</small><b>${esc(
                fmtCount(s.interactions, rc.interactions)
              )}</b></div>
              <div class="dock-metric-box"><small>新增笔记</small><b class="red">${
                nn.length ? `+${nn.length}` : '0'
              }</b></div>
            </div>
          </div>
        </div>
      </div>
      <div class="dock-links-row">
        <a href="${esc(
          acc.profile_url
        )}" target="_blank" rel="noopener noreferrer" class="dock-link-btn">${ICON.external}<span>打开主页</span></a>
        <button id="dockCopyBtn" type="button" class="dock-link-btn">${ICON.copy}<span>复制链接</span></button>
        <button id="dockRefreshBtn" type="button" class="dock-link-btn">${ICON.refresh}<span>刷新此号</span></button>
      </div>
    </div>
    <div class="dock-trend">
      <div class="trend-head">
        <div class="trend-head-left">
          <span class="trend-title">新增笔记动态</span>
        </div>
        <div class="trend-head-right">
          <div class="trend-summary-text">本轮检测到 ${nn.length} 篇新发布笔记</div>
        </div>
      </div>
      ${newNotesHtml}
    </div>`;

  $('#dockCopyBtn').onclick = () => copyText(acc.profile_url, '博主主页链接已复制');
  $('#dockRefreshBtn').onclick = () => refreshSingleAccount(acc.id);
}

function renderAccountsView() {
  renderAccountsHead();
  renderAccountsToolbar();
  renderAccountsTable();
}

async function loadAccounts(showToast = false) {
  try {
    const d = await api('/api/accounts');
    state.accounts.items = d.items || [];
    const validIds = new Set(state.accounts.items.map((x) => x.id));
    state.accounts.checkedIds = new Set(
      [...state.accounts.checkedIds].filter((id) => validIds.has(id))
    );
    if (state.view === 'accounts') renderAccountsView();
    if (showToast) showNotice('账号监控列表已刷新', 'success');
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function refreshSingleAccount(id) {
  try {
    await api(`/api/accounts/${id}/refresh`, { method: 'POST' });
    showNotice('账号最新数据已更新', 'success');
    await loadAccounts();
  } catch (e) {
    showNotice(e.message, 'error');
    await loadAccounts();
  }
}

async function refreshAllAccounts() {
  const btn = $('#headPrimaryAction');
  if (btn) btn.disabled = true;
  try {
    const d = await api('/api/accounts/refresh-all', { method: 'POST' });
    showNotice(
      d.errors?.length ? `采集完成，其中 ${d.errors.length} 个账号异常` : '全部监控账号采集完成',
      d.errors?.length ? 'error' : 'success'
    );
  } catch (e) {
    showNotice(e.message, 'error');
  } finally {
    if (btn) btn.disabled = false;
    await loadAccounts();
  }
}

async function deleteSingleAccount(id) {
  const ok = await confirmDialog({
    title: '移出账号监控',
    message: '删除后将同时清除该账号的历史快照与新增记录，确定继续吗？',
    confirmText: '确认删除',
  });
  if (!ok) return;
  try {
    await api(`/api/accounts/${id}`, { method: 'DELETE' });
    state.accounts.checkedIds.delete(id);
    showNotice('已移出账号监控', 'success');
    await loadAccounts();
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function batchDeleteAccounts() {
  const ids = [...state.accounts.checkedIds];
  if (!ids.length) return;
  const ok = await confirmDialog({
    title: `批量删除 ${ids.length} 个监控账号`,
    message: '删除后将同时清除所选账号的历史数据，确定继续吗？',
    confirmText: '确认删除',
  });
  if (!ok) return;
  let failed = 0;
  for (const id of ids) {
    try {
      await api(`/api/accounts/${id}`, { method: 'DELETE' });
    } catch (_e) {
      failed += 1;
    }
  }
  state.accounts.checkedIds.clear();
  showNotice(
    failed ? `批量删除完成，${failed} 个失败` : `已删除 ${ids.length} 个账号监控`,
    failed ? 'error' : 'success'
  );
  await loadAccounts();
}

/* ==========================================================================
   视图三：关键词采集（对标「选品中心」）
   ========================================================================== */

function getFilteredSearchItems() {
  const st = state.search;
  const q = st.query.trim().toLowerCase();
  let list = st.items.filter((f) => {
    if (st.filter === 'new' && !f.is_new) return false;
    if (!q) return true;
    return (
      String(f.title || '').toLowerCase().includes(q) ||
      String(f.nickname || '').toLowerCase().includes(q) ||
      String(f.feed_id || '').toLowerCase().includes(q)
    );
  });

  if (st.sort === 'liked_desc') {
    list = [...list].sort((a, b) => Number(b.liked || 0) - Number(a.liked || 0));
  } else if (st.sort === 'collected_desc') {
    list = [...list].sort((a, b) => Number(b.collected || 0) - Number(a.collected || 0));
  } else if (st.sort === 'comments_desc') {
    list = [...list].sort((a, b) => Number(b.comments || 0) - Number(a.comments || 0));
  } else if (st.sort === 'date_desc') {
    list = [...list].sort((a, b) =>
      String(b.publish_date || '').localeCompare(String(a.publish_date || ''))
    );
  }
  return list;
}

function renderSearchHead() {
  const st = state.search;
  const meta = st.meta || {};
  const shown = Number(meta.count ?? st.items.length ?? 0);
  const poolRecent = Number(meta.pool_recent_count ?? shown);
  const poolTotal = Number(meta.pool_total_count ?? poolRecent);
  const newCnt = Number(meta.new_count ?? 0);
  const kwTotal = st.keywords.length;
  const job = state.activeSearchJob;

  const jobBadge = job
    ? `<span class="badge-collecting"><span class="badge-collecting-dot"></span><span>采集中「${esc(
        job.keyword
      )}」· ${esc(job.stage || '执行中')} · ${Math.round(Number(job.elapsed_seconds || 0))}s</span></span>`
    : '';

  $('#pageHead').innerHTML = `
    <div class="page-title-row">
      <div class="page-title-left">
        <h1>关键词采集</h1>
        <div class="subtitle">采集规则：最多点赞 · 一周内 · 点赞 ≥ 100；连续 5 屏无新增百赞笔记自动停止并沉淀至本地词池。</div>
      </div>
      <div class="page-title-actions">
        ${jobBadge}
        <button class="btn-page-primary" id="headPrimaryAction" type="button" ${
          job ? 'disabled' : ''
        }>${ICON.refresh}<span>${job ? '采集中…' : '立即采集'}</span></button>
      </div>
    </div>
    <div class="metrics-grid">
      <div class="metric-card">
        <div class="metric-icon-box icon-box-red">${ICON.kpiMonitor}</div>
        <div class="metric-content">
          <div class="label">当前池笔记</div>
          <div class="val">${fmt(shown)}</div>
        </div>
      </div>
      <div class="metric-card">
        <div class="metric-icon-box icon-box-blue">${ICON.kpiBar}</div>
        <div class="metric-content">
          <div class="label">近7天 / 累计池</div>
          <div class="val">${fmt(poolRecent)} / ${fmt(poolTotal)}</div>
        </div>
      </div>
      <div class="metric-card clickable-card" data-search-kpi="new">
        <div class="metric-icon-box icon-box-blue">${ICON.kpiSpark}</div>
        <div class="metric-content">
          <div class="label">本轮新发现</div>
          <div class="val">${newCnt > 0 ? `+${fmt(newCnt)}` : '0'}</div>
        </div>
      </div>
      <div class="metric-card">
        <div class="metric-icon-box icon-box-red">${ICON.kpiClock}</div>
        <div class="metric-content">
          <div class="label">历史关键词池</div>
          <div class="val">${fmt(kwTotal)}</div>
        </div>
      </div>
    </div>`;

  $('#headPrimaryAction').onclick = () => openKeywordCollectModal();
  $$('[data-search-kpi]').forEach((card) => {
    card.onclick = () => {
      state.search.filter = state.search.filter === 'new' ? 'all' : 'new';
      state.search.page = 1;
      renderSearchView();
    };
  });
}

function renderSearchToolbar() {
  const st = state.search;
  $('#toolbar').innerHTML = `
    <div class="searchbox">
      ${ICON.search}
      <input id="tbSearchInput" value="${esc(st.query)}" placeholder="在当前词池中筛选标题 / 作者" />
    </div>
    <select class="selectbox" id="tbScopeSelect">
      <option value="7d" ${st.scope === '7d' ? 'selected' : ''}>范围：仅看近7天</option>
      <option value="all" ${st.scope === 'all' ? 'selected' : ''}>范围：全部历史池</option>
    </select>
    <select class="selectbox" id="tbSortSelect">
      <option value="liked_desc" ${st.sort === 'liked_desc' ? 'selected' : ''}>排序：点赞从高到低</option>
      <option value="collected_desc" ${st.sort === 'collected_desc' ? 'selected' : ''}>排序：收藏从高到低</option>
      <option value="comments_desc" ${st.sort === 'comments_desc' ? 'selected' : ''}>排序：评论从高到低</option>
      <option value="date_desc" ${st.sort === 'date_desc' ? 'selected' : ''}>排序：发布时间 ↓</option>
    </select>
    <select class="selectbox" id="tbFilterSelect">
      <option value="all" ${st.filter === 'all' ? 'selected' : ''}>状态：全部笔记</option>
      <option value="new" ${st.filter === 'new' ? 'selected' : ''}>状态：仅看新发现</option>
    </select>
    <select class="selectbox" id="tbPageSizeSelect">
      <option value="15" ${st.pageSize === 15 ? 'selected' : ''}>每页：15</option>
      <option value="30" ${st.pageSize === 30 ? 'selected' : ''}>每页：30</option>
      <option value="50" ${st.pageSize === 50 ? 'selected' : ''}>每页：50</option>
    </select>
    <div class="grow"></div>
    <button class="btn-tool" id="tbExportBtn" type="button">${ICON.export}<span>导出</span></button>
    <button class="btn-tool primary-outline" id="tbAddBtn" type="button" ${
      state.activeSearchJob ? 'disabled' : ''
    }>${ICON.plus}<span>新词采集</span></button>
    <button class="btn-tool" id="tbSettingsBtn" type="button">${ICON.settings}<span>设置</span></button>
    <button class="btn-tool" id="tbRefreshBtn" type="button">${ICON.refresh}<span>刷新池</span></button>`;

  // 紧凑历史词池切换条
  const strip = $('#kwStrip');
  strip.hidden = false;
  const meta = st.meta;
  const metaSummary = meta
    ? `上轮扫描 ${fmt(meta.scanned_count ?? meta.total_count ?? 0)} 条 · ${
        meta.stop_reason_text || '采集已结束'
      } · ${meta.ran_at || ''}`
    : '点击右侧「新词采集」启动采集任务';

  const chipsHtml = st.keywords.length
    ? st.keywords
        .map(
          (k) =>
            `<button class="kw-chip ${
              k.keyword === st.currentKeyword ? 'active' : ''
            }" type="button" data-kw-chip="${esc(k.keyword)}">${esc(k.keyword)} (${fmt(
              k.recent_count
            )}/${fmt(k.total_count)})</button>`
        )
        .join('')
    : '<span class="kw-chip-meta">暂无历史词池</span>';

  strip.innerHTML = `<div class="kw-chips"><span class="kw-chip-label">历史词池：</span>${chipsHtml}</div><div class="kw-chip-meta">${esc(
    metaSummary
  )}</div>`;

  $$('[data-kw-chip]').forEach((btn) => {
    btn.onclick = () => loadKeywordPool(btn.dataset.kwChip, st.scope);
  });

  $('#tbSearchInput').oninput = (e) => {
    st.query = e.target.value;
    st.page = 1;
    renderSearchTable();
  };
  $('#tbScopeSelect').onchange = (e) => {
    st.scope = e.target.value;
    st.page = 1;
    if (st.currentKeyword) loadKeywordPool(st.currentKeyword, st.scope);
  };
  $('#tbSortSelect').onchange = (e) => {
    st.sort = e.target.value;
    st.page = 1;
    renderSearchTable();
  };
  $('#tbFilterSelect').onchange = (e) => {
    st.filter = e.target.value;
    st.page = 1;
    renderSearchTable();
  };
  $('#tbPageSizeSelect').onchange = (e) => {
    st.pageSize = Number(e.target.value);
    st.page = 1;
    renderSearchTable();
  };
  $('#tbExportBtn').onclick = () => openExportModal('search');
  $('#tbAddBtn').onclick = () => openKeywordCollectModal();
  $('#tbSettingsBtn').onclick = () => openSettingsModal();
  $('#tbRefreshBtn').onclick = () => {
    if (st.currentKeyword) loadKeywordPool(st.currentKeyword, st.scope, true);
    else loadLatestSearch();
  };
}

function renderSearchTable() {
  const st = state.search;
  const filtered = getFilteredSearchItems();
  const total = filtered.length;
  const totalPages = Math.max(1, Math.ceil(total / st.pageSize));
  if (st.page > totalPages) st.page = totalPages;
  const start = (st.page - 1) * st.pageSize;
  const pageItems = filtered.slice(start, start + st.pageSize);

  if (pageItems.length && !filtered.some((x) => x.feed_id === st.selectedId)) {
    st.selectedId = pageItems[0].feed_id;
  }
  if (!filtered.length) st.selectedId = null;

  const allPageChecked =
    pageItems.length > 0 && pageItems.every((item) => st.checkedIds.has(item.feed_id));

  const rowsHtml = pageItems.length
    ? pageItems
        .map((f) => {
          const selected = st.selectedId === f.feed_id;
          const checked = st.checkedIds.has(f.feed_id);
          const subTag = f.is_new
            ? '本轮新发现'
            : Number(f.seen_count || 1) > 1
            ? `已累计出现 ${fmt(f.seen_count)} 次`
            : `ID: ${f.feed_id}`;

          return `<tr class="data-row ${selected ? 'selected-row' : ''}" data-feed-id="${esc(
            f.feed_id
          )}">
            <td><input type="checkbox" class="row-check" data-check-feed="${esc(f.feed_id)}" ${
              checked ? 'checked' : ''
            } /></td>
            <td class="align-left">
              <div class="item-cell">
                ${
                  f.cover
                    ? `<img class="item-thumb" src="${esc(
                        f.cover
                      )}" referrerpolicy="no-referrer" alt="" />`
                    : '<div class="item-thumb" style="display:grid;place-items:center;color:#aaa">图</div>'
                }
                <div class="item-copy">
                  <a class="item-title-link" href="${esc(
                    f.note_url
                  )}" target="_blank" rel="noopener noreferrer" title="${esc(f.title)}">${esc(
            f.title || '(无标题)'
          )}</a>
                  <span class="item-sub ${f.is_new ? 'accent' : ''}">${esc(subTag)}</span>
                </div>
              </div>
            </td>
            <td class="align-left">
              <a class="author-link" href="${esc(
                f.profile_url
              )}" target="_blank" rel="noopener noreferrer">
                ${
                  f.avatar
                    ? `<img class="mini-avatar" src="${esc(
                        f.avatar
                      )}" referrerpolicy="no-referrer" alt="" />`
                    : ''
                }
                <span>${esc(f.nickname || '—')}</span>
              </a>
            </td>
            <td>${esc(f.publish_date || '—')}</td>
            <td class="num highlight" title="精确值：${fmt(f.liked)}">${esc(
            fmtCount(f.liked, f.liked_raw)
          )}</td>
            <td class="num" title="精确值：${fmt(f.collected)}">${esc(
            fmtCount(f.collected, f.collected_raw)
          )}</td>
            <td class="num" title="精确值：${fmt(f.comments)}">${esc(
            fmtCount(f.comments, f.comments_raw)
          )}</td>
            <td class="num" title="精确值：${fmt(f.shared)}">${esc(
            fmtCount(f.shared, f.shared_raw)
          )}</td>
            <td>${
              f.is_new
                ? '<span class="status-badge new">新发现</span>'
                : '<span class="status-badge success">已收录</span>'
            }</td>
            <td><button class="more-btn" type="button" data-feed-more="${esc(
              f.feed_id
            )}" title="更多操作">…</button></td>
          </tr>`;
        })
        .join('')
    : `<tr><td colspan="10" class="empty-cell">当前筛选范围内没有 100 赞以上的笔记，点击「+ 新词采集」或切换历史词池</td></tr>`;

  $('#content').innerHTML = `
    <div class="tablewrap">
      <table>
        <colgroup>
          <col style="width:42px" />
          <col style="width:31%" />
          <col style="width:14%" />
          <col style="width:10%" />
          <col style="width:8%" />
          <col style="width:8%" />
          <col style="width:7%" />
          <col style="width:7%" />
          <col style="width:84px" />
          <col style="width:54px" />
        </colgroup>
        <thead>
          <tr>
            <th><input type="checkbox" id="checkAllPage" ${allPageChecked ? 'checked' : ''} /></th>
            <th class="align-left">笔记</th>
            <th class="align-left">作者</th>
            <th>发布时间</th>
            <th>点赞</th>
            <th>收藏</th>
            <th>评论</th>
            <th>分享</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>
    ${buildPagerHtml(total, st.checkedIds.size, st.page, st.pageSize)}`;

  bindPagerEvents(st, renderSearchTable);

  $('#checkAllPage')?.addEventListener('change', (e) => {
    pageItems.forEach((item) => {
      if (e.target.checked) st.checkedIds.add(item.feed_id);
      else st.checkedIds.delete(item.feed_id);
    });
    renderSearchTable();
  });

  $$('.row-check').forEach((cb) => {
    cb.onclick = (e) => e.stopPropagation();
    cb.onchange = (e) => {
      const fid = cb.dataset.checkFeed;
      if (e.target.checked) st.checkedIds.add(fid);
      else st.checkedIds.delete(fid);
      renderSearchTable();
    };
  });

  $$('tr.data-row[data-feed-id]').forEach((tr) => {
    tr.onclick = (e) => {
      if (e.target.closest('a,button,input')) return;
      st.selectedId = tr.dataset.feedId;
      $$('tr.data-row').forEach((r) => r.classList.remove('selected-row'));
      tr.classList.add('selected-row');
      const feed = st.items.find((x) => x.feed_id === st.selectedId);
      renderSearchDock(feed);
    };
  });

  $$('[data-feed-more]').forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      const feed = st.items.find((x) => x.feed_id === btn.dataset.feedMore);
      if (feed) openFeedActionModal(feed);
    };
  });

  const selectedFeed = st.items.find((x) => x.feed_id === st.selectedId);
  renderSearchDock(selectedFeed);
}

function renderSearchDock(feed) {
  const dock = $('#dockCard');
  if (!feed) {
    dock.hidden = true;
    return;
  }
  dock.hidden = false;
  const imgHtml = feed.cover
    ? `<img src="${esc(feed.cover)}" alt="" referrerpolicy="no-referrer" class="dock-thumb" />`
    : '<div class="dock-thumb" style="display:grid;place-items:center;color:#aaa">图</div>';

  dock.innerHTML = `
    <div class="dock-detail">
      <div>
        <div class="dock-title-line">笔记详情（已选择 1 篇笔记）</div>
        <div class="dock-detail-body">
          ${imgHtml}
          <div class="dock-info">
            <div class="dock-product-title" title="${esc(feed.title)}">${esc(
              feed.title || '(无标题)'
            )}</div>
            <div class="dock-shop-row">
              <span style="font-weight:500;color:var(--ink)">${esc(feed.nickname || '—')}</span>
              <span>|</span>
              <span>发布于 ${esc(feed.publish_date || '—')}</span>
            </div>
            <div class="dock-metrics-grid">
              <div class="dock-metric-box"><small>点赞</small><b class="red">${esc(
                fmtCount(feed.liked, feed.liked_raw)
              )}</b></div>
              <div class="dock-metric-box"><small>收藏</small><b>${esc(
                fmtCount(feed.collected, feed.collected_raw)
              )}</b></div>
              <div class="dock-metric-box"><small>评论</small><b>${esc(
                fmtCount(feed.comments, feed.comments_raw)
              )}</b></div>
              <div class="dock-metric-box"><small>分享</small><b>${esc(
                fmtCount(feed.shared, feed.shared_raw)
              )}</b></div>
            </div>
          </div>
        </div>
      </div>
      <div class="dock-links-row">
        <a href="${esc(
          feed.note_url
        )}" target="_blank" rel="noopener noreferrer" class="dock-link-btn">${ICON.external}<span>查看原笔记</span></a>
        <button id="dockCopyBtn" type="button" class="dock-link-btn">${ICON.copy}<span>复制链接</span></button>
      </div>
    </div>
    <div class="dock-trend">
      <div class="trend-head">
        <div class="trend-head-left">
          <span class="trend-title">一键转入持续监控</span>
        </div>
        <div class="trend-head-right">
          <div class="trend-summary-text">词池「${esc(
            state.search.currentKeyword || '-'
          )}」 · 出现 ${fmt(feed.seen_count || 1)} 次</div>
        </div>
      </div>
      <div class="dock-quick-actions">
        <button class="action-tile primary" id="dockWatchNoteBtn" type="button">
          <span class="action-icon">☆</span>
          <span><strong>加入笔记监控</strong><small>持续记录点赞/收藏/评论增速曲线</small></span>
        </button>
        <button class="action-tile" id="dockWatchAccBtn" type="button">
          <span class="action-icon">账</span>
          <span><strong>加入账号监控</strong><small>追踪博主粉丝变化与最新笔记</small></span>
        </button>
      </div>
      <div class="trend-note" style="margin-top:12px">笔记 ID：${esc(
        feed.feed_id
      )} ｜ 博主 ID：${esc(feed.user_id || '—')}</div>
    </div>`;

  $('#dockCopyBtn').onclick = () => copyText(feed.note_url, '笔记链接已复制到剪贴板');
  $('#dockWatchNoteBtn').onclick = () => watchFeedNote(feed);
  $('#dockWatchAccBtn').onclick = () => watchFeedAccount(feed);
}

function renderSearchView() {
  renderSearchHead();
  renderSearchToolbar();
  renderSearchTable();
}

async function loadPoolKeywords() {
  try {
    const d = await api('/api/search/keywords');
    state.search.keywords = d.items || [];
    return state.search.keywords;
  } catch (_e) {
    return [];
  }
}

async function loadKeywordPool(keyword, scope = state.search.scope, showToast = false) {
  if (!keyword) return;
  state.search.currentKeyword = keyword;
  state.search.scope = scope;
  try {
    const d = await api(
      `/api/search/pool?keyword=${encodeURIComponent(keyword)}&scope=${encodeURIComponent(scope)}`
    );
    state.search.meta = d;
    state.search.items = d.feeds || [];
    state.search.page = 1;
    await loadPoolKeywords();
    if (state.view === 'search') renderSearchView();
    if (showToast) showNotice(`已加载词池「${keyword}」`, 'success');
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function loadLatestSearch() {
  const kwItems = await loadPoolKeywords();
  try {
    const d = await api('/api/search/latest');
    if (d.has_result && d.keyword) {
      await loadKeywordPool(d.keyword, state.search.scope);
      return;
    }
  } catch (_e) {
    // 忽略
  }
  if (kwItems.length) {
    await loadKeywordPool(kwItems[0].keyword, state.search.scope);
  } else if (state.view === 'search') {
    renderSearchView();
  }
}

async function watchFeedAccount(f) {
  try {
    await api('/api/accounts/watch', {
      method: 'POST',
      body: JSON.stringify({
        user_id: f.user_id,
        xsec_token: f.xsec_token,
        nickname: f.nickname,
      }),
    });
    showNotice(`已加入账号监控：${f.nickname || f.user_id}`, 'success');
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

async function watchFeedNote(f) {
  try {
    await api('/api/notes/watch', {
      method: 'POST',
      body: JSON.stringify({
        feed_id: f.feed_id,
        xsec_token: f.xsec_token,
        title: f.title,
        author: f.nickname,
        user_id: f.user_id,
        cover: f.cover,
      }),
    });
    showNotice('已加入单篇笔记监控', 'success');
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

/* 后台关键词采集任务轮询 */
function stopSearchJobPolling() {
  if (searchJobTimer) {
    clearInterval(searchJobTimer);
    searchJobTimer = null;
  }
  state.activeSearchJob = null;
}

async function pollSearchJob(jobId) {
  if (!jobId) return;
  try {
    const d = await api(`/api/search/jobs/${encodeURIComponent(jobId)}`);
    const job = d.job;
    if (!job) {
      stopSearchJobPolling();
      if (state.view === 'search') renderSearchView();
      return;
    }
    if (job.status === 'queued' || job.status === 'running') {
      state.activeSearchJob = job;
      if (state.view === 'search') renderSearchHead();
      return;
    }
    stopSearchJobPolling();
    if (job.status === 'done') {
      const r = job.result || {};
      const newTip = r.new_count > 0 ? `，新发现 ${fmt(r.new_count)} 篇` : '';
      showNotice(`「${job.keyword}」采集完成：达标 ${fmt(r.matched_count || 0)} 篇${newTip}`, 'success');
      await loadKeywordPool(job.keyword, state.search.scope);
      checkStatus();
    } else {
      showNotice(job.error || '关键词采集失败', 'error');
      if (state.view === 'search') renderSearchView();
      checkStatus();
    }
  } catch (_e) {
    // 忽略瞬态轮询异常
  }
}

function startSearchJobPolling(job) {
  stopSearchJobPolling();
  state.activeSearchJob = job;
  if (state.view === 'search') renderSearchView();
  searchJobTimer = setInterval(() => pollSearchJob(job.job_id), 1500);
}

async function restoreActiveSearchJob() {
  try {
    const d = await api('/api/search/jobs/current');
    if (d.has_active && d.job) {
      startSearchJobPolling(d.job);
    }
  } catch (_e) {
    // 忽略
  }
}

async function startKeywordSearch(keyword) {
  const kw = String(keyword || '').trim();
  if (!kw) return showNotice('请输入关键词', 'error');
  try {
    const d = await api('/api/search/start', {
      method: 'POST',
      body: JSON.stringify({ keyword: kw }),
    });
    showNotice(`已启动后台采集「${kw}」，连续 5 屏无新增百赞笔记后自动停止`, 'success');
    startSearchJobPolling(d.job);
  } catch (e) {
    showNotice(e.message, 'error');
  }
}

/* ==========================================================================
   各类弹窗（行操作宫格、添加/采集、导出、全局设置）
   ========================================================================== */

function openActionModal({ title, subtitle, tiles }) {
  const overlay = $('#actionOverlay');
  $('#actionTitle').textContent = title;
  $('#actionSubtitle').textContent = subtitle || '—';
  const grid = $('#actionGrid');
  grid.innerHTML = tiles
    .map(
      (t, i) => `<button class="action-tile ${t.tone || ''}" type="button" data-tile-idx="${i}">
        <span class="action-icon">${t.icon}</span>
        <span><strong>${esc(t.label)}</strong><small>${esc(t.desc)}</small></span>
      </button>`
    )
    .join('');

  $$('[data-tile-idx]').forEach((btn) => {
    btn.onclick = () => {
      overlay.hidden = true;
      tiles[Number(btn.dataset.tileIdx)].onClick();
    };
  });
  overlay.hidden = false;
}

function openNoteActionModal(note) {
  openActionModal({
    title: '笔记操作',
    subtitle: note.title || note.feed_id,
    tiles: [
      {
        icon: '↻',
        label: '立即刷新',
        desc: '立即获取一次最新点赞/收藏/评论',
        tone: 'primary',
        onClick: () => refreshSingleNote(note.id),
      },
      {
        icon: '↗',
        label: '打开原笔记',
        desc: '在浏览器中查看小红书原页面',
        onClick: () => openExternalUrl(note.note_url),
      },
      {
        icon: '⧉',
        label: '复制笔记链接',
        desc: '复制小红书链接到剪贴板',
        onClick: () => copyText(note.note_url, '笔记链接已复制'),
      },
      {
        icon: '−',
        label: '移出监控',
        desc: '删除该笔记及历史快照数据',
        tone: 'danger',
        onClick: () => deleteSingleNote(note.id),
      },
    ],
  });
}

function openAccountActionModal(acc) {
  openActionModal({
    title: '账号操作',
    subtitle: acc.nickname || acc.user_id,
    tiles: [
      {
        icon: '↻',
        label: '立即刷新',
        desc: '立即获取最新粉丝与主页新笔记',
        tone: 'primary',
        onClick: () => refreshSingleAccount(acc.id),
      },
      {
        icon: '↗',
        label: '打开小红书主页',
        desc: '在浏览器中查看博主主页',
        onClick: () => openExternalUrl(acc.profile_url),
      },
      {
        icon: '⧉',
        label: '复制主页链接',
        desc: '复制博主主页链接到剪贴板',
        onClick: () => copyText(acc.profile_url, '主页链接已复制'),
      },
      {
        icon: '−',
        label: '移出监控',
        desc: '删除该账号及历史监控记录',
        tone: 'danger',
        onClick: () => deleteSingleAccount(acc.id),
      },
    ],
  });
}

function openFeedActionModal(feed) {
  openActionModal({
    title: '采集笔记操作',
    subtitle: feed.title || feed.feed_id,
    tiles: [
      {
        icon: '☆',
        label: '加入笔记监控',
        desc: '持续追踪该笔记的增速与趋势曲线',
        tone: 'primary',
        onClick: () => watchFeedNote(feed),
      },
      {
        icon: '账',
        label: '加入账号监控',
        desc: '追踪作者粉丝变动与新发笔记',
        onClick: () => watchFeedAccount(feed),
      },
      {
        icon: '↗',
        label: '打开原笔记',
        desc: '跳转到小红书查看原内容',
        onClick: () => openExternalUrl(feed.note_url),
      },
      {
        icon: '⧉',
        label: '复制笔记链接',
        desc: '复制笔记链接到剪贴板',
        onClick: () => copyText(feed.note_url, '笔记链接已复制'),
      },
    ],
  });
}

function openAddNoteModal() {
  const overlay = $('#addOverlay');
  $('#addModalTitle').textContent = '添加笔记监控';
  $('#addModalDesc').textContent = '粘贴小红书笔记分享口令或链接，系统自动解析 feed_id 和 xsec_token。';
  $('#addModalBody').innerHTML = `
    <textarea class="import-text" id="modalShareText" placeholder="例如：复制小红书笔记分享口令粘贴到这里…"></textarea>
    <details class="manual-fold">
      <summary>高级：手动输入 feed_id / xsec_token</summary>
      <div class="manual-fields">
        <input class="field-input" id="modalManualId" placeholder="feed_id" />
        <input class="field-input" id="modalManualToken" placeholder="xsec_token" />
        <input class="field-input full" id="modalManualName" placeholder="备注标题（可选）" />
      </div>
    </details>
    <div class="import-hint">添加后将自动抓取一次最新互动数据作为基线快照。</div>
    <div class="settings-actions">
      <button class="btn" id="addModalCancel" type="button">取消</button>
      <button class="btn primary" id="addModalSubmit" type="button">提交添加</button>
    </div>`;

  overlay.hidden = false;
  $('#modalShareText').focus();
  $('#addModalCancel').onclick = () => {
    overlay.hidden = true;
  };
  $('#addModalSubmit').onclick = async () => {
    const share = $('#modalShareText').value.trim();
    const fid = $('#modalManualId').value.trim();
    const token = $('#modalManualToken').value.trim();
    const title = $('#modalManualName').value.trim();
    const btn = $('#addModalSubmit');
    btn.disabled = true;
    btn.textContent = '解析中…';
    try {
      if (share) {
        const d = await api('/api/notes/watch-share', {
          method: 'POST',
          body: JSON.stringify({ text: share }),
        });
        showNotice(`已识别并加入笔记监控：${d.item.title || d.item.feed_id}`, 'success');
      } else if (fid) {
        await api('/api/notes/watch', {
          method: 'POST',
          body: JSON.stringify({ feed_id: fid, xsec_token: token, title }),
        });
        showNotice('已加入单篇笔记监控', 'success');
      } else {
        throw new Error('请粘贴分享口令或填写 feed_id');
      }
      overlay.hidden = true;
      await loadNotes();
    } catch (e) {
      showNotice(e.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = '提交添加';
    }
  };
}

function openAddAccountModal() {
  const overlay = $('#addOverlay');
  $('#addModalTitle').textContent = '添加账号监控';
  $('#addModalDesc').textContent = '粘贴小红书博主主页分享口令，例如：@某某 在小红书收获了... https://xhslink.cn/...';
  $('#addModalBody').innerHTML = `
    <textarea class="import-text" id="modalShareText" placeholder="粘贴小红书账号主页分享口令或链接…"></textarea>
    <details class="manual-fold">
      <summary>高级：手动输入 user_id / xsec_token</summary>
      <div class="manual-fields">
        <input class="field-input" id="modalManualId" placeholder="user_id" />
        <input class="field-input" id="modalManualToken" placeholder="xsec_token" />
        <input class="field-input full" id="modalManualName" placeholder="备注昵称（可选）" />
      </div>
    </details>
    <div class="import-hint">添加后将自动记录当前主页首屏笔记作为基线，后续新发笔记将高亮提示。</div>
    <div class="settings-actions">
      <button class="btn" id="addModalCancel" type="button">取消</button>
      <button class="btn primary" id="addModalSubmit" type="button">提交添加</button>
    </div>`;

  overlay.hidden = false;
  $('#modalShareText').focus();
  $('#addModalCancel').onclick = () => {
    overlay.hidden = true;
  };
  $('#addModalSubmit').onclick = async () => {
    const share = $('#modalShareText').value.trim();
    const uid = $('#modalManualId').value.trim();
    const token = $('#modalManualToken').value.trim();
    const nickname = $('#modalManualName').value.trim();
    const btn = $('#addModalSubmit');
    btn.disabled = true;
    btn.textContent = '解析中…';
    try {
      if (share) {
        const d = await api('/api/accounts/watch-share', {
          method: 'POST',
          body: JSON.stringify({ text: share }),
        });
        showNotice(`已识别并加入账号监控：${d.item.nickname || d.item.user_id}`, 'success');
      } else if (uid) {
        await api('/api/accounts/watch', {
          method: 'POST',
          body: JSON.stringify({ user_id: uid, xsec_token: token, nickname }),
        });
        showNotice('已加入账号监控', 'success');
      } else {
        throw new Error('请粘贴主页分享口令或填写 user_id');
      }
      overlay.hidden = true;
      await loadAccounts();
    } catch (e) {
      showNotice(e.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = '提交添加';
    }
  };
}

function openKeywordCollectModal() {
  const overlay = $('#addOverlay');
  $('#addModalTitle').textContent = '启动关键词采集';
  $('#addModalDesc').textContent =
    '按「最多点赞 · 一周内 · 点赞≥100」规则在后台滚动采集，并自动合并去重到本地词池。';
  $('#addModalBody').innerHTML = `
    <input class="field-input" id="modalKeywordInput" value="${esc(
      state.search.currentKeyword
    )}" placeholder="输入关键词，例如：AI、班主任、效率工具…" />
    <div class="import-hint">采集在后台异步执行，切换页面或刷新不会中断任务。</div>
    <div class="settings-actions">
      <button class="btn" id="addModalCancel" type="button">取消</button>
      <button class="btn primary" id="addModalSubmit" type="button">开始采集</button>
    </div>`;

  overlay.hidden = false;
  const input = $('#modalKeywordInput');
  input.focus();
  input.select();

  const submit = async () => {
    const kw = input.value.trim();
    if (!kw) return showNotice('请输入关键词', 'error');
    overlay.hidden = true;
    await startKeywordSearch(kw);
  };

  $('#addModalCancel').onclick = () => {
    overlay.hidden = true;
  };
  $('#addModalSubmit').onclick = submit;
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') submit();
  });
}

let pendingExportKind = 'notes';

function openExportModal(kind) {
  pendingExportKind = kind;
  const overlay = $('#exportOverlay');
  const titleMap = {
    notes: '导出笔记监控数据',
    accounts: '导出账号监控数据',
    search: '导出关键词笔记池',
  };
  const countMap = {
    notes: `${fmt(state.notes.items.length)} 篇监控笔记`,
    accounts: `${fmt(state.accounts.items.length)} 个监控账号`,
    search: `关键词「${state.search.currentKeyword || '最近结果'}」（${
      state.search.scope === 'all' ? '全部历史池' : '近7天池'
    }，共 ${fmt(state.search.items.length)} 篇）`,
  };
  $('#exportTitle').textContent = titleMap[kind] || '导出数据';
  $('#exportSummary').textContent = `当前待导出：${countMap[kind]}`;
  overlay.hidden = false;
}

function exportSuggestedName(kind, format) {
  const ext = format === 'xlsx' ? 'xlsx' : 'csv';
  const now = new Date();
  const stamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(
    now.getDate()
  ).padStart(2, '0')}-${String(now.getHours()).padStart(2, '0')}${String(
    now.getMinutes()
  ).padStart(2, '0')}`;
  const kw = (state.search.currentKeyword || '最近结果').trim();
  const scopeTag = state.search.scope === 'all' ? '全部池' : '近7天';
  const names = {
    search: `关键词_${kw}_${scopeTag}`,
    accounts: '账号监控',
    notes: '笔记监控',
  };
  return `${names[kind] || '小红书数据'}_${stamp}.${ext}`;
}

function getDesktopApi() {
  return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
}

function openExternalUrl(url) {
  if (!url) return;
  const desktopApi = getDesktopApi();
  if (desktopApi && typeof desktopApi.open_external_url === 'function') {
    desktopApi.open_external_url(url);
    return;
  }
  window.open(url, '_blank', 'noopener,noreferrer');
}

async function runExport(format) {
  $('#exportOverlay').hidden = true;
  const kind = pendingExportKind;
  const filename = exportSuggestedName(kind, format);
  const isXlsx = format === 'xlsx';
  const desktopApi = getDesktopApi();

  // 独立桌面窗口环境下优先调用原生保存文件对话框，兼容 Windows / macOS 双端
  if (desktopApi && typeof desktopApi.save_export_file === 'function') {
    try {
      const result = await desktopApi.save_export_file(
        kind,
        format,
        kind === 'search' ? state.search.currentKeyword || '' : '',
        kind === 'search' ? state.search.scope || '7d' : '',
        filename
      );
      if (result?.cancelled) return;
      if (result?.ok) {
        showNotice(`导出完成：${result.path || filename}`, 'success');
      } else {
        showNotice(result?.error || '导出失败', 'error');
      }
    } catch (e) {
      showNotice(e.message || '导出失败', 'error');
    }
    return;
  }

  let handle = null;
  try {
    if (window.showSaveFilePicker) {
      handle = await window.showSaveFilePicker({
        suggestedName: filename,
        types: [
          {
            description: isXlsx ? 'Excel 工作簿' : 'CSV 文件',
            accept: {
              [isXlsx
                ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                : 'text/csv']: [isXlsx ? '.xlsx' : '.csv'],
            },
          },
        ],
      });
    }

    const qs = new URLSearchParams({ format });
    if (kind === 'search') {
      if (state.search.currentKeyword) qs.set('keyword', state.search.currentKeyword);
      qs.set('scope', state.search.scope);
    }
    const res = await fetch(`/api/export/${kind}?${qs.toString()}`);
    if (!res.ok) {
      let msg = '导出失败';
      try {
        const d = await res.json();
        msg = d.error || msg;
      } catch (_e) {}
      throw new Error(msg);
    }
    const blob = await res.blob();
    if (handle) {
      const writable = await handle.createWritable();
      await writable.write(blob);
      await writable.close();
      showNotice('导出完成', 'success');
    } else {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      showNotice('已开始下载导出文件', 'success');
    }
  } catch (e) {
    if (e?.name === 'AbortError') return;
    showNotice(e.message || '导出失败', 'error');
  }
}

async function syncDesktopSettingsRow() {
  const row = $('#settingsDesktopRow');
  const textEl = $('#settingsDataDirText');
  const verEl = $('#settingsVersionText');
  const desktopApi = getDesktopApi();
  if (!desktopApi || typeof desktopApi.get_desktop_info !== 'function') return;
  try {
    const info = await desktopApi.get_desktop_info();
    if (info?.data_dir && row) {
      row.style.display = 'flex';
      textEl.textContent = info.data_dir;
    }
    if (info?.version && verEl) {
      const modeText = info.is_portable ? '绿色便携版' : info.is_frozen ? '桌面安装版' : '开发模式';
      verEl.textContent = `当前版本：v${info.version}（${modeText} · 检测到新版本自动下载安装）`;
    }
  } catch (_e) {
    // 忽略非桌面环境查询失败
  }
}

function fmtBytes(bytes) {
  const n = Number(bytes || 0);
  if (!Number.isFinite(n) || n <= 0) return '0 B';
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${n} B`;
}

function stopUpdatePolling() {
  if (updatePollTimer) {
    clearInterval(updatePollTimer);
    updatePollTimer = null;
  }
}

function closeUpdateModal() {
  stopUpdatePolling();
  $('#updateOverlay').hidden = true;
}

function cleanReleaseNotes(raw) {
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => {
      if (!line) return false;
      if (/^\*\*Full Changelog\*\*/i.test(line)) return false;
      if (/^Full Changelog:/i.test(line)) return false;
      if (/^https?:\/\/github\.com\//i.test(line)) return false;
      return true;
    });
  return lines.join('\n').trim();
}

function setUpdateModalUi({
  title = '检测更新',
  subtitle = '',
  statusText = '',
  statusTone = '',
  showProgress = false,
  percent = 0,
  progressMeta = '',
  notes = '',
  showOpenRelease = false,
  showCancel = false,
  showRetry = false,
  showDone = true,
}) {
  $('#updateModalTitle').textContent = title;
  const subEl = $('#updateModalSubtitle');
  if (subtitle) {
    subEl.textContent = subtitle;
    subEl.hidden = false;
  } else {
    subEl.textContent = '';
    subEl.hidden = true;
  }
  const stEl = $('#updateStatusText');
  stEl.textContent = statusText;
  stEl.className = `update-status-text${statusTone ? ` ${statusTone}` : ''}`;

  $('#updateProgressWrap').hidden = !showProgress;
  $('#updateProgressFill').style.width = `${Math.max(0, Math.min(100, Number(percent || 0)))}%`;
  $('#updateProgressMeta').textContent = progressMeta;

  const notesEl = $('#updateNotes');
  const cleanedNotes = cleanReleaseNotes(notes);
  if (cleanedNotes) {
    notesEl.textContent = cleanedNotes;
    notesEl.hidden = false;
  } else {
    notesEl.textContent = '';
    notesEl.hidden = true;
  }

  $('#updateOpenReleaseBtn').style.display = showOpenRelease ? 'inline-flex' : 'none';
  $('#updateCancelBtn').style.display = showCancel ? 'inline-flex' : 'none';
  $('#updateRetryBtn').style.display = showRetry ? 'inline-flex' : 'none';
  $('#updateDoneBtn').style.display = showDone ? 'inline-flex' : 'none';
}

async function pollDesktopUpdateProgress(info) {
  const desktopApi = getDesktopApi();
  if (!desktopApi || typeof desktopApi.get_update_progress !== 'function') {
    stopUpdatePolling();
    return;
  }
  try {
    const st = await desktopApi.get_update_progress();
    if (st.stage === 'downloading') {
      const pct = Number(st.percent || 0);
      const meta = st.total_bytes
        ? `${pct}% · ${fmtBytes(st.downloaded_bytes)} / ${fmtBytes(st.total_bytes)}`
        : `${fmtBytes(st.downloaded_bytes)}`;
      setUpdateModalUi({
        title: `正在自动更新至 v${info.latest_version}`,
        subtitle: `当前 v${info.current_version} → 最新 v${info.latest_version}`,
        statusText: st.message || '正在下载更新包…',
        showProgress: true,
        percent: pct,
        progressMeta: meta,
        notes: info.release_notes || '',
        showOpenRelease: false,
        showCancel: true,
        showDone: false,
      });
    } else if (st.stage === 'verifying' || st.stage === 'installing') {
      if (st.stage === 'installing') {
        // 即将关闭旧进程并拉起安装器，立即停止轮询避免退出瞬间报连接断开错误
        stopUpdatePolling();
      }
      setUpdateModalUi({
        title: `正在自动更新至 v${info.latest_version}`,
        subtitle: `当前 v${info.current_version} → 最新 v${info.latest_version}`,
        statusText: st.message || '正在校验并安装，即将自动重启…',
        statusTone: 'ok',
        showProgress: true,
        percent: 100,
        progressMeta: st.stage === 'verifying' ? '正在校验安装包完整性…' : '正在关闭旧版并自动完成安装…',
        notes: info.release_notes || '',
        showDone: false,
      });
    } else if (st.stage === 'cancelled') {
      stopUpdatePolling();
      setUpdateModalUi({
        title: '已取消更新',
        subtitle: `最新版本：v${info.latest_version}`,
        statusText: '你已取消本次自动更新，可随时再次点击“检测更新”。',
        showOpenRelease: false,
        showRetry: true,
        showDone: true,
      });
    } else if (st.stage === 'error') {
      stopUpdatePolling();
      setUpdateModalUi({
        title: '自动更新失败',
        subtitle: `最新版本：v${info.latest_version}`,
        statusText: st.error || st.message || '下载或安装失败，请重试或手动下载。',
        statusTone: 'err',
        showOpenRelease: !!info.release_url,
        showRetry: true,
        showDone: true,
      });
    }
  } catch (e) {
    stopUpdatePolling();
    setUpdateModalUi({
      title: '更新状态获取异常',
      subtitle: '',
      statusText: String(e.message || e),
      statusTone: 'err',
      showOpenRelease: !!latestUpdateReleaseUrl,
      showDone: true,
    });
  }
}

async function beginDesktopAutoUpdate(info) {
  const desktopApi = getDesktopApi();
  if (!desktopApi || typeof desktopApi.start_auto_update !== 'function') return;
  const startRes = await desktopApi.start_auto_update();
  if (!startRes?.ok) {
    setUpdateModalUi({
      title: `发现新版本 v${info.latest_version}`,
      subtitle: `当前版本 v${info.current_version}`,
      statusText: startRes?.error || '无法启动自动安装，请前往下载页手动更新。',
      statusTone: 'err',
      notes: info.release_notes || '',
      showOpenRelease: !!info.release_url,
      showDone: true,
    });
    return;
  }
  stopUpdatePolling();
  await pollDesktopUpdateProgress(info);
  updatePollTimer = setInterval(() => pollDesktopUpdateProgress(info), 400);
}

/**
 * 点击“检测更新”：有新版本时在桌面客户端中直接自动下载、校验并安装重启
 */
async function triggerCheckUpdate() {
  $('#settingsOverlay').hidden = true;
  $('#updateOverlay').hidden = false;
  stopUpdatePolling();
  setUpdateModalUi({
    title: '检测更新',
    subtitle: '',
    statusText: '正在检查新版本，请稍候…',
    showDone: true,
  });

  const desktopApi = getDesktopApi();
  let info = null;
  try {
    if (desktopApi && typeof desktopApi.check_for_update === 'function') {
      info = await desktopApi.check_for_update();
    } else {
      info = await api('/api/update/check');
    }
  } catch (e) {
    setUpdateModalUi({
      title: '检测更新失败',
      subtitle: '',
      statusText: String(e.message || '无法连接到更新服务器，请检查网络后重试'),
      statusTone: 'err',
      showRetry: true,
      showDone: true,
    });
    return;
  }

  if (!info || info.ok === false) {
    setUpdateModalUi({
      title: '检测更新失败',
      subtitle: info?.current_version ? `当前版本 v${info.current_version}` : '',
      statusText: info?.error || '检测更新失败，请稍后重试',
      statusTone: 'err',
      showRetry: true,
      showDone: true,
    });
    return;
  }

  latestUpdateReleaseUrl = info.release_url || '';

  if (!info.has_update) {
    setUpdateModalUi({
      title: '已是最新版本',
      subtitle: `当前版本 v${info.current_version}`,
      statusText: info.message || `当前 v${info.current_version} 已是最新版本，无需更新。`,
      statusTone: 'ok',
      showOpenRelease: false,
      showDone: true,
    });
    return;
  }

  // 发现新版本：在桌面客户端支持自动安装时立即自动开始下载并安装
  if (info.can_auto_install) {
    setUpdateModalUi({
      title: `发现新版本 v${info.latest_version}`,
      subtitle: `当前 v${info.current_version} → 最新 v${info.latest_version}`,
      statusText: '正在启动自动下载…',
      showProgress: true,
      percent: 2,
      progressMeta: info.asset_size ? `安装包大小约 ${fmtBytes(info.asset_size)}` : '准备下载…',
      notes: info.release_notes || '',
      showOpenRelease: false,
      showCancel: true,
      showDone: false,
    });
    await beginDesktopAutoUpdate(info);
    return;
  }

  // 非打包环境或当前平台无自动安装包时，给出更新说明和一键下载入口
  setUpdateModalUi({
    title: `发现新版本 v${info.latest_version}`,
    subtitle: `当前版本 v${info.current_version}`,
    statusText: info.is_frozen
      ? '该版本未包含当前系统的自动安装包，请前往下载页手动安装。'
      : '当前为网页/开发模式，请下载桌面安装包以体验一键自动更新。',
    notes: info.release_notes || '',
    showOpenRelease: !!info.release_url,
    showDone: true,
  });
}

function openSettingsModal() {
  renderSettingsModalState();
  syncDesktopSettingsRow();
  $('#settingsOverlay').hidden = false;
}

/* ==========================================================================
   初始化与全局事件绑定
   ========================================================================== */

function bindGlobalEvents() {
  $$('.workspace-tab').forEach((tab) => {
    tab.onclick = () => switchView(tab.dataset.view);
  });

  $('#navUpdateBtn').onclick = () => triggerCheckUpdate();
  $('#settingsCheckUpdateBtn').onclick = () => triggerCheckUpdate();
  $('#updateClose').onclick = closeUpdateModal;
  $('#updateDoneBtn').onclick = closeUpdateModal;
  $('#updateOpenReleaseBtn').onclick = () => {
    if (latestUpdateReleaseUrl) openExternalUrl(latestUpdateReleaseUrl);
  };
  $('#updateCancelBtn').onclick = async () => {
    const desktopApi = getDesktopApi();
    if (desktopApi && typeof desktopApi.cancel_update === 'function') {
      await desktopApi.cancel_update();
    }
  };
  $('#updateRetryBtn').onclick = () => triggerCheckUpdate();

  $('#navStatusPill').onclick = () => {
    if (!state.statusError && state.status && !state.loginOk) {
      openLoginModal();
    } else {
      openSettingsModal();
    }
  };

  // 弹窗关闭
  $('#actionClose').onclick = () => ($('#actionOverlay').hidden = true);
  $('#actionOverlay').onclick = (e) => {
    if (e.target === $('#actionOverlay')) $('#actionOverlay').hidden = true;
  };

  $('#addModalClose').onclick = () => ($('#addOverlay').hidden = true);
  $('#addOverlay').onclick = (e) => {
    if (e.target === $('#addOverlay')) $('#addOverlay').hidden = true;
  };

  $('#exportClose').onclick = () => ($('#exportOverlay').hidden = true);
  $('#exportCancel').onclick = () => ($('#exportOverlay').hidden = true);
  $('#exportOverlay').onclick = (e) => {
    if (e.target === $('#exportOverlay')) $('#exportOverlay').hidden = true;
  };
  $('#exportXlsx').onclick = () => runExport('xlsx');
  $('#exportCsv').onclick = () => runExport('csv');

  $('#settingsClose').onclick = () => ($('#settingsOverlay').hidden = true);
  $('#settingsDone').onclick = () => ($('#settingsOverlay').hidden = true);
  $('#settingsOverlay').onclick = (e) => {
    if (e.target === $('#settingsOverlay')) $('#settingsOverlay').hidden = true;
  };
  $('#settingsLoginBtn').onclick = () => openLoginModal();
  $('#settingsLogoutBtn').onclick = () => logoutAccount();
  $('#settingsToggleAutoBtn').onclick = () => toggleCollection();
  $('#settingsRefreshStatus').onclick = () => checkStatus(true);
  $('#settingsOpenDataDirBtn').onclick = () => {
    const desktopApi = getDesktopApi();
    if (desktopApi && typeof desktopApi.open_data_dir === 'function') {
      desktopApi.open_data_dir();
    }
  };

  // 独立桌面窗口下拦截外部链接，统一使用系统默认浏览器打开
  document.addEventListener('click', (e) => {
    const anchor = e.target.closest('a[target="_blank"]');
    if (!anchor) return;
    const href = anchor.getAttribute('href') || '';
    if (!/^https?:\/\//i.test(href)) return;
    const desktopApi = getDesktopApi();
    if (desktopApi && typeof desktopApi.open_external_url === 'function') {
      e.preventDefault();
      desktopApi.open_external_url(href);
    }
  });

  $('#loginClose').onclick = closeLoginOverlay;
  $('#loginOverlay').onclick = (e) => {
    if (e.target === $('#loginOverlay')) closeLoginOverlay();
  };

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      $('#actionOverlay').hidden = true;
      $('#addOverlay').hidden = true;
      $('#exportOverlay').hidden = true;
      $('#settingsOverlay').hidden = true;
      closeLoginOverlay();
    }
  });
}

bindGlobalEvents();
switchView('notes');
loadLatestSearch();
restoreActiveSearchJob();
checkStatus();
setInterval(checkStatus, 60000);
