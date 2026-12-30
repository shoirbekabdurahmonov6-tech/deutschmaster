/* Asos: Python bilan aloqa, sahifalar almashishi, ovoz, mikrofon va umumiy vidjetlar.
   Sahifa qo‘shish: PAGES.nom = {title, async show(root, ctx)} va kerak bo‘lsa MENU ga bitta qator. */
'use strict';
const PAGES = {};
const NAV = [['home', 'Bosh sahifa', 'house'], ['course', 'Kurs', 'graduation-cap'], ['tutor', 'Ustoz', 'mic'], ['vocabulary', 'Lug‘at', 'book-open'], ['more', 'Yana', 'list-todo']];
const MENU = [
  ['weakness', 'Kamchiliklarim', 'target', 'Ko‘p xato qilayotgan mavzularingiz va ularning mashqi'],
  ['lesen', 'Lesen (o‘qish)', 'book-open-text', 'Uzun matnlar, savollar va bo‘sh joylar'], ['listening', 'Hören (eshitish)', 'headphones', 'Uzun matnlar, o‘yinlar va dialoglar'], ['sentence', 'Gap tuzish', 'pencil-line', 'O‘tgan so‘zlaringizdan gap'],
  ['translate', 'Tarjima', 'languages', 'Nemischa ertak, hikoya va gazeta xabarlari'],
  ['library', 'Kutubxona', 'library', 'Kitoblar, mashqlar kitobi va o‘z kitoblaringiz'],
  ['email', 'Email yozish', 'mail', 'Goethe va telc formatida'], ['essay', 'Esse yozish', 'file-text', 'Fikr bildirish va dalillash'],
  ['exam', 'Imtihon', 'trophy', 'Goethe tuzilishidagi sinov'], ['videos', 'Video darslar', 'square-play', 'Grammatika va suhbat kurslari'],
  ['settings', 'Sozlamalar', 'settings', 'Kalitlar, budilnik, takrorlash kunlari, Google']];
const ALIAS = {speaking: 'tutor'}; // core/plan.py dagi sahifa nomlari

// --- Python bilan aloqa ------------------------------------------------------------
const waiting = new Map();
let lastCall = 0;
window.__reply = (id, text) => { const done = waiting.get(id); waiting.delete(id); if (done) done(text); };
async function call(method, args = {}) {
  const body = JSON.stringify(args);
  const text = window.Native
    ? await new Promise(done => { const id = ++lastCall; waiting.set(id, done); Native.call(id, method, body); })
    : await (await fetch('/api/' + method, {method: 'POST', body})).text();
  const reply = JSON.parse(text);
  if (reply.error !== undefined) throw Object.assign(new Error(reply.error), {kind: reply.kind});
  return reply.ok;
}

// --- elementlar -----------------------------------------------------------------------
function h(tag, props, ...children) {
  const [name, ...classes] = tag.split('.');
  const node = document.createElement(name || 'div');
  if (classes.length) node.className = classes.join(' ');
  if (props && (props.nodeType || typeof props !== 'object' || Array.isArray(props))) { children.unshift(props); props = null; }
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'style') node.style.cssText = value;
    else if (key === 'value') node.value = value;
    else node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...children.flat(3).filter(child => child !== null && child !== undefined && child !== false && child !== ''));
  return node;
}
const icon = (name, color = '', size = 20) => h('i.icon' + (color ? '.' + color : ''), {style: `--i:url(/res/assets/icons/${name}.png);width:${size}px;height:${size}px`, 'aria-hidden': 'true'});
function btn(text, onclick, {kind = '', icon: name = '', wide = false, disabled = false, label = ''} = {}) {
  const node = h('button.btn', {onclick, disabled, 'aria-label': label || undefined}, name && icon(name), text && h('span', text));
  if (kind) node.classList.add(...kind.split(' ').filter(Boolean));
  if (wide) node.classList.add('wide');
  if (!text) node.classList.add('icon-only');
  return node;
}
const card = (...children) => h('div.card', children);
const busy = text => h('div.busy', text);
const rich = parts => parts.map(([text, style]) => style ? h(style === 'bold' ? 'b' : 'b.accent', text) : text);
const bar = (share, tone = '') => h('div.bar' + (tone ? '.' + tone : ''), h('i', {style: `width:${Math.round(share * 100)}%`}));
const tone = score => score >= 75 ? 'good' : score >= 50 ? 'warn' : 'bad';
const starsRow = count => h('span.stars', [0, 1, 2].map(n => icon('star-full', n < count ? 'accent' : 'off', 15)));
function note(text, kind = '', action = '', onclick = null) { return h('div.note' + (kind ? '.' + kind + '-box' : ''), h('p', text), action && btn(action, onclick)); }
function seg(options, value, onpick) {
  const node = h('div.seg');
  const draw = current => node.replaceChildren(...Object.entries(options).map(([id, text]) => h('button' + (id === String(current) ? '.on' : ''), {onclick: () => { draw(id); onpick(id); }}, text)));
  draw(value);
  requestAnimationFrame(() => { const on = node.querySelector('.on'); if (on) node.scrollLeft = on.offsetLeft + on.offsetWidth - node.offsetLeft - node.clientWidth + 8; }); // o‘ngda qolgan tanlangan varaq ko‘rinsin
  return node;
}
function pick(options, value, onpick, label = '') {
  return h('select', {onchange: event => onpick(event.target.value), 'aria-label': label || undefined},
    Object.entries(options).map(([id, text]) => h('option', {value: id, selected: id === String(value)}, text)));
}
function toggle(text, on, onchange) {
  const node = h('button.switch' + (on ? '.on' : ''), {role: 'switch', 'aria-checked': String(on), onclick: () => {
    on = !on; node.classList.toggle('on', on); node.setAttribute('aria-checked', String(on)); onchange(on);
  }}, h('i'), h('span.grow', text));
  return node;
}
/* target: maydon yoki hozir yozilayotgan maydonni qaytaradigan funksiya. */
function umlauts(target) {
  return h('div.umlaut', [...'äöüßÄÖÜ'].map(char => h('button', {onpointerdown: event => event.preventDefault(), onclick: () => {
    const field = typeof target === 'function' ? target() : target;
    if (field.disabled) return;
    field.setRangeText(char, field.selectionStart, field.selectionEnd, 'end');
    field.dispatchEvent(new Event('input', {bubbles: true}));
  }}, char)));
}
const field = (props = {}) => h('input', {type: 'text', autocomplete: 'off', autocorrect: 'off', autocapitalize: 'off', spellcheck: 'false', ...props});
const area = (rows, props = {}) => h('textarea', {rows, autocomplete: 'off', autocorrect: 'off', autocapitalize: 'sentences', spellcheck: 'false', ...props});

