/* Mashqlar kitobi: kutubxonadagi varag‘i, PDF ni ko‘rish va javoblarni tekshirish (qo‘lda yoki varaq suratidan).
   Suratdagi yozuvni AI o‘qiydi, o‘quvchi tasdiqlaydi, to‘g‘ri-noto‘g‘rini ilova kalit bilan hal qiladi. */
'use strict';
async function workbookTab(body, token) {
  const draw = async level => {
    const data = await call('workbook_shelf', {level});
    if (!alive(token)) return;
    body.replaceChildren(...[seg(Object.fromEntries(data.levels.map(one => [one, one])), data.level, name => draw(name).catch(fail)),
      !data.books.length && note(`${data.level} darajasi uchun mashqlar kitobi hali tayyor emas. Hozircha A1 ning birinchi kitobi bor.`),
      ...data.books.map(one => {
        let gray = false;
        const send = async action => { try { pdfSend((await call('workbook_pdf', {book: one.id, gray})).name, action); } catch (error) { fail(error); } };
        return card(h('div.row.top', icon('book-open-text', 'accent', 28), h('div.grow', h('b', one.title), h('p.small.muted', `${one.size} ta topshiriq: test, bo‘sh joy, gap tuzish, tarjima, o‘qish va eshitish. ${one.last}-darsdan keyingi oraliq imtihonga tayyorlaydi.`))),
          h('div', {style: 'margin:12px 0 4px'}, bar(one.done / one.tasks, one.done === one.tasks ? 'good' : '')), h('p.tiny.muted', `${one.done} / ${one.tasks} mashq tekshirildi${one.score === null ? '' : `, o‘rtacha ${one.score} %`}`),
          h('div.stack.gap', btn('Javoblarni tekshirish', () => go('workbook', {book: one.id}), {kind: 'primary', icon: 'camera', wide: true}), btn('Kitobni ochish', () => go('workbookpdf', {book: one.id}), {icon: 'book-open', wide: true})),
          h('p.small.muted', {style: 'margin:14px 0 6px'}, 'PDF ni saqlash yoki chop etish uchun yuborish'), seg({color: 'Rangli', gray: 'Oq-qora'}, 'color', value => { gray = value === 'gray'; }),
          h('div.row', h('div.grow', btn('Saqlash', () => send('save'), {icon: 'save', wide: true})), h('div.grow', btn('Ulashish', () => send('share'), {icon: 'send', wide: true}))));
      })].filter(Boolean));
  };
  await draw('');
}
/* Kitobning betlari ketma-ket. Bet ekranga yaqinlashganda chiziladi. */
PAGES.workbookpdf = {title: 'Mashqlar kitobi', async show(box, ctx, token) {
  const {name, pages} = await call('workbook_pdf', {book: ctx.book});
  if (!alive(token)) return;
  let zoom = 1;
  const sheets = h('div');
  const draw = () => {
    const width = Math.round(root().clientWidth * zoom);
    sheets.replaceChildren(...Array.from({length: pages}, (_one, index) => h('div.pdf-page', h('img', {loading: 'lazy', alt: `${index + 1}-bet`, style: `width:${width}px;aspect-ratio:210/297;max-width:none`, src: `/pdf/${encodeURIComponent(name)}?page=${index + 1}&width=${Math.round(width * Math.min(2.5, devicePixelRatio || 1))}`}))));
  };
  head('Mashqlar kitobi', `${pages} bet`, [btn('', () => { zoom = Math.max(1, zoom - .5); draw(); }, {kind: 'ghost', icon: 'zoom-out', label: 'Kichikroq'}), btn('', () => { zoom = Math.min(2.5, zoom + .5); draw(); }, {kind: 'ghost', icon: 'zoom-in', label: 'Kattaroq'})]);
  draw();
  put(token, sheets);
  dock(btn('Javoblarni tekshirish', () => go('workbook', {book: ctx.book}), {kind: 'primary', icon: 'camera', wide: true}));
  if (ctx.page > 1) sheets.children[ctx.page - 1]?.scrollIntoView();
}};

