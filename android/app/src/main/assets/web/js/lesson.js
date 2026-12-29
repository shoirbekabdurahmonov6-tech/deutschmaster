/* Bitta dars: bosqichlar ro‘yxati va har bosqichning oynasi. Tartib va ochilish qoidasi core/progress.py da. */
'use strict';
PAGES.lesson = {title: 'Dars', async show(box, ctx, token) {
  const lesson = await call('lesson', {number: ctx.number, level: ctx.level || ''});
  if (alive(token)) (ctx.step ? openStep(lesson, ctx.step) : lessonMenu(lesson));
}};
function lessonMenu(lesson) {
  view.ctx = {number: lesson.number, level: lesson.level};
  guard = null;
  fresh();
  head(`${lesson.number}-dars. ${lesson.title}`, `${lesson.title_de}, ${lesson.stage}`);
  const next = lesson.steps.find(step => step.id === lesson.next);
  root().append(
    card(h('p.small.muted', 'Bu darsdan keyin'), lesson.goals.map(goal => h('div.row.top', {style: 'margin-top:6px'}, icon('target', 'accent', 18), h('span', goal))),
      !lesson.finished && h('div.gap', btn(next.title, () => openStep(lesson, next.id), {kind: 'primary', icon: 'arrow-right', wide: true}))),
    ...stepTiles(lesson, id => openStep(lesson, id), step => step.id === 'test' && (lesson.best > 0 ? h('b.small.' + tone(lesson.best), `${lesson.best} %`) : !lesson.test_open && icon('lock', 'faint', 18))));
}
function openStep(lesson, id) {
  const which = {number: lesson.number, level: lesson.level}, spot = {lesson: lesson.number, level: lesson.level};
  view.ctx = {...which, step: id};
  guard = () => { lessonMenu(lesson); return false; }; // “orqaga” avval bosqichlar ro‘yxatiga qaytaradi
  const token = fresh();
  const step = lesson.steps.find(one => one.id === id), place = lesson.steps.indexOf(step), next = lesson.steps[Math.min(place + 1, lesson.steps.length - 1)];
  head(step.title, `${lesson.number}-dars. ${lesson.title}`);
  const onward = () => openStep(lesson, next.id);
  const finish = async (score = 100) => { try { Object.assign(lesson, await call('finish_step', {...which, step: id, score})); syncAlarm(); return true; } catch (error) { fail(error); return false; } };
  const footer = (text, ...extra) => dock(h('div.stack', btn(text, async () => { if (await finish()) onward(); }, {kind: 'primary', icon: 'arrow-right', wide: true}), ...extra));
  const show = {video, grammar, words, cloze, listening, talk, test}[id] || exercise;
  show();

  function video() {
    const [first] = lesson.videos;
    if (first) root().append(...videoCards(lesson.videos));
    root().append(card(h('p.small.muted', 'Bu darsdan keyin'), lesson.goals.map(goal => h('div.row.top', {style: 'margin-top:6px'}, icon('target', 'accent', 18), h('span', goal)))));
    if (first) root().append(wordAdder(spot), ...notesBox(lesson, first));
    if (lesson.search_url) {
      const link = field({type: 'url', placeholder: 'YouTube havolasini joylang'});
      const attach = btn('Biriktirish', async () => {
        attach.disabled = true;
        try { const changed = await call('lesson_video', {...which, url: link.value}); if (alive(token)) openStep(changed, id); } catch (error) { fail(error); attach.disabled = false; }
      }, {icon: 'plus', wide: true});
      root().append(card(h('b', first ? 'Boshqa video biriktirish' : 'Mavzu bo‘yicha video'), h('p.small.muted', 'YouTube’dan shu mavzudagi videoni topib, havolasini shu yerga joylang. Video darsda va videolar bo‘limida saqlanadi.'),
        h('div.stack.gap', link, h('div.row', h('div.grow', btn('Qidirish', () => openUrl(lesson.search_url), {icon: 'external-link', wide: true})), h('div.grow', attach)))));
    }
    footer(first ? 'Ko‘rib bo‘ldim' : 'Boshlash');
  }
  function grammar() {
    const adder = wordAdder(spot);
    root().append(grammarView(lesson.blocks), adder);
    footer('Tushundim', h('div.row', h('div.grow', btn('So‘z qo‘shish', () => adder.focusInput(), {icon: 'book-plus', wide: true})), h('div.grow', btn('Ustozdan so‘rash', () => { guard = null; go('tutor', {lesson: lesson.number, level: lesson.level, question: `Menga “${lesson.title}” mavzusini sodda misollar bilan tushuntiring.`}); }, {icon: 'message-circle', wide: true}))));
  }
  function words() { wordsStep(spot, step.title, lesson.days.words, finish, next.title, onward); }
  function exercise() {
    const run = () => runExercise({type: 'exercise', lesson: lesson.number, level: lesson.level, number: +id.slice(2)}, step.title, result => {
      Object.assign(lesson, result.lesson);
      showResult(result, `${result.total} tadan ${result.good} tasi birinchi urinishda to‘g‘ri`, result.score < 100 ? 'Xato qilingan savollar ertaga takrorlashga qaytadi.' : '', [[next.title, 'arrow-right', onward], ['Yana bir marta', 'rotate-ccw', run]]);
    });
    run();
  }
  function cloze() { // o‘tish balidan past bo‘lsa, matn yana to‘ldiriladi: shungacha dars sinovi yopiq
    runCloze(which, step.title, {checked: async (result, again) => {
      await finish(result.score);
      return result.passed ? [[next.title.split(':')[0], 'arrow-right', onward], ['Yana bir marta', 'rotate-ccw', again]] : [['Qayta to‘ldirish', 'rotate-ccw', again]];
    }});
  }
  function listening() {
    showDialog(lesson.dialogue, async (score, answers) => {
      try { Object.assign(lesson, await call('dialog_done', {task: lesson.dialogue, score, answers, lesson: lesson.number, level: lesson.level})); syncAlarm(); } catch (error) { fail(error); }
      if (alive(token)) dock(btn(next.title, onward, {kind: 'primary', icon: 'arrow-right', wide: true}));
    });
  }
  function talk() {
    root().append(card(icon('mic', 'accent', 34), h('h3', {style: 'margin-top:8px'}, 'Mavzuni ustoz bilan gaplashing'), h('p', lesson.talk),
      h('p.small.muted.gap', 'Ustoz shu dars grammatikasi va so‘zlarini biladi. Uchta javob bersangiz, bosqich bajarilgan hisoblanadi.'),
      actionButtons([['Suhbatni boshlash', 'mic', () => { guard = null; go('tutor', {lesson: lesson.number, level: lesson.level}); }], [next.title, 'arrow-right', onward]])));
  }
  function test() {
    const run = () => runExercise({type: 'test', lesson: lesson.number, level: lesson.level}, step.title, result => {
      Object.assign(lesson, result.lesson);
      const again = ['Yana topshirish', 'rotate-ccw', run], {following, exam} = lesson, open = (page, ctx) => () => { guard = null; render(page, ctx); };
      if (!result.passed) return showResult(result, `Hali ${lesson.pass_score} % emas`, 'Grammatikani yana bir ko‘rib chiqing, keyin qayta topshiring. Savollar har safar yangilanadi.', [['Grammatikaga qaytish', 'book-open', () => openStep(lesson, 'grammar')], again]);
      const days = `Endi bu dars o‘zi qaytadi. Mavzusi: ${lesson.days.topic}, lug‘ati: ${lesson.days.words}.`;
      if (exam && !result.was_finished && !(following && following.open)) showResult(result, `Dars o‘tildi! Endi ${exam.first}–${exam.number}-darslar bo‘yicha oraliq imtihon`, days, [['Oraliq imtihon', 'list-checks', open('checkpoint', {level: exam.level, number: exam.number})], again]);
      else if (following) showResult(result, result.was_finished ? 'Dars o‘tildi!' : `Dars o‘tildi, ${following.number}-dars ochildi!`, days, [[`${following.number}. ${following.title}`, 'arrow-right', open('lesson', {number: following.number, level: lesson.level})], again]);
      else { const [advice, offers] = afterLevel(lesson.after); showResult(result, `${lesson.level} kursi tugadi!`, `${days} ${advice}`, [...offers, again]); }
    });
    root().append(card(icon(lesson.test_open ? 'trophy' : 'lock', 'accent', 34), h('h3', {style: 'margin-top:8px'}, 'Dars sinovi'),
      h('p.muted', lesson.test_open ? `${lesson.test_size} ta savol: grammatika va so‘zlar. ${lesson.pass_score} % to‘plasangiz, keyingi dars ochiladi.`
        : `Sinov “Matnni to‘ldirish” bosqichidan keyin ochiladi: unda ${lesson.pass_score} % kerak. Mavzuni oldindan bilsangiz, qolgan bosqichlarni o‘tkazib yuborib, matnni to‘ldiring va sinovni darhol topshiring.`),
      lesson.best > 0 && h('p.bold.gap.' + tone(lesson.best), `Eng yaxshi natijangiz: ${lesson.best} %`),
      actionButtons([lesson.test_open ? ['Sinovni boshlash', 'play', run] : ['Matnni to‘ldirish', 'file-text', () => openStep(lesson, 'cloze')]])));
  }
}
function grammarView(blocks) {
  return h('div.lesson', blocks.map(one => {
    if (one.kind === 'table') return h('div.table', h('table', one.rows.map((row, index) => h('tr', row.map(cell => h(index ? 'td' : 'th', rich(cell)))))));
    if (one.kind === 'example') return h('button.example', {onclick: () => say(one.say)}, icon('volume-2', '', 19), h('span', h('b', rich(one.de)), h('p.small.muted', {style: 'margin:2px 0'}, rich(one.uz))));
    if (one.kind === 'tip') return h('div.note', rich(one.text));
    if (one.kind === 'warning') return h('div.note.bad-box', rich(one.text));
    return h(one.kind === 'head' ? 'h3' : one.kind === 'point' ? 'p.point' : 'p', rich(one.text));
  }));
}
