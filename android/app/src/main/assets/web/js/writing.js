/* Email va esse: “Qanday yoziladi” darslari (qoida, qolip, iboralar, namuna, mashq) va yozish varag‘i. */
'use strict';
const KINDS = {
  email: {title: 'Email yozish', phrases: 'Foydali iboralar (Redemittel)', checks: 'Leitpunkte bajarilishi', learn: 'Email qanday yoziladi?'},
  essay: {title: 'Esse yozish', phrases: 'Iboralar va bog‘lovchilar', checks: 'Tuzilishi', learn: 'Esse qanday yoziladi?'},
};
/* ctx: {guide, level} darsni ochadi, {tab: 'write'} yozish varag‘ini. Bo‘lmasa, o‘zlashtirilmagan dars bor-yo‘qligiga qarab varaq tanlanadi. */
const writingPage = kind => ({title: KINDS[kind].title, async show(box, ctx, token) {
  if (ctx.guide) { const data = await call('guide', {kind, number: ctx.guide, level: ctx.level || ''}); if (alive(token)) (ctx.step ? guideStep(data, ctx.step) : guideMenu(data)); return; }
  const list = await call('guide_list', {kind, level: ctx.level || ''});
  if (!alive(token)) return;
  const tab = list.guides.length ? ctx.tab || (list.next ? 'learn' : 'write') : 'write';
  root().append(seg(Object.fromEntries(list.levels.map(level => [level, level])), list.level, level => render(kind, {tab, level})));
  if (list.guides.length) root().append(seg({learn: 'Qanday yoziladi', write: 'Yozish'}, tab, value => render(kind, {level: list.level, tab: value})));
  if (tab === 'write') return writeTab(kind, list.level, token);
  root().append(h('h2', KINDS[kind].learn), h('p.small.muted', {style: 'margin:0 4px 10px'}, 'Har darsda qoida, tayyor qolip, iboralar, namuna va mashq bor. Oxirida shu qolip bilan o‘zingiz yozasiz.'),
    ...list.guides.map(one => h('button.tile' + (one.number === list.next ? '.now' : ''), {onclick: () => render(kind, {guide: one.number, level: list.level})},
      icon(one.finished ? 'circle-check' : 'book-open', one.finished ? 'good' : 'accent', 24), h('span.grow', h('b', `${one.number}. ${one.title}`), h('small', one.title_de)), h('span.tiny.muted', `${one.done} / ${one.total}`))));
}});
async function writeTab(kind, level, token) {
  const groups = await call('writing_groups', {kind});
  let group = Object.keys(groups)[0], round = 0;
  const stage = h('div');
  const load = async (method, text) => {
    const mine = ++round;
    dock();
    stage.replaceChildren(busy(text));
    try { const data = await call(method, {kind, group, level}); if (alive(token) && mine === round) writingEditor(stage, token, kind, data); } catch (error) { if (alive(token) && mine === round) { fail(error); stage.replaceChildren(note(error.message, 'bad', 'Tayyor topshiriq', ready)); } }
  };
  const ready = () => load('writing_ready', 'Yuklanmoqda…');
  if (!alive(token)) return;
  root().append(card(h('div.stack', pick(groups, group, value => { group = value; ready(); }, 'Mavzu'), btn('AI yangi topshiriq', () => load('writing_ai', 'Topshiriq tayyorlanmoqda…'), {icon: 'sparkles', wide: true}))), stage);
  ready();
}

