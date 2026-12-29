/* Imtihon: variant tanlash, topshirish va natija. */
'use strict';
const LETTERS = 'abcdefghij';
const neat = value => String(Math.round(value * 100) / 100);
PAGES.exam = {title: 'Imtihon', async show(box, ctx, token) {
  if (ctx.variant) { const {variant, section} = ctx; view.ctx = {}; return runExam(variant, section || ''); }
  const data = await call('exam_hub');
  if (!alive(token)) return;
  head('Imtihon', data.name);
  const body = h('div');
  const choose = h('div.variants', data.variants.map(one => h('button', {onclick: () => draw(one.number), 'aria-label': one.title}, h('b', one.number), h('small.' + (one.full === null ? 'faint' : tone(one.full)), one.full === null ? '—' : one.full))));
  const draw = number => {
    choose.childNodes.forEach((node, at) => node.classList.toggle('on', data.variants[at].number === +number));
    const one = data.variants.find(item => item.number === +number);
    body.replaceChildren(card(h('h3', `To‘liq imtihon: ${one.title}`), h('p.muted', `${data.minutes} daqiqa, ${one.sections.length} bo‘lim ketma-ket, natija 100 ballik. ${data.rule}`), one.full !== null && h('p.bold.' + tone(one.full), `Eng yaxshi natijangiz: ${one.full} ball`), h('div.gap', btn('Boshlash', () => runExam(one.number, ''), {kind: 'primary', icon: 'play', wide: true}))),
      h('h2', 'Bo‘limlarni alohida mashq qilish'), ...one.sections.map(section => h('button.tile', {onclick: () => runExam(one.number, section.id)}, icon(section.best !== null && section.best >= data.pass_score ? 'circle-check' : section.icon, section.best !== null && section.best >= data.pass_score ? 'good' : 'info', 24),
        h('span.grow', h('b', section.title), h('small', `${section.uz}, ${section.minutes} daqiqa`)), section.best !== null && h('b.small.' + tone(section.best), `${section.best} %`))),
      h('p.tiny.faint', {style: 'margin:12px 4px'}, 'Topshiriqlar shu ilova uchun yozilgan. Rasmiy sertifikat faqat Goethe-Institut o‘tkazadigan imtihonda beriladi.'));
  };
  put(token, data.level !== data.course ? note(`${data.course} imtihoni hali tayyor emas. Hozircha ${data.level} imtihonida bilimingizni sinab ko‘ring.`) : data.open_lesson <= data.lessons && note(`Kursda ${data.open_lesson}-darsdasiz. Imtihon ${data.lessons} ta darsning hammasini qamraydi, lekin bo‘limlarini hozir ham sinab ko‘rish mumkin.`),
    h('div.row', {style: 'margin:4px 4px 8px'}, h('b.grow', 'Variantlar'), h('span.small.muted', `${data.passed} / ${data.variants.length} tasidan o‘tilgan`)), choose, body);
  draw(data.suggested);
}};

