/* TillTalk – menu ☰: đặt lịch phòng khám, lịch hẹn của tôi, tài khoản (email + mật khẩu + mã kích hoạt).
   Phiên đăng nhập nằm trong cookie HttpOnly do máy chủ đặt; trang này không giữ token. */
(function () {
  'use strict';
  const $ = (s) => document.querySelector(s);
  const L = () => (document.documentElement.lang === 'en' ? 'en' : 'vi');

  const T = {
    vi: {
      menu: 'Menu', back: 'Quay lại', close: 'Đóng',
      mBook: 'Đặt lịch khám', mAppts: 'Lịch hẹn của tôi', mAccount: 'Tài khoản', mLogin: 'Đăng nhập / Đăng ký',
      mClinic: 'Dành cho phòng khám', mPrivacy: 'Quyền riêng tư', mAsk: 'Hỏi đáp sức khỏe',
      signedAs: 'Đang đăng nhập:',
      login: 'Đăng nhập', signup: 'Tạo tài khoản', email: 'Email', password: 'Mật khẩu', showPw: 'Hiện mật khẩu',
      pwHint: 'Ít nhất 8 ký tự, có ít nhất 1 chữ số.', noAccount: 'Chưa có tài khoản? Tạo tài khoản',
      haveAccount: 'Đã có tài khoản? Đăng nhập', forgotLink: 'Quên mật khẩu?',
      needLogin: 'Để đặt lịch khám, bạn cần một tài khoản. Chỉ cần email, không cần số điện thoại.',
      signupConsent: 'Tôi đồng ý cho TillTalk dùng email này để đăng nhập và nhận mã xác nhận.',
      confirmTitle: 'Kích hoạt tài khoản',
      confirmText: (e) => `Chúng tôi đã gửi mã 6 số tới ${e}. Nếu không thấy, hãy xem thư mục Spam hoặc Quảng cáo.`,
      code: 'Mã 6 số', activate: 'Kích hoạt', resend: 'Gửi lại mã', resendIn: (n) => `Gửi lại mã sau ${n} giây`, resent: 'Đã gửi lại mã.',
      forgotTitle: 'Đặt lại mật khẩu', forgotText: 'Nhập email đã đăng ký. Nếu có tài khoản, chúng tôi sẽ gửi mã 6 số.',
      sendCode: 'Gửi mã', newPw: 'Mật khẩu mới', resetBtn: 'Đặt lại mật khẩu',
      logout: 'Đăng xuất', deleteAcc: 'Xóa tài khoản',
      deleteAsk: 'Xóa tài khoản và mọi lịch hẹn của bạn? Không thể hoàn tác.', deleted: 'Đã xóa tài khoản.',
      bookTitle: 'Đặt lịch khám', pickClinic: 'Chọn phòng khám', pickTime: 'Chọn ngày và giờ', info: 'Thông tin đặt lịch',
      demo: 'Thử nghiệm', demoNote: 'Đây là phòng khám thử nghiệm để làm quen với chức năng. Lịch hẹn không có giá trị khám thật.',
      noClinic: 'Chưa có phòng khám nhận đặt lịch.', noDays: 'Phòng khám chưa có ngày nhận lịch trong 2 tuần tới.',
      noSlots: 'Ngày này đã hết chỗ. Bạn chọn ngày khác nhé.', left: (n) => `còn ${n}`,
      name: 'Họ tên người đi khám', phone: 'Số điện thoại', reason: 'Lý do khám (không bắt buộc)',
      reasonPh: 'Ví dụ: khám tổng quát, tái khám', reasonNote: 'Chỉ ghi ngắn gọn, không ghi chi tiết bệnh án.',
      bookConsent: 'Tôi đồng ý gửi họ tên, số điện thoại và lý do khám cho phòng khám này để đặt lịch. Thông tin được xóa 30 ngày sau ngày hẹn.',
      submit: 'Gửi yêu cầu đặt lịch',
      doneTitle: 'Đã gửi yêu cầu', doneText: 'Phòng khám sẽ xem và xác nhận. Bạn theo dõi trạng thái ở mục Lịch hẹn của tôi.',
      toAppts: 'Xem lịch hẹn của tôi', toAsk: 'Về trang hỏi đáp', newBooking: 'Đặt lịch mới',
      noAppts: 'Bạn chưa có lịch hẹn nào.', cancel: 'Hủy lịch hẹn', cancelAsk: 'Hủy lịch hẹn này?',
      clinicNote: 'Phòng khám ghi chú:',
      st: { pending: 'Chờ xác nhận', confirmed: 'Đã xác nhận', declined: 'Phòng khám từ chối', cancelled: 'Đã hủy',
        done: 'Đã khám', no_show: 'Không đến' },
      days: ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'], loading: 'Đang tải…',
      err: {
        bad_email: 'Email chưa đúng.', weak_password: 'Mật khẩu cần ít nhất 8 ký tự và có chữ số.',
        consent_required: 'Bạn cần đánh dấu đồng ý để tiếp tục.', exists: 'Email này đã có tài khoản. Bạn đăng nhập nhé.',
        bad_code: 'Mã chưa đúng.', expired_code: 'Mã đã hết hạn. Bấm Gửi lại mã.', bad_login: 'Email hoặc mật khẩu chưa đúng.',
        not_confirmed: 'Tài khoản chưa kích hoạt.', too_many: 'Bạn thử quá nhiều lần. Chờ vài phút rồi thử lại.',
        mail_failed: 'Chưa gửi được email. Bạn thử lại sau.', bad_name: 'Bạn nhập họ tên nhé.',
        bad_phone: 'Số điện thoại chưa đúng (ví dụ 0912345678).', slot_full: 'Giờ này vừa hết chỗ. Bạn chọn giờ khác nhé.',
        too_many_active: 'Bạn đang có 3 lịch hẹn chưa khám. Hủy bớt một lịch để đặt thêm.',
        same_day: 'Bạn đã có lịch ở phòng khám này trong ngày đó.', bad_time: 'Giờ này không còn đặt được.',
        cannot_cancel: 'Lịch hẹn này không hủy được nữa.', login_required: 'Phiên đăng nhập đã hết. Bạn đăng nhập lại nhé.',
        reset_required: 'Bạn cần đặt lại mật khẩu.', network: 'Mất kết nối. Bạn thử lại nhé.',
        other: 'Có lỗi xảy ra. Bạn thử lại sau.',
      },
    },
    en: {
      menu: 'Menu', back: 'Back', close: 'Close',
      mBook: 'Book a clinic visit', mAppts: 'My appointments', mAccount: 'Account', mLogin: 'Sign in / Sign up',
      mClinic: 'For clinics', mPrivacy: 'Privacy', mAsk: 'Health Q&A',
      signedAs: 'Signed in as:',
      login: 'Sign in', signup: 'Create account', email: 'Email', password: 'Password', showPw: 'Show password',
      pwHint: 'At least 8 characters, including a number.', noAccount: 'No account yet? Create one',
      haveAccount: 'Already have an account? Sign in', forgotLink: 'Forgot password?',
      needLogin: 'You need an account to book a visit. Only an email is needed, no phone number.',
      signupConsent: 'I agree that TillTalk uses this email to sign me in and send verification codes.',
      confirmTitle: 'Activate your account',
      confirmText: (e) => `We sent a 6-digit code to ${e}. If you cannot find it, check your Spam or Promotions folder.`,
      code: '6-digit code', activate: 'Activate', resend: 'Send a new code', resendIn: (n) => `New code in ${n} s`, resent: 'A new code was sent.',
      forgotTitle: 'Reset password', forgotText: 'Enter your email. If it has an account, we will send a 6-digit code.',
      sendCode: 'Send code', newPw: 'New password', resetBtn: 'Reset password',
      logout: 'Sign out', deleteAcc: 'Delete account',
      deleteAsk: 'Delete your account and all your appointments? This cannot be undone.', deleted: 'Account deleted.',
      bookTitle: 'Book a visit', pickClinic: 'Choose a clinic', pickTime: 'Choose a day and time', info: 'Booking details',
      demo: 'Test', demoNote: 'This is a test clinic for trying out the feature. Bookings here are not real visits.',
      noClinic: 'No clinic takes bookings yet.', noDays: 'This clinic has no open days in the next 2 weeks.',
      noSlots: 'This day is full. Please choose another day.', left: (n) => `${n} left`,
      name: 'Patient name', phone: 'Phone number', reason: 'Reason for the visit (optional)',
      reasonPh: 'For example: general check-up, follow-up', reasonNote: 'Keep it short; do not write medical details.',
      bookConsent: 'I agree to send the name, phone number and reason to this clinic to book the visit. They are deleted 30 days after the visit date.',
      submit: 'Send booking request',
      doneTitle: 'Request sent', doneText: 'The clinic will review and confirm it. You can follow the status in My appointments.',
      toAppts: 'See my appointments', toAsk: 'Back to Q&A', newBooking: 'New booking',
      noAppts: 'You have no appointments yet.', cancel: 'Cancel appointment', cancelAsk: 'Cancel this appointment?',
      clinicNote: 'Clinic note:',
      st: { pending: 'Waiting for clinic', confirmed: 'Confirmed', declined: 'Declined by clinic', cancelled: 'Cancelled',
        done: 'Visited', no_show: 'Missed' },
      days: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'], loading: 'Loading…',
      err: {
        bad_email: 'Please check the email.', weak_password: 'The password needs at least 8 characters and a number.',
        consent_required: 'Please tick the box to continue.', exists: 'This email already has an account. Please sign in.',
        bad_code: 'The code is not correct.', expired_code: 'The code has expired. Tap Send a new code.',
        bad_login: 'Email or password is not correct.', not_confirmed: 'The account is not activated yet.',
        too_many: 'Too many tries. Please wait a few minutes.', mail_failed: 'The email could not be sent. Please try later.',
        bad_name: 'Please enter the name.', bad_phone: 'Please check the phone number (e.g. 0912345678).',
        slot_full: 'This time was just taken. Please choose another.',
        too_many_active: 'You already have 3 upcoming appointments. Cancel one to book another.',
        same_day: 'You already have a booking at this clinic that day.', bad_time: 'This time can no longer be booked.',
        cannot_cancel: 'This appointment can no longer be cancelled.', login_required: 'Your session ended. Please sign in again.',
        reset_required: 'You need to reset your password.', network: 'No connection. Please try again.',
        other: 'Something went wrong. Please try later.',
      },
    },
  };
  const t = (k) => T[L()][k];
  const errText = (e) => T[L()].err[e && e.code] || T[L()].err.other;

  // ---------- gọi API ----------
  async function api(method, path, body) {
    let r;
    try {
      r = await fetch(path, { method, credentials: 'same-origin', headers: body ? { 'content-type': 'application/json' } : {},
        body: body ? JSON.stringify(body) : undefined });
    } catch (e) {
      const err = new Error('network'); err.code = 'network'; throw err;
    }
    let data = null;
    try { data = await r.json(); } catch (e) { /* 204 */ }
    if (!r.ok) { const err = new Error('api'); err.code = (data && data.error) || 'other'; err.status = r.status; throw err; }
    return data;
  }
  const track = (name) => fetch('/api/event', { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ name, lang: L() }) }).catch(() => {});

  // ---------- dựng phần tử an toàn (không chèn HTML thô) ----------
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
  function field(label, input, hint) {
    const id = 'f' + Math.random().toString(36).slice(2, 8);
    input.id = id;
    return h('div', { class: 'field' }, h('label', { for: id, text: label }), input, hint ? h('small', { text: hint }) : null);
  }
  const msg = () => h('p', { class: 'form-msg', role: 'alert' });
  function busyBtn(btn, on) { btn.disabled = on; btn.classList.toggle('is-busy', on); }

  // ---------- khung hộp thoại, điều hướng ----------
  const panel = $('#panel');
  let stack = [];
  let me;                       // undefined: chưa hỏi; null: chưa đăng nhập; {email, staff, admin}
  async function loadMe() {
    try { me = (await api('GET', '/api/me')).user; } catch (e) { me = null; }
    return me;
  }
  function show(title, body, opts) {
    opts = opts || {};
    $('#panelTitle').textContent = title;
    $('#panelBack').hidden = !stack.length;
    const box = $('#panelBody');
    box.replaceChildren(body);
    if (!panel.open) panel.showModal();
    const first = box.querySelector('input:not([type=checkbox]), select, textarea');
    if (first && !opts.noFocus) setTimeout(() => first.focus(), 50);
    box.scrollTop = 0;
  }
  function go(fn, ...args) {                 // mở màn hình mới, nhớ màn hình cũ để quay lại
    if (panel.open && stack.cur) stack.push(stack.cur);
    stack.cur = () => fn(...args);
    return fn(...args);
  }
  function replace(fn, ...args) { stack.cur = () => fn(...args); return fn(...args); }
  $('#panelBack').onclick = () => { const prev = stack.pop(); stack.cur = prev; if (prev) prev(); else menu(); };
  $('#panelClose').onclick = () => panel.close();
  panel.addEventListener('close', () => { stack = []; stack.cur = null; });
  panel.addEventListener('click', (e) => { if (e.target === panel) panel.close(); });   // bấm ra ngoài để đóng

  function loading(title) {
    $('#panelTitle').textContent = title;
    $('#panelBody').replaceChildren(h('p', { class: 'muted', text: t('loading') }));
    if (!panel.open) panel.showModal();
  }

  // ---------- menu ☰ ----------
  async function menu() {
    if (me === undefined) await loadMe();
    const item = (icon, label, onclick, extra) => h('button', { type: 'button', class: 'menu-item', onclick, ...extra },
      h('span', { class: 'mi', 'aria-hidden': 'true', text: icon }), h('span', { text: label }));
    const box = h('nav', { class: 'menu-list', 'aria-label': t('menu') },
      item('💬', t('mAsk'), () => panel.close()),
      item('📅', t('mBook'), () => { track('book_open'); go(book); }),
      item('🗓️', t('mAppts'), () => go(appts)),
      item('👤', me ? t('mAccount') : t('mLogin'), () => go(account)),
      item('🔒', t('mPrivacy'), () => { panel.close(); $('#privacy').showModal(); }),
      h('a', { class: 'menu-item', href: '/clinic.html' }, h('span', { class: 'mi', 'aria-hidden': 'true', text: '🏥' }),
        h('span', { text: t('mClinic') })));
    if (me) box.prepend(h('p', { class: 'muted signed' }, t('signedAs') + ' ', h('b', { text: me.email })));
    stack = []; stack.cur = menu;
    show(t('menu'), box, { replace: true, noFocus: true });
  }
  $('#menuBtn').onclick = () => { track('menu'); menu(); };

  // ---------- tài khoản ----------
  function pwInput(auto) {
    return h('input', { type: 'password', autocomplete: auto, minlength: '8', maxlength: '128', required: true });
  }
  function pwToggle(...inputs) {
    const cb = h('input', { type: 'checkbox', onchange: () => inputs.forEach((i) => { i.type = cb.checked ? 'text' : 'password'; }) });
    return h('label', { class: 'check small' }, cb, h('span', { text: t('showPw') }));
  }
  async function afterLogin(next) {
    await loadMe();
    stack = [];
    if (next) return replace(next);
    return replace(account);
  }

  function login(next, intro, presetEmail) {
    const email = h('input', { type: 'email', autocomplete: 'username', inputmode: 'email', required: true, value: presetEmail || '' });
    const pw = pwInput('current-password');
    const m = msg();
    const btn = h('button', { class: 'primary', type: 'submit', text: t('login') });
    const form = h('form', { class: 'form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault(); m.textContent = ''; busyBtn(btn, true);
      try {
        await api('POST', '/api/auth/login', { email: email.value, password: pw.value });
        await afterLogin(next);
      } catch (err) {
        if (err.code === 'not_confirmed') {
          api('POST', '/api/auth/resend', { email: email.value }).catch(() => {});
          return go(confirm, email.value.trim(), pw.value, next);
        }
        if (err.code === 'reset_required') return go(forgot, next, email.value.trim());
        m.textContent = errText(err);
      } finally { busyBtn(btn, false); }
    } },
    intro ? h('p', { class: 'lead', text: intro }) : null,
    field(t('email'), email), field(t('password'), pw), pwToggle(pw), m, btn,
    h('div', { class: 'links' },
      h('button', { type: 'button', class: 'link', text: t('noAccount'), onclick: () => go(signup, next, email.value) }),
      h('button', { type: 'button', class: 'link', text: t('forgotLink'), onclick: () => go(forgot, next, email.value) })));
    show(t('login'), form);
  }

  function signup(next, presetEmail) {
    const email = h('input', { type: 'email', autocomplete: 'email', inputmode: 'email', required: true, value: presetEmail || '' });
    const pw = pwInput('new-password');
    const ok = h('input', { type: 'checkbox' });
    const m = msg();
    const btn = h('button', { class: 'primary', type: 'submit', text: t('signup') });
    const form = h('form', { class: 'form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault(); m.textContent = '';
      if (pw.value.length < 8 || !/\d/.test(pw.value)) { m.textContent = T[L()].err.weak_password; return; }
      if (!ok.checked) { m.textContent = T[L()].err.consent_required; return; }
      busyBtn(btn, true);
      try {
        await api('POST', '/api/auth/signup', { email: email.value, password: pw.value, consent: true, lang: L() });
        go(confirm, email.value.trim(), pw.value, next);
      } catch (err) {
        m.textContent = errText(err);
        if (err.code === 'exists') m.append(' ', h('button', { type: 'button', class: 'link', text: t('login'),
          onclick: () => go(login, next, null, email.value) }));
      } finally { busyBtn(btn, false); }
    } },
    field(t('email'), email), field(t('password'), pw, t('pwHint')), pwToggle(pw),
    h('label', { class: 'check' }, ok, h('span', { text: t('signupConsent') })), m, btn,
    h('div', { class: 'links' }, h('button', { type: 'button', class: 'link', text: t('haveAccount'),
      onclick: () => go(login, next, null, email.value) })));
    show(t('signup'), form);
  }

  function codeInput() {
    return h('input', { type: 'text', inputmode: 'numeric', autocomplete: 'one-time-code', pattern: '[0-9]{6}',
      maxlength: '6', required: true, class: 'code' });
  }
  function resendButton(email, path) {
    const b = h('button', { type: 'button', class: 'link' });
    let n = 0, timer = null;
    const tick = () => {
      b.disabled = n > 0;
      b.textContent = n > 0 ? t('resendIn')(n) : t('resend');
      if (n <= 0 && timer) { clearInterval(timer); timer = null; }
      n -= 1;
    };
    const wait = () => { n = 60; tick(); timer = setInterval(tick, 1000); };
    b.onclick = async () => {
      try { await api('POST', path, { email }); b.dispatchEvent(new CustomEvent('sent')); } catch (e) { /* bỏ qua */ }
      wait();
    };
    wait();
    return b;
  }

  function confirm(email, password, next) {
    const code = codeInput();
    const m = msg();
    const btn = h('button', { class: 'primary', type: 'submit', text: t('activate') });
    const rs = resendButton(email, '/api/auth/resend');
    rs.addEventListener('sent', () => { m.textContent = t('resent'); });
    const form = h('form', { class: 'form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault(); m.textContent = ''; busyBtn(btn, true);
      try {
        const r = await api('POST', '/api/auth/confirm', { email, code: code.value.trim(), password });
        if (r && r.ok) return afterLogin(next);
        return replace(login, next, null, email);
      } catch (err) { m.textContent = errText(err); } finally { busyBtn(btn, false); }
    } },
    h('p', { class: 'lead', text: t('confirmText')(email) }), field(t('code'), code), m, btn, h('div', { class: 'links' }, rs));
    show(t('confirmTitle'), form);
  }

  function forgot(next, presetEmail) {
    const email = h('input', { type: 'email', autocomplete: 'username', inputmode: 'email', required: true, value: presetEmail || '' });
    const m = msg();
    const btn = h('button', { class: 'primary', type: 'submit', text: t('sendCode') });
    const form = h('form', { class: 'form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault(); m.textContent = ''; busyBtn(btn, true);
      try {
        await api('POST', '/api/auth/forgot', { email: email.value });
        go(resetPw, email.value.trim(), next);
      } catch (err) { m.textContent = errText(err); } finally { busyBtn(btn, false); }
    } }, h('p', { class: 'lead', text: t('forgotText') }), field(t('email'), email), m, btn);
    show(t('forgotTitle'), form);
  }

  function resetPw(email, next) {
    const code = codeInput();
    const pw = pwInput('new-password');
    const m = msg();
    const btn = h('button', { class: 'primary', type: 'submit', text: t('resetBtn') });
    const form = h('form', { class: 'form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault(); m.textContent = '';
      if (pw.value.length < 8 || !/\d/.test(pw.value)) { m.textContent = T[L()].err.weak_password; return; }
      busyBtn(btn, true);
      try {
        await api('POST', '/api/auth/reset', { email, code: code.value.trim(), password: pw.value });
        await afterLogin(next);
      } catch (err) { m.textContent = errText(err); } finally { busyBtn(btn, false); }
    } },
    h('p', { class: 'lead', text: t('confirmText')(email) }), field(t('code'), code), field(t('newPw'), pw, t('pwHint')),
    pwToggle(pw), m, btn, h('div', { class: 'links' }, resendButton(email, '/api/auth/forgot')));
    show(t('forgotTitle'), form);
  }

  async function account() {
    if (me === undefined) await loadMe();
    if (!me) return login(null);
    const m = msg();
    const out = h('button', { class: 'primary', type: 'button', text: t('logout'), onclick: async () => {
      await api('POST', '/api/auth/logout').catch(() => {});
      me = null; stack = []; replace(menu);
    } });
    const del = h('button', { class: 'danger', type: 'button', text: t('deleteAcc'), onclick: async () => {
      if (!window.confirm(t('deleteAsk'))) return;
      busyBtn(del, true);
      try {
        await api('POST', '/api/account/delete');
        me = null; stack = []; replace(menu);
        const s = $('#status'); if (s) s.textContent = t('deleted');
      } catch (err) { m.textContent = errText(err); busyBtn(del, false); }
    } });
    show(t('mAccount'), h('div', { class: 'form' },
      h('p', { class: 'lead' }, t('signedAs') + ' ', h('b', { text: me.email })),
      h('button', { class: 'secondary', type: 'button', text: t('mAppts'), onclick: () => go(appts) }),
      out, m, del));
  }

  async function needLogin(next) {
    if (me === undefined) await loadMe();
    if (me) return true;
    replace(login, next, t('needLogin'));
    return false;
  }
  function onAuthLost(err, next) {
    if (err && err.code === 'login_required') { me = null; replace(login, next, t('needLogin')); return true; }
    return false;
  }

  // ---------- đặt lịch ----------
  const fmtDay = (iso) => {
    const d = new Date(iso + 'T00:00:00');
    return `${T[L()].days[d.getDay()]} ${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}`;
  };
  const demoTag = () => h('span', { class: 'tag demo', text: t('demo') });

  async function book() {
    if (!(await needLogin(book))) return;
    loading(t('bookTitle'));
    let data;
    try { data = await api('GET', '/api/clinics'); } catch (err) {
      return show(t('bookTitle'), h('p', { class: 'form-msg', text: errText(err) }), { replace: true });
    }
    const list = h('div', { class: 'pick-list' });
    if (!data.clinics.length) list.append(h('p', { class: 'muted', text: t('noClinic') }));
    let city = null;
    for (const c of data.clinics) {
      if (c.city !== city) { city = c.city; list.append(h('h3', { class: 'city', text: city })); }
      list.append(h('button', { type: 'button', class: 'pick', onclick: () => go(pickTime, c) },
        h('span', { class: 'pick-name' }, c.name, c.demo ? demoTag() : null),
        c.address ? h('span', { class: 'pick-sub', text: c.address }) : null,
        c.phone ? h('span', { class: 'pick-sub', text: '☎ ' + c.phone }) : null));
    }
    show(t('pickClinic'), list, { replace: true, noFocus: true });
  }

  async function pickTime(c, chosenDay) {
    const days = c.days || [];
    const wrap = h('div', { class: 'form' }, h('p', { class: 'lead' }, h('b', { text: c.name }), c.demo ? demoTag() : null,
      c.address ? h('br') : null, c.address ? h('small', { class: 'muted', text: c.address }) : null,
      c.phone ? h('br') : null, c.phone ? h('a', { class: 'tel', href: 'tel:' + c.phone, text: '☎ ' + c.phone }) : null));
    if (c.demo) wrap.append(h('p', { class: 'note', text: t('demoNote') }));
    if (!days.length) { wrap.append(h('p', { class: 'muted', text: t('noDays') })); return show(t('pickTime'), wrap); }
    const day = chosenDay || days[0];
    const dayRow = h('div', { class: 'day-row', role: 'group' });
    days.forEach((d) => dayRow.append(h('button', { type: 'button', class: 'day' + (d === day ? ' on' : ''),
      'aria-pressed': d === day ? 'true' : 'false', text: fmtDay(d), onclick: () => replace(pickTime, c, d) })));
    const grid = h('div', { class: 'slot-grid' }, h('p', { class: 'muted', text: t('loading') }));
    wrap.append(dayRow, grid);
    show(t('pickTime'), wrap, { replace: !!chosenDay, noFocus: true });
    const on = dayRow.querySelector('.on'); if (on) on.scrollIntoView({ inline: 'center', block: 'nearest' });
    try {
      const r = await api('GET', `/api/slots?clinic=${encodeURIComponent(c.id)}&date=${day}`);
      const open = r.slots.filter((s) => s.left > 0);
      grid.replaceChildren(...(open.length ? r.slots.map((s) => h('button', { type: 'button', class: 'slot', disabled: s.left <= 0,
        onclick: () => go(details, c, day, s.time) }, h('b', { text: s.time }), h('small', { text: s.left > 0 ? t('left')(s.left) : '—' })))
        : [h('p', { class: 'muted', text: t('noSlots') })]));
    } catch (err) { grid.replaceChildren(h('p', { class: 'form-msg', text: errText(err) })); }
  }

  function details(c, day, time) {
    const name = h('input', { type: 'text', autocomplete: 'name', maxlength: '80', required: true });
    const phone = h('input', { type: 'tel', autocomplete: 'tel', inputmode: 'tel', maxlength: '15', required: true });
    const reason = h('textarea', { maxlength: '300', rows: '2', placeholder: t('reasonPh') });
    const ok = h('input', { type: 'checkbox' });
    const m = msg();
    const btn = h('button', { class: 'primary', type: 'submit', text: t('submit') });
    const form = h('form', { class: 'form', novalidate: true, onsubmit: async (e) => {
      e.preventDefault(); m.textContent = '';
      if (!ok.checked) { m.textContent = T[L()].err.consent_required; return; }
      busyBtn(btn, true);
      try {
        const r = await api('POST', '/api/appointments', { clinicId: c.id, date: day, time, name: name.value,
          phone: phone.value, reason: reason.value, consent: true });
        stack = [];
        replace(done, r.appointment, c);
      } catch (err) {
        if (onAuthLost(err, () => details(c, day, time))) return;
        m.textContent = errText(err);
      } finally { busyBtn(btn, false); }
    } },
    h('div', { class: 'summary' }, h('b', { text: c.name }), c.demo ? demoTag() : null, h('br'), `${fmtDay(day)} · ${time}`),
    c.demo ? h('p', { class: 'note', text: t('demoNote') }) : null,
    field(t('name'), name), field(t('phone'), phone), field(t('reason'), reason, t('reasonNote')),
    h('label', { class: 'check' }, ok, h('span', { text: t('bookConsent') })), m, btn);
    show(t('info'), form);
  }

  function done(a, c) {
    show(t('doneTitle'), h('div', { class: 'form' },
      h('p', { class: 'done-mark', 'aria-hidden': 'true', text: '✓' }),
      h('div', { class: 'summary' }, h('b', { text: c.name }), c.demo ? demoTag() : null, h('br'),
        `${fmtDay(a.date)} · ${a.time} · `, h('span', { class: 'status-tag st-' + a.status, text: T[L()].st[a.status] })),
      h('p', { text: t('doneText') }),
      h('button', { class: 'primary', type: 'button', text: t('toAppts'), onclick: () => replace(appts) }),
      h('button', { class: 'secondary', type: 'button', text: t('toAsk'), onclick: () => panel.close() })), { replace: true, noFocus: true });
  }

  async function appts() {
    if (!(await needLogin(appts))) return;
    loading(t('mAppts'));
    let r;
    try { r = await api('GET', '/api/appointments'); } catch (err) {
      if (onAuthLost(err, appts)) return;
      return show(t('mAppts'), h('p', { class: 'form-msg', text: errText(err) }), { replace: true });
    }
    const now = new Date();
    const upcoming = (a) => new Date(`${a.date}T${a.time}:00+07:00`) > now;
    const list = r.appointments.slice().sort((x, y) => {
      const ux = upcoming(x), uy = upcoming(y);
      if (ux !== uy) return ux ? -1 : 1;
      const k = `${x.date}${x.time}`.localeCompare(`${y.date}${y.time}`);
      return ux ? k : -k;
    });
    const box = h('div', { class: 'appt-list' });
    if (!list.length) box.append(h('p', { class: 'muted', text: t('noAppts') }));
    for (const a of list) {
      const m = msg();
      const card = h('div', { class: 'appt' + (upcoming(a) ? '' : ' past') },
        h('div', { class: 'appt-top' }, h('b', { text: `${fmtDay(a.date)} · ${a.time}` }),
          h('span', { class: 'status-tag st-' + a.status, text: T[L()].st[a.status] || a.status })),
        h('div', {}, a.clinic, a.demo ? demoTag() : null),
        a.name ? h('div', { class: 'muted', text: a.name + (a.reason ? ' · ' + a.reason : '') }) : null,
        a.note ? h('div', { class: 'note', text: `${t('clinicNote')} ${a.note}` }) : null, m);
      if (upcoming(a) && (a.status === 'pending' || a.status === 'confirmed')) {
        const b = h('button', { type: 'button', class: 'danger small', text: t('cancel'), onclick: async () => {
          if (!window.confirm(t('cancelAsk'))) return;
          busyBtn(b, true);
          try { await api('POST', '/api/appointments/cancel', { id: a.id }); replace(appts); } catch (err) {
            m.textContent = errText(err); busyBtn(b, false);
          }
        } });
        card.append(b);
      }
      box.append(card);
    }
    box.append(h('button', { class: 'primary', type: 'button', text: t('newBooking'), onclick: () => go(book) }));
    show(t('mAppts'), box, { replace: true, noFocus: true });
  }
})();
