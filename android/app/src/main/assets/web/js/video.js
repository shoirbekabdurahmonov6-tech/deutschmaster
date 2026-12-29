/* Video darslar: grammatika kursi, suhbat kursi va foydalanuvchining o‘z videolari. */
'use strict';
PAGES.videos = {title: 'Video darslar', async show(box, ctx, token) {
  const data = await call('video_home'), body = h('div'), tabs = {grammar: 'Grammatika', talk: 'Suhbat', opened: 'Ochilgan darslar', own: 'Mening videolarim'};
  const course = (one, page, image) => [
    card(h('h3', one.title), h('p.small.muted', one.note), h('div.row', {style: 'margin:10px 0 14px'}, h('div.grow', bar(one.done / one.rows.length)), h('span.tiny.muted', `${one.done} / ${one.rows.length}`)),
      one.next ? btn('Boshlash', () => go(page, {number: one.next}), {kind: 'primary', icon: 'arrow-right', wide: true}) : nextButton()),
    ...one.rows.map(row => h('button.tile' + (row.now ? '.now' : ''), {onclick: () => go(page, {number: row.number})}, icon(row.seen ? 'circle-check' : row.now ? 'play' : image, row.seen ? 'good' : row.now ? 'accent' : row.ready ? 'info' : 'faint', 22),
      h('span.grow', h('b' + (row.seen || !row.ready ? '.muted' : ''), `${row.number}. ${row.title}`), h('small', row.note))))];
  const own = () => {
    const input = field({type: 'url', placeholder: 'YouTube havolasini joylang'}), list = h('div');
    const add = btn('', async () => { add.disabled = true; try { await call('video_add', {url: input.value}); toast('Video qo‘shildi.', 'good'); reload(); } catch (error) { fail(error); add.disabled = false; } }, {kind: 'primary', icon: 'plus', label: 'Qo‘shish'});
    const draw = filter => list.replaceChildren(...data.own.filter(row => filter === 'all' || row.watched === (filter === 'seen')).map(row => h('button.tile', {onclick: () => detail(row)},
      icon(row.watched ? 'circle-check' : 'square-play', row.watched ? 'good' : 'bad', 24), h('span.grow', h('b', row.title), h('small', `${row.level}, ${row.topic}`)))));
    draw('all');
    return [h('div.row', {style: 'margin-bottom:12px'}, input, add), data.own.length ? seg({all: 'Hammasi', new: 'Ko‘rilmagan', seen: 'Ko‘rilgan'}, 'all', draw) : note('Bu yerda o‘zingiz topgan videolar turadi. YouTube havolasini yuqoriga joylab, “+” ni bosing.'), list];
  };
  const opened = async () => {
    const found = await call('videos_opened');
    if (!alive(token)) return;
    body.replaceChildren(card(h('p', 'Hamma ochilgan darslaringiz videosi shu yerda. PDF’da ularning havolalari va so‘zlari bo‘ladi.'), pdfButton('opened', {primary: true}), h('p.tiny.muted.gap', found.offline)),
      ...found.groups.flatMap(group => [h('h2', group.title), h('div.stack', {style: 'margin-bottom:12px'}, group.links.map((link, index) => btn('Hammasini ketma-ket ochish' + (group.links.length > 1 ? `, ${index + 1}-qism` : ''), () => openUrl(link), {icon: 'play', wide: true}))),
        ...group.rows.map(row => h('button.tile', {onclick: () => row.url ? openUrl(row.url) : go('lesson', {number: row.number, level: row.level})}, icon(row.seen ? 'circle-check' : row.url ? 'square-play' : 'graduation-cap', row.seen ? 'good' : row.url ? 'info' : 'faint', 22),
          h('span.grow', h('b' + (row.seen || !row.url ? '.muted' : ''), row.name), h('small', row.note))))]));
  };
  const detail = row => {
    guard = () => { guard = null; reload(); return false; };
    fresh(); head(row.title, row.topic);
    const notes = area(8, {value: row.notes, placeholder: 'Konspekt'});
    const save = watched => { row.notes = notes.value; row.watched = watched; return call('video_save', {id: row.id, notes: notes.value, watched}); };
    onLeave(() => { if (notes.value !== row.notes) save(row.watched).catch(fail); });
    root().append(card(btn('YouTube’da ochish', () => openUrl(row.url), {kind: 'primary', icon: 'play', wide: true}), toggle('Ko‘rilgan', row.watched, on => save(on).catch(fail))), h('h2', 'Konspekt (o‘zi saqlanadi)'), notes,
      h('div.gap', btn('Videoni o‘chirish', async () => { await call('video_delete', {id: row.id}); row.notes = notes.value; goBack(); }, {kind: 'danger', icon: 'trash-2', wide: true})));
  };
  const draw = tab => { view.ctx = {tab}; if (tab === 'opened') return opened().catch(fail); body.replaceChildren(...{grammar: () => course(data.grammar, 'grammar', 'square-play'), talk: () => course(data.talk, 'unit', 'message-circle'), own}[tab]()); };
  if (put(token, seg(tabs, ctx.tab || 'grammar', draw), body)) draw(ctx.tab || 'grammar');
}};

