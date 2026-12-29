/* Ovozli ustoz: 6 ta ustoz bilan yozma va og‘zaki suhbat. Suhbat ilova ochiq turganda saqlanib turadi. */
'use strict';
const STARTERS = {
  de: ['So‘zlarimni takrorlaymiz. Birinchi savolni bering.', 'Kema nemischada nima deyiladi?', 'Hallo! Ich heiße … Und wie heißt du?'],
  en: ['Hello! How are you today?', 'Kema inglizchada nima deyiladi?'], ru: ['Привет! Как дела?', 'Kema ruschada nima deyiladi?'], uz: ['Assalomu alaykum! Bugun nimalar haqida gaplashamiz?']};
const OPENING = STARTERS.de[0], TARGET_TRIES = 2; // asked: ustoz hozir so‘rayotgan so‘z. Ustoz bitta so‘zni ketma-ket shuncha marta so‘raydi, keyin keyingisiga o‘tadi
/* lesson (level bilan), unit yoki words: suhbat nima haqida. batch: hozirgi so‘zlar, practice: hali aytilmaganlari, marks: {so‘z id: “used” yoki “missed”}. */
const emptyTalk = () => ({history: [], nodes: [], answers: 0, batch: null, practice: [], seen: [], marks: {}, tries: 0, asked: 0});
const talk = {lesson: 0, level: '', unit: 0, words: [], ...emptyTalk()};
const startTalk = (topic = {}) => Object.assign(talk, {lesson: 0, level: '', unit: 0, words: []}, topic, emptyTalk());
PAGES.tutor = {title: 'Ovozli ustoz', async show(box, ctx, token) {
  const same = ctx.unit ? ctx.unit === talk.unit : ctx.lesson === talk.lesson && (ctx.level || '') === talk.level;
  if (ctx.words || (ctx.lesson || ctx.unit) && (!same || ctx.question)) startTalk({lesson: ctx.lesson || 0, level: ctx.level || '', unit: ctx.unit || 0, words: ctx.words || []});
  else if (ctx.talk && (talk.lesson || talk.unit)) startTalk();
  const place = () => ({lesson: talk.lesson, level: talk.level, unit: talk.unit}), topical = () => talk.lesson || talk.unit || talk.words.length;
  if (topical()) await call('setting_save', {key: 'target_lang', value: 'de'});
  const data = await call('tutor_page', place());
  if (!alive(token)) return;
  let tutor = data.tutor, round = 0, busyNow = false;
  if (data.topic && data.topic.done) talk.answers = Math.max(talk.answers, data.need);
  const target = () => data.target_lang;
  const chat = h('div'), state = h('span.small.muted', 'Tayyor'), image = h('img', {alt: ''}), name = h('b', {style: 'font-size:18px'}), tagline = h('p.tiny.muted'), faces = h('div.faces'), wordsBox = h('div.card.words'), lessonBox = h('div');
  const mood = value => {
    image.src = `/res/assets/avatars/${tutor}/${{talking: 'talking', thinking: 'thinking'}[value] || 'idle'}.png`;
    state.textContent = {idle: 'Tayyor', recording: 'Tinglayapman…', thinking: 'O‘ylayapman…', talking: 'Gapiryapman…'}[value];
    stop.hidden = value !== 'talking';
  };
  const stop = btn('To‘xtatish', () => Sound.stop(), {kind: 'ghost', icon: 'square'});
  const save = (key, value) => call('setting_save', {key, value}).catch(fail);
  const drawTutor = () => {
    const one = data.tutors.find(item => item.id === tutor);
    name.textContent = `${one.name}, ${one.title}`; name.style.color = one.color; tagline.textContent = one.tagline;
    faces.replaceChildren(...data.tutors.map(item => h('button', {onclick: () => { tutor = data.tutor = item.id; save('tutor', item.id); Sound.stop(); drawTutor(); }},
      h('img', {src: `/res/assets/avatars/${item.id}/idle.png`, alt: '', style: item.id === tutor ? `border-color:${item.color}` : ''}), item.name)));
    mood('idle');
  };
  const loadWords = async () => { // keyingi oltita so‘z
    talk.batch = await call('tutor_words', {...place(), pool: talk.words, seen: talk.seen});
    talk.practice = talk.batch.map(word => word.id); talk.seen.push(...talk.practice); talk.tries = 0; talk.asked = 0;
    if (alive(token)) drawWords();
  };
  const drawWords = () => {
    const batch = talk.batch || [];
    wordsBox.hidden = !batch.length;
    wordsBox.replaceChildren(h('div.row', h('span.small.muted.grow', `Suhbatda ishlating: ${batch.filter(word => talk.marks[word.id] === 'used').length} / ${batch.length}`), btn('Boshqalari', () => loadWords().catch(fail), {kind: 'ghost', icon: 'shuffle'})),
      h('div.chips', batch.map(word => { const mark = talk.marks[word.id]; return h('button.chip.small' + (mark ? '.' + mark : ''), {onclick: () => say(word.head)}, mark && icon(mark === 'used' ? 'circle-check' : 'bookmark-x', mark === 'used' ? 'good' : 'bad', 14), ' ', h('b.' + (word.article || 'text'), word.head), h('span.muted', ` ${word.short}`)); })));
  };
  /* Ishlatilgan so‘z takrorlangan hisoblanadi, bilinmagani Xatolar bankiga tushadi. Hammasi tugasa, keyingi oltitasi keladi.
     tried: javob berildi. Yordam so‘ralganda false: so‘z almashmaydi, ustoz uni osonroq qilib yana so‘raydi. */
  const markWords = async (used, missed, tried) => {
    const names = ids => ids.map(id => talk.batch.find(word => word.id === id)?.head).filter(Boolean).join(', '), first = talk.asked || talk.practice[0];
    used.forEach(id => { talk.marks[id] = 'used'; }); missed.forEach(id => { talk.marks[id] = 'missed'; });
    if (used.length) add(remark(`${names(used)}: takrorlandi`, 'circle-check', 'good', true));
    if (missed.length) add(remark(`${names(missed)}: xatolar bankiga tushdi, ertaga so‘raladi`, 'bookmark-x', 'bad', true));
    talk.practice = talk.practice.filter(id => !talk.marks[id]);
    talk.tries = talk.marks[first] ? 0 : talk.tries + (tried ? 1 : 0);
    if (talk.tries >= TARGET_TRIES && talk.practice.length > 1) { talk.tries = 0; talk.practice.push(talk.practice.shift()); } // suhbat bitta so‘zda qotib qolmasin
    if (talk.batch.length && !talk.practice.length) { add(remark('Hamma so‘zni ishlatdingiz, endi keyingilari.', 'sparkles', 'accent')); await loadWords(); } else drawWords();
  };
  const remark = (text, image, color, mine = false) => h('div.remark' + (mine ? '.mine' : ''), icon(image, color, 16), h('span.small.' + color, text));
  const drawLesson = () => {
    if (!data.topic) return lessonBox.replaceChildren();
    const done = talk.answers >= data.need, {lesson, level, unit} = talk;
    const back = () => lesson ? go('lesson', {number: lesson, level, step: done ? 'test' : 'talk'}) : go('unit', {number: unit});
    lessonBox.replaceChildren(h('div.note.' + (done ? 'good' : '') + '-box', h('b', `${data.topic.title}. ` + (done ? 'Suhbat bajarildi' : `${talk.answers} / ${data.need} javob`)), !talk.answers && h('p.small', data.topic.text),
      h('div.row', btn(lesson ? 'Darsga qaytish' : 'Mavzuga qaytish', back, {kind: done ? 'primary' : '', icon: lesson ? 'graduation-cap' : 'square-play'}), btn('Erkin suhbat', () => { startTalk(); render('tutor', {}); }, {kind: 'ghost'}))));
  };
  const add = node => { if (!talk.nodes.length) chat.replaceChildren(); talk.nodes.push(node); if (talk.nodes.length > 60) talk.nodes.shift().remove(); chat.append(node); if (alive(token)) root().scrollTop = root().scrollHeight; return node; };
  const speak = (segments, who) => Sound.play(call('say_tutor', {segments, tutor: who}), {onstart: () => mood('talking')}).then(() => { if (alive(token) && state.textContent === 'Gapiryapman…') mood('idle'); });
  /* Har gapning tagida ma’nosi, savol qalin, tagida kerakli so‘z va namuna javob. Qattiqqo‘l ustozda avval namunaning boshi (hint) chiqadi. */
  const replyBubble = (reply, who) => {
    const asked = (talk.batch || []).find(word => word.id === reply.asked), stages = [reply.hint && ['Ishora', reply.hint], reply.example && [reply.hint ? 'To‘liq namuna' : 'Namuna', reply.example]].filter(Boolean), sample = h('div');
    const help = stages.length && btn(stages[0][0], () => {
      const [, found] = stages.shift();
      sample.replaceChildren(h('div.part', {style: 'margin-top:8px'}, h('p.bold.good', found.text), found.meaning && h('p.small.muted', found.meaning)));
      if (stages.length) return help.replaceChildren(icon('lightbulb'), h('span', stages[0][0]));
      help.remove();
      if (target() === 'de') say(found.text, {quiet: true});
    }, {kind: 'ghost', icon: 'lightbulb'});
    return h('div.bubble', reply.parts.map(part => part.kind === 'explain' ? h('div.part', h('p.small.info', part.text)) : h('div.part', h(part.kind === 'question' ? 'p.bold' : 'p', part.text), part.meaning && h('p.small.muted', part.meaning))),
      asked && h('p.small.accent', {style: 'margin:8px 0 0'}, `Javobda ishlating: ${asked.short}`), sample,
      h('div.row', btn('Qayta eshitish', () => speak(reply.segments, who), {kind: 'ghost', icon: 'volume-2'}), help));
  };
  const input = area(1, {placeholder: 'Xabar yozing', style: 'max-height:110px;padding:11px 12px', oninput: () => { input.style.height = 'auto'; input.style.height = input.scrollHeight + 'px'; }});
  const refill = text => { input.value = text; input.dispatchEvent(new Event('input')); input.focus(); };
  const send = async (text, {heard = false, starter = false} = {}) => { // starter: tayyor boshlang‘ich gap, o‘quvchining javobi hisoblanmaydi
    text = text.trim();
    if (!text || busyNow) return;
    busyNow = true;
    Sound.stop();
    const mine = ++round, who = tutor, position = talk.history.length, before = talk.nodes.length;
    talk.history.push({role: 'user', text, starter});
    const bubble = add(h('div.bubble.mine', text, heard && h('div', btn('Tuzatish', () => {
      if (busyNow) return;
      Sound.stop(); talk.history.length = position; while (talk.nodes.length && talk.nodes.at(-1) !== bubble) talk.nodes.pop().remove(); talk.nodes.pop(); bubble.remove(); refill(text);
    }, {kind: 'ghost', icon: 'pencil-line'}))));
    input.value = ''; input.style.height = 'auto';
    mood('thinking');
    try {
      if (!talk.batch) await loadWords();
      const said = Object.keys(talk.marks).filter(id => talk.marks[id] === 'used').map(Number);
      const reply = await call('tutor_send', {...place(), history: talk.history.slice(-12), tutor: who, practice: talk.practice, said, answers: talk.answers, starter});
      if (mine !== round) return;
      talk.history.push({role: 'assistant', text: reply.text, example: reply.example});
      if (reply.answered) talk.answers++;
      const fix = reply.correction;
      if (fix) add(h('div.bubble.fix', fix.you_said && h('p.small.muted', fix.you_said), h('p.bold', icon('check', 'good', 16), ' ', fix.correct), fix.why && h('p.small.warn', fix.why)));
      if (!starter) await markWords(reply.used, reply.missed, reply.answered);
      if (reply.asked !== talk.asked) { talk.asked = reply.asked; talk.tries = 0; }
      talk.practice.sort((a, b) => (b === reply.asked) - (a === reply.asked)); // so‘ralgan so‘z keyingi javobgacha ro‘yxat boshida
      add(replyBubble(reply, who));
      reply.new_words.forEach(word => { // yangi so‘z lug‘atga o‘zi yozilgan, kerak bo‘lmasa bitta tugma bilan qaytariladi
        const row = add(remark(`${word.full}: ${word.uz}. Lug‘atga yozildi, ertaga so‘raladi`, 'book-plus', 'info'));
        row.append(btn('Kerak emas', async () => { try { await call('tutor_drop_word', {word}); row.replaceWith(row.gone = h('p.small.faint', `${word.full}: lug‘atdan olib tashlandi`)); talk.nodes[talk.nodes.indexOf(row)] = row.gone; } catch (error) { fail(error); } }, {kind: 'ghost'}));
      });
      if (!alive(token)) return;
      drawLesson(); syncAlarm();
      if (data.speak) speak(reply.segments, who); else mood('idle');
    } catch (error) {
      if (mine !== round) return;
      talk.history.pop(); while (talk.nodes.length > before) talk.nodes.pop().remove();
      if (alive(token)) { mood('idle'); refill(text); if (!talk.nodes.length) welcome(); fail(error); }
    } finally { busyNow = false; }
  };
  const welcome = () => {
    const missing = !data.keys.gemini && !data.keys.groq;
    chat.replaceChildren(...[missing ? note('Suhbat uchun bepul Gemini kaliti kerak. Uni olish 2 daqiqa vaqt oladi.', 'warn', 'Kalit kiritish', () => go('settings')) : !data.keys.gemini && note('O‘zbekcha gapni yaxshi tushunadigan nutq modeli Gemini’da. Bepul Gemini kalitini ham kiriting.', 'warn', 'Kalit kiritish', () => go('settings')),
      h('p.small.muted', {style: 'margin:0 4px 10px'}, (talk.batch && talk.batch.length ? 'Tepadagi so‘zlarni ustoz birma-bir so‘raydi, to‘g‘ri aytganingiz takrorlangan hisoblanadi. ' : '') + 'Har bir gap nemischa va o‘zbekcha chiqadi. Javobni bilmasangiz, savol tagidagi “Namuna” tugmasini bosing yoki “bilmayman” deb yozing.'),
      ...(talk.lesson ? ['Suhbatni boshlaymiz. Menga birinchi savolni bering.', 'Shu darsning qoidasini bitta misol bilan eslating.'] : talk.unit ? ['Shu mavzuda suhbatlashamiz. Birinchi savolni bering.', 'Mavzudagi iboralardan birini misol bilan tushuntiring.'] : STARTERS[target()]).map(text => h('div', {style: 'margin-bottom:8px'}, btn(text, () => text.includes('…') ? refill(text) : send(text, {starter: true}), {kind: 'left', icon: 'message-circle'})))].filter(Boolean));
  };
  const spoken = {auto: 'Avto', uz: 'O‘zbekcha', ...({de: {target: 'Nemischa'}, en: {target: 'Inglizcha'}, ru: {target: 'Ruscha'}}[target()] || {})};
  const options = h('details.card', h('summary.bold', 'Suhbat sozlamasi'), h('div.stack.gap',
    h('p.tiny.muted', 'O‘rganilayotgan til'), pick(data.languages, data.target_lang, async value => { await save('target_lang', value); startTalk(); render('tutor', {}); }, 'Til'),
    h('p.tiny.muted', 'Mikrofonga qaysi tilda gapirasiz'), seg(spoken, spoken[data.speech_lang] ? data.speech_lang : 'auto', value => { data.speech_lang = value; save('speech_lang', value); }),
    toggle('Javobni ovozda o‘qish', data.speak, on => { data.speak = on; save('speak_replies', on ? '1' : '0'); }),
    btn('Yangi suhbat', () => { round++; Object.assign(talk, emptyTalk()); render('tutor', {}); }, {icon: 'rotate-ccw', wide: true})));
  const adder = (talk.lesson || talk.unit) && h('details.card', h('summary.bold', 'Shu mavzuga so‘z qo‘shish'), wordAdder(talk.unit ? {unit: talk.unit} : {lesson: talk.lesson, level: talk.level}));
  root().replaceChildren(h('div.hero', image, h('div.grow', name, tagline, state, h('div', stop))), faces, lessonBox, wordsBox, ...(adder ? [adder] : []), options, chat);
  drawTutor(); drawWords(); drawLesson();
  if (!talk.batch || !talk.history.length) { talk.seen = []; await loadWords(); if (!alive(token)) return; } // bo‘sh suhbatda so‘zlar har safar yangilanadi
  const mic = Mic.button('', text => send(text, {heard: true}), () => ({target: target(), speech: spoken[data.speech_lang] ? data.speech_lang : 'auto', hints: (talk.batch || []).map(word => word.lemma)}), {kind: 'primary', onstate: value => alive(token) && mood(value)});
  mic.setAttribute('aria-label', 'Gapirish');
  dock(h('div.row', {style: 'align-items:flex-end'}, mic, input, btn('', () => send(input.value), {icon: 'send', label: 'Yuborish'})));
  if (talk.nodes.length) { chat.append(...talk.nodes); root().scrollTop = root().scrollHeight; } else welcome();
  const opening = ctx.question || ((ctx.talk || ctx.words) && !talk.history.length ? OPENING : '');
  view.ctx = {};
  if (opening && (data.keys.gemini || data.keys.groq)) send(opening, {starter: true});
}};
