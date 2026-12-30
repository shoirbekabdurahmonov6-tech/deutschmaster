/* Xatolarni takrorlash, matnni to‘ldirish, mavzu takrori va oraliq imtihon. */
'use strict';
PAGES.review = {title: 'Xatolarni takrorlash', async show() {
  const begin = () => runExercise({type: 'review'}, 'Xatolarni takrorlash', result => {
    if (!result) { dock(); return root().replaceChildren(card(h('h3', 'Hozircha takrorlanadigan xato yo‘q'), h('p.muted', 'Mashqlarda xato qilgan savollaringiz ertasiga shu yerga keladi.'), actionButtons([NEXT]))); }
    showResult(result, `${result.total} ta savoldan ${result.good} tasi to‘g‘ri`, '', [...(result.left ? [[`Yana takrorlash: ${result.left} ta`, 'rotate-ccw', begin]] : []), NEXT]);
  });
  begin();
}};

/* Bo‘sh joylarga pastdagi so‘zlar qo‘yiladi. which: {level, number} yoki {} — boshlangan takror yoki imtihonning matni.
   checked(natija, qayta boshlash) tekshirilgach chaqiriladi va tugmalarni qaytaradi (actionButtons). exam: so‘z ma’nosi va tarjimasi ko‘rsatilmaydi.
   board: uzun matn uchun, so‘zlar tepadagi ko‘k lavhada turadi va matn surilganda ham ko‘rinib turadi. load, grade: matnni beradigan va tekshiradigan
   funksiyalar. source: matnning o‘z lug‘ati (wordHint). Matnda sections (eshittiriladigan qismlar) bo‘lsa, lavhada tinglash tugmasi ham chiqadi. */
