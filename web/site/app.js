/* TillTalk web – một màn hình: hỏi bằng giọng nói hoặc chữ.
   Giai đoạn 0 + chức năng 1 (hỏi tiếp, nói dễ hiểu hơn), 2 (trò chuyện bằng giọng nói), 3 (gửi qua Zalo / Messenger). */
(function () {
  'use strict';
  const $ = (s) => document.querySelector(s);
  const SITE = 'https://tilltalk.olym3.com/';

  const T = {
    vi: {
      call115: 'Gọi 115', hello: 'Chào bạn! Bạn muốn hỏi gì về sức khỏe cộng đồng?', mic: 'Bấm để nói',
      micStop: 'Bấm để dừng', micStopRead: 'Dừng đọc', typeLabel: 'Câu hỏi của bạn', typeHere: 'Hoặc gõ câu hỏi ở đây', send: 'Gửi',
      disclaimer: 'Công cụ học tập, không thay thế bác sĩ.', privacy: 'Quyền riêng tư', close: 'Đóng',
      consentTitle: 'Trước khi bắt đầu', agree: 'Tôi đồng ý, bắt đầu',
      c1: 'TillTalk trả lời dựa trên tư liệu Y Pháp Liên Tâm. Đây là công cụ học tập, <b>không chẩn đoán, không kê đơn</b>.',
      c2: 'Khi cấp cứu, hãy gọi ngay <b>115</b>.',
      c3: 'Câu hỏi được gửi tới máy chủ AWS để trả lời. Hệ thống không lưu nội dung câu hỏi quá <b>30 ngày</b>.',
      c4: 'Đừng nhập họ tên, số điện thoại, số giấy tờ hay mã hồ sơ bệnh án.',
      p1: 'TillTalk by SkillTutorAI không yêu cầu đăng nhập. Câu hỏi (chữ hoặc giọng nói) được xử lý trên Amazon Web Services để tạo câu trả lời.',
      p2: 'Giọng nói được chuyển thành chữ ngay khi bạn nói và không được lưu thành tệp âm thanh. Nhật ký hệ thống chỉ ghi số liệu kỹ thuật (độ dài câu hỏi, thời gian trả lời), được xóa sau 30 ngày.',
      p3: 'Theo Luật Bảo vệ dữ liệu cá nhân, thông tin sức khỏe là dữ liệu nhạy cảm. Vui lòng không nhập thông tin định danh của bạn hay người khác. Khi bạn bấm Zalo hoặc Messenger, nội dung chỉ được gửi tới người bạn chọn.',
      chips: ['Nam y là gì?', 'Chăm sóc sức khỏe ban đầu là gì?', 'Tâm trong YPLT có nghĩa là gì?'],
      thinking: 'TillTalk đang tra cứu', listen: '🔊 Nghe', stopListen: '⏹ Dừng đọc', more: 'Xem thêm', less: 'Thu gọn',
      retry: 'Gửi lại', findCare: 'Tìm cơ sở y tế gần tôi', careQuery: 'bệnh viện gần tôi',
      simpler: 'Nói dễ hiểu hơn', simplerPrompt: 'Giải thích lại câu trả lời vừa rồi dễ hiểu hơn.',
      error: 'Chưa tra cứu được, bạn thử lại sau nhé.', offline: 'Điện thoại đang mất mạng. Khi có mạng, bấm Gửi lại.',
      listening: 'Đang nghe… nói xong thì dừng lại một chút', connecting: 'Đang mở micro…',
      autoSend: (n) => `Sẽ gửi sau ${n} giây`, edit: 'Sửa', sendNow: 'Gửi ngay',
      heard: 'Kiểm tra lại chữ rồi bấm Gửi', micDenied: 'Không dùng được micro. Bạn gõ câu hỏi ở ô bên dưới nhé.',
      noVoice: 'Điện thoại chưa có giọng đọc tiếng Việt. Bạn có thể cài trong Cài đặt › Chuyển văn bản thành giọng nói.',
      thanks: 'Cảm ơn bạn đã góp ý!', langName: 'EN', langLabel: 'Switch to English',
      shareTo: 'Gửi qua', shareHead: 'Hỏi TillTalk', shareFoot: 'Công cụ học tập, không thay thế bác sĩ. Cấp cứu gọi 115.\nHỏi thêm tại:',
      copied: 'Đã chép câu trả lời. Mở cuộc trò chuyện rồi dán vào nhé.',
      copiedZalo: 'Đã chép câu trả lời. Chọn Zalo trong danh sách, hoặc mở Zalo rồi dán vào.',
      sharePrivacy: 'Tin gửi đi chỉ có câu hỏi và câu trả lời. Hãy chắc chắn trong đó không có thông tin cá nhân.',
      todayLabel: 'Cuộc trò chuyện hôm nay', clear: 'Xóa cuộc trò chuyện',
      clearAsk: 'Xóa cuộc trò chuyện hôm nay trên điện thoại này?',
      c5: 'Cuộc trò chuyện hôm nay được giữ <b>trên điện thoại này</b> tới hết ngày. Nếu dùng chung máy, hãy bấm <b>Xóa cuộc trò chuyện</b>.',
      p5: 'Khi đặt lịch khám, bạn tạo tài khoản bằng email. Họ tên, số điện thoại và lý do khám chỉ được gửi cho phòng khám bạn chọn và được xóa 30 ngày sau ngày hẹn. Bạn có thể xóa tài khoản bất cứ lúc nào trong menu ☰ › Tài khoản.',
      p4: 'Câu hỏi và câu trả lời trong ngày chỉ được lưu trên trình duyệt của điện thoại này để bạn xem lại khi tải lại trang. Chúng tự xóa lúc 0 giờ, hoặc khi bạn bấm Xóa cuộc trò chuyện.',
    },
    en: {
      call115: 'Call 115', hello: 'Hello! What would you like to ask about community health?', mic: 'Tap to speak',
      micStop: 'Tap to stop', micStopRead: 'Stop reading', typeLabel: 'Your question', typeHere: 'Or type your question here', send: 'Send',
      disclaimer: 'A learning tool, not a replacement for a doctor.', privacy: 'Privacy', close: 'Close',
      consentTitle: 'Before you start', agree: 'I agree, start',
      c1: 'TillTalk answers from the Y Phap Lien Tam materials. It is a learning tool: <b>no diagnosis, no prescriptions</b>.',
      c2: 'In an emergency, call <b>115</b> right away.',
      c3: 'Your question is sent to AWS servers to be answered. Question content is not kept longer than <b>30 days</b>.',
      c4: 'Do not enter names, phone numbers, ID numbers or medical record numbers.',
      p1: 'TillTalk by SkillTutorAI needs no sign-in. Questions (typed or spoken) are processed on Amazon Web Services to produce an answer.',
      p2: 'Speech is turned into text as you speak and is not saved as an audio file. System logs only keep technical figures (question length, response time) and are deleted after 30 days.',
      p3: 'Under Viet Nam\'s Personal Data Protection Law, health information is sensitive data. Please do not enter identifying details about yourself or others. When you tap Zalo or Messenger, the content only goes to the people you choose.',
      chips: ['What is Nam y?', 'What is primary health care?', 'What does Tâm mean in YPLT?'],
      thinking: 'TillTalk is looking it up', listen: '🔊 Listen', stopListen: '⏹ Stop', more: 'Show more', less: 'Show less',
      retry: 'Send again', findCare: 'Find health care near me', careQuery: 'hospital near me',
      simpler: 'Explain more simply', simplerPrompt: 'Explain your last answer more simply.',
      error: 'The sources cannot be searched right now. Please try again later.', offline: 'Your phone is offline. When you are back online, tap Send again.',
      listening: 'Listening… pause briefly when you finish', connecting: 'Opening the microphone…',
      autoSend: (n) => `Sending in ${n} s`, edit: 'Edit', sendNow: 'Send now',
      heard: 'Check the text, then tap Send', micDenied: 'The microphone is not available. Please type your question below.',
      noVoice: 'No English voice is available on this phone.',
      thanks: 'Thank you for the feedback!', langName: 'VI', langLabel: 'Chuyển sang tiếng Việt',
      shareTo: 'Send via', shareHead: 'Asked TillTalk', shareFoot: 'A learning tool, not a replacement for a doctor. Emergency: call 115.\nAsk more at:',
      copied: 'Answer copied. Open the chat and paste it.',
      copiedZalo: 'Answer copied. Pick Zalo in the list, or open Zalo and paste it.',
      sharePrivacy: 'Only the question and answer are sent. Make sure they contain no personal details.',
      todayLabel: "Today's conversation", clear: 'Clear conversation',
      clearAsk: "Clear today's conversation on this phone?",
      c5: "Today's conversation is kept <b>on this phone</b> until the end of the day. If you share the phone, tap <b>Clear conversation</b>.",
      p5: 'When you book a clinic visit, you create an account with your email. The name, phone number and reason are sent only to the clinic you choose and are deleted 30 days after the visit date. You can delete your account at any time in the ☰ menu › Account.',
      p4: "Today's questions and answers are stored only in this phone's browser so you can see them again after reloading. They are deleted at midnight, or when you tap Clear conversation.",
    },
  };

  let lang = localStorage.getItem('tt-lang') === 'en' ? 'en' : 'vi';

  // ---------- lịch sử trong ngày (chỉ trên điện thoại này, tự xóa lúc 0:00 giờ Việt Nam) ----------
  const MAX_HISTORY = 60, MAX_RECENT = 3;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* bộ nhớ đầy hoặc bị chặn: bỏ qua */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* bỏ qua */ } },
  };
  const today = () => new Date(Date.now() + 7 * 3600e3).toISOString().slice(0, 10);   // UTC+7
  const newId = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + '-' + Math.random().toString(36).slice(2)).padEnd(24, '0');
  let session, history;
  function startDay(force) {
    try { sessionStorage.removeItem('tt-session'); } catch (e) { /* mã theo thẻ của bản cũ */ }
    if (force || store.get('tt-day') !== today() || !store.get('tt-session')) {
      store.set('tt-day', today());
      store.set('tt-session', newId());
      store.del('tt-history');
    }
    session = store.get('tt-session') || session || newId();
    try { history = JSON.parse(store.get('tt-history') || '[]'); } catch (e) { history = []; }
    if (!Array.isArray(history)) history = [];
  }
  startDay();
  function remember(item) {
    if (store.get('tt-day') !== today()) return;   // đã sang ngày mới khi đang chờ trả lời
    history.push(item);
    history = history.slice(-MAX_HISTORY);
    store.set('tt-history', JSON.stringify(history));
  }
  // Tối đa 3 câu hỏi gần nhất (không gồm câu bị chặn) để máy chủ nối lại mạch nếu đã quên. Không gửi câu trả lời cũ.
  const recentQs = () => history.filter((h) => !h.b && typeof h.q === 'string').slice(-MAX_RECENT).map((h) => h.q.slice(0, 200));

  const t = (k) => T[lang][k];
  const statusEl = $('#status');
  const status = (msg) => { statusEl.textContent = msg || ''; };
  const track = (name) => {
    fetch('/api/event', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ name, lang }) }).catch(() => {});
  };

  // Chế độ giọng nói: bật khi người dùng hỏi bằng micro, tắt khi gõ chữ. Đang bật thì câu trả lời tự đọc to.
  let voiceMode = false;

  // ---------- ngôn ngữ ----------
  function applyLang() {
    document.documentElement.lang = lang;
    document.querySelectorAll('[data-t]').forEach((el) => { el.innerHTML = t(el.dataset.t); });
    document.querySelectorAll('[data-tp]').forEach((el) => { el.placeholder = t(el.dataset.tp); });
    $('#langBtn').textContent = t('langName');
    $('#langBtn').setAttribute('aria-label', t('langLabel'));
    const chips = $('#chips');
    chips.innerHTML = '';
    t('chips').forEach((c) => chips.appendChild(button(c, () => ask(c), 'chip')));
    micUi();
  }
  $('#langBtn').onclick = () => {
    lang = lang === 'vi' ? 'en' : 'vi';
    localStorage.setItem('tt-lang', lang);
    applyLang();
    warm();
  };

  // ---------- hiển thị câu trả lời ----------
  const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  function inline(s) {
    return esc(s)
      .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
      .replace(/\[((?:[A-Z][A-Z0-9-]{2,}|Nguồn|Source)[^\]]{0,120})\]/g, '<span class="src">$1</span>');
  }
  function renderMd(text) {
    const out = [];
    for (const block of text.split(/\n\s*\n/)) {
      const lines = block.split('\n').filter((l) => l.trim());
      if (!lines.length) continue;
      if (lines.every((l) => /^\s*([-*•]|\d+[.)])\s+/.test(l))) {
        const ordered = /^\s*\d/.test(lines[0]);
        out.push(`<${ordered ? 'ol' : 'ul'}>` + lines.map((l) => `<li>${inline(l.replace(/^\s*([-*•]|\d+[.)])\s+/, ''))}</li>`).join('') + `</${ordered ? 'ol' : 'ul'}>`);
      } else {
        out.push('<p>' + lines.map((l) => inline(l.replace(/^#{1,6}\s*/, ''))).join('<br>') + '</p>');
      }
    }
    return out.join('');
  }
  const plain = (text) => text.replace(/\[[^\]]*\]/g, '').replace(/[*#•]/g, '').replace(/\s+/g, ' ').trim();
  // Lời từ chối của guardrail có hai thứ tiếng "VI / EN": chỉ đọc phần đúng ngôn ngữ.
  const spoken = (text, blocked, l) => {
    const p = plain(text);
    if (!blocked || !p.includes(' / ')) return p;
    const [vi, en] = p.split(' / ');
    return l === 'en' ? en : vi;
  };
  const shareBody = (text) => text.replace(/\*\*/g, '').replace(/\n{3,}/g, '\n\n').trim();

  function addItem(cls, html, quiet) {
    const li = document.createElement('li');
    li.className = cls;
    li.innerHTML = html;
    $('#thread').appendChild(li);
    if (!quiet) li.scrollIntoView({ behavior: 'smooth', block: 'end' });
    return li;
  }
  function button(label, onclick, cls) {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = label; if (cls) b.className = cls;
    b.onclick = onclick;
    return b;
  }
  function row(cls) {
    const d = document.createElement('div');
    d.className = cls;
    return d;
  }

  function showAnswer(card, data, q, restoredLang) {
    const answerLang = restoredLang || lang;
    const answer = data.answer || t('error');
    card.className = 'card' + (data.blocked ? ' blocked' : '');
    card.innerHTML = `<div class="body">${renderMd(answer)}</div>`;
    const body = card.querySelector('.body');

    // Hàng nút chính: Nghe · Zalo · Messenger (tối đa 3 nút)
    const acts = row('actions');
    if (!data.blocked && answer.length > 650) {
      body.classList.add('clamp');
      const more = button(t('more'), () => {
        const open = body.classList.toggle('clamp');
        more.textContent = open ? t('more') : t('less');
      }, 'more');
      acts.appendChild(more);
    }
    const speakBtn = button(t('listen'), () => speak(spoken(answer, data.blocked, answerLang), answerLang, speakBtn));
    acts.appendChild(speakBtn);
    if (data.blocked) {
      const sos = document.createElement('a');
      sos.href = 'tel:115'; sos.className = 'sosbtn'; sos.textContent = t('call115');
      const care = document.createElement('a');
      care.href = 'https://www.google.com/maps/search/' + encodeURIComponent(t('careQuery'));
      care.target = '_blank'; care.rel = 'noopener'; care.textContent = t('findCare');
      acts.append(sos, care);
    } else {
      const shareText = `${T[answerLang].shareHead}: ${q}\n\n${shareBody(answer)}\n\n${T[answerLang].shareFoot}`;
      const zalo = button('Zalo', () => shareTo('zalo', shareText, answerLang), 'share zalo');
      const msgr = button('Messenger', () => shareTo('messenger', shareText, answerLang), 'share messenger');
      zalo.setAttribute('aria-label', `${T[answerLang].shareTo} Zalo`);
      msgr.setAttribute('aria-label', `${T[answerLang].shareTo} Messenger`);
      acts.append(zalo, msgr);
    }
    card.appendChild(acts);

    // Hỏi tiếp một chạm
    if (!data.blocked) {
      const next = row('next');
      next.appendChild(button(T[answerLang].simpler, () => { track('simpler'); ask(T[answerLang].simplerPrompt); }, 'chip small'));
      (data.follow_ups || []).forEach((f) => next.appendChild(button(f, () => { track('followup'); ask(f); }, 'chip small')));
      card.appendChild(next);

      const fb = row('feedback');
      ['up', 'down'].forEach((v) => {
        const b = button(v === 'up' ? '👍' : '👎', () => vote(v, fb, b));
        b.setAttribute('aria-label', v === 'up' ? 'Hữu ích / Helpful' : 'Chưa tốt / Not helpful');
        b.setAttribute('aria-pressed', 'false');
        fb.appendChild(b);
      });
      card.appendChild(fb);
    }

    if (voiceMode && !restoredLang) {
      track('auto_read');
      speak(spoken(answer, data.blocked, answerLang), answerLang, speakBtn);
    }
  }

  function showError(card, q) {
    card.className = 'card error';
    card.innerHTML = `<p>${esc(navigator.onLine ? t('error') : t('offline'))}</p>`;
    const acts = row('actions');
    acts.appendChild(button(t('retry'), () => { card.closest('li').remove(); ask(q, true); }, 'more'));
    card.appendChild(acts);
  }

  // ---------- gửi qua Zalo / Messenger ----------
  const isAndroid = /Android/i.test(navigator.userAgent);
  async function copy(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) { return false; }
  }
  async function shareTo(app, text, l) {
    const url = `${SITE}?src=${app}`;
    const full = `${text} ${url}`;
    if (!localStorage.getItem('tt-share-note')) {     // nhắc quyền riêng tư ở lần gửi đầu
      localStorage.setItem('tt-share-note', '1');
      status(T[l].sharePrivacy);
    }
    track('share_' + app);
    const copied = await copy(full);
    if (app === 'messenger' && isAndroid) {
      // Mở thẳng Messenger kèm link; nội dung câu trả lời đã nằm trong bộ nhớ tạm để dán
      if (copied) status(T[l].copied);
      location.href = 'fb-messenger://share/?link=' + encodeURIComponent(url);
      return;
    }
    if (navigator.share) {
      try {
        await navigator.share({ title: 'TillTalk', text: full });
        return;
      } catch (e) {
        if (e && e.name === 'AbortError') return;
      }
    }
    status(copied ? (app === 'zalo' ? T[l].copiedZalo : T[l].copied) : T[l].error);
    if (!copied) track('share_copy');
  }

  // ---------- hỏi ----------
  let busy = false;
  async function ask(q, isRetry) {
    q = (q || '').trim();
    if (!q || busy) return;
    if (store.get('tt-day') && store.get('tt-day') !== today()) newDay();   // trang mở qua đêm
    const askSession = session;
    cancelAutoSend();
    stopSpeaking();
    busy = true;
    $('#sendBtn').disabled = true;
    $('#q').value = '';
    status('');
    $('#welcome').hidden = true;
    if (!isRetry) addItem('q', esc(q));
    const li = addItem('', `<div class="card wait"><span class="dots">${esc(t('thinking'))}</span></div>`);
    const card = li.firstChild;
    try {
      const ctl = new AbortController();
      const timer = setTimeout(() => ctl.abort(), 40000);
      const r = await fetch('/api/chat', {
        method: 'POST', headers: { 'content-type': 'application/json' }, signal: ctl.signal,
        body: JSON.stringify({ prompt: q, lang, session, recent: recentQs() }),
      });
      clearTimeout(timer);
      if (!r.ok) throw new Error('http ' + r.status);
      const data = await r.json();
      showAnswer(card, data, q);
      if (data.answer && askSession === session) {
        remember({ q, a: data.answer, f: (data.follow_ups || []).slice(0, 2), b: !!data.blocked, l: lang, t: Date.now() });
        dayUi();
      }
    } catch (e) {
      showError(card, q);
    } finally {
      busy = false;
      $('#sendBtn').disabled = false;
      li.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }
  $('#askForm').onsubmit = (e) => {
    e.preventDefault();
    if (rec) stopMic();
    if (!autoSendTimer) voiceMode = false;        // gõ chữ rồi bấm Gửi: không tự đọc
    ask($('#q').value);
  };
  $('#q').addEventListener('input', () => { if (autoSendTimer) { cancelAutoSend(); track('voice_edit'); } });

  function vote(v, box, b) {
    box.querySelectorAll('[aria-pressed]').forEach((x) => x.setAttribute('aria-pressed', 'false'));
    b.setAttribute('aria-pressed', 'true');
    status(t('thanks'));
    fetch('/api/feedback', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ vote: v, lang, session }) }).catch(() => {});
  }

  // ---------- đọc to (giọng có sẵn của điện thoại) ----------
  let speakingBtn = null;
  function stopSpeaking() {
    if (!speakingBtn) return;
    if (window.speechSynthesis) speechSynthesis.cancel();
    speakingBtn.textContent = speakingBtn.dataset.label;
    speakingBtn = null;
    micUi();
  }
  function speak(text, l, btn) {
    const synth = window.speechSynthesis;
    if (!synth) { status(T[l].noVoice); return; }
    const was = speakingBtn;
    stopSpeaking();
    if (was === btn) return;
    const code = l === 'en' ? 'en' : 'vi';
    const voice = synth.getVoices().find((v) => v.lang.toLowerCase().replace('_', '-').startsWith(code));
    if (!voice && code === 'vi') status(T[l].noVoice);
    const u = new SpeechSynthesisUtterance(text);
    u.lang = l === 'en' ? 'en-US' : 'vi-VN';
    if (voice) u.voice = voice;
    u.rate = 0.9;
    u.onend = u.onerror = () => { if (speakingBtn === btn) stopSpeaking(); };
    btn.dataset.label = T[l].listen;
    btn.textContent = T[l].stopListen;
    speakingBtn = btn;
    micUi();
    synth.cancel();
    synth.speak(u);
  }
  if (window.speechSynthesis) speechSynthesis.getVoices();

  // ---------- micro → Amazon Transcribe streaming ----------
  let rec = null;
  const MAX_SECONDS = 45;
  const SILENCE_MS = 1800;      // ngừng nói chừng này thì tự dừng micro
  const NO_SPEECH_MS = 8000;    // không nói gì thì tự tắt
  const AUTO_SEND_S = 3;

  function micUi() {
    const btn = $('#micBtn');
    const mode = rec ? 'rec' : speakingBtn ? 'read' : 'idle';
    btn.setAttribute('aria-pressed', mode === 'rec' ? 'true' : 'false');
    btn.classList.toggle('reading', mode === 'read');
    $('#micLabel').textContent = mode === 'rec' ? t('micStop') : mode === 'read' ? t('micStopRead') : t('mic');
  }

  async function startMic() {
    const S = window.TTStt;
    if (!navigator.mediaDevices || !window.WebSocket || !S) { status(t('micDenied')); return; }
    cancelAutoSend();
    const AC = window.AudioContext || window.webkitAudioContext;
    let ctx;
    try { ctx = new AC({ sampleRate: 16000 }); } catch (e) { ctx = new AC(); }
    const state = rec = { ctx, ws: null, stream: null, proc: null, finals: '', partial: '', queue: [], closed: false,
      started: Date.now(), heard: false, lastVoice: 0 };
    micUi();
    status(t('connecting'));
    try {
      state.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      if (rec !== state) return cleanup(state);
      await ctx.resume();
      const rate = Math.round(ctx.sampleRate);
      const r = await fetch(`/api/stt-url?lang=${lang === 'en' ? 'en-US' : 'vi-VN'}&rate=${rate}`);
      if (!r.ok) throw new Error('stt-url ' + r.status);
      const { url } = await r.json();
      if (rec !== state) return cleanup(state);

      const ws = state.ws = new WebSocket(url);
      ws.binaryType = 'arraybuffer';
      ws.onopen = () => { state.queue.forEach((c) => ws.send(c)); state.queue = []; status(t('listening')); };
      ws.onmessage = (ev) => {
        const m = S.decodeMessage(ev.data);
        if (m.headers[':message-type'] !== 'event') { console.warn('transcribe', m.headers, m.payload); return; }
        const res = (JSON.parse(m.payload).Transcript || {}).Results || [];
        for (const x of res) {
          const txt = ((x.Alternatives || [])[0] || {}).Transcript || '';
          if (x.IsPartial) state.partial = txt;
          else { state.finals = (state.finals + ' ' + txt).trim(); state.partial = ''; }
        }
        $('#q').value = (state.finals + ' ' + state.partial).trim();
      };
      ws.onerror = () => { if (!state.finals) status(t('micDenied')); };
      ws.onclose = () => { state.closed = true; finish(state); };

      const src = ctx.createMediaStreamSource(state.stream);
      const proc = state.proc = ctx.createScriptProcessor(4096, 1, 1);
      proc.onaudioprocess = (e) => {
        const data = e.inputBuffer.getChannelData(0);
        const chunk = S.audioEvent(S.floatTo16(data));
        if (ws.readyState === 1) ws.send(chunk); else if (ws.readyState === 0) state.queue.push(chunk);
        // phát hiện im lặng theo mức âm lượng (RMS)
        let sum = 0;
        for (let i = 0; i < data.length; i++) sum += data[i] * data[i];
        const rms = Math.sqrt(sum / data.length);
        const now = Date.now();
        if (rms > 0.02) { state.heard = true; state.lastVoice = now; }
        if (rec !== state) return;
        if (state.heard && now - state.lastVoice > SILENCE_MS && ($('#q').value || '').trim()) stopMic();
        else if (!state.heard && now - state.started > NO_SPEECH_MS) stopMic();
      };
      src.connect(proc);
      proc.connect(ctx.destination);
      state.timer = setTimeout(() => { if (rec === state) stopMic(); }, MAX_SECONDS * 1000);
    } catch (e) {
      console.warn(e);
      status(t('micDenied'));
      if (rec === state) rec = null;
      micUi();
      cleanup(state);
    }
  }

  function cleanup(state) {
    clearTimeout(state.timer);
    try { state.proc && state.proc.disconnect(); } catch (e) { /* đã ngắt */ }
    if (state.stream) state.stream.getTracks().forEach((tr) => tr.stop());
    if (state.ctx && state.ctx.state !== 'closed') state.ctx.close().catch(() => {});
  }

  function stopMic() {
    const state = rec;
    if (!state) return;
    rec = null;
    micUi();
    cleanup(state);
    const ws = state.ws;
    if (ws && ws.readyState === 1) {
      ws.send(window.TTStt.audioEvent(new Uint8Array(0)));      // gói rỗng = kết thúc âm thanh
      setTimeout(() => { if (!state.closed) ws.close(); }, 3000);
    } else {
      if (ws) ws.close();
      finish(state);
    }
  }

  function finish(state) {
    if (state.done) return;
    state.done = true;
    if (rec === state) { rec = null; micUi(); cleanup(state); }
    const text = (state.finals + ' ' + state.partial).trim();
    if (text) {
      $('#q').value = text;
      voiceMode = true;
      startAutoSend();
    } else if (statusEl.textContent === t('listening') || statusEl.textContent === t('connecting')) {
      status('');
    }
  }

  // Sau khi nghe xong: hiện chữ 3 giây kèm nút Sửa / Gửi ngay, rồi tự gửi.
  let autoSendTimer = null;
  function startAutoSend() {
    cancelAutoSend();
    let n = AUTO_SEND_S;
    const bar = $('#voiceBar');
    bar.hidden = false;
    $('#voiceCount').textContent = t('autoSend')(n);
    $('#voiceEdit').textContent = t('edit');
    $('#voiceSend').textContent = t('sendNow');
    status('');
    autoSendTimer = setInterval(() => {
      n -= 1;
      if (n <= 0) { const q = $('#q').value; cancelAutoSend(); ask(q); return; }
      $('#voiceCount').textContent = t('autoSend')(n);
    }, 1000);
  }
  function cancelAutoSend() {
    if (autoSendTimer) clearInterval(autoSendTimer);
    autoSendTimer = null;
    $('#voiceBar').hidden = true;
  }
  $('#voiceEdit').onclick = () => { cancelAutoSend(); track('voice_edit'); status(t('heard')); $('#q').focus(); };
  $('#voiceSend').onclick = () => { const q = $('#q').value; cancelAutoSend(); ask(q); };

  $('#micBtn').onclick = () => {
    if (rec) return stopMic();
    if (speakingBtn) return stopSpeaking();
    startMic();
  };

  // ---------- hiện lại lịch sử trong ngày, nút xóa ----------
  function dayUi() {
    const has = history.length > 0;
    $('#todayLabel').hidden = !has;
    $('#dayBar').hidden = !has;
    if (has) $('#welcome').hidden = true;
  }
  function restore() {
    history.forEach((h) => {
      if (!h || typeof h.q !== 'string' || typeof h.a !== 'string') return;
      addItem('q', esc(h.q), true);
      const li = addItem('', '<div class="card"></div>', true);
      const fu = Array.isArray(h.f) ? h.f.filter((x) => typeof x === 'string') : [];
      showAnswer(li.firstChild, { answer: h.a, blocked: !!h.b, follow_ups: fu }, h.q, h.l === 'en' ? 'en' : 'vi');
    });
    dayUi();
    const last = $('#thread').lastElementChild;
    if (last) last.scrollIntoView({ block: 'start' });
  }
  function newDay(force) {
    stopSpeaking();
    cancelAutoSend();
    startDay(force);
    $('#thread').innerHTML = '';
    $('#welcome').hidden = false;
    dayUi();
    Object.keys(warmed).forEach((k) => { delete warmed[k]; });
    warm();
  }
  // Xóa cuộc trò chuyện KHÔNG trả lại lượt hỏi: bộ đếm lượt (tài liệu 09) nằm ở máy chủ, theo mã thiết bị/tài khoản.
  // Ở đây chỉ được xóa tt-day, tt-session, tt-history; không bao giờ xóa mã thiết bị hay cookie tài khoản.
  $('#clearBtn').onclick = () => {
    if (busy || !confirm(t('clearAsk'))) return;
    newDay(true);
    status('');
    track('clear');
  };
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && !busy && store.get('tt-day') && store.get('tt-day') !== today()) newDay();
  });

  // ---------- màn hình đồng ý, quyền riêng tư ----------
  const consent = $('#consent');
  $('#agreeBtn').onclick = () => { store.set('tt-consent-v2', new Date().toISOString()); consent.close(); };
  consent.addEventListener('cancel', (e) => e.preventDefault());
  $('#privacyBtn').onclick = () => $('#privacy').showModal();
  document.querySelectorAll('[data-close]').forEach((b) => { b.onclick = () => b.closest('dialog').close(); });

  // khởi động sẵn phiên agent (không gọi model) để câu hỏi đầu tiên không phải chờ
  const warmed = {};
  function warm() {
    if (warmed[lang] || !navigator.onLine) return;
    warmed[lang] = true;
    fetch('/api/warm', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ lang, session }) }).catch(() => { warmed[lang] = false; });
  }

  applyLang();
  restore();
  warm();
  if (!store.get('tt-consent-v2') && consent.showModal) consent.showModal();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
})();