// --- bitta yozish darsi ---------------------------------------------------------------------------
function guideMenu(guide) {
  view.ctx = {guide: guide.number, level: guide.level};
  guard = () => { guard = null; render(guide.kind, {tab: 'learn', level: guide.level}); return false; };
  fresh();
  head(guide.title, `${KINDS[guide.kind].title}, ${guide.level}. ${guide.title_de}`);
  const next = guide.steps.find(step => step.id === guide.next);
  root().append(card(h('p.small.muted', 'Bu darsdan keyin'), guide.goals.map(goal => h('div.row.top', {style: 'margin-top:6px'}, icon('target', 'accent', 18), h('span', goal))),
    h('div.gap', btn(guide.finished && next.done ? 'Qoidalarni takrorlash' : next.title, () => guideStep(guide, next.id), {kind: 'primary', icon: 'arrow-right', wide: true}))),
    ...stepTiles(guide, id => guideStep(guide, id), step => { const score = {practice: guide.best, write: guide.written}[step.id]; return score > 0 && h('b.small.' + tone(score), step.id === 'write' ? `${score} ball` : `${score} %`); }));
}
function guideStep(guide, id) {
  const which = {kind: guide.kind, number: guide.number, level: guide.level};
  view.ctx = {guide: guide.number, level: guide.level, step: id};
  guard = () => { guideMenu(guide); return false; };
  const token = fresh(), place = guide.steps.findIndex(step => step.id === id), next = guide.steps[place + 1];
  head(guide.steps[place].title, `${guide.number}. ${guide.title}`);
  const onward = () => guideStep(guide, next.id);
  const following = guide.following ? [`${guide.following.number}. ${guide.following.title}`, 'arrow-right', () => { guard = null; render(guide.kind, {guide: guide.following.number, level: guide.level}); }] : NEXT;
  if (id === 'practice') {
    const run = () => runExercise({type: 'guide', ...which}, guide.steps[place].title, result => {
      Object.assign(guide, result.guide);
      const again = ['Yana bir marta', 'rotate-ccw', run];
      showResult(result, `${result.total} tadan ${result.good} tasi birinchi urinishda to‘g‘ri`, result.passed ? 'Qoida va qolipni bilib oldingiz. Endi shu qolip bilan o‘zingiz yozib ko‘ring.' : `O‘tish uchun ${guide.pass_score} % kerak. Qoidalarga bir qarang va qayta urinib ko‘ring.`,
        result.passed ? [[next.title, 'pencil-line', onward], ...(following === NEXT ? [] : [following]), again] : [['Qoidalarga qaytish', 'book-open', () => guideStep(guide, 'rules')], again]);
    });
    return run();
  }
  if (id === 'write') {
    const stage = h('div', busy('Yuklanmoqda…'));
    root().append(...[!guide.has_key && note('Matnni AI tekshiradi. Kalitni “Yana → Sozlamalar” bo‘limida kiritsangiz, baho va tuzatishlar chiqadi.', 'warn'), stage].filter(Boolean));
    call('writing_guided', which).then(data => alive(token) && writingEditor(stage, token, guide.kind, data, async () => { Object.assign(guide, await call('guide', which)); return following === NEXT ? [] : [following]; }))
      .catch(error => { if (alive(token)) stage.replaceChildren(note(error.message, 'bad')); });
    return;
  }
  root().append(grammarView(guide.blocks[id]), id === 'sample' && h('div.row.gap', btn('Hammasini tinglash', () => say(guide.sample), {icon: 'volume-2'}), btn('To‘xtatish', () => Sound.stop(), {kind: 'ghost', icon: 'square'})) || '');
  dock(btn(next.title, async () => { try { Object.assign(guide, await call('guide_finish', {...which, step: id})); syncAlarm(); onward(); } catch (error) { fail(error); } }, {kind: 'primary', icon: 'arrow-right', wide: true}));
}