async function runCloze(which, title, {exam = false, board = false, load = 'cloze_text', grade = 'cloze_check', source = {}, checked}) {
  let token = fresh();
  head(...[title].flat());
  root().append(busy('Tayyorlanmoqda…'));
  let data, recorded = false;
  try { data = await call(load, which); } catch (error) { if (alive(token)) { fail(error); goBack(); } return; }
  if (!alive(token)) return;
  const begin = () => {
    token = fresh();
    head(...[title].flat());
    const chosen = data.parts.slice(1).map(() => -1); // har bo‘sh joyga ro‘yxatdagi qaysi so‘z qo‘yilgan
    let target = 0, done = false, asked = false;
    const hint = exam ? null : wordHint(source), text = h('p.cloze'), after = h('div'), plain = data.parts.join('…');
    const gaps = chosen.map((_word, place) => h('button.gap-word', {onclick: () => { if (done) return; target = place; chosen[place] = -1; draw(); }}));
    let start = 0;
    data.parts.forEach((part, place) => {
      // bo‘sh joyga yopishgan tinish belgisi (qo‘shtirnoq, vergul) undan ajralib keyingi qatorga o‘tib ketmasin
      const before = place ? part.match(/^[^\s\p{L}\p{N}]*/u)[0] : '', tail = place < gaps.length ? part.slice(before.length).match(/[^\s\p{L}\p{N}]*$/u)[0] : '';
      const inner = part.slice(before.length, part.length - tail.length), shift = start + before.length;
      if (place) text.lastChild.append(before);
      exam ? text.append(inner) : putWords(text, inner, (word, raw, at) => { if (!asked) { asked = true; if (board && !done) draw(); } hint.look(word, raw, plain, shift + at); });
      if (place < gaps.length) text.append(h('span.nowrap', tail, gaps[place]));
      start += part.length + 1;
    });
    const bank = data.bank.map((word, place) => h('button.chip', {onclick: () => put(place)}, word)), words = h('div.chips', bank);
    const seen = place => { const {top, bottom} = gaps[place].getBoundingClientRect(); return top > desk.getBoundingClientRect().bottom && bottom < root().getBoundingClientRect().bottom; };
    const put = word => {
      if (done) return;
      if (chosen.includes(word)) { if (board) { target = chosen.indexOf(word); chosen[target] = -1; draw(); } return; }
      // uzun matn: so‘z ko‘rinmay turgan joyga emas, ekrandagi birinchi bo‘sh joyga tushadi
      if (board && !seen(target)) { const near = chosen.findIndex((one, place) => one < 0 && seen(place)); const below = chosen.findIndex((one, place) => one < 0 && gaps[place].getBoundingClientRect().top > desk.getBoundingClientRect().bottom); if (near >= 0 || below >= 0) target = near >= 0 ? near : below; }
      if (chosen[target] >= 0 && chosen.includes(-1)) target = chosen.indexOf(-1);
      chosen[target] = word;
      for (let step = 1; step <= chosen.length; step++) { const place = (target + step) % chosen.length; if (chosen[place] < 0) { target = place; break; } }
      draw();
      if (board && !seen(chosen.indexOf(word))) gaps[chosen.indexOf(word)].scrollIntoView({block: 'center'});
    };
    const draw = () => {
      const left = chosen.includes(-1);
      gaps.forEach((gap, place) => { gap.textContent = chosen[place] < 0 ? '……' : data.bank[chosen[place]]; gap.className = 'gap-word' + (chosen[place] < 0 ? '' : ' filled') + (left && place === target ? ' active' : ''); });
      bank.forEach((chip, place) => { chip.disabled = !board && chosen.includes(place); chip.classList.toggle('spent', board && chosen.includes(place)); });
      const count = h('span.small.muted.grow', `${chosen.filter(word => word >= 0).length} / ${chosen.length} joy to‘ldirildi`), ready = btn('Tekshirish', check, {kind: left ? '' : 'primary', icon: 'check'});
      if (board) dock(player && player.controls, asked && h('div.gap', hint.node), left ? h('p.tiny.muted.center', {style: 'margin-top:6px'}, count) : h('div.row.gap', count, ready)); // uzun matnga joy qolsin
      else dock(words, h('div.row.gap', count, ready));
    };
    const translation = () => { after.replaceChildren(card(h('p.small.muted', 'Tarjimasi'), h('p', data.uz), done && h('div.gap', !player && btn('Matnni tinglash', () => say(full), {icon: 'volume-2'})))); };
    let full = '';
    const check = async () => {
      if (chosen.includes(-1)) { if (board) gaps[target].scrollIntoView({block: 'center'}); return toast('Avval hamma bo‘sh joyni to‘ldiring.'); }
      done = true; dock();
      const given = chosen.map(word => data.bank[word]);
      try {
        const result = await call(grade, grade === 'cloze_check' ? {level: data.level, number: data.number, answers: given, record: !recorded, in_run: !which.number} : {...which, answers: given});
        recorded = true; // takrorlash ro‘yxatiga faqat birinchi urinish ta’sir qiladi
        if (!alive(token)) return;
        result.gaps.forEach(({ok, answer}, place) => { gaps[place].className = 'gap-word ' + (ok ? 'right' : 'wrong'); gaps[place].textContent = ok ? given[place] : `${given[place]} → ${answer}`; });
        full = result.text; if (player) player.stop(); desk.remove(); translation();
        const actions = await checked(result, begin);
        if (!alive(token)) return;
        const [image, color] = result.good === result.total ? ['circle-check', 'good'] : result.passed ? ['circle-check', 'warn'] : ['circle-x', 'bad'];
        dock(h('div.row.top', icon(image, color, 24), h('b.grow', `${result.total} tadan ${result.good} tasi to‘g‘ri.` + (result.passed || exam ? '' : ' Xatolaringizga qarang va matnni yana to‘ldiring.'))), actionButtons(actions));
      } catch (error) { if (alive(token)) { done = false; draw(); fail(error); } }
    };
    const player = data.sections && linesPlayer(data.sections), desk = h('div.board', words, player && player.line);
    if (board) root().append(desk);
    root().append(card(h('p.small.muted', (player ? 'Avval matnni o‘qib chiqing, keyin tinglab, bo‘sh joylarga eshitgan so‘zingizni qo‘ying.' : 'Bo‘sh joylarga mos so‘zni qo‘ying.') + (data.extra ? ` ${data.extra} ta so‘z ortiqcha.` : '')),
      h('div.row', h('h3.grow', data.title), !exam && !player && btn('Tarjimasi', () => { if (!done) after.children.length ? after.replaceChildren() : translation(); }, {kind: 'ghost', icon: 'languages'})), text, !board && hint && hint.node, player && h('div.gap', player.speeds)), after);
    draw();
  };
  begin();
}