/* Grammatika kursining bitta videosi: shu mavzudagi darslar yoki darsi bo‘lmasa, qisqa qoida va savollar. */
PAGES.grammar = {title: 'Grammatika videosi', async show(box, ctx, token) {
  const data = await call('grammar_video', {number: ctx.number});
  if (!alive(token)) return;
  head(`${data.number}. ${data.title}`, `Grammatika kursi, ${data.teacher}, ${data.number} / ${data.total}`);
  const again = () => render('grammar', {number: data.number});
  const ask = () => { guard = () => { guard = null; again(); return false; }; runExercise({type: 'video', number: data.number}, data.title, result => showResult(result, `${result.total} ta savoldan ${result.good} tasi birinchi urinishda to‘g‘ri`, '',
    result.passed ? [NEXT, ['Yana bir marta', 'rotate-ccw', ask]] : [['Qoida va video', 'book-open', () => { guard = null; again(); }], ['Yana bir marta', 'rotate-ccw', ask], NEXT])); };
  const watched = async seen => { try { await call('grammar_watch', {number: data.number, seen}); data.seen = seen; syncAlarm(); foot(); } catch (error) { fail(error); } };
  const foot = () => {
    const questions = [`${data.questions} ta savol`, 'puzzle', ask], waiting = data.questions && !data.answered;
    const main = !data.seen ? ['Ko‘rib bo‘ldim', 'check', () => watched(true)] : waiting ? questions : data.number < data.total ? ['Keyingi video', 'arrow-right', () => render('grammar', {number: data.number + 1})] : NEXT;
    dock(actionButtons([main, ...(data.questions && main !== questions ? [questions] : [])]), data.seen && btn('Ko‘rilmagan deb belgilash', () => watched(false), {kind: 'ghost', wide: true}));
  };
  if (!put(token, videoCards([data]),
    data.lessons.length > 0 && h('h2', 'Shu mavzudagi darslar'),
    data.lessons.map(one => h('button.tile' + (one.open ? '' : '.locked'), {onclick: () => one.open ? go('lesson', {level: one.level, number: one.number}) : toast(one.note)}, icon(one.finished ? 'circle-check' : one.open ? 'graduation-cap' : 'lock', one.finished ? 'good' : one.open ? 'accent' : 'faint', 22),
      h('span.grow', h('b', `${one.level}, ${one.number}-dars. ${one.title}`), h('small', one.note)))),
    data.rule.length > 0 && card(h('b', 'Qisqa qoida'), h('div.lesson', data.rule.map(([kind, text, uz]) => kind === 'point' ? h('p.point', text) : h('button.example', {onclick: () => say(text)}, icon('volume-2', '', 19), h('span', h('b', text), h('p.small.muted', {style: 'margin:2px 0'}, uz)))))),
    wordAdder({video: data.number}), notesBox(data, data))) return;
  foot();
}};

