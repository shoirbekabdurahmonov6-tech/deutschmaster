/* Eshitish arenasi, dialog, gap tuzish, email va esse. */
'use strict';
PAGES.listening = {title: 'Hören (eshitish)', async show(box, ctx, token) {
  if (ctx.text) return openText(ctx.text, ctx.part);
  const data = await call('games');
  if (!alive(token)) return;
  const open = game => {
    if (!game.open) return toast(`“${game.title}” o‘yini kursda ${game.opens}-darsga yetganingizda ochiladi.`);
    guard = () => { guard = null; render('listening', {}); return false; };
    if (game.dialog) return dialogGame(data.topics);
    const run = one => runExercise({type: 'game', game: one.id}, one.title, result => showResult(result, `${result.total} tadan ${result.good} tasi birinchi eshitishda topildi`, '',
      [NEXT, ['Yana o‘ynash', 'rotate-ccw', () => run(one)], [`Keyingi o‘yin: ${result.following.title}`, result.following.icon, () => open(data.games.find(other => other.id === result.following.id))]]));
    run(game);
  };
  if (ctx.game) { const chosen = data.games.find(game => game.id === ctx.game); view.ctx = {}; if (chosen) return open(chosen); }
  const best = data.games.find(game => game.id === data.best);
  const texts = await textTiles('hoeren', token);
  put(token, h('h2', 'Uzun matnlar'), texts, h('h2', 'O‘yinlar: savollar o‘tgan darslaringizdan'), card(h('p.small.muted', 'Bugungi o‘yin'), h('h3', best.title), h('p.muted', best.note), h('div.gap', btn('O‘ynash', () => open(best), {kind: 'primary', icon: 'play', wide: true}))),
    data.games.map(game => h('button.tile' + (game.open ? '' : '.locked'), {onclick: () => open(game)}, icon(game.open ? game.icon : 'lock', game.open ? 'info' : 'faint', 24),
      h('span.grow', h('b', game.title), h('small', game.open ? game.note : `${game.opens}-darsda ochiladi`)), game.best !== null && h('b.small.' + tone(game.best), `${game.best} %`))));
}};
function dialogGame(topics) {
  let last = '', topic = '';
  const load = async (method, args, text) => {
    const token = fresh();
    head('Dialog', 'Tinglang va savollarga javob bering');
    root().append(busy(text));
    try {
      const task = await call(method, args);
      if (!alive(token)) return;
      last = task.id;
      root().replaceChildren();
      showDialog(task, (score, answers) => { call('dialog_done', {task, score, answers}).then(syncAlarm).catch(fail); });
      root().append(card(h('div.stack', btn('Boshqa dialog', ready, {icon: 'shuffle', wide: true}), pick({'': 'Istalgan mavzu', ...topics}, topic, value => { topic = value; }, 'Mavzu'),
        btn('AI yangi dialog yozsin', () => load('dialog_ai', {topic}, 'AI dialog yozmoqda…'), {icon: 'sparkles', wide: true}))));
    } catch (error) { if (alive(token)) { fail(error); method === 'dialog_ai' ? ready() : goBack(); } }
  };
  const ready = () => load('dialog_ready', {last}, 'Yuklanmoqda…');
  ready();
}
/* Tinglash tugmalari. sections: [[{speaker, text}]] — uzun matn qismlarga bo‘linadi va har qismi alohida tinglanadi. */
function linesPlayer(sections) {
  const line = h('i', {style: 'width:0'}), label = h('span'), image = h('span');
  let speed = 1, state = 'idle', run = 0, now = 0;
  const show = (text, name) => { label.textContent = text; image.replaceChildren(icon(name)); };
  const begin = async () => {
    const mine = ++run;
    state = 'loading'; show('Tayyorlanmoqda…', 'clock');
    await Sound.play(call('say_lines', {lines: sections[now], speed}), {onstart: () => { if (mine === run) { state = 'playing'; show('Pauza', 'pause'); } }, onprogress: share => { if (mine === run) line.style.width = share * 100 + '%'; }});
    if (mine === run) stop();
  };
  const stop = () => { run++; Sound.stop(); state = 'idle'; show('Tinglash', 'play'); line.style.width = 0; };
  const play = h('button.btn.primary.grow', {onclick: () => {
    if (state === 'playing') { Sound.pause(); state = 'paused'; show('Davom etish', 'play'); } else if (state === 'paused') { Sound.resume(); state = 'playing'; show('Pauza', 'pause'); } else if (state === 'idle') begin();
  }}, image, label);
  show('Tinglash', 'play');
  const parts = sections.length > 1 && pick(Object.fromEntries(sections.map((_one, index) => [index, `${index + 1}-qism`])), '0', value => { now = +value; stop(); });
  if (parts) parts.style.width = 'auto';
  return {stop, controls: h('div.row', parts, play, btn('', begin, {icon: 'rotate-ccw', label: 'Boshidan'})), line: h('div.bar', line),
    speeds: seg({'0.75': '0.75x', '1.0': '1.0x', '1.25': '1.25x'}, '1.0', value => { speed = +value; if (state === 'playing') begin(); })};
}
/* task: {title, intro, lines, questions}. checked(ball, javoblar) tekshirilgandan keyin chaqiriladi. */
function showDialog(task, checked) {
  const player = linesPlayer([task.lines]);
  root().append(card(h('h3', task.title), h('p.small.muted', task.intro), h('div', {style: 'margin:14px 0 10px'}, player.controls), player.speeds, player.line));
  questionList(task.questions, (score, chosen, footer) => { footer.append(card(h('p.small.muted', 'Suhbat matni'), spokenLines(task.lines))); checked(score, chosen); });
}
const spokenLines = lines => h('div', {style: 'user-select:text'}, lines.map(one => h('p', {style: 'margin-top:6px'}, h('b.info', one.speaker ? one.speaker + ': ' : ''), one.text)));
/* Hammasi birdaniga ko‘rinadigan testlar. questions: [{question, options, correct, why}]. checked(ball, javoblar, natija tagidagi joy) */
function questionList(questions, checked) {
  const chosen = questions.map(() => -1);
  const blocks = questions.map((question, number) => {
    const buttons = question.options.map((option, index) => btn(option, () => { chosen[number] = index; buttons.forEach((one, place) => one.classList.toggle('chosen', place === index)); }, {kind: 'left', wide: true}));
    const why = h('p.small.gap');
    root().append(card(h('p.bold', {style: 'margin-bottom:10px'}, `${number + 1}. ${question.question}`), h('div.options', buttons), why));
    return {buttons, why};
  });
  const footer = h('div', {style: 'margin-bottom:12px'}, btn('Javoblarni tekshirish', () => {
    if (chosen.includes(-1)) { blocks[chosen.indexOf(-1)].buttons[0].scrollIntoView({block: 'center'}); return toast('Avval hamma savolga javob bering.'); }
    let good = 0;
    questions.forEach((question, number) => {
      const right = chosen[number] === question.correct, {buttons, why} = blocks[number];
      good += right;
      buttons.forEach((one, index) => { one.disabled = true; one.classList.remove('chosen'); if (index === question.correct) one.classList.add('right'); else if (index === chosen[number]) one.classList.add('wrong'); });
      why.textContent = question.why; why.classList.add(right ? 'good' : 'warn');
    });
    const score = Math.round(good / questions.length * 100);
    footer.replaceChildren(card(h('h3.' + tone(score), `${questions.length} tadan ${good} tasi to‘g‘ri`)));
    checked(score, chosen, footer);
  }, {kind: 'primary', icon: 'check', wide: true}));
  root().append(footer);
}