// --- yozish varag‘i va baho -----------------------------------------------------------------------
/* Yozish varag‘i: topshiriq, soat, matn, tagida qolip va iboralar. stage ga chiziladi. graded(baho): natija ostidagi tugmalar ro‘yxati. */
function writingEditor(stage, token, kind, {task, words, minutes, sheet: guide}, graded = () => []) {
  const key = `${kind}|${task.title}`, saved = JSON.parse(localStorage.getItem('draft') || '{}'); // qoralama ilova yopilsa ham qoladi
  let left = minutes * 60, timer = 0, count = 0;
  const text = area(11, {placeholder: 'Matnni shu yerga yozing', value: saved.key === key ? saved.text : ''}), clock = h('b.small'), counter = h('b.small');
  const show = () => { clock.textContent = `${Math.floor(Math.abs(left) / 60)}:${String(Math.abs(left) % 60).padStart(2, '0')}`; clock.className = 'small ' + (left < 60 ? 'bad' : 'muted'); };
  const recount = () => { count = (text.value.match(/[\p{L}\d]+(?:[-'’][\p{L}\d]+)*/gu) || []).length; counter.textContent = `${count} / ${words} so‘z`; counter.className = 'small ' + (count >= words * .8 ? 'good' : 'muted'); };
  text.addEventListener('input', () => {
    recount();
    localStorage.setItem('draft', JSON.stringify({key, text: text.value}));
    if (!timer && count) { timer = setInterval(() => { left--; show(); if (left === 0) { clearInterval(timer); toast('Vaqt tugadi. Matnni hozir tekshirishingiz mumkin.'); } }, 1000); onLeave(() => clearInterval(timer)); }
  });
  const insert = phrase => { text.setRangeText(phrase + ' ', text.selectionStart, text.selectionEnd, 'end'); text.dispatchEvent(new Event('input')); toast('Ibora matnga qo‘shildi.'); };
  /* Bo‘sh qolip faqat bo‘sh varaqqa qo‘yiladi: yozilgan matn yo‘qolmasin. */
  const outline = () => {
    if (text.value.trim()) return toast('Varaqda matn bor. Qolip bo‘sh varaqqa qo‘yiladi.');
    text.value = guide.outline; text.dispatchEvent(new Event('input')); text.scrollIntoView({block: 'center'}); toast('Qolip qo‘yildi: “…” o‘rnini to‘ldiring.');
  };
  const check = async () => {
    if (count < 10) return toast('Matn juda qisqa. Kamida 10 ta so‘z yozing.');
    if (guide && text.value.includes('…')) return toast('Qolipdagi “…” o‘rinlari hali to‘ldirilmagan.');
    clearInterval(timer);
    const nodes = [...stage.childNodes], working = busy('Matn 100 ballik mezon bo‘yicha tekshirilmoqda…'); // boshqa topshiriq ochilsa, working yo‘qoladi
    const back = () => { stage.replaceChildren(...nodes); dock(btn('Tekshirish', check, {kind: 'primary', icon: 'check', wide: true})); };
    stage.replaceChildren(working); dock();
    try {
      const grade = await call('writing_grade', {kind, task, text: text.value, count, minutes: Math.floor((minutes * 60 - left) / 60)});
      if (!alive(token) || !working.isConnected) return;
      stage.replaceChildren(...gradeView(grade, count, words, KINDS[kind].checks)); root().scrollTop = 0;
      const actions = await Promise.resolve(graded(grade)).catch(() => []);
      dock(h('div.stack', actions.map((one, index) => btn(one[0], one[2], {kind: index ? '' : 'primary', icon: one[1], wide: true})), btn('Matnga qaytish', back, {icon: 'pencil-line', wide: true}))); syncAlarm();
    } catch (error) { if (alive(token) && working.isConnected) { fail(error); back(); } }
  };
  show(); recount();
  const register = {formell: 'Uslub: rasmiy (Sie).', informell: 'Uslub: do‘stona (du).'}[task.register] || '';
  stage.replaceChildren(card(h('h3', task.title), h('p', {style: 'user-select:text'}, task.situation_de), h('p.small.muted.gap', task.situation_uz), h('p.small.accent.gap', `Hajmi: taxminan ${words} so‘z. ${register}`),
    h('p.bold.gap', 'Leitpunkte'), task.points.map((point, index) => h('div', {style: 'margin-top:6px'}, h('p', h('b.accent', `${index + 1}. `), point.de), h('p.tiny.muted', point.uz)))),
  card(h('div.row', {style: 'margin-bottom:10px'}, clock, h('span.grow'), counter), text, umlauts(text)),
  ...(!guide ? [] : [h('details.card', h('summary.bold', `Qolip: ${guide.title}`), h('div.gap', btn('Qolipni matnga qo‘yish', () => outline(), {icon: 'layers', wide: true})), grammarView(guide.frame))]),
  h('details.card', h('summary.bold', KINDS[kind].phrases), [...task.phrases, ...(guide ? guide.phrases.filter(one => one.kind === 'example').map(one => ({de: one.say, uz: one.uz.map(part => part[0]).join('')})) : [])].map(one => h('button.example', {onclick: () => insert(one.de)}, icon('plus', '', 18), h('span', one.de, h('p.tiny.muted', one.uz))))));
  dock(btn('Tekshirish', check, {kind: 'primary', icon: 'check', wide: true}));
}
function gradeView(grade, count, words, checks) {
  return [card(h('div.row', h('span.score.' + tone(grade.total), `${grade.total}`), h('span.muted', '/ 100 ball', h('br'), `${count} so‘z, maqsad ${words}`)), grade.summary && h('p.gap', grade.summary),
    grade.scores.map(one => h('div.gap', h('div.row', h('b.small.grow', one.title), h('span.small.muted', `${one.score} / ${one.max}`)), bar(one.score / one.max, tone(one.score / one.max * 100)), one.comment && h('p.tiny.muted', {style: 'margin-top:4px'}, one.comment)))),
  grade.checks.length > 0 && h('h2', checks), grade.checks.length > 0 && card(grade.checks.map(one => h('div.row.top', {style: 'padding:4px 0'}, icon(one.ok ? 'check' : 'x', one.ok ? 'good' : 'bad', 19), h('p.small', h('b', one.label + ': '), one.comment)))),
  h('h2', grade.corrections.length ? `Tuzatishlar: ${grade.corrections.length} ta` : 'Tuzatishlar'), !grade.corrections.length && note('Matnda xato topilmadi. Ajoyib natija!', 'good'),
  ...grade.corrections.map(one => card(h('p.tiny.muted', one.type), h('div.row.top', icon('x', 'bad', 18), h('p.muted', one.original)), h('div.row.top', icon('check', 'good', 18), h('p.bold', one.corrected)), h('p.small.warn', one.why))),
  h('h2', 'Namunaviy matn'), card(h('p.pre', {style: 'user-select:text'}, grade.model_text), h('div.row.gap', btn('Tinglash', () => say(grade.model_text), {icon: 'volume-2'}), btn('To‘xtatish', () => Sound.stop(), {kind: 'ghost', icon: 'square'})))].filter(Boolean);
}
PAGES.email = writingPage('email');
PAGES.essay = writingPage('essay');