/* Suhbat kursining bitta mavzusi: video, so‘zlar va ustoz bilan suhbat. */
PAGES.unit = {title: 'Suhbat mavzusi', async show(box, ctx, token) {
  const data = await call('unit', {number: ctx.number});
  if (alive(token)) (ctx.step ? unitStep(data, ctx.step) : unitMenu(data));
}};
function unitMenu(unit) {
  view.ctx = {number: unit.number};
  guard = null;
  fresh();
  head(`${unit.number}. ${unit.title}`, `${unit.title_de}, ${unit.level}, ${unit.lesson}-darsdan keyin`);
  const next = unit.steps.find(step => step.id === unit.next);
  root().append(card(h('h3', unit.videos[0].title), h('p.small.muted', unit.videos[0].note), h('div.gap', unit.finished ? nextButton() : btn(next.title, () => unitStep(unit, next.id), {kind: 'primary', icon: 'arrow-right', wide: true}))), ...stepTiles(unit, id => unitStep(unit, id)));
}
function unitStep(unit, id) {
  view.ctx = {number: unit.number, step: id};
  guard = () => { unitMenu(unit); return false; };
  fresh();
  const place = unit.steps.findIndex(step => step.id === id), next = unit.steps[Math.min(place + 1, unit.steps.length - 1)], onward = () => unitStep(unit, unit.steps[Math.min(unit.steps.findIndex(step => step.id === id) + 1, unit.steps.length - 1)].id);
  head(unit.steps[place].title, `${unit.number}. ${unit.title}`);
  const finish = async score => { try { Object.assign(unit, await call('unit_finish', {number: unit.number, step: id, score})); syncAlarm(); return true; } catch (error) { fail(error); return false; } };
  const restep = async () => { try { Object.assign(unit, await call('unit', {number: unit.number})); } catch (error) { fail(error); } }; // birinchi o‘z so‘zi bilan so‘z yodlash bosqichi paydo bo‘ladi
  if (id === 'words') return wordsStep({unit: unit.number}, unit.steps[place].title, unit.days, finish, next.title, onward);
  if (id === 'video') {
    root().append(...videoCards(unit.videos), wordAdder({unit: unit.number}, {onchange: restep}), ...(unit.review ? [card(h('b', 'Kursda o‘tgan so‘zlaringizdan kerak bo‘ladi'), h('p.small.muted', unit.review))] : []), ...notesBox(unit, unit.videos[0]));
    return dock(btn('Ko‘rib bo‘ldim', async () => { if (await finish(100)) onward(); }, {kind: 'primary', icon: 'arrow-right', wide: true}));
  }
  const talk = ['Suhbatni boshlash', 'mic', () => { guard = null; go('tutor', {unit: unit.number}); }]; // ixtiyoriy, kalitsiz esa ustoz javob bera olmaydi
  root().append(card(h('h3', 'Mavzuni ustoz bilan gaplashing'), h('p.small.muted', (unit.phrases.length ? 'Avval iboralarni eshitib, ovoz chiqarib takrorlang. Keyin ustoz shu mavzuda savol beradi: ' : 'Ustoz shu mavzuda savol beradi: ') + 'uchta javob bersangiz, bosqich bajarilgan hisoblanadi.')),
    card(h('div.lesson', unit.phrases.map(one => h('button.example', {onclick: () => say(one.de)}, icon('volume-2', '', 19), h('span', h('b', one.de), h('p.small.muted', {style: 'margin:2px 0'}, one.uz)))))));
  dock(actionButtons(unit.steps[place].done || !unit.has_key ? [NEXT, talk] : [talk]));
}