let toastTimer = 0;
function toast(text, kind = '') {
  const node = document.getElementById('toast');
  node.textContent = text;
  node.className = 'show ' + kind;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.className = kind; }, Math.min(8000, 2500 + text.length * 45));
}
function fail(error) {
  toast(error.message || String(error), 'bad');
  if (error.kind === 'no_key') setTimeout(() => toast('Kalitni “Yana → Sozlamalar” bo‘limida kiritasiz.'), 5000);
}

// --- sahifalar ---------------------------------------------------------------------------
let guard = null; // “orqaga” bosilganda avval shu so‘raladi: true qaytsa, sahifa yopiladi
const view = {name: '', ctx: {}, token: 0, leave: [], stack: []};
const root = () => document.getElementById('page');
const alive = token => token === view.token;
const onLeave = action => view.leave.push(action);
function dock(...children) { document.getElementById('dock').replaceChildren(...children.flat().filter(Boolean)); }
function head(title, small = '', tools = []) {
  const back = view.stack.length ? btn('', goBack, {kind: 'ghost', icon: 'arrow-left', label: 'Orqaga'}) : null;
  document.getElementById('top').replaceChildren(...[back, h('div.names', h('h1', title), small && h('small', small)), ...[tools].flat()].filter(Boolean));
}
/* Bitta ekranni tozalab, yangisini ochadi. Eski ekranning kechikkan javoblari alive(token) bilan tashlab yuboriladi. */
function fresh() {
  view.leave.splice(0).forEach(action => action());
  Sound.stop();
  dock();
  root().replaceChildren();
  root().scrollTop = 0;
  return ++view.token;
}
async function render(name, ctx) {
  name = ALIAS[name] || name;
  guard = null;
  document.body.classList.remove('exam');
  Object.assign(view, {name, ctx});
  const token = fresh();
  const tab = NAV.some(([id]) => id === name) ? name : {lesson: 'course', review: 'course', topic: 'course', checkpoint: 'course'}[name] || 'more';
  document.getElementById('nav').replaceChildren(...NAV.map(([id, title, image]) => h('button' + (id === tab ? '.on' : ''), {onclick: () => openTab(id)}, icon(image, '', 23), title)));
  head(PAGES[name].title);
  const slow = setTimeout(() => alive(token) && !root().children.length && root().append(busy('Yuklanmoqda…')), 250);
  try { await PAGES[name].show(root(), ctx, token); } catch (error) { if (alive(token)) { root().replaceChildren(note(error.message, 'bad', 'Qayta urinish', () => render(name, ctx))); } }
  clearTimeout(slow);
}
function put(token, ...children) { if (!alive(token)) return false; root().replaceChildren(...children.flat(2).filter(Boolean)); return true; }
function go(name, ctx = {}) { view.stack.push([view.name, view.ctx]); return render(name, ctx); }
function openTab(name) { view.stack = name === 'home' ? [] : [['home', {}]]; return render(name, {}); }
function reload() { return render(view.name, view.ctx); }
/* Telefonning “orqaga” tugmasi ham shu yerga keladi. false: ilova yopiladi. */
function goBack() {
  if (guard && !guard()) return true;
  guard = null;
  const last = view.stack.pop();
  if (!last) return false;
  render(...last);
  return true;
}
window.__back = goBack;
const openUrl = url => window.Native ? Native.openUrl(url) : window.open(url, '_blank');