// --- mavzu takrori ----------------------------------------------------------------------------------
PAGES.topic = {title: 'Mavzu takrori', async show(box, ctx, token) {
  const {level, number} = ctx, data = await call('topic_start', {level: level || '', number});
  if (!alive(token)) return;
  const title = [data.title, `Mavzu takrori. ${data.note}`];
  const finish = async () => {
    const mine = view.token;
    try {
      const result = await call('topic_finish');
      if (!alive(mine)) return;
      const rule = ['Qoidani o‘qish', 'book-open', () => go('lesson', {level, number, step: 'grammar'})];
      fresh(); head(...title);
      showResult(result, result.title, result.note, result.passed ? [NEXT, rule] : [rule, NEXT]);
    } catch (error) { if (alive(mine)) { fail(error); goBack(); } }
  };
  const begin = () => runExercise({type: 'topic'}, title, () => data.text ? runCloze({}, title, {checked: () => [['Natijani ko‘rish', 'arrow-right', finish]]}) : finish());
  head(...title);
  put(token, h('p.small.muted', {style: 'margin:0 4px 10px'}, 'Savollardan oldin mavzuning so‘zlariga bir qarang.'), topicWords({lesson: number, level: level || ''}));
  dock(btn('Savollarga o‘tish', begin, {kind: 'primary', icon: 'arrow-right', wide: true}));
}};