PAGES.workbook = {title: 'Javoblarni tekshirish', async show(box, ctx, token) {
  const book = await call('workbook', {book: ctx.book});
  if (alive(token)) workbookList(book);
}};
function workbookList(book) {
  guard = null;
  fresh();
  head('Javoblarni tekshirish', book.title);
  root().append(card(h('div.row', icon('camera', 'accent', 26), h('h3.grow', 'Varaqni suratga oling')), h('p.small.muted', {style: 'margin:8px 0 12px'}, 'Bir bet to‘liq, tik va yorug‘ tushsin, mashq kodi ko‘rinib tursin. Oq-qora nusxa yoki daftarga kodi bilan yozilgan javob ham bo‘ladi.'), photoButtons(paper => workbookPhoto(book, paper))),
    !book.has_key && note('Suratdagi yozuvni AI o‘qiydi, buning uchun bepul kalit va internet kerak. Kalitsiz javobni pastdan qo‘lda kiriting.', 'warn', 'Kalit kiritish', () => go('settings')) || '',
    card(h('b', 'Yoki mashqni tanlab, javobni o‘zingiz kiriting'), h('p.small.muted', 'Kod mashqning yonida yozilgan. Bunga internet kerak emas.'),
      book.groups.map(group => h('div.gap', h('p.small.muted', {style: 'margin-bottom:6px'}, group.title), h('div.chips', group.tasks.map(task => h('button.chip', {onclick: () => workbookTask(book, task.code)}, task.code, task.score !== null && h('b.small.' + tone(task.score), ` ${task.score} %`))))))));
}
const toList = async book => { try { Object.assign(book, await call('workbook', {book: book.id})); } catch (error) { fail(error); } workbookList(book); };
/* Yuborishdan oldin: surat to‘g‘ri turibdimi. */
function workbookPhoto(book, paper) {
  guard = () => { workbookList(book); return false; };
  const token = fresh();
  head('Surat to‘g‘ri turibdimi?', 'Yozuvlar tik ko‘rinsin');
  const image = paper.toDataURL('image/jpeg', .88);
  root().append(h('img.photo.whole', {src: image, alt: 'Varaq surati', onclick: event => event.target.classList.toggle('full')}), card(['Harflar yotib qolgan bo‘lsa, “Burish” tugmasini bosing.', 'Suratni bossangiz, u kattalashadi.', 'Surat yozuvni o‘qish uchun Google yoki Groq xizmatiga yuboriladi. Unda ism, telefon kabi shaxsiy ma’lumot bo‘lmasin.'].map(text => h('div.row.top', {style: 'margin-top:6px'}, icon('check', 'accent', 17), h('span.small.grow', text)))),
    photoButtons(other => workbookPhoto(book, other), false));
  const read = async () => {
    dock(busy('Yozuvingiz o‘qilmoqda…'));
    try {
      const found = await call('workbook_read', {book: book.id, image: image.split(',')[1]});
      if (!alive(token)) return;
      if (!found.length) throw new Error('Suratda kitobning mashqi topilmadi. Mashq kodi va javoblar aniq ko‘rinadigan qilib qayta oling.');
      workbookTask(book, found[0].code, {image, found});
    } catch (error) { if (alive(token)) { fail(error); buttons(); } }
  };
  const buttons = () => dock(h('div.row', btn('Burish', () => workbookPhoto(book, photoSheet(paper, true)), {icon: 'refresh-cw'}), h('div.grow', btn('Javoblarni o‘qish', read, {kind: 'primary', icon: 'wand-sparkles', wide: true}))));
  buttons();
}
const sheetImage = src => h('div.sheet-photo', h('img.photo', {src, alt: 'Varaq surati', onclick: event => event.target.classList.toggle('full')}));
/* read: {image, found: [{code, answers, unsure}]} — suratdan o‘qilganlari. given: tuzatishga qaytilganda kiritilgan javoblar. */
async function workbookTask(book, code, read = null, given = null) {
  guard = () => { toList(book); return false; };
  const token = fresh();
  let task;
  try { task = await call('workbook_task', {book: book.id, code}); } catch (error) { if (alive(token)) { fail(error); workbookList(book); } return; }
  if (!alive(token)) return;
  const mine = read && read.found.find(one => one.code === code), answers = {...(given || (mine ? mine.answers : {}))}, unsure = given || !mine ? [] : mine.unsure;
  const codes = read ? read.found.map(one => one.code) : book.groups.flatMap(group => group.tasks.map(one => one.code)), following = codes[codes.indexOf(code) + 1];
  head(`${code}  ${task.name}`, read ? `Suratdan: ${codes.indexOf(code) + 1} / ${codes.length} mashq` : task.page ? `Kitobning ${task.page}-beti` : book.title);
  let last = null; // oxirgi bosilgan maydon: ä ö ü ß shunga yoziladi
  const rows = task.questions.map(one => {
    const names = Object.keys(one.letters), result = h('div'), doubt = unsure.includes(one.number) && h('p.tiny.warn', {style: 'margin-top:6px'}, 'Aniq o‘qilmadi, tekshirib ko‘ring.');
    const old = String(answers[one.number] || ''), row = {number: one.number, value: '', result};
    let input;
    if (names.length) {
      const chosen = h('p.small.muted'), letter = old.replace(/[().,\s]/g, '').toLowerCase().replace(/[−–]/g, '-');
      row.value = names.includes(letter) ? letter : '';
      const draw = () => { buttons.forEach((node, index) => node.classList.toggle('chosen', names[index] === row.value)); chosen.textContent = one.letters[row.value] || ''; };
      const buttons = names.map(name => h('button.chip', {onclick: () => { row.value = row.value === name ? '' : name; draw(); }}, name === '-' ? '−' : name));
      input = h('div', h('div.chips.letters', buttons), chosen);
      row.close = ok => buttons.forEach((node, index) => { node.disabled = true; node.classList.remove('chosen', 'right', 'wrong'); if (names[index] === row.value) node.classList.add(ok ? 'right' : 'wrong'); });
      draw();
    } else {
      input = field({value: old, placeholder: task.advice, onfocus: () => { last = input; }});
      last = last || input;
      input.addEventListener('input', () => { row.value = input.value.trim(); });
      row.value = old.trim();
      row.close = ok => { input.disabled = true; input.classList.toggle('good', ok); input.classList.toggle('bad', !ok); };
    }
    row.node = card(h('div.row.top', h('b.accent', `${one.number}`), h('span.grow', one.text)), h('div', {style: 'margin-top:8px'}, input), doubt, result);
    row.doubt = doubt;
    if (doubt) row.node.classList.add('unsure');
    return row;
  });
  root().append(...[read && sheetImage(read.image), read && !given && note('O‘qilganini qog‘ozdagi yozuvingiz bilan solishtiring. AI noto‘g‘ri o‘qigan joyini tuzating, keyin tekshiring.', 'warn'), h('p.bold', {style: 'margin:0 4px 10px'}, task.title), ...rows.map(row => row.node)].filter(Boolean));
  const letters = last && umlauts(() => last);
  const collect = () => Object.fromEntries(rows.map(row => [row.number, row.value]));
  const accepted = [];
  const show = data => {
    data.marks.forEach((mark, index) => {
      const row = rows[index], again = mark.appeal && !row.asked && btn('Javobim ham to‘g‘ri', async () => {
        again.disabled = true; again.lastChild.textContent = 'AI qayta ko‘ryapti…';
        try {
          const opinion = await call('workbook_appeal', {book: book.id, code, answers: sent, accepted, number: mark.number});
          row.asked = opinion.note || ' ';
          if (opinion.ok) accepted.push(mark.number);
          if (alive(token)) show(opinion);
        } catch (error) { if (alive(token)) { fail(error); again.disabled = false; again.lastChild.textContent = 'Javobim ham to‘g‘ri'; } }
      }, {kind: 'ghost', icon: 'circle-help'});
      row.close(mark.ok);
      if (row.doubt) row.doubt.hidden = true;
      row.node.classList.remove('unsure', 'mark-good', 'mark-bad');
      row.node.classList.add(mark.ok ? 'mark-good' : 'mark-bad');
      row.result.replaceChildren(...[!mark.ok && h('p.bold.good.gap', mark.given ? mark.right : `Yozilmagan. Javobi: ${mark.right}`), (row.asked || mark.note) && h('p.small.muted', {style: 'margin-top:4px'}, (row.asked || '').trim() || mark.note), again].filter(Boolean));
    });
    dock(h('div.row', h('b.grow.' + tone(data.score), `${data.good} / ${data.total} to‘g‘ri`), btn('Tuzatish', () => workbookTask(book, code, read, sent), {kind: 'ghost', icon: 'pencil-line'})),
      data.good < data.total && h('p.tiny.muted', {style: 'margin-bottom:8px'}, 'Xato savollar takrorlash ro‘yxatiga qo‘shildi.'),
      following ? btn(`Keyingisi: ${following}`, () => workbookTask(book, following, read), {kind: 'primary', icon: 'arrow-right', wide: true}) : btn('Mashqlar ro‘yxati', () => toList(book), {kind: 'primary', icon: 'list-checks', wide: true}));
  };
  let sent = {};
  const check = async () => {
    sent = collect();
    if (!Object.values(sent).some(Boolean)) return toast('Avval javobingizni kiriting.');
    try { const data = await call('workbook_check', {book: book.id, code, answers: sent}); if (alive(token)) { show(data); root().scrollTop = 0; syncAlarm(); } } catch (error) { fail(error); }
  };
  dock(letters, h('div' + (letters ? '.gap' : ''), btn('Tekshirish', check, {kind: 'primary', icon: 'check', wide: true})));
}
