/* “Kamchiliklarim”: xulosa, ko‘nikmalar, xato ko‘p bo‘lgan mavzular va ulardan tuzilgan mashq. Hisobi core/weakness.py da. */
'use strict';
const TOPICS_SHOWN = 6;
PAGES.weakness = {title: 'Kamchiliklarim', async show(box, ctx, token) {
  const data = await call('weakness_report', {level: ctx.level || ''});
  if (!alive(token)) return;
  head('Kamchiliklarim', 'Ilova xatolaringizni o‘zi yig‘adi');
  const {change} = data;
  if (change) syncAlarm();
  const practise = () => runExercise({type: 'weak', level: data.level}, ['Xatolar ustida ishlash', data.names], result => {
    const report = ['Kamchiliklarim', 'target', () => reload()];
    if (!result) return reload();
    showResult(result, `${result.total} ta savoldan ${result.good} tasi to‘g‘ri`, result.passed ? 'Har savol ikki marta to‘g‘ri topilsa, u o‘zlashtirilgan hisoblanadi va mavzu ro‘yxatdan chiqadi.' : 'Avval qoidasini qayta o‘qib chiqing, keyin mashq osonroq ketadi.',
      [report, ['Yana bir marta', 'rotate-ccw', practise]]);
  });
  const skill = one => h('button.skill', {onclick: () => one.page === 'course' ? openTab('course') : go(one.page)}, h('div.row', h('b.small.grow', one.title), one.score === null ? h('span.small.faint', '—') : h('b.small.' + tone(one.score), `${one.score} %`), icon('arrow-right', 'faint', 16)),
    h('div', {style: 'margin:6px 0 4px'}, bar((one.score || 0) / 100, one.score === null ? '' : tone(one.score))), h('p.tiny.muted', one.note || 'Hali ma’lumot yo‘q'));
  const topic = one => card(h('div.row.top', h('b.grow', `${one.lesson}-dars. ${one.title}`), h('b.small.' + (one.weak ? 'bad' : 'warn'), one.weak ? 'Zaif' : 'E’tibor bering')), h('p.small.muted', one.note),
    one.samples.length > 0 && h('div.gap', h('p.tiny.faint', 'Shu savollarda adashgansiz, to‘g‘risi:'), one.samples.map(text => h('div.row.top', {style: 'margin-top:5px'}, icon('check', 'good', 17), h('span.small.grow', text)))),
    one.words.length > 0 && h('p.small.gap', `So‘zlar: ${one.words.join(', ')}`),
    h('div.row.gap', h('div.grow', btn('Takrorlash', () => openTask(one), {kind: one.weak ? 'primary' : '', icon: 'repeat-2', wide: true})), h('div.grow', btn('Qoidasi', () => go('lesson', {number: one.lesson, level: one.level, step: 'grammar'}), {icon: 'book-open', wide: true}))));
  const list = h('div'), fill = count => list.replaceChildren(...data.topics.slice(0, count).map(topic), ...(data.topics.length > count ? [btn(`Yana ${data.topics.length - count} ta mavzu`, () => fill(data.topics.length), {kind: 'ghost', wide: true})] : []));
  fill(TOPICS_SHOWN);
  put(token, data.levels.length > 1 && seg(Object.fromEntries(data.levels.map(one => [one, one])), data.level, level => { view.ctx = {level}; reload(); }),
    card(h('h3', data.lessons ? `${data.lessons} ta dars bo‘yicha xulosa` : 'Hali xulosa uchun ma’lumot kam'), h('p.gap', data.text),
      change && change.before > 0 && h('p.gap', `Oldingi xulosadagi ${change.before} ta zaif mavzudan ${change.closed} tasi yopildi.`),
      h('div.gap', data.topics.length ? btn('Xatolarim ustida ishlash', practise, {kind: 'primary', icon: 'target', wide: true}) : nextButton()),
      data.left > 0 && h('p.tiny.muted', {style: 'margin-top:8px'}, `Keyingi xulosa yana ${data.left} ta darsdan keyin chiqadi.`)),
    h('h2', 'Ko‘nikmalar'), card(data.skills.map(skill)),
    h('h2', data.weak ? `Xato ko‘p bo‘lgan mavzular: ${data.weak} ta` : 'Mavzular'), !data.topics.length && note('Hozircha tuzatilmagan xato yo‘q.', 'good'), list,
    data.history.length > 0 && h('h2', 'Oldingi xulosalar'),
    data.history.length > 0 && card(data.history.map(one => h('div', {style: 'padding:5px 0'}, h('b.small', one.title), h('p.tiny.muted', `${one.day}, ${one.weak ? `${one.weak} ta zaif mavzu` : 'zaif mavzu yo‘q'}`)))));
}};
