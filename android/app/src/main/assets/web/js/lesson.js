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
    card(h('p.small.muted', 'Bu darsdan keyin'), lesson.goal && h('p.bold', `“${lesson.goal}”`), lesson.goals.map(goal => h('div.row.top', {style: 'margin-top:6px'}, icon('target', 'accent', 18), h('span', goal))),
      !lesson.finished && h('div.gap', btn(next.title, () => openStep(lesson, next.id), {kind: 'primary', icon: 'arrow-right', wide: true}))),
    ...stepTiles(lesson, id => openStep(lesson, id), step => step.need > 0 && step.score !== null && h('b.small.' + tone(step.score), `${step.score} %`)));
}
/* Bosqichlar majburiy tartibda: talabi (need) bajarilmagani keyingisini ochmaydi. */
function openStep(lesson, id) {
  const wanted = lesson.steps.find(one => one.id === id);
  if (!wanted || wanted.closed) { if (wanted) toast(wanted.closed); id = lesson.next; }
  const which = {number: lesson.number, level: lesson.level}, spot = {lesson: lesson.number, level: lesson.level};
  view.ctx = {...which, step: id};
  guard = () => { lessonMenu(lesson); return false; }; // “orqaga” avval bosqichlar ro‘yxatiga qaytaradi
  const token = fresh();
  const step = lesson.steps.find(one => one.id === id), place = lesson.steps.indexOf(step), next = lesson.steps[Math.min(place + 1, lesson.steps.length - 1)];
  head(step.title, `${lesson.number}-dars. ${lesson.title}`);
  const onward = () => openStep(lesson, next.id), again = 'Yana bir marta';
  const following = () => lesson.steps.find(one => one.id === next.id); // natijadan keyin ochilgan bo‘lishi mumkin
  const finish = async (score = 100) => { try { Object.assign(lesson, await call('finish_step', {...which, step: id, score})); syncAlarm(); return true; } catch (error) { fail(error); return false; } };
  const footer = (text, ...extra) => dock(h('div.stack', btn(text, async () => { if (await finish()) onward(); }, {kind: 'primary', icon: 'arrow-right', wide: true}), ...extra));
  const show = {video, grammar, words, see, sentences, recall, mixed, cloze, listening, talk, test}[id] || exercise;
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
  /* Natija ostidagi tugmalar: talab bajarilmagan bo‘lsa, faqat qayta ishlash. */
  function offers(run) { return following().closed ? [['Qayta ishlash', 'rotate-ccw', run]] : [[next.name, 'arrow-right', onward], [again, 'rotate-ccw', run]]; }
  function ask(source, advice = '') {
    const run = () => runExercise({...source, lesson: lesson.number, level: lesson.level}, [step.name, advice], result => {
      if (!result) return finish().then(ok => ok && onward());
      Object.assign(lesson, result.lesson);
      const low = result.score < step.need;
      showResult(result, `${result.total} tadan ${result.good} tasi birinchi urinishda to‘g‘ri`, low ? `Keyingi bosqich ${step.need} % dan ochiladi. Savollar yana bir marta so‘raladi, endi osonroq bo‘ladi.` : result.score < 100 ? 'Xato qilingan savollar ertaga takrorlashga qaytadi.' : '', offers(run));
    });
    run();
  }
  function exercise() { ask({type: 'exercise', number: +id.slice(2)}); }
  function recall() { ask({type: 'recall'}, 'Oldingi darslardan, xotirangizdan toping'); }
  function mixed() { ask({type: 'mixed'}, 'Eski va yangi qoidalar aralash'); }
  function sentences() { ask({type: 'sentences'}, 'Gapni nemischada o‘zingiz tuzing'); }
  function words() {
    wordsStep(spot, step.title, lesson.days.words, finish, next.name, onward, cards => runExercise({type: 'known', lesson: lesson.number, level: lesson.level}, ['So‘zlarni bilasizmi?', `${lesson.pass_score} % kerak`], result => {
      Object.assign(lesson, result.lesson);
      if (result.passed) showResult(result, 'Bu so‘zlarni bilasiz', `Ular baribir o‘zi qaytadi: ${lesson.days.words}.`, [[next.name, 'arrow-right', onward]]);
      else showResult(result, 'Bu so‘zlarni yodlab olish kerak', 'Kartochkalar bilan bir marta ko‘rib chiqing, keyin dars osonroq boradi.', [['Kartochka bilan yodlash', 'layers', cards]]);
    }));
  }
  function see() { // yangi qoida avval tanish so‘zli matnda ko‘rinadi, o‘quvchi uni o‘zi topadi
    const {title, text, plain, uz} = lesson.see, hint = wordHint(), meaning = h('p.muted.gap', {hidden: true}, uz);
    root().append(card(h('h3', title), h('p.small.muted', 'O‘qing va rangli joylarga e’tibor bering: yangi qoida shu yerda. So‘zni bossangiz, ma’nosi chiqadi.'),
      putRich(h('p.reading.gap'), text, (word, raw, at) => hint.look(word, raw, plain, at)), meaning,
      h('div.row.gap', h('div.grow', btn('Tinglash', () => say(plain), {icon: 'volume-2', wide: true})), h('div.grow', btn('Tarjimasi', () => { meaning.hidden = !meaning.hidden; }, {icon: 'languages', wide: true})))));
    dock(hint.node, h('div.gap', btn('Savollarga o‘tish', () => ask({type: 'see'}), {kind: 'primary', icon: 'arrow-right', wide: true})));
  }
  function cloze() { // o‘tish balidan past bo‘lsa, matn yana to‘ldiriladi: shungacha keyingi bosqich yopiq
    runCloze(which, step.title, {checked: async (result, retry) => { await finish(result.score); return offers(retry); }});
  }
  function listening() {
    showDialog(lesson.dialogue, async (score, answers) => {
      try { Object.assign(lesson, await call('dialog_done', {task: lesson.dialogue, score, answers, lesson: lesson.number, level: lesson.level})); syncAlarm(); } catch (error) { fail(error); }
      if (!alive(token)) return;
      const [[text, image, run]] = offers(() => openStep(lesson, id));
      dock(following().closed && h('p.small.muted.center', {style: 'margin-bottom:8px'}, `Keyingi bosqich ${step.need} % dan ochiladi.`), btn(text, run, {kind: 'primary', icon: image, wide: true}));
    });
  }
  function talk() { ownText(lesson, which, token, next.name, onward); }
  function test() {
    const run = () => runExercise({type: 'test', lesson: lesson.number, level: lesson.level}, step.title, result => {
      Object.assign(lesson, result.lesson);
      const retry = ['Yana topshirish', 'rotate-ccw', run], {following, exam} = lesson, open = (page, ctx) => () => { guard = null; render(page, ctx); };
      if (!result.passed) return showResult(result, `Hali ${lesson.pass_score} % emas`, 'Grammatikani yana bir ko‘rib chiqing, keyin qayta topshiring. Savollar har safar yangilanadi.', [['Grammatikaga qaytish', 'book-open', () => openStep(lesson, 'grammar')], retry]);
      const days = `${lesson.goal ? `Endi siz ayta olasiz: “${lesson.goal}” ` : ''}Bu dars o‘zi qaytadi. Mavzusi: ${lesson.days.topic}, lug‘ati: ${lesson.days.words}.`;
      if (exam && !result.was_finished && !(following && following.open)) showResult(result, `Dars o‘tildi! Endi ${exam.first}–${exam.number}-darslar bo‘yicha oraliq imtihon`, days, [['Oraliq imtihon', 'list-checks', open('checkpoint', {level: exam.level, number: exam.number})], retry]);
      else if (following) showResult(result, result.was_finished ? 'Dars o‘tildi!' : `Dars o‘tildi, ${following.number}-dars ochildi!`, days, [[`${following.number}. ${following.title}`, 'arrow-right', open('lesson', {number: following.number, level: lesson.level})], retry]);
      else { const [advice, choices] = afterLevel(lesson.after); showResult(result, `${lesson.level} kursi tugadi!`, `${days} ${advice}`, [...choices, retry]); }
    });
    root().append(card(icon('trophy', 'accent', 34), h('h3', {style: 'margin-top:8px'}, 'Dars sinovi'),
      h('p.muted', `${lesson.test_size} ta savol: grammatika va so‘zlar. ${lesson.pass_score} % to‘plasangiz, keyingi dars ochiladi. Bu yerda maslahat chiqmaydi.`),
      lesson.best > 0 && h('p.bold.gap.' + tone(lesson.best), `Eng yaxshi natijangiz: ${lesson.best} %`),
      actionButtons([['Sinovni boshlash', 'play', run]])));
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
/* “O‘zingiz haqingizda”: ustoz bilan gaplashadi yoki yozadi, bittasi yetadi. Talablarni ilovaning o‘zi tekshiradi, AI bo‘lmasa ham dars to‘xtamaydi. */
function ownText(lesson, which, token, following, onward) {
  const {own} = lesson, checks = h('div', {style: 'margin:10px 0'}), after = h('div');
  const text = area(5, {value: own.draft, placeholder: 'Ich …'});
  let timer = 0, turn = 0, last = null;
  const save = () => { if (text.value !== own.draft) { own.draft = text.value; call('own_draft', {...which, text: text.value}).catch(fail); } };
  const recount = async () => {
    const mine = ++turn, found = await call('own_check', {...which, text: text.value}).catch(fail);
    if (!found || mine !== turn) return;
    last = found;
    checks.replaceChildren(...found.map(one => h('div.row', {style: 'margin-top:4px'}, icon(one.ok ? 'circle-check' : 'circle-dashed', one.ok ? 'good' : 'faint', 18), h('span.small.grow' + (one.ok ? '' : '.muted'), one.text))));
  };
  const german = (title, content, remark = '') => card(h('div.row', h('b.small.muted.grow', title), btn('', () => say(content), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'})), h('p', {style: 'user-select:text'}, content), remark && h('p.small.good.gap', remark));
  const buttons = () => dock(h('div.row', btn('Namuna', () => { after.replaceChildren(german('Namuna: ko‘chirmang, o‘zingiznikini yozing', own.sample)); after.scrollIntoView({block: 'center'}); }, {kind: 'ghost', icon: 'lightbulb'}), h('div.grow', btn('Tekshirish', send, {kind: 'primary', icon: 'check', wide: true}))));
  const send = async () => {
    clearTimeout(timer);
    await recount();
    if (!alive(token) || !last) return;
    if (!last.every(one => one.ok)) { checks.scrollIntoView({block: 'center'}); return toast('Avval to‘rtta talabni bajaring: qaysilari qolgani ko‘rinib turibdi.'); }
    save(); dock(); after.replaceChildren(busy('Matningiz o‘qilmoqda…')); after.scrollIntoView({block: 'center'});
    try {
      const {review, note: remark, lesson: changed} = await call('own_send', {...which, text: text.value});
      Object.assign(lesson, changed); syncAlarm();
      if (!alive(token)) return;
      after.replaceChildren(...(review ? [german(review.mistakes.length ? 'Tuzatilgan matn' : 'Xato topilmadi!', review.corrected, review.praise),
        ...review.mistakes.map(one => card(h('div.row.top', icon('x', 'bad', 18), h('p.muted', one.original)), h('div.row.top', icon('check', 'good', 18), h('p.bold', one.corrected)), h('p.small.warn', one.why)))] : [note(remark), german('Namuna', own.sample)]));
      after.scrollIntoView({block: 'start'});
      dock(btn(following, onward, {kind: 'primary', icon: 'arrow-right', wide: true}));
    } catch (error) { if (alive(token)) { fail(error); after.replaceChildren(); buttons(); } }
  };
  text.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(recount, 250); });
  onLeave(() => { clearTimeout(timer); save(); });
  root().append(card(h('h3', 'O‘zingiz haqingizda'), h('p.small.muted', 'Yangi qoida va so‘zlar bilan o‘z hayotingiz haqida gapiring yoki yozing. Bittasi yetadi.'),
    own.prompts.map((prompt, index) => h('p', {style: 'margin-top:8px'}, h('b.accent', `${index + 1}. `), prompt)),
    h('div.gap', btn('Ustoz bilan gaplashish', () => { guard = null; go('tutor', {lesson: lesson.number, level: lesson.level}); }, {icon: 'mic', wide: true})), h('p.tiny.muted', {style: 'margin-top:6px'}, 'Uchta javob bersangiz, bosqich bajariladi.')),
  card(h('b', 'Yoki nemischa yozing'), h('p.small.muted', {style: 'margin:4px 0 10px'}, `Dars so‘zlari: ${own.words.join(', ')}`), text, umlauts(text), checks), after);
  buttons(); recount();
  if (lesson.steps.find(one => one.id === 'talk').done) after.append(h('div', btn(following, onward, {icon: 'arrow-right', wide: true})));
}
