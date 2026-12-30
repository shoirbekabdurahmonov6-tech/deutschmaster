/* Mashq oynasi: kurs mashqlari, sinov, takrorlash va eshitish o‘yinlari shu bitta oynadan foydalanadi. */
'use strict';
const STATUS = {correct: ['To‘g‘ri', 'circle-check', 'good'], minor: ['Deyarli to‘g‘ri', 'circle-check', 'warn'], wrong: ['Xato', 'circle-x', 'bad']};

/* source: exercise_start() argumentlari. title: sarlavha yoki [sarlavha, izoh]. done(natija) oxirida chaqiriladi. */
async function runExercise(source, title, done) {
  const token = fresh();
  head(...[title].flat());
  root().append(busy('Tayyorlanmoqda…'));
  let data;
  try { data = await call('exercise_start', source); } catch (error) { if (alive(token)) { fail(error); goBack(); } return; }
  if (!alive(token)) return;
  if (!data.items.length) return done(null);
  const items = data.items, first = new Set();
  const screens = [];
  let played = ''; // oxirgi o‘zi yangragan yozuv: bitta dialogga bir nechta savol bo‘lsa, u qayta boshlanmaydi
  let shown = 0; // ekrandagi savol almashsa, kechikkan AI javobi ko‘rsatilmaydi
  items.forEach((item, index) => { // “juftini topish” savollari bitta ekranda chiqadi
    const last = screens.length && items[screens.at(-1)[0]];
    if (item.kind === 'match' && last && last.kind === 'match' && last.title === item.title && last.lesson === item.lesson) screens.at(-1).push(index);
    else screens.push([index]);
  });
  const line = h('i', {style: 'width:0'}), count = h('span.tiny.muted'), stage = h('div');
  put(token, h('div.row', {style: 'margin-bottom:12px'}, h('div.bar.grow', line), count), stage);

  async function next() {
    shown++;
    Sound.stop();
    if (!screens.length) {
      root().replaceChildren(busy('Natija hisoblanmoqda…')); dock();
      try { const result = await call('exercise_finish', {session: data.session}); if (alive(token)) done(result); } catch (error) { if (alive(token)) { fail(error); goBack(); } }
      return;
    }
    const screen = screens.shift(), index = screen[0], item = items[index];
    line.style.width = first.size / items.length * 100 + '%';
    count.textContent = `${first.size} / ${items.length}`;
    root().scrollTop = 0;
    const box = card(h('p.small.muted', (first.has(index) ? 'Yana bir marta: ' : '') + item.title));
    stage.replaceChildren(...[item.text.length && card(h('p.reading', rich(item.text))), box].filter(Boolean));
    if (item.sound.length) {
      const listen = (speed, options) => Sound.play(call('say_lines', {lines: item.sound, speed}), options);
      const hint = item.kind === 'dictation' && item.hint ? btn('Tarjimasi', () => hint.replaceWith(h('span.small.muted', item.hint)), {kind: 'ghost', icon: 'lightbulb'}) : null;
      box.append(h('div.row.wrap', {style: 'margin:12px 0'}, btn('Tinglash', () => listen(1), {kind: 'primary', icon: 'volume-2'}), btn('Sekin', () => listen(0.7), {icon: 'turtle'}), hint));
      const sound = JSON.stringify(item.sound);
      if (sound !== played) listen(1, {quiet: item.kind === 'reply'});
      played = sound;
    }
    const following = screens.map(one => items[one[0]]).find(one => one.sound.length);
    if (following) call('say_later', {lines: following.sound}).catch(() => {});
    const prompt = item.prompt.replaceAll('___', '……');
    if (item.prompt.replaceAll('_', '').trim() && !['dictation', 'match'].includes(item.kind)) box.append(h('p.big', {style: 'margin:6px 0 14px'}, prompt));
    if (item.kind === 'match') return askMatch(box, screen);
    if (item.kind === 'order') return askOrder(box, index, item);
    if (item.options.length) return askOptions(box, index, item);
    askText(box, index, item);
  }

  async function submit(index, item, answer, giveUp = false) {
    if (!giveUp && !answer.trim()) { toast('Avval javob bering. Bilmasangiz, “Bilmayman” tugmasini bosing.'); return null; }
    dock(...[...document.querySelectorAll('#dock > *')].map(node => { node.querySelectorAll('button').forEach(one => { one.disabled = true; }); return node; }));
    let verdict;
    try { verdict = await call('exercise_answer', {session: data.session, index, answer, give_up: giveUp}); } catch (error) { if (alive(token)) { fail(error); goBack(); } return null; }
    if (!alive(token)) return null;
    first.add(index);
    if (verdict.hint) { hintPanel(verdict, index, answer); return verdict; }
    if (!verdict.ok && data.repeat) screens.push([index]);
    document.activeElement?.blur();
    panel(verdict.status, verdict.answer, verdict.note, verdict.spoken, verdict.appeal && (() => appeal(index, answer)));
    if (item.own_sound) { if (!verdict.ok) Sound.play(call('say_lines', {lines: item.sound}), {quiet: true}); } else if (verdict.spoken && data.speak) say(verdict.spoken, {quiet: true});
    return verdict;
  }
  async function appeal(index, answer) { // “Javobim ham to‘g‘ri”
    const mine = ++shown, waiting = !document.querySelector('#dock .answered'); // maslahat chiqqan paytda: savol shu yerda yakunlanadi
    try {
      const opinion = await call('exercise_appeal', {session: data.session, index, answer});
      const place = screens.findIndex(one => one.length === 1 && one[0] === index);
      if (opinion.ok && place >= 0) screens.splice(place, 1);
      if (!opinion.ok && waiting && place < 0) screens.push([index]);
      if (alive(token) && mine === shown) stage.querySelectorAll('input, .chip').forEach(one => { one.disabled = true; });
      if (alive(token) && mine === shown) panel(opinion.ok ? 'correct' : 'wrong', opinion.answer, opinion.note);
    } catch (error) { if (alive(token) && mine === shown) fail(error); }
  }
  function panel(status, answer, text, spoken = '', objection = null) {
    const again = objection && btn('Javobim ham to‘g‘ri', () => { again.disabled = true; again.lastChild.textContent = 'AI qayta ko‘ryapti…'; objection(); }, {kind: 'ghost', icon: 'circle-help'});
    const [name, image, color] = STATUS[status];
    dock(h('div.answered', h('div.row.top', icon(image, color, 26), h('div.grow', h('b.' + color, name), answer && h('p.bold', answer), text && h('p.small', text), again),
      spoken && btn('', () => say(spoken), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'})),
    h('div.gap', btn(screens.length ? 'Keyingisi' : 'Yakunlash', next, {kind: 'primary', icon: 'arrow-right', wide: true}))));
  }
  let ask = null; // ekrandagi yozma savolning tugmalari
  /* Yozma javobdagi birinchi xato: to‘g‘risi aytilmaydi, o‘quvchi o‘zi tuzatib ko‘radi. */
  function hintPanel(verdict, index, answer) {
    const again = verdict.appeal && btn('Javobim ham to‘g‘ri', () => { again.disabled = true; again.lastChild.textContent = 'AI qayta ko‘ryapti…'; appeal(index, answer); }, {kind: 'ghost', icon: 'circle-help'});
    checkPanel(...ask, h('div.row.top', icon('lightbulb', 'info', 26), h('div.grow', h('b.info', 'O‘zingiz tuzatib ko‘ring'), h('p.small', verdict.hint), again)));
  }
  function checkPanel(check, giveUp, above = null) {
    ask = [check, giveUp];
    dock(above, h('div.row' + (above ? '.gap' : ''), btn('Bilmayman', giveUp, {kind: 'ghost'}), h('div.grow', btn('Tekshirish', check, {kind: 'primary', icon: 'check', wide: true}))));
  }

  function askOptions(box, index, item) {
    dock();
    const inline = ['truefalse', 'sort'].includes(item.kind) && item.options.length <= 3 && item.options.join('').length < 34;
    const buttons = item.options.map(option => btn(option, async () => {
      buttons.forEach(one => { one.disabled = true; });
      const verdict = await submit(index, item, option);
      if (verdict) item.options.forEach((other, place) => { if (verdict.right.includes(other)) buttons[place].classList.add('right'); else if (other === option) buttons[place].classList.add('wrong'); });
    }, {kind: ['der', 'die', 'das'].includes(option) ? option : inline ? '' : 'left', wide: true}));
    box.append(h('div.options' + (inline ? '.inline' : ''), buttons));
  }
  function askText(box, index, item) {
    const input = field({placeholder: 'Javobni nemischa yozing', enterkeyhint: 'done', onkeydown: event => { if (event.key === 'Enter') check(); }});
    let sent = false;
    const check = async (_event, giveUp = false) => {
      if (sent) return;
      if (giveUp || input.value.trim()) sent = true;
      input.disabled = sent;
      const verdict = await submit(index, item, input.value, giveUp);
      if (verdict && verdict.hint) { sent = false; input.disabled = false; }
    };
    box.append(input, umlauts(input));
    checkPanel(check, () => check(null, true));
    if (!item.sound.length) input.focus({preventScroll: true});
  }
  function askOrder(box, index, item) {
    const chosen = [], answer = h('div.chips.line'), pool = h('div.chips');
    let sent = false;
    const draw = () => {
      answer.replaceChildren(...chosen.map(place => h('button.chip', {onclick: () => { if (!sent) { chosen.splice(chosen.indexOf(place), 1); draw(); } }}, item.chips[place])));
      pool.replaceChildren(...item.chips.map((word, place) => h('button.chip', {disabled: chosen.includes(place), onclick: () => { if (!sent) { chosen.push(place); draw(); } }}, word)));
    };
    draw();
    box.append(answer, pool);
    const check = async giveUp => {
      if (sent) return;
      sent = giveUp || chosen.length > 0;
      const verdict = await submit(index, item, chosen.map(place => item.chips[place]).join(' '), giveUp);
      if (verdict && verdict.hint) sent = false;
    };
    checkPanel(() => check(false), () => check(true));
  }
  function askMatch(box, screen) {
    dock(h('p.small.muted.center', 'Chapdan bittasini, keyin o‘ngdan unga mosini bosing.'));
    const right = [...screen].sort(() => Math.random() - .5), missed = new Set(), left = new Set(screen);
    let active = null;
    const cell = (side, index) => {
      const node = btn(side ? items[index].answer : items[index].prompt, () => touch({side, index, node}));
      return node;
    };
    const touch = one => {
      if (!active || active.side === one.side) { active?.node.classList.remove('active'); active = one; one.node.classList.add('active'); return; }
      const pair = [active, one].sort((a, b) => a.side - b.side);
      active.node.classList.remove('active'); active = null;
      const index = pair[0].index;
      if (items[index].answer === items[pair[1].index].answer) {
        pair.forEach(({node}) => { node.disabled = true; node.classList.add('right'); });
        left.delete(index); first.add(index);
        call('exercise_match', {session: data.session, index, ok: !missed.has(index)}).then(() => {
          if (!left.size && alive(token)) panel(missed.size ? 'minor' : 'correct', 'Juftliklar topildi', missed.size ? `${missed.size} ta juftlikda adashdingiz.` : 'Hammasi birinchi urinishda topildi.');
        }).catch(fail);
      } else {
        missed.add(index);
        pair.forEach(({node}) => { node.classList.add('wrong'); setTimeout(() => node.classList.remove('wrong'), 450); });
      }
    };
    box.append(h('div.pairs', {style: 'margin-top:12px'}, screen.flatMap((index, row) => [cell(0, index), cell(1, right[row])])));
  }
  next();
}

/* Yakuniy natija kartochkasi: yulduzlar, ball, xato savollar va keyingi amallar (actionButtons). */
function resultCard(result, title, text, actions) {
  return card(
    h('div.row', h('div.stars.grow', [0, 1, 2].map(n => icon('star-full', n < result.stars ? 'accent' : 'off', 32))), h('span.big.' + tone(result.score), `${result.score} %`)),
    h('h3', {style: 'margin-top:12px'}, title), text && h('p.small.muted', text),
    result.missed.length > 0 && h('div.gap', h('p.small.muted', 'Yana bir ko‘z tashlang'), result.missed.map(one => h('div', {style: 'margin-top:8px'}, h('b', one.text), one.note && h('p.tiny.muted', one.note)))),
    actionButtons(actions));
}
function showResult(result, title, text, actions, ...extra) {
  dock();
  root().replaceChildren(resultCard(result, title, text, actions), ...extra.filter(Boolean));
  root().scrollTop = 0;
  syncAlarm();
}