// --- ovoz ------------------------------------------------------------------------------------
const Sound = {
  audio: new Audio(), token: 0, blobs: new Map(), ended: null,
  async load(url) {
    if (!this.blobs.has(url)) {
      const data = await (await fetch(url)).blob();
      if (this.blobs.size > 40) { const [old, address] = this.blobs.entries().next().value; URL.revokeObjectURL(address); this.blobs.delete(old); }
      this.blobs.set(url, URL.createObjectURL(data));
    }
    return this.blobs.get(url);
  },
  /* sounds: say* funksiyalari qaytargan ro‘yxat yoki uning va’dasi. Oxirigacha chalinsa true qaytadi. */
  async play(sounds, {quiet = false, onstart = null, onprogress = null} = {}) {
    this.stop();
    const token = this.token;
    try {
      const list = await sounds;
      for (let index = 0; index < list.length; index++) {
        const address = await this.load(list[index].url);
        if (token !== this.token) return false;
        const audio = this.audio;
        audio.src = address;
        audio.preservesPitch = false; // ustoz tembri: tezlik bilan birga ovoz balandligi ham o‘zgaradi
        audio.playbackRate = audio.defaultPlaybackRate = list[index].rate || 1;
        await new Promise((done, broken) => {
          this.ended = done;
          audio.onended = done;
          audio.onerror = () => broken(new Error('Ovozni ijro etib bo‘lmadi.'));
          audio.ontimeupdate = () => onprogress && audio.duration && onprogress((index + audio.currentTime / audio.duration) / list.length);
          audio.play().then(() => { if (index === 0 && onstart && token === this.token) onstart(); }, error => error.name === 'AbortError' ? done() : broken(error));
        });
        if (token !== this.token) return false;
      }
      return true;
    } catch (error) {
      if (token === this.token && !quiet) fail(error);
      return false;
    }
  },
  stop() { this.token++; this.audio.pause(); if (this.ended) { this.ended(); this.ended = null; } },
  pause() { this.audio.pause(); }, resume() { this.audio.play().catch(() => {}); },
};
const say = (text, options) => Sound.play(call('say', {text}), options);
window.__hidden = () => { Sound.stop(); Mic.cancel(); };
window.__resumed = () => { receiveFile(); if (view.resumed) view.resumed(); };

// --- mikrofon -----------------------------------------------------------------------------------
const Mic = {
  live: null,
  cancel() { if (this.live) { clearTimeout(this.live.timer); Native.recStop(); this.live.idle(); this.live = null; } },
  /* Bosilganda yozadi, yana bosilganda matnga aylantiradi. ontext(matn), args(): hear() ga beriladigan qiymatlar. */
  button(text, ontext, args = () => ({}), {kind = '', onstate = () => {}} = {}) {
    const label = h('span', text);
    const node = h('button.btn.mic', icon('mic'), label);
    if (kind) node.classList.add(kind);
    const idle = () => { node.classList.remove('live'); node.disabled = false; label.textContent = text; onstate('idle'); };
    const finish = async () => {
      const session = Mic.live;
      Mic.live = null;
      clearTimeout(session.timer);
      node.classList.remove('live');
      node.disabled = true;
      label.textContent = 'Yozilmoqda…';
      onstate('thinking');
      const loud = Native.recStop();
      try {
        if (loud < 400) throw new Error('Ovoz eshitilmadi. Telefonga yaqinroq turib, qayta gapiring.');
        const heard = await call('hear', args());
        idle();
        if (node.isConnected) ontext(heard);
      } catch (error) { idle(); if (node.isConnected) fail(error); }
    };
    node.addEventListener('click', () => {
      if (Mic.live && Mic.live.node === node) return finish();
      if (!window.Native) return toast('Mikrofon faqat telefonda ishlaydi.');
      Mic.cancel();
      Sound.stop();
      const state = Native.recStart();
      if (state === 'ask') return; // ruxsat oynasi ochildi, ruxsatdan keyin yana bosiladi
      if (state !== 'ok') return toast('Mikrofon ochilmadi. Telefon sozlamalarida ilovaga mikrofon ruxsatini bering.', 'bad');
      node.classList.add('live');
      label.textContent = 'Tugatish';
      Mic.live = {node, idle, timer: setTimeout(finish, 60000)};
      onLeave(() => Mic.live && Mic.live.node === node && Mic.cancel());
      onstate('recording');
    });
    return node;
  },
};