// --- oraliq imtihon ------------------------------------------------------------------------------------
PAGES.checkpoint = {title: 'Oraliq imtihon', async show(box, ctx, token) {
  const data = await call('checkpoint_page', {level: ctx.level, number: ctx.number});
  if (!alive(token)) return;
  head(data.title, `${data.level} kursi, taxminan ${data.minutes} daqiqa`);
  put(token, card(icon('list-checks', 'accent', 36), h('h3', {style: 'margin-top:8px'}, `${data.lessons} ta mavzuni birga tekshiramiz`),
    data.parts.map(part => h('div.row', {style: 'margin-top:8px'}, icon(part.icon, 'muted'), h('span', part.text))),
    h('p.small.muted.gap', `O‘tish uchun ${data.pass_score} % kerak. ${data.promise} Xato ko‘p chiqqan mavzular bugungi takrorga o‘zi qo‘shiladi.`.replace('  ', ' ')),
    data.score > 0 && h('p.bold.gap.' + tone(data.score), `Eng yaxshi natijangiz: ${data.score} %`), h('div.gap', btn('Imtihonni boshlash', () => runCheckpoint(data), {kind: 'primary', icon: 'play', wide: true}))));
}};
async function runCheckpoint(one) {
  const which = {level: one.level, number: one.number}, leave = twice(), empty = twice();
  let paper;
  try { paper = await call('checkpoint_begin', which); } catch (error) { return fail(error); }
  guard = () => { if (leave('Imtihon to‘xtatilsa, javoblar o‘chadi. Chiqish uchun yana bir marta bosing.')) { guard = null; render('checkpoint', which); } return false; };
  document.body.classList.add('exam'); // pastki menyu yashirin, uni render() yoki natija oynasi qaytaradi
  const part = (number, name, open) => open([one.title, `${number} / 4 qism. ${name}`]);
  const questions = () => part(1, 'So‘zlar va grammatika', title => runExercise({type: 'questions'}, title, paper.text ? text : tasks));
  const text = () => part(2, 'Matnni to‘ldirish', title => runCloze({}, title, {exam: true, checked: () => [['Keyingi qism', 'arrow-right', tasks]]}));
  const tasks = () => part(3, 'O‘qish va eshitish', title => runExercise({type: 'tasks'}, title, letter));
  const letter = () => part(4, 'Yozish', title => {
    fresh(); head(...title);
    const answer = area(8, {placeholder: 'Nemischa yozing'}), counter = h('span.small.muted');
    const count = () => { counter.textContent = `${(answer.value.match(WORD) || []).length} / ${paper.letter.words} so‘z`; };
    answer.addEventListener('input', count); count();
    const send = async () => {
      if (!answer.value.trim() && !empty('Yozma ish bo‘sh. Shu holida yakunlash uchun yana bir marta bosing.')) return;
      const mine = view.token, nodes = [...root().childNodes];
      dock(); root().replaceChildren(busy(answer.value.trim() ? 'Yozma ishingiz tekshirilmoqda…' : 'Natija hisoblanmoqda…'));
      try {
        const result = await call('checkpoint_finish', {text: answer.value});
        if (alive(mine)) checkpointResult(one, result);
      } catch (error) { if (alive(mine)) { root().replaceChildren(...nodes); dock(done); fail(error); } }
    };
    const done = btn('Imtihonni yakunlash', send, {kind: 'primary', icon: 'check', wide: true});
    root().append(card(h('p', paper.letter.text), paper.letter.points.map(point => h('p.bold', {style: 'margin-top:6px'}, `•  ${point}`))), card(answer, umlauts(answer), h('div.row.end.gap', counter)));
    dock(done);
  });
  questions();
}
const MARKS = {full: ['bajarildi', 'good'], half: ['qisman', 'warn'], none: ['bajarilmadi', 'bad']};
function checkpointResult(one, result) {
  guard = null; document.body.classList.remove('exam');
  fresh(); head(one.title, 'Natija');
  const {opened, weak, letter} = result, again = ['Yana topshirish', 'rotate-ccw', () => runCheckpoint(one)];
  const lesson = opened ? [[`${opened.number}. ${opened.title}`, 'arrow-right', () => go('lesson', {level: result.level, number: opened.number})]] : [];
  const title = !result.passed ? `Hali ${result.pass_score} % emas` : opened ? `O‘tdingiz, ${opened.number}-dars ochildi!` : result.complete ? `O‘tdingiz, ${result.level} kursi tugadi!` : 'O‘tdingiz!';
  const actions = !result.passed ? [NEXT, again] : weak.length ? [NEXT, ...lesson] : [...lesson, NEXT];
  const texts = [['Sizning javobingiz', letter.text, ''], ['Tuzatilgani', letter.corrected, 'good'], ['Namuna', letter.model, ''], ['Maslahat', letter.summary, '']].filter(([, text]) => text);
  showResult(result, title, result.passed ? '' : 'Avval zaif mavzularni takrorlang, keyin qayta topshiring. Savollar har safar boshqacha tuziladi.', actions,
    weak.length > 0 && card(h('b', 'Bugungi takrorga qo‘shildi'), weak.map(row => h('div.row', {style: 'margin-top:6px'}, icon('repeat-2', 'warn', 18), h('span', `${row.number}-dars. ${row.title}`)))),
    card(h('b', 'Yozma ish'), letter.text && !letter.graded && h('div.note.gap', 'AI tekshira olmadi, shuning uchun yozma ish ballga qo‘shilmadi. Javobingizni namuna bilan solishtiring.', result.error && h('p.tiny.muted', result.error)),
      letter.marks.map(row => h('div.gap', h('div.row.top', h('span.grow', row.title), h('b.small.' + MARKS[row.result][1], MARKS[row.result][0])), row.comment && h('p.small.muted', row.comment))),
      texts.map(([name, text, color]) => h('div.gap', h('p.small.muted', name), h('p.pre' + (color ? '.' + color : ''), text)))));
}
