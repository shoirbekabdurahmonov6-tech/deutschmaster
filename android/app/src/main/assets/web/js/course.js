/* Kurs yo‘li: darslar, oraliq imtihonlar va daraja almashtirish. */
'use strict';
async function chooseLevel(level) {
  try { await call('course_level', {level}); } catch (error) { return fail(error); }
  openTab('course');
  toast(`Endi hamma bo‘lim ${level} darajasida.`, 'good');
}
/* Daraja tugaganda: [izoh, tugmalar]. Keyingi daraja va shu darajaning imtihoni taklif qilinadi. */
function afterLevel({following, exam}) {
  const offers = [following && [`${following} kursini boshlash`, 'arrow-right', () => { guard = null; chooseLevel(following); }], exam && ['Imtihonga o‘tish', 'trophy', () => { guard = null; go('exam'); }]].filter(Boolean);
  const notes = [following && `${following} kursini boshlang`, exam && 'bilimingizni Goethe imtihoni ko‘rinishida sinab ko‘ring'].filter(Boolean);
  return [notes.length ? `Endi ${notes.join(' yoki ')}.` : 'Barcha darslarni o‘tdingiz.', offers];
}

PAGES.course = {title: 'Kurs', async show(box, ctx, token) {
  const data = await call('course_path');
  if (!alive(token)) return;
  head(`${data.level} kursi`, 'O‘tilgan dars o‘z kunida o‘zi qaytadi');
  const now = data.current, exam = data.exam, [advice, offers] = afterLevel(data.after), exams = data.stages.flatMap(stage => stage.lessons).map(one => one.exam).filter(Boolean);
  const openExam = one => one.ready || one.passed ? go('checkpoint', {level: one.level, number: one.number}) : toast(`Bu imtihon ${one.first}–${one.number}-darslar o‘tilgandan keyin ochiladi.`);
  const openLesson = one => {
    if (one.open) return go('lesson', {number: one.number});
    const before = exams.find(item => item.number === one.number - 1);
    toast(before && before.ready ? `Avval “${before.title}”dan o‘ting.` : 'Avval oldingi darslarni o‘ting: har dars sinovdan keyin navbatdagisini ochadi.');
  };
  const lessonTile = one => h('button.tile' + (one.current ? '.now' : '') + (one.open ? '' : '.locked'), {onclick: () => openLesson(one)},
    icon(one.finished ? 'circle-check' : one.open ? 'play' : 'lock', one.finished ? 'good' : one.current ? 'accent' : 'faint', 22), h('span.grow', h('b', `${one.number}. ${one.title}`), h('small', one.note)), one.finished && starsRow(one.stars));
  const examTile = one => h('button.tile.checkpoint' + (one.ready && !one.passed ? '.now' : '') + (one.ready || one.passed ? '' : '.locked'), {onclick: () => openExam(one)},
    icon(one.passed ? 'circle-check' : 'list-checks', one.passed ? 'good' : one.ready ? 'accent' : 'faint', 22),
    h('span.grow', h('b', one.title), h('small', one.passed ? `O‘tilgan, eng yaxshi natija ${one.score} %` : one.ready ? 'Topshirish vaqti keldi' : `${one.number}-darsdan keyin ochiladi`)));
  put(token,
    h('div', {style: 'margin-bottom:12px'}, seg(Object.fromEntries(data.levels.map(one => [one, one])), data.level, chooseLevel)),
    data.topic ? note(`“${data.topic.number}-dars. ${data.topic.title}”` + (data.due > 1 ? ` va yana ${data.due - 1} ta mavzuni` : ' mavzusini') + ' takrorlash vaqti keldi.', '', 'Takrorlash', () => go('topic', {level: data.topic.level, number: data.topic.number}))
      : data.weak > 0 && note(`Oldin xato qilgan ${data.weak} ta savolni takrorlash vaqti keldi.`, '', 'Takrorlash', () => go('review')),
    !now ? note('Kurs fayllari topilmadi.', 'bad') : data.complete
      ? card(h('h3', `${data.level} kursi tugadi!`), h('p.muted', advice), actionButtons(offers))
      : exam ? card(h('h3', exam.title), h('p.small.muted', `${exam.lessons} ta mavzuni o‘tdingiz. ${exam.promise}`), h('div.gap', btn('Topshirish', () => openExam(exam), {kind: 'primary', icon: 'arrow-right', wide: true})))
      : card(h('h3', `${now.number}-dars. ${now.title}`), h('p.small.muted', `Keyingi qadam: ${now.step}`), h('div', {style: 'margin:10px 0 14px'}, bar(now.share)), btn('Davom etish', () => go('lesson', {number: now.number}), {kind: 'primary', icon: 'arrow-right', wide: true})),
    data.stages.map(stage => [h('h2', `${stage.id} ${stage.title}`, h('span.small.muted', {style: 'float:right;font-weight:400'}, `${stage.done} / ${stage.lessons.length} dars`)),
      ...stage.lessons.flatMap(one => [lessonTile(one), one.exam && examTile(one.exam)]).filter(Boolean)]));
}};
