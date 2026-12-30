/* Uzun matnlar: Lesen sahifasi, Hören ro‘yxati va bitta matnning qismlari. Bo‘sh joylar oynasi stage.js dagi runCloze. */
'use strict';
PAGES.lesen = {title: 'Lesen (o‘qish)', async show(box, ctx, token) {
  if (ctx.text) return openText(ctx.text, ctx.part);
  const texts = await textTiles('lesen', token);
  put(token, h('p.small.muted', {style: 'margin:0 4px 12px'}, 'Uzun matnni qismlab o‘qing, savollariga javob bering, keyin tushib qolgan so‘zlarni joyiga qo‘ying.'), texts);
}};
/* Daraja tugmalari, navbatdagi matn va ro‘yxat. */
async function textTiles(section, token) {
  const box = h('div'), page = section === 'lesen' ? 'lesen' : 'listening';
  const draw = async level => {
    const data = await call('longtexts', {section, level});
    if (!alive(token)) return;
    const following = data.following;
    box.replaceChildren(...[seg(Object.fromEntries(data.levels.map(one => [one, one])), data.level, name => draw(name).catch(fail)),
      following && note(`Navbatdagi matn: “${following.title}”, ${following.title_uz}.`, '', section === 'lesen' ? 'O‘qish' : 'Tinglash', () => go(page, {text: following.id, part: following.part})),
      !data.texts.length && note(`${data.level} matnlari keyingi yangilanishlarda qo‘shiladi.`),
      ...data.texts.map(one => h('button.tile' + (one.ready ? '' : '.locked'), {onclick: () => one.ready ? go(page, {text: one.id}) : toast(`Bu matn ${data.level} kursining ${one.lesson}-darsidan keyin ochiladi: shunda hamma qoidasi tanish bo‘ladi.`)},
        icon(!one.ready ? 'lock' : one.mean !== null ? 'circle-check' : section === 'lesen' ? 'book-open-text' : 'headphones', !one.ready ? 'faint' : one.mean !== null ? 'good' : 'accent', 24),
        h('span.grow', h('b', one.title), h('small', !one.ready ? `${one.lesson}-darsdan keyin ochiladi` : one.mean !== null ? `Natija ${one.mean} %` : one.done ? `${one.done} / ${one.parts} qism bajarildi` : `${one.title_uz}. ${one.size} ta gap`)),
        one.mean !== null && starsRow(one.stars)))].filter(Boolean));
  };
  await draw('');
  return box;
}
async function openText(id, part) {
  const token = view.token;
  const one = await call('longtext_open', {id});
  if (alive(token)) (part ? textPart(one, part) : textMenu(one));
}
const textPage = one => one.section === 'lesen' ? 'lesen' : 'listening';
function textMenu(one) {
  view.ctx = {text: one.id};
  guard = null;
  fresh();
  head(one.title, `${one.title_uz}. ${one.level}, ${one.size} ta gap`);
  const listening = one.section !== 'lesen', rows = [...one.sections.map((part, index) => ({id: part.part, title: `${index + 1}. ${part.title}`, note: `${part.title_uz}, ${part.questions.length} ta savol`, icon: listening ? 'headphones' : 'book-open-text'})),
    {id: 'gaps', title: 'Bo‘sh joylar', note: 'Lavhadagi so‘zlarni matnga qo‘yish', icon: 'file-text'}], next = rows.find(row => row.id === one.next);
  root().append(card(h('p', one.about), h('div.gap', next ? btn(next.title, () => textPart(one, next.id), {kind: 'primary', icon: 'arrow-right', wide: true}) : nextButton())),
    ...rows.map(row => { const score = one.scores[row.id]; return h('button.tile' + (row.id === one.next ? '.now' : ''), {onclick: () => textPart(one, row.id)}, icon(score === undefined ? row.icon : 'circle-check', score === undefined ? 'muted' : 'good', 22),
      h('span.grow', h('b', row.title), h('small', row.note)), score !== undefined && h('b.small.' + tone(score), `${score} %`)); }));
}
function textPart(one, id) {
  view.ctx = {text: one.id, part: id};
  guard = () => { textMenu(one); return false; };
  if (id === 'gaps') return runCloze({id: one.id}, [one.title, 'Bo‘sh joylar'], {board: true, load: 'longtext_gaps', grade: 'longtext_check', source: {longtext_id: one.id}, checked: (result, again) => {
    Object.assign(one, {scores: result.scores, next: result.next, mean: result.mean});
    syncAlarm();
    const retry = ['Yana to‘ldirish', 'rotate-ccw', again];
    return result.passed ? [NEXT, retry] : [retry];
  }});
  const token = fresh(), place = one.sections.findIndex(part => part.part === id), part = one.sections[place], following = one.sections[place + 1];
  head(part.title, `${one.title}. ${place + 1} / ${one.sections.length}-qism`);
  const listening = one.section !== 'lesen', hint = wordHint({longtext_id: one.id});
  const sheet = () => { // har abzas yoki replika alohida, so‘zining ma’nosi o‘z gapidan qidiriladi
    const look = text => (word, raw, at) => hint.look(word, raw, text, at);
    return h('div.reading', part.lines.map(line => { const node = h('p', {style: 'margin-top:10px'}, line.speaker && h('b.info', line.speaker + ': ')); return putWords(node, line.text, look(line.text)); }));
  };
  if (listening) {
    const player = linesPlayer([part.lines]);
    root().append(card(h('h3', part.title), h('p.small.muted', part.title_uz), h('div', {style: 'margin:14px 0 10px'}, player.controls), player.speeds, player.line));
  } else {
    root().append(card(h('h3', part.title), h('p.small.muted', part.title_uz), sheet()));
    dock(hint.node);
  }
  questionList(part.questions, async (score, answers, footer) => {
    if (listening) footer.append(card(h('p.small.muted', 'Matni'), sheet()));
    footer.append(card(h('div.row', h('b.small.muted.grow', 'Tarjimasi'), !listening && btn('Matnni tinglash', () => say(part.lines.map(line => line.text).join(' ')), {kind: 'ghost', icon: 'volume-2'})), h('p', part.uz)));
    try { Object.assign(one, await call('longtext_done', {id: one.id, part: id, score, answers})); syncAlarm(); } catch (error) { fail(error); }
    if (alive(token)) dock(hint.node, h('div.gap', btn(following ? `Keyingi qism: ${following.title}` : 'Bo‘sh joylar', () => textPart(one, following ? following.part : 'gaps'), {kind: 'primary', icon: 'arrow-right', wide: true})));
  });
}