// --- gap tuzish --------------------------------------------------------------------------------
PAGES.sentence = {title: 'Gap tuzish', async show(box, ctx, token) {
  const info = await call('sentence_topics');
  let grammar = '', topic = '', round = 0;
  const stage = h('div'), prepared = {}; // tanlov -> AI oldindan tuzib qo‘ygan gap
  const make = async () => {
    const mine = ++round, choice = {grammar, topic}, key = `${grammar}|${topic}`;
    dock();
    stage.replaceChildren(busy('Gap tayyorlanmoqda…'));
    try {
      const data = prepared[key] || await call('sentence_make', choice);
      delete prepared[key];
      if (!alive(token) || mine !== round) return;
      ask(data);
      if (data.prepare) call('sentence_ai', choice).then(next => { prepared[key] = {...next, prepare: true}; }).catch(() => {}); // ulgurmasa, eski gap takrorlanadi
    } catch (error) { if (alive(token) && mine === round) { fail(error); intro(); } }
  };
  const intro = () => stage.replaceChildren(card(h('p', 'Gaplar faqat o‘tgan darslaringizning so‘zlari va grammatikasidan tuzilgan. Xato yozgan gapingiz keyinroq yana chiqadi.'), h('div.gap', btn('Yangi gap', make, {kind: 'primary', icon: 'sparkles', wide: true}))));
  const ask = ({task, words}) => {
    let heard = false;
    const answer = area(3, {placeholder: 'Nemischa tarjimangiz', oninput: () => { heard = false; }}), result = h('div');
    const again = () => dock(h('div.row', btn('Qayta', () => send(), {icon: 'rotate-ccw'}), h('div.grow', btn('Keyingi gap', make, {kind: 'primary', icon: 'arrow-right', wide: true}))));
    const start = () => dock(h('div.row', btn('Bilmayman', () => send(true), {kind: 'ghost'}), h('div.grow', btn('Tekshirish', () => send(), {kind: 'primary', icon: 'check', wide: true}))));
    const wait = async (text, method, args, done, after) => { // done: natija bilan, after: xato bo‘lsa
      const mine = round;
      dock();
      result.replaceChildren(busy(text));
      try {
        const reply = await call(method, args);
        if (alive(token) && mine === round) done(reply);
      } catch (error) { if (alive(token) && mine === round) { result.replaceChildren(); after(); fail(error); } }
    };
    const show = (reply, details) => { result.replaceChildren(...verdict(reply, task, details)); again(); result.scrollIntoView({behavior: 'smooth'}); };
    const send = (giveUp = false) => {
      const text = answer.value.trim();
      if (!giveUp && !text) return toast('Avval tarjimangizni yozing yoki ayting. Bilmasangiz, “Bilmayman” tugmasini bosing.');
      const args = {task, answer: text, from_mic: heard};
      wait('Javobingiz tahlil qilinmoqda…', 'sentence_check', {...args, give_up: giveUp}, reply => {
        task.graded = true; // qayta tekshirish takrorlash jadvaliga ikkinchi marta ta’sir qilmaydi
        const details = reply.analyse && (() => wait('Tahlil qilinmoqda…', 'sentence_analyse', args, // holat o‘zgarmaydi: to‘g‘ri deb aytilgan javob keyin “xato” bo‘lib qolmasin
          more => show({...more, status: reply.status, message: reply.message}), () => show(reply, details)));
        show(reply, details);
        syncAlarm();
      }, start);
    };
    const hint = task.hint && btn('Maslahat', () => hint.replaceWith(h('p.small.info', task.hint)), {kind: 'ghost', icon: 'lightbulb'});
    stage.replaceChildren(card(h('p.small.muted', 'Nemischaga o‘giring'), h('p.big', {style: 'margin:4px 0 12px'}, task.uz),
      h('div.chips', words.map(word => { const chip = h('button.chip.small', {onclick: () => { chip.textContent = word.head; if (word.article) chip.classList.add(word.article); }}, word.short); return chip; })),
      h('p.tiny.faint', {style: 'margin:6px 0 12px'}, words.length ? 'So‘zni bossangiz, nemischasi ochiladi.' : ''), answer, umlauts(answer),
      h('div.row.wrap.gap', Mic.button('Aytish', text => { answer.value = text; heard = true; }, () => ({target: 'de', speech: 'de', hints: task.words})), hint)), result);
    start();
  };
  const verdict = (reply, task, details) => {
    const [name, image, color] = STATUS[reply.status], comment = reply.natural_note || task.note;
    return [h('div.note.' + color + '-box.row.top', icon(image, color, 24), h('div', h('b.' + color, name), reply.message && h('p.small', reply.message))),
      reply.artikel && card([['artikel', 'Artikl'], ['wortstellung', 'So‘z tartibi'], ['verb', 'Fe’l tuslanishi'], ['kasus', 'Kelishik']].map(([key, title]) => h('div.row.top', {style: 'padding:5px 0'}, icon(reply[key].ok ? 'check' : 'x', reply[key].ok ? 'good' : 'bad', 19),
        h('div', h('b.small', title), reply[key].note && h('p.small.muted', reply[key].note))))),
      card(h('p.small.muted', 'Eng tabiiy variant'), h('div.row', h('p.bold.grow', {style: 'font-size:18px'}, reply.natural), btn('', () => say(reply.natural), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'})), comment && h('p.small.muted', comment)),
      details && btn('Batafsil tahlil', details, {icon: 'sparkles', wide: true})].filter(Boolean);
  };
  if (!put(token, card(h('div.stack', pick({'': 'O‘tilgan mavzular', ...Object.fromEntries(info.grammar.map(name => [name, name]))}, '', value => { grammar = value; }, 'Grammatika'), pick({'': 'Hamma so‘z mavzusi', ...info.topics}, '', value => { topic = value; }, 'So‘z mavzusi'))), stage)) return;
  intro();
}};
