/* TillTalk – trang quản lý lịch hẹn cho nhân viên phòng khám (/clinic.html). */
(function () {
  'use strict';
  const $ = (s) => document.querySelector(s);
  const ST = { pending: 'Chờ xác nhận', confirmed: 'Đã xác nhận', declined: 'Đã từ chối', cancelled: 'Người bệnh đã hủy',
    done: 'Đã khám', no_show: 'Không đến' };
  const ERR = { bad_email: 'Email chưa đúng.', bad_login: 'Email hoặc mật khẩu chưa đúng.',
    weak_password: 'Mật khẩu cần ít nhất 8 ký tự và có chữ số.', session_expired: 'Hết thời gian, bạn đăng nhập lại nhé.',
    bad_code: 'Mã chưa đúng.', expired_code: 'Mã đã hết hạn.', too_many: 'Thử quá nhiều lần, chờ vài phút.',
    bad_status: 'Lịch hẹn vừa được cập nhật ở nơi khác. Đã tải lại danh sách.', forbidden: 'Không có quyền với phòng khám này.',
    login_required: 'Phiên đăng nhập đã hết.', network: 'Mất kết nối.', other: 'Có lỗi xảy ra, thử lại sau.' };
  const err = (e) => ERR[e && e.code] || ERR.other;

  async function api(method, path, body) {
    let r;
    try {
      r = await fetch(path, { method, credentials: 'same-origin', headers: body ? { 'content-type': 'application/json' } : {},
        body: body ? JSON.stringify(body) : undefined });
    } catch (e) { const x = new Error('network'); x.code = 'network'; throw x; }
    let data = null;
    try { data = await r.json(); } catch (e) { /* 204 */ }
    if (!r.ok) { const x = new Error('api'); x.code = (data && data.error) || 'other'; throw x; }
    return data;
  }
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else if (k === 'text') el.textContent = v;
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids.flat()) if (c != null && c !== false) el.append(c.nodeType ? c : String(c));
    return el;
  }
  const todayVN = () => new Date(Date.now() + 7 * 3600e3).toISOString().slice(0, 10);
  const shift = (iso, n) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  function view(id) { ['loginBox', 'noAccess', 'board'].forEach((x) => { $('#' + x).hidden = x !== id; }); }

  let info = null, email = '', challenge = null, timer = null;

  async function start() {
    try { info = await api('GET', '/api/clinic/info'); } catch (e) {
      if (e.code === 'forbidden') {
        const me = await api('GET', '/api/me').catch(() => ({}));
        $('#naEmail').textContent = (me.user && me.user.email) || '';
        $('#logoutBtn').hidden = false;
        return view('noAccess');
      }
      $('#logoutBtn').hidden = true;
      showLogin('loginForm');
      return view('loginBox');
    }
    $('#logoutBtn').hidden = false;
    const sel = $('#clinicSel');
    sel.replaceChildren(...info.clinics.map((c) => h('option', { value: c.id, text: c.name + (c.demo ? ' (thử nghiệm)' : '') })));
    const saved = localStorage.getItem('tt-staff-clinic');
    if (saved && info.clinics.some((c) => c.id === saved)) sel.value = saved;
    sel.hidden = info.clinics.length < 2;
    if (!$('#dateSel').value) $('#dateSel').value = todayVN();
    view('board');
    load();
    clearInterval(timer);
    timer = setInterval(() => { if (document.visibilityState === 'visible') load(true); }, 60000);
  }

  function showLogin(form) {
    ['loginForm', 'newPwForm', 'resetForm'].forEach((x) => { $('#' + x).hidden = x !== form; });
    const f = $('#' + form).querySelector('input'); if (f) f.focus();
  }

  $('#loginForm').onsubmit = async (e) => {
    e.preventDefault();
    $('#loginMsg').textContent = '';
    email = $('#em').value.trim();
    try {
      const r = await api('POST', '/api/auth/login', { email, password: $('#pw').value });
      if (r && r.challenge === 'new_password') { challenge = r.session; return showLogin('newPwForm'); }
      $('#pw').value = '';
      start();
    } catch (x) { $('#loginMsg').textContent = err(x); }
  };
  $('#newPwForm').onsubmit = async (e) => {
    e.preventDefault();
    $('#newPwMsg').textContent = '';
    try {
      await api('POST', '/api/auth/new-password', { email, session: challenge, password: $('#npw').value });
      $('#npw').value = ''; $('#pw').value = '';
      start();
    } catch (x) {
      $('#newPwMsg').textContent = err(x);
      if (x.code === 'session_expired') showLogin('loginForm');
    }
  };
  $('#forgotBtn').onclick = async () => {
    email = $('#em').value.trim();
    if (!email) { $('#loginMsg').textContent = 'Nhập email trước, rồi bấm Quên mật khẩu.'; return; }
    try { await api('POST', '/api/auth/forgot', { email }); showLogin('resetForm'); } catch (x) { $('#loginMsg').textContent = err(x); }
  };
  $('#resetForm').onsubmit = async (e) => {
    e.preventDefault();
    $('#resetMsg').textContent = '';
    try {
      await api('POST', '/api/auth/reset', { email, code: $('#rc').value.trim(), password: $('#rpw').value });
      start();
    } catch (x) { $('#resetMsg').textContent = err(x); }
  };
  $('#logoutBtn').onclick = async () => {
    await api('POST', '/api/auth/logout').catch(() => {});
    clearInterval(timer);
    info = null;
    showLogin('loginForm');
    view('loginBox');
    $('#logoutBtn').hidden = true;
  };

  $('#clinicSel').onchange = () => { localStorage.setItem('tt-staff-clinic', $('#clinicSel').value); load(); };
  $('#dateSel').onchange = () => load();
  $('#prevDay').onclick = () => { $('#dateSel').value = shift($('#dateSel').value || todayVN(), -1); load(); };
  $('#nextDay').onclick = () => { $('#dateSel').value = shift($('#dateSel').value || todayVN(), 1); load(); };
  $('#todayBtn').onclick = () => { $('#dateSel').value = todayVN(); load(); };

  async function load(quiet) {
    const cid = $('#clinicSel').value, date = $('#dateSel').value;
    if (!cid || !date) return;
    const c = info.clinics.find((x) => x.id === cid);
    $('#demoNote').hidden = !(c && c.demo);
    if (!quiet) { $('#boardMsg').textContent = ''; $('#list').replaceChildren(h('p', { class: 'muted', text: 'Đang tải…' })); }
    let r;
    try { r = await api('GET', `/api/clinic/appointments?clinic=${encodeURIComponent(cid)}&date=${date}`); } catch (x) {
      if (x.code === 'login_required') return start();
      $('#boardMsg').textContent = err(x);
      return;
    }
    const list = r.appointments;
    const n = (s) => list.filter((a) => a.status === s).length;
    $('#counts').textContent = list.length
      ? `${list.length} lịch hẹn · ${n('pending')} chờ xác nhận · ${n('confirmed')} đã xác nhận · ${n('done')} đã khám`
      : 'Không có lịch hẹn trong ngày này.';
    $('#list').replaceChildren(...list.map(card));
  }

  const ACTIONS = { pending: [['confirmed', 'Xác nhận', 'primary'], ['declined', 'Từ chối', 'danger']],
    confirmed: [['done', 'Đã khám', 'primary'], ['no_show', 'Không đến', 'secondary'], ['declined', 'Hủy lịch', 'danger']] };

  function card(a) {
    const m = h('p', { class: 'form-msg', role: 'alert' });
    const btns = (ACTIONS[a.status] || []).map(([st, label, cls]) => h('button', { type: 'button', class: cls + ' small', text: label,
      onclick: async (e) => {
        let note = '';
        if (st === 'declined') {
          note = window.prompt('Lý do từ chối/hủy (người bệnh sẽ thấy, có thể để trống):', '') ;
          if (note === null) return;
        }
        e.target.disabled = true;
        try { await api('POST', '/api/clinic/status', { id: a.id, status: st, note: (note || '').slice(0, 200) }); load(true); } catch (x) {
          m.textContent = err(x);
          e.target.disabled = false;
          if (x.code === 'bad_status') load(true);
        }
      } }));
    return h('div', { class: 'appt staff-appt st-row-' + a.status },
      h('div', { class: 'appt-top' }, h('b', { class: 'time', text: a.time }),
        h('span', { class: 'status-tag st-' + a.status, text: ST[a.status] || a.status })),
      h('div', { class: 'who' }, h('b', { text: a.name }), ' · ', h('a', { href: 'tel:' + a.phone, text: a.phone })),
      a.reason ? h('div', { class: 'muted', text: 'Lý do: ' + a.reason }) : null,
      a.note ? h('div', { class: 'note', text: 'Ghi chú: ' + a.note }) : null,
      btns.length ? h('div', { class: 'actions' }, btns) : null, m);
  }

  start();
})();
