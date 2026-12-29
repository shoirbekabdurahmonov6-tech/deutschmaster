/* Lug‘at: kartochkalar, takrorlash jadvali, ro‘yxat, xatolar banki va so‘z qo‘shish. */
'use strict';
function wordRow(word, onremove = null) {
  return h('div.card', {style: 'padding:10px 8px 10px 14px;margin-bottom:8px'}, h('div.row', h('div.grow', h('b.' + (word.article || 'text'), word.full), h('p.small', word.uz), word.example_de && h('p.tiny.muted', `${word.example_de} ${word.example_uz}`)),
    btn('', () => say(word.speak), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'}), onremove && btn('', onremove, {kind: 'ghost', icon: 'x', label: 'Olib tashlash'})));
}
/* done({so‘z id: birinchi urinishda to‘g‘rimi}) oxirida chaqiriladi. source: “cards” takrorlash, “lesson” yangi so‘zlarni yodlash. */
function runCards(words, title, done, source = 'cards') {
  const token = fresh(), queue = [...words], results = {}, total = words.length;
  head(title);
  const next = () => {
    if (!queue.length) { dock(); return done(results); }
    const word = queue.shift(), count = Object.keys(results).length;
    let hint = false, sent = false;
    const input = field({placeholder: word.pos === 'n' ? 'der, die yoki das bilan yozing' : 'Nemischasini yozing', enterkeyhint: 'done', style: 'text-align:center', onkeydown: event => { if (event.key === 'Enter') check(); }});
    const help = btn('', () => { hint = true; help.replaceWith(h('span.muted', {style: 'padding:0 10px'}, word.lemma[0] + ' _'.repeat(word.lemma.length - 1))); }, {icon: 'lightbulb', label: 'Yordam'});
    const answerBox = h('div');
    const check = async (_event, unknown = false) => {
      if (sent) return;
      if (!unknown && !input.value.trim()) return toast('Javobni yozing yoki “Bilmayman” tugmasini bosing.');
      sent = true;
      let reply;
      try { reply = await call('card_check', {id: word.id, answer: unknown ? '?' : input.value, hint, first: !(word.id in results), source}); } catch (error) { sent = false; return fail(error); }
      if (!alive(token)) return;
      if (reply.status === 'twin') { sent = false; return toast(reply.message); }
      if (!(word.id in results)) results[word.id] = reply.correct;
      if (!reply.correct) queue.splice(Math.min(4, queue.length), 0, word);
      input.disabled = true;
      const [name, image, color] = STATUS[reply.status];
      answerBox.replaceChildren(h('div.note.' + color + '-box.row.top', icon(image, color, 24), h('div', h('b.' + color, name), reply.message && h('p.small', reply.message))),
        card(h('div.row', h('b.grow.' + (word.article || 'text'), {style: 'font-size:19px'}, word.full), btn('', () => say(word.speak), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'})),
          word.example_de && h('p', word.example_de), word.example_uz && h('p.small.muted', word.example_uz),
          reply.when && h('p.tiny.faint.gap', reply.when)));
      dock(btn(queue.length ? 'Keyingisi' : 'Yakunlash', next, {kind: 'primary', icon: 'arrow-right', wide: true}));
      say(word.head, {quiet: true});
    };
    root().replaceChildren(h('div.row', {style: 'margin-bottom:12px'}, h('div.grow', bar(count / total)), h('span.tiny.muted', `${count} / ${total}`)),
      card(h('p.tiny.muted.center', `${word.pos_name}, ${word.level}, ${word.place}` + (word.in_mistakes ? ', xatolar bankidan' : '')), h('p.big.center', {style: 'margin:8px 0 16px'}, word.uz), input, umlauts(input)), answerBox);
    root().scrollTop = 0;
    dock(h('div.row', help, btn('Bilmayman', () => check(null, true), {kind: 'ghost'}), h('div.grow', btn('Tekshirish', check, {kind: 'primary', wide: true}))));
    input.focus({preventScroll: true});
  };
  next();
}
function cardsResult(results, words, actions, note = '') {
  const right = Object.values(results).filter(Boolean).length, total = Object.keys(results).length;
  const missed = words.filter(word => results[word.id] === false);
  dock();
  root().replaceChildren(card(h('h3', `${total} ta so‘zdan ${right} tasi birinchi urinishda to‘g‘ri`), note && h('p.small.muted', note), missed.length > 0 && h('p.small.muted', 'Xatolar bankiga tushganlar:'), missed.map(word => h('p', h('b.' + (word.article || 'text'), word.head), ` ${word.uz}`)),
    actionButtons(actions)));
  syncAlarm();
}

PAGES.vocabulary = {title: 'Lug‘at', async show(box, ctx, token) {
  const info = await call('word_filters');
  const topics = {'': 'Hamma mavzu', ...info.topics}, body = h('div');
  const tabs = {cards: 'Takrorlash', plan: 'Jadval', list: 'Ro‘yxat', mistakes: 'Xatolar', add: 'Qo‘shish', pdf: 'PDF'};
  const views = {
    pdf: () => pdfSheet(body, token),
    async cards() { // bugungi takrorda tanlov yo‘q: muddati kelgan darslarning hamma so‘zi ketma-ket so‘raladi
      const today = await call('cards_today');
      if (!alive(token)) return;
      let topic = '', only = ctx.only || 'due';
      const begin = async () => {
        try {
          const words = await call('cards', {topic, only});
          if (!words.length) return toast('Bu tanlovda so‘z yo‘q. Boshqasini tanlang.');
          guard = () => { guard = null; view.ctx = {tab: 'cards'}; reload(); return false; };
          runCards(words, only === 'due' ? 'Bugungi takror' : 'Kartochkalar', results => cardsResult(results, words, [NEXT, ...(only === 'due' ? [] : [['Yana 15 ta so‘z', 'layers', begin]]),
            ['Shu so‘zlar bilan suhbat', 'mic', () => { guard = null; go('tutor', {words: words.map(word => word.id)}); }]]));
        } catch (error) { fail(error); }
      };
      const choice = h('div.stack.gap'), later = today.coming.length > 0 && card(h('b', 'Keyingi takrorlar'), today.coming.map(comingRow));
      const drawChoice = () => {
        choice.replaceChildren(...[pick({due: 'Bugungi takror', mistakes: 'Xatolar banki', new: 'Yangi so‘zlar', learned: 'O‘tilgan so‘zlar'}, only, value => { only = value; drawChoice(); }, 'Qaysi so‘zlar'),
          only !== 'due' && pick(topics, topic, value => { topic = value; }, 'Mavzu'),
          only === 'due' && (today.due ? h('p.small.muted', today.text) : h('div', h('b', 'Bugun takrorlanadigan so‘z qolmadi'), h('p.small.muted', 'Har dars so‘zlari o‘z kunida o‘zi qaytadi, eslab yurishingiz shart emas.'))),
          only !== 'due' || today.due ? btn(only === 'due' ? `Boshlash: ${today.due} ta so‘z` : 'Boshlash', begin, {kind: 'primary', icon: 'layers', wide: true}) : nextButton()].filter(Boolean));
      };
      drawChoice();
      body.replaceChildren(...[card(choice, toggle('Ko‘plikni ham so‘rash', info.check_plural, on => { info.check_plural = on; call('setting_save', {key: 'check_plural', value: on ? '1' : '0'}).catch(fail); })), later].filter(Boolean));
      if (ctx.only) { view.ctx = {tab: 'cards'}; if (only !== 'due' || today.due) await begin(); }
    },
    async plan() {
      const data = await call('schedule');
      if (!alive(token)) return;
      body.replaceChildren(h('p.small.muted', {style: 'margin:0 4px 12px'}, `Dars so‘zlari yodlangan kundan boshlab ${data.days}lari qaytadi. Bir kunga bir nechta dars to‘g‘ri kelsa, hammasi so‘raladi.`),
        btn('Kunlarni o‘zgartirish', () => go('settings', {section: 'repeat'}), {icon: 'calendar-days', wide: true}), h('div', {style: 'height:12px'}),
        ...(data.rows.length ? data.rows : [null]).map(row => row ? card(h('b' + (row.due ? '' : '.muted'), row.name), h('div.row', h('span.small.grow.' + (row.due ? 'accent' : 'faint'), '●'.repeat(row.done) + '○'.repeat(row.total - row.done)), h('b.small.' + (row.is_due ? 'accent' : 'muted'), row.due || 'tugagan')), h('p.tiny.faint', `O‘tilgan kuni: ${row.start}`))
          : note('Birinchi darsning so‘zlarini yodlaganingizdan keyin jadval shu yerda paydo bo‘ladi.')));
    },
    list() {
      let topic = '', timer = 0, round = 0;
      const search = field({placeholder: 'Qidirish: nemischa yoki o‘zbekcha', oninput: () => { clearTimeout(timer); timer = setTimeout(load, 200); }}), list = h('div'), count = h('p.tiny.muted', {style: 'margin:10px 4px'});
      const load = async () => {
        const mine = ++round;
        try {
          const data = await call('words', {search: search.value, topic});
          if (mine !== round || !alive(token)) return;
          count.textContent = data.count > data.words.length ? `${data.count} ta so‘z, birinchi ${data.words.length} tasi ko‘rsatildi` : `${data.count} ta so‘z`;
          list.replaceChildren(...data.words.map(word => {
            const row = h('div.card', {style: 'padding:11px 14px;margin-bottom:7px', onclick: () => open()}, h('div.row', h('div.grow', h('b.' + (word.article || 'text'), word.full), h('p.small.muted', word.uz)), h('span.tiny.faint', word.state)));
            let shown = false;
            const open = () => { if (shown) return; shown = true; row.append(h('div', word.example_de && h('p.small.gap', word.example_de), word.example_uz && h('p.tiny.muted', word.example_uz),
              h('div.row', btn('Tinglash', () => say(word.speak), {kind: 'ghost', icon: 'volume-2'}), btn('O‘chirish', async () => { await call('word_delete', {id: word.id}); row.remove(); toast(`O‘chirildi: ${word.head}`); }, {kind: 'ghost danger', icon: 'trash-2'})))); };
            return row;
          }));
        } catch (error) { fail(error); }
      };
      body.replaceChildren(h('div.stack', search, pick(topics, '', value => { topic = value; load(); }, 'Mavzu'), btn('PDF qilib olish', () => render('vocabulary', {tab: 'pdf'}), {icon: 'save', wide: true})), count, list);
      load();
    },
    async mistakes() {
      const rows = await call('mistakes');
      if (!alive(token)) return;
      body.replaceChildren(h('p.small.muted', {style: 'margin:0 4px 12px'}, rows.length ? `${rows.length} ta so‘z. Ketma-ket 3 marta to‘g‘ri yozsangiz, so‘z bankdan chiqadi.` : 'Hozircha xato yo‘q. Kartochkada yoki gap tuzishda xato qilingan so‘zlar shu yerga o‘zi tushadi.'),
        rows.length ? btn('Xatolarni mashq qilish', () => { render('vocabulary', {tab: 'cards', only: 'mistakes'}); }, {kind: 'primary', icon: 'layers', wide: true}) : '', h('div', {style: 'height:12px'}),
        ...rows.map(word => card(h('b.' + (word.article || 'text'), word.full), h('p.small.muted', word.uz), word.answer && h('p.small', 'Siz yozgansiz: ', h('span.bad', word.answer)))));
    },
    add() {
      let pos = 'n', article = 'der', topic = 'KH';
      const inputs = {lemma: field({placeholder: 'Nemischa so‘z: Tisch'}), plural: field({placeholder: 'Ko‘pligi: Tische (yo‘q bo‘lsa —)'}), uz: field({placeholder: 'O‘zbekcha: stol'}), example_de: field({placeholder: 'Misol gap (ixtiyoriy)'})};
      const noun = h('div', seg({der: 'der', die: 'die', das: 'das'}, article, value => { article = value; }), inputs.plural);
      const save = async () => {
        try {
          await call('word_add', {pos, topic, article: pos === 'n' ? article : '', ...Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value]))});
          toast(`Qo‘shildi: ${inputs.lemma.value}`, 'good');
          Object.values(inputs).forEach(input => { input.value = ''; });
        } catch (error) { fail(error); }
      };
      const text = area(5, {placeholder: 'der Tisch, die Tische = stol\ngehen (geht, ist gegangen) = bormoq'});
      const saveList = async () => {
        try {
          const done = await call('words_add_list', {text: text.value, topic});
          text.value = done.bad.join('\n');
          toast(`${done.added} ta so‘z qo‘shildi.` + (done.known ? ` ${done.known} tasi lug‘atda bor edi.` : '') + (done.bad.length ? ` ${done.bad.length} qatorni tuzating: ${done.error}` : ''), done.bad.length ? 'bad' : 'good');
        } catch (error) { fail(error); }
      };
      body.replaceChildren(card(h('div.stack', seg({n: 'Ot', v: 'Fe’l', a: 'Sifat', d: 'Ravish', x: 'Ibora'}, pos, value => { pos = value; noun.hidden = value !== 'n'; }), inputs.lemma, umlauts(inputs.lemma), noun, inputs.uz, inputs.example_de,
        pick(info.topics, topic, value => { topic = value; }, 'Mavzu'), btn('Lug‘atga qo‘shish', save, {kind: 'primary', icon: 'plus', wide: true}))),
      card(h('b', 'Tayyor ro‘yxatni joylash'), h('p.small.muted', {style: 'margin-bottom:10px'}, 'Har qatorda bitta so‘z.'), text, h('div.gap', btn('Ro‘yxatni qo‘shish', saveList, {icon: 'plus', wide: true}))));
    },
  };
  const tab = ctx.tab || 'cards';
  if (put(token, seg(tabs, tab, id => { view.ctx = ctx = {tab: id}; dock(); Promise.resolve(views[id]()).catch(fail); }), body)) await views[tab]();
}};