// --- budilnik va ishga tushish -----------------------------------------------------------------------
/* Mashq tugagach chaqiriladi. Budilnik ilova yopiq paytda ham chalishi uchun Android tomoni bugungi holatni bilib turadi. Vazifa shu orada tugagan bo‘lsa,
   qisqa xabar ham chiqadi. */
let leftTasks = null;
async function refreshToday() {
  const text = await call('alarm_state'), {left, done, total} = JSON.parse(text);
  if (window.Native) Native.setAlarms(text);
  if (leftTasks && done && leftTasks.some(id => !left.includes(id))) toast(left.length ? `Vazifa bajarildi. Bugungi reja: ${done} / ${total}.` : 'Bugungi rejaning hammasi bajarildi!', 'good');
  leftTasks = left;
}
const syncAlarm = () => refreshToday().catch(() => {});

// --- kunlik reja --------------------------------------------------------------------------------------
/* Rejadagi vazifani (core/plan.py) o‘z sahifasida ochadi. */
function openTask({page, context}) {
  const {lesson, level, topic, checkpoint, review, unit, video, book, own} = context;
  if (page === 'course') {
    if (review) return go('review');
    if (topic) return go('topic', {level, number: topic});
    if (checkpoint) return go('checkpoint', {level, number: checkpoint});
    if (lesson) return go('lesson', {level, number: lesson});
    return level ? chooseLevel(level) : go('course');
  }
  if (page === 'videos' && unit) return go('unit', {number: unit});
  if (page === 'videos' && video) return go('grammar', {number: video});
  if (page === 'library' && (book || own)) return go('reader', context);
  return go(PAGES[ALIAS[page] || page] ? page : 'more', context);
}
/* Natija oynalaridagi tugma: rejadagi navbatdagi vazifani boshlaydi, hammasi tugagan bo‘lsa, bosh sahifani ochadi. */
const NEXT = 'next';
function nextButton(kind = 'primary') {
  const task = call('next_task');
  const node = btn('Keyingisi', async () => {
    let found = null;
    try { found = await task; } catch (error) { return fail(error); }
    guard = null;
    if (!found) return openTab('home');
    Object.assign(view, {name: 'home', ctx: {}, stack: []}); // vazifadan “orqaga” bosilsa, bosh sahifa chiqadi
    openTask(found);
  }, {kind, icon: 'arrow-right', wide: true});
  task.then(found => { node.lastChild.textContent = found ? `Keyingisi: ${found.title}` : 'Bosh sahifa'; }).catch(() => {});
  return node;
}
/* actions: [[matn, ikonka, buyruq] yoki NEXT, …], birinchisi asosiy. */
const actionButtons = actions => h('div.stack.gap', actions.map((action, index) => action === NEXT ? nextButton(index ? '' : 'primary') : btn(action[0], action[2], {kind: index ? '' : 'primary', icon: action[1], wide: true})));
/* Birinchi bosishda so‘raydi, 6 soniya ichida qayta bosilsa rozilik. */
function twice() {
  let asked = 0;
  return question => { if (Date.now() - asked < 6000) return true; asked = Date.now(); toast(question); return false; };
}

PAGES.more = {title: 'Bo‘limlar', async show(box, ctx, token) {
  put(token, MENU.map(([id, title, image, text]) => h('button.tile', {onclick: () => go(id)}, icon(image, 'accent', 26), h('span.grow', h('b', title), h('small', text)), icon('arrow-right', 'faint', 18))));
}};

/* Telegram yoki Fayllar ilovasidan yuborilgan Google ulanish fayli: qabul qilinsa, ulash o‘zi davom etadi. */
async function receiveFile() {
  const text = window.Native ? Native.sharedFile() : '';
  if (!text) return;
  try {
    if ((await call('cloud')).signed_in) toast('Google akkaunt allaqachon ulangan.', 'good');
    else { await call('cloud_client', {text}); await call('cloud_connect'); }
    go('settings', {section: 'google'});
  } catch (error) { fail(error); }
}

function start() {
  const typing = () => document.body.classList.toggle('typing', /INPUT|TEXTAREA/.test(document.activeElement?.tagName || '') && innerHeight < 560);
  addEventListener('focusin', typing); addEventListener('focusout', () => setTimeout(typing, 80)); addEventListener('resize', typing);
  openTab('home');
  receiveFile();
  setInterval(async () => { if (view.name === 'home' && document.visibilityState === 'visible' && await call('fresh')) reload(); }, 20000);
}
