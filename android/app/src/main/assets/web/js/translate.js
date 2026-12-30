/* Tarjima arenasi: nemischa ertak, hikoya yoki gazeta xabari gapma-gap o‘zbekchaga o‘giriladi. */
'use strict';
const GRADES = {full: ['To‘g‘ri', 'good'], half: ['Qisman', 'warn'], none: ['Xato', 'bad']};
const translations = {}; // yozib qo‘yilgan, hali tekshirilmagan tarjimalar: {matn: [gaplar]}
const translateView = {level: ''};
PAGES.translate = {title: 'Tarjima', async show(box, ctx, token) {
  if (ctx.text) return translateText(ctx.text);
  const data = await call('translate_home', {chosen: translateView.level});
  put(token, seg(Object.fromEntries(data.levels.map(one => [one, one])), data.level, level => { translateView.level = level; reload(); }),
    data.next && card(h('div.row.top', icon(data.next.icon, 'accent', 32), h('div.grow', h('h3', data.next.title), h('p.small.muted', `Navbatdagi matn: ${data.next.note}`))), h('div.gap', btn('Boshlash', () => go('translate', {text: data.next.id}), {kind: 'primary', icon: 'arrow-right', wide: true}))),
    data.groups.filter(group => group.texts.length).map(group => [h('h2', group.title), ...group.texts.map(one => h('button.tile' + (one.open ? '' : '.locked'),
      {onclick: () => one.open ? go('translate', {text: one.id}) : toast(`Bu matnda ${one.level} ${one.lesson}-darsgacha o‘tiladigan so‘zlar bor. U o‘sha darsdan keyin ochiladi.`)},
      icon(one.open ? one.icon : 'lock', one.open ? 'info' : 'faint', 24), h('span.grow', h('b', one.title), h('small', one.note)), one.best !== null && starsRow(one.stars)))]));
}};
async function translateText(id) {
  const token = fresh();
  root().append(busy('Yuklanmoqda…'));
  let data;
  try { data = await call('translate_open', {id}); } catch (error) { if (alive(token)) { fail(error); goBack(); } return; }
  if (!alive(token)) return;
  head(data.title, data.note, btn('', () => say(data.lines.join(' ')), {icon: 'volume-2', label: 'Tinglash'}));
  const answers = translations[id] = translations[id] || data.lines.map(() => ''), hint = wordHint({translation: id}), top = h('div'), count = h('span.small.muted.grow');
  const rows = data.lines.map((line, place) => {
    const text = area(2, {value: answers[place], placeholder: 'O‘zbekcha tarjimasi', enterkeyhint: place + 1 < data.lines.length ? 'next' : 'done', oninput: () => { answers[place] = text.value; foot(); },
      onkeydown: event => { if (event.key !== 'Enter') return; event.preventDefault(); place + 1 < rows.length ? rows[place + 1].text.focus() : text.blur(); }}), result = h('div');
    const box = card(h('div.row.top', putWords(h('p.reading.grow'), line, (word, raw, at) => hint.look(word, raw, line, at)), btn('', () => say(line), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'})), text, result);
    return {box, text, result, grade: (found, better) => { const [name, color] = GRADES[found.result]; text.style.borderColor = `var(--${color})`; result.replaceChildren(...[h('p.bold.gap.' + color, name), found.comment && h('p.small.muted', found.comment), better && h('p.small', better)].filter(Boolean)); }};
  });
  const written = () => answers.filter(answer => answer.trim()).length;
  const check = btn('Tekshirish', () => send(), {icon: 'check'});
  const foot = () => { count.textContent = `${written()} / ${rows.length} gap`; check.classList.toggle('primary', written() === rows.length); };
  const begin = () => { foot(); dock(hint.node, h('div.row.gap', count, check)); };
  const lock = on => rows.forEach(row => { row.text.disabled = on; });
  const finish = (result, words = '') => {
    delete translations[id];
    top.replaceChildren(...[resultCard(result, result.title, result.summary, [NEXT, ['Qayta tarjima', 'rotate-ccw', () => translateText(id)], ['Boshqa matn', 'languages', () => { view.stack = [['home', {}]]; render('translate', {}); }]]),
      words && note(`Ertaga kartochkada so‘raladi: ${words}.`)].filter(Boolean));
    dock(hint.node); root().scrollTop = 0; syncAlarm();
  };
  const send = async () => {
    if (!written()) return toast('Avval kamida bitta gapni tarjima qiling.');
    lock(true);
    if (!data.has_key) return compare();
    dock(h('p.muted.center', 'Tarjimangiz tekshirilmoqda…'));
    try {
      const grade = await call('translate_check', {id, answers});
      if (!alive(token)) return;
      grade.lines.forEach((line, place) => rows[place].grade(line, line.better));
      finish(grade, grade.words);
    } catch (error) { if (alive(token)) { fail(error); compare(); } }
  };
  const compare = async () => { // kalit yoki internet yo‘q: namuna ochiladi, bahoni o‘quvchining o‘zi qo‘yadi
    let models;
    try { models = await call('translate_compare', {id, answers}); } catch (error) { lock(false); begin(); return fail(error); }
    if (!alive(token)) return;
    const results = models.map(one => one.guess);
    rows.forEach((row, place) => row.result.replaceChildren(h('p.small.gap', `Namuna: ${models[place].model}`), h('div.gap', seg(Object.fromEntries(Object.entries(GRADES).map(([code, [name]]) => [code, name])), results[place], code => { results[place] = code; }))));
    root().scrollTop = 0;
    dock(h('p.small.muted.center', 'Namuna bilan solishtiring va har gapni o‘zingiz baholang.'), h('div.gap', btn('Natijani saqlash', async () => {
      try {
        const result = await call('translate_finish', {id, results});
        if (!alive(token)) return;
        rows.forEach((row, place) => row.grade({result: results[place]}, `Namuna: ${models[place].model}`));
        finish(result);
      } catch (error) { fail(error); }
    }, {kind: 'primary', icon: 'check', wide: true})));
  };
  root().replaceChildren(top, ...rows.map(row => row.box));
  begin();
}