async function runExam(variant, section) {
  const token = fresh();
  head('Imtihon');
  root().append(busy('Yuklanmoqda…'));
  let data;
  try { data = await call('exam_start', {variant, section}); } catch (error) { if (alive(token)) { fail(error); goBack(); } return; }
  if (!alive(token)) return;
  const answers = {}, heard = {}, asked = {}, clock = h('b');
  let rest = 0; // yozma bo‘limlar orasida tanaffus yo‘q: keyingisi 30 soniyadan keyin o‘zi boshlanadi
  let current = 0, place = -1, until = 0, playing = false, timer = 0;
  const twice = (action, question) => { // birinchi bosishda so‘raydi, 6 soniya ichida qayta bosilsa rozilik
    if (Date.now() - (asked[action] || 0) < 6000) return true;
    asked[action] = Date.now(); toast(question); return false;
  };
  guard = () => { if (Object.keys(answers).length && !twice('quit', 'Imtihon to‘xtatilsa, javoblar o‘chadi. Chiqish uchun yana bir marta bosing.')) return false; guard = null; render('exam', {}); return false; };
  const clean = () => { Sound.stop(); Mic.cancel(); playing = false; dock(); root().replaceChildren(); root().scrollTop = 0; };
  const stopClock = () => { clearInterval(timer); clearInterval(rest); timer = rest = 0; };
  document.body.classList.add('exam'); // imtihon paytida pastki menyu yashirin
  onLeave(() => { stopClock(); document.body.classList.remove('exam'); });
  const filled = teil => teil.keys.filter(key => (answers[key] || '').trim()).length;
  const intro = () => {
    clean(); stopClock();
    const one = data.sections[current];
    head(`${data.title}: ${one.title}`, data.sections.length > 1 ? `${current + 1} / ${data.sections.length}-bo‘lim` : 'Bitta bo‘lim');
    root().append(card(icon(one.icon, 'accent', 36), h('h3', {style: 'margin-top:8px'}, `${one.title} (${one.uz})`), h('p.muted', `${one.minutes} daqiqa, ${one.teile.length} ta Teil, ${neat(one.points)} ball`),
      one.teile.map((teil, index) => h('div.gap', h('b', `Teil ${index + 1}. ${teil.title}`), h('p.small.muted', teil.note)))));
    const wait = h('p.small.muted.center', {style: 'margin-bottom:8px'}, 'Vaqt “Boshlash” bosilgandan keyin hisoblanadi.');
    if (current && one.nonstop && data.sections[current - 1].nonstop) { // haqiqiy imtihondagidek
      const end = Date.now() + 30000, tick = () => { const left = Math.ceil((end - Date.now()) / 1000); wait.textContent = `Imtihondagidek tanaffus yo‘q: ${Math.max(0, left)} soniyadan keyin o‘zi boshlanadi.`; if (left <= 0) begin(); };
      rest = setInterval(tick, 1000); tick();
    }
    dock(wait, btn('Boshlash', begin, {kind: 'primary', icon: 'play', wide: true}));
  };
  const begin = () => {
    if (timer) return;
    clearInterval(rest);
    until = Date.now() + data.sections[current].minutes * 60000;
    const tick = () => {
      const left = Math.max(0, Math.round((until - Date.now()) / 1000));
      clock.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`; clock.className = left < 60 ? 'bad' : left < 300 ? 'warn' : '';
      if (!left) { toast(`${data.sections[current].title} bo‘limining vaqti tugadi. Javoblaringiz saqlandi.`); advance(); }
    };
    timer = setInterval(tick, 1000); tick(); open(0);
  };
  const advance = () => { stopClock(); if (current + 1 < data.sections.length) { current++; intro(); } else submit(); };
  const finish = () => {
    const empty = data.sections[current].teile.reduce((sum, teil) => sum + teil.keys.length - filled(teil), 0);
    if (!empty || twice('finish', `${empty} ta topshiriq javobsiz qoldi. Baribir tugatish uchun yana bir marta bosing.`)) advance();
  };
  const open = index => {
    clean(); place = index;
    const one = data.sections[current], teil = one.teile[index], last = index === one.teile.length - 1, count = h('p.small.muted.center', {style: 'margin-bottom:8px'});
    head(`${one.title}, Teil ${index + 1}`, teil.title, clock);
    const set = (key, value) => { answers[key] = value; count.textContent = `Javob berildi: ${filled(teil)} / ${teil.keys.length}`; };
    const show = () => { count.textContent = `Javob berildi: ${filled(teil)} / ${teil.keys.length}`; };
    show();
    root().append(h('p.small.muted', {style: 'margin:0 4px 10px'}, teil.note), ...VIEWS[teil.view](teil, set).filter(Boolean));
    dock(count, h('div.row', index > 0 && btn('', () => open(index - 1), {icon: 'arrow-left', label: 'Oldingi Teil'}), h('div.grow', btn(last ? 'Bo‘limni tugatish' : 'Keyingi Teil', last ? finish : () => open(index + 1), {kind: 'primary', icon: last ? 'check' : 'arrow-right', wide: true}))));
    if (teil.plays) teil.passages.forEach(passage => call('say_later', {lines: passage.say}).catch(() => {}));
  };
  const listenButton = (passage, plays) => {
    const box = h('span'), draw = () => { const left = plays - (heard[passage.key] || 0); box.replaceChildren(btn(left > 0 ? `Tinglash (${left})` : 'Eshitildi', listen, {icon: left > 0 ? 'play' : 'check', disabled: left <= 0})); };
    const listen = async () => {
      if (playing) return toast('Avval yangrayotgan yozuv tugasin.');
      playing = true; box.firstChild.disabled = true;
      await Sound.play(call('say_lines', {lines: passage.say}), {onstart: () => { heard[passage.key] = (heard[passage.key] || 0) + 1; }}); // internet uzilsa, urinish yo‘qolmaydi
      playing = false; draw();
    };
    draw();
    return box;
  };
  const choice = (unit, set) => {
    const inline = unit.options.length === 2 && unit.options.every(one => one.text.length < 18);
    const buttons = unit.options.map((option, index) => btn((inline ? '' : LETTERS[index] + '   ') + option.text, () => { set(unit.key, option.value); buttons.forEach((one, at) => one.classList.toggle('chosen', at === index)); }, {kind: (inline ? '' : 'left ') + (answers[unit.key] === option.value ? 'chosen' : ''), wide: true}));
    return h('div.options' + (inline ? '.inline' : ''), buttons);
  };
  const recording = (passage, plays, text) => h('div', {style: 'margin-bottom:16px'}, h('p.small.muted', {style: 'margin-bottom:8px'}, `${text}. Avval savollarni o‘qib chiqing, keyin yozuvni tinglang.`), listenButton(passage, plays)); // bir nechta savolli yozuv
  const VIEWS = {
    questions(teil, set) {
      let number = 0;
      return [teil.text && card(sheet(teil.text)), ...teil.passages.map(passage => {
        const single = passage.units.length === 1, first = number + 1;
        return card(passage.text && sheet(passage.text), passage.say.length > 0 && !single && recording(passage, teil.plays, `${first}–${number + passage.units.length}-savollar`),
          passage.units.map(unit => h('div', {style: 'margin-bottom:14px'}, h('p.bold', {style: 'margin-bottom:8px'}, `${++number}. ${unit.title}`), passage.say.length > 0 && single && h('div', {style: 'margin-bottom:10px'}, listenButton(passage, teil.plays)), choice(unit, set))));
      })];
    },
    match(teil, set) { // kartochkalar (e’lon, odam, gap, sarlavha), har savolga bitta harf tanlanadi
      const shared = teil.passages.length === 1 ? teil.passages[0] : null, named = teil.cards.length <= 5;
      const letters = unit => {
        const buttons = unit.options.map(({value}) => { const one = teil.cards.find(item => item.letter === value); return h('button.chip' + (answers[unit.key] === value ? '.chosen' : ''), {onclick: () => { set(unit.key, value); buttons.forEach((node, at) => node.classList.toggle('chosen', unit.options[at].value === value)); }}, named && one && one.title ? `${value}  ${one.title}` : value); });
        return h('div.chips.letters', buttons);
      };
      let number = 0;
      return [teil.text && card(sheet(teil.text)),
        shared && (shared.text || shared.say.length > 0) && card(shared.say.length > 0 && recording(shared, teil.plays, `${shared.units.length} ta savol`), shared.text && sheet(shared.text)),
        card(teil.cards.map(one => h('div.row.top.option-card', h('b.letter', one.letter), h('div.grow', one.title && h('b.info', one.title), h('p', one.text))))),
        ...teil.passages.flatMap(passage => passage.units.map(unit => card(passage !== shared && passage.text && sheet(passage.text), h('p.bold', {style: 'margin-bottom:10px'}, `${++number}. ${unit.title}`), letters(unit))))];
    },
    ads(teil, set) {
      return teil.passages.flatMap(passage => passage.units).map((unit, number) => {
        const sites = unit.options.map((option, index) => { const [site, text = ''] = option.text.split(' | '); return h('button.site' + (answers[unit.key] === option.value ? '.on' : ''), {onclick: () => { set(unit.key, option.value); sites.forEach((one, at) => one.classList.toggle('on', at === index)); }}, h('b.info', `${LETTERS[index]}   ${site}`), h('p', text)); });
        return card(h('p.bold', {style: 'margin-bottom:10px'}, `${number + 1}. ${unit.title}`), sites);
      });
    },
    form(teil, set) {
      return [card(sheet(teil.text)), card(h('h3', 'Formular'), teil.fields.map(one => h('div.gap', h('p.small.muted', one.name), one.key ? field({value: answers[one.key] || '', oninput: event => set(one.key, event.target.value)}) : h('b', one.value))))];
    },
    letter(teil, set) {
      const key = teil.keys[0], count = h('b.small.muted'), text = area(teil.words > 60 ? 16 : 10, {value: answers[key] || '', placeholder: 'Shu yerga yozing', oninput: () => { set(key, text.value); words(); }});
      const words = () => { count.textContent = `${(text.value.match(/[\p{L}\d]+/gu) || []).length} / ${teil.words} so‘z`; };
      const least = teil.least > 0 && h('p.tiny.muted.gap', `${teil.least} so‘zdan kam yozilsa, imtihonda 0 ball qo‘yiladi.`);
      words();
      return [card(sheet(teil.text), teil.points.map(point => h('p.bold', `• ${point}`))), card(text, umlauts(text), h('div.row.end.gap', count), least)];
    },
    speaking(teil, set) {
      return [teil.text && card(sheet(teil.text)), ...teil.units.map((unit, number) => {
        const talk = unit.kind === 'tell', rows = unit.most >= 20 ? 9 : talk || ['intro', 'respond'].includes(unit.kind) ? 4 : 2; // uzun nutq bo‘laklab aytiladi, davomi qo‘shib yoziladi
        const text = area(rows, {value: answers[unit.key] || '', placeholder: talk ? 'Bo‘laklab gapirsangiz ham bo‘ladi' : 'Gapiring yoki yozing', oninput: () => set(unit.key, text.value)});
        return card(h('p.small.muted', `${number + 1}. ${unit.title}`), speakingCard(unit), h('div', {style: 'margin:12px 0'}, Mic.button('Gapirish', said => { text.value = talk ? `${text.value} ${said}`.trim() : said; set(unit.key, text.value); }, () => ({target: 'de', speech: 'de'}))), text);
      })];
    },
  };
  const submit = async () => {
    clean(); stopClock(); head('Natija', data.title);
    root().append(busy('Javoblar baholanmoqda…'));
    try {
      const reply = await call('exam_submit', {answers});
      if (alive(token)) reply.self ? selfMark(reply) : examResult(reply);
    } catch (error) { if (alive(token)) root().replaceChildren(note(error.message, 'bad', 'Qayta urinish', submit)); }
  };
  const selfMark = ({self, error}) => {
    const shares = {}, all = self.flatMap(row => row.units);
    root().replaceChildren(note(`AI bahosi olinmadi: ${error} Namunaga qarab, javobingizni o‘zingiz baholang.`, 'warn'), ...self.map(row => card(h('p.small.muted', row.title), h('p.tiny.muted.gap', 'Sizning javobingiz'), h('p.pre', row.mine), h('p.tiny.muted.gap', 'Namuna'), h('p.pre.good', row.model),
      row.units.map(unit => h('div.gap', h('b.small', unit.title), rate(unit.key))))));
    function rate(key) { const names = {'1.0': 'To‘liq', '0.5': 'Qisman', '0.0': 'Yo‘q'}; return seg(names, 'none', value => { shares[key] = +value; }); }
    dock(btn('Natijani hisoblash', async () => { if (all.some(unit => !(unit.key in shares))) return toast('Avval hamma javobni baholang.'); try { examResult(await call('exam_self', {shares})); } catch (problem) { fail(problem); } }, {kind: 'primary', icon: 'check', wide: true}));
  };
  const examResult = result => {
    guard = () => { guard = null; render('exam', {}); return false; };
    document.body.classList.remove('exam');
    dock(); root().scrollTop = 0; syncAlarm();
    const review = h('div'), names = Object.fromEntries(result.sections.map(one => [one.id, one.title]));
    const draw = id => {
      const rows = result.sections.find(one => one.id === id).review;
      review.replaceChildren(...(rows.length ? rows.map(row => card(h('div.row', h('span.small.muted.grow', row.head), h('b.small.' + (row.points === row.most ? 'good' : row.points ? 'warn' : 'bad'), `${neat(row.points)} / ${neat(row.most)} ball`)), row.text && sheet(row.text), (row.points_list || []).map(point => h('p.small.muted', `• ${point}`)),
        row.say.map(line => h('p.small.muted', `${line.speaker}: ${line.text}`)), row.say.length > 0 && btn('Tinglash', () => Sound.play(call('say_lines', {lines: row.say})), {kind: 'ghost', icon: 'volume-2'}), row.title && h('p.bold', row.title),
        row.lines.map(([name, text, color]) => h('div.gap', h('p.tiny.muted', name), text && h('p.pre' + (color ? '.' + color : ''), text))), row.comment && h('p.small.muted.gap', row.comment))) : [note('Bu bo‘limda xato yo‘q. Ajoyib natija!', 'good')]));
    };
    root().replaceChildren(...[card(h('div.row', h('span.score.' + (result.passed ? 'good' : 'bad'), `${result.score}`), h('span.muted', result.full && result.certificate.most === 100 ? '/ 100 ball' : '%'), h('div.grow', h('h3', result.passed ? 'O‘tdingiz!' : 'Hali o‘tmadi'), h('p.small.muted', `${result.full && result.passed ? result.grade + '. ' : ''}${result.rule}`), result.full && result.certificate.most !== 100 && h('p.small.muted', `Sertifikat hisobida: ${neat(result.certificate.points)} / ${result.certificate.most} ball`))),
      result.sections.map(one => h('div.gap', h('div.row', h('b.small.grow', `${one.title} (${one.uz})`), h('span.small.muted', `${neat(result.certificate.sections[one.id])} / ${result.certificate.each} ball`)), bar(one.points / one.most, tone(one.points / one.most * 100)))),
      h('div.stack.gap', btn('Boshqa bo‘limlar', goBack, {kind: 'primary', icon: 'arrow-left', wide: true}), btn('Qayta topshirish', () => runExam(result.variant, result.mode), {icon: 'rotate-ccw', wide: true}))),
    ...result.notes.map(one => note(`${one.title}: ${one.text}`)),
    result.weakest && note(`Eng ko‘p ball ${result.weakest.title} bo‘limida yo‘qoldi. ${result.weakest.uz} ko‘nikmasini mashq qiling.`, '', 'Mashqqa o‘tish', () => { guard = null; go(result.weakest.page); }),
    h('h2', 'Javoblar tahlili'), result.sections.length > 1 && seg(names, result.review, draw), review].filter(Boolean));
    draw(result.review);
  };
  intro();
}
function sheet(text) {
  const [place, sign] = text.split(' | ');
  return sign ? h('div', h('p.tiny.muted', place), h('div.sheet.sign', sign)) : h('div.sheet', text);
}
function speakingCard(unit) {
  if (unit.heard) { const show = btn('Matnini ko‘rish', () => show.replaceWith(h('p.small', unit.card)), {kind: 'ghost', icon: 'eye'}); return h('div.row.wrap.gap', btn('Tinglash', () => say(unit.card), {icon: 'volume-2'}), show); }
  const at = unit.card.indexOf(': '), theme = at < 0 ? '' : unit.card.slice(0, at), cues = (at < 0 ? unit.card : unit.card.slice(at + 2)).split(' / ');
  if (cues.some(one => one.length > 34)) return h('div.gap', theme && h('b', theme), cues.map(one => h('p', `• ${one}`)));
  return h('div.gap', theme && h('p.small.muted', `Thema: ${theme}`), h('div.chips', cues.map(text => h('b.chip', text))));
}
