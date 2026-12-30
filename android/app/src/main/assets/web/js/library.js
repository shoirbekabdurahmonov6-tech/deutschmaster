/* Kutubxona: kitoblar ro‘yxati va o‘qish oynasi. So‘z bosilsa, ma’nosi pastdan chiqadi. */
'use strict';
const COVERS = ['#2F5D8C', '#8C4A5E', '#3D7A5F', '#7A5C2E', '#5E4B8C', '#2E7378'];
const SHELF_TABS = {ready: 'Kitoblar', tasks: 'Mashqlar kitobi', own: 'Mening kitoblarim', free: 'Bepul saytlar'};
const PIECE = 768 * 1024; // fayl Python’ga shunday bo‘laklarda beriladi
const LETTER_SIZES = [14, 26], PDF_ZOOMS = [1, 1.5, 2, 2.6];
const shelfView = {tab: 'ready', level: ''};
const cover = (image, color) => h('span.cover', {style: `background:${color}`}, icon(image, '', 26));

PAGES.library = {title: 'Kutubxona', async show(box, ctx, token) {
  const data = await call('library_home', {chosen: shelfView.level});
  call('library_warm').catch(() => {});
  const body = h('div');
  const draw = tab => { shelfView.tab = tab; if (tab === 'tasks') { body.replaceChildren(); workbookTab(body, token).catch(fail); } else body.replaceChildren(...{ready, own, free}[tab]().filter(Boolean)); };
  const ready = () => [
    seg(Object.fromEntries(data.levels.map(one => [one, one])), data.level, level => { shelfView.level = level; reload(); }),
    h('p.small.muted', {style: 'margin:0 4px 12px'}, 'Har kitob kursdagi so‘zlarga moslab yozilgan. Notanish so‘zni bossangiz, ma’nosi chiqadi.'),
    ...data.books.map((one, index) => h('button.tile.book' + (one.current ? '.now' : ''), {onclick: () => go('reader', {book: one.id, chapter: one.next || 1})}, cover(one.icon, COVERS[index % COVERS.length]),
      h('span.grow', h('b', one.title), h('small', `${one.title_uz}${/[?!.]$/.test(one.title_uz) ? '' : '.'} ${one.about}`),
        h('small.' + (one.next ? 'faint' : 'good'), `${one.chapters} bob, ${one.size} so‘z` + (one.read ? ` · ${one.read} bob o‘qildi, savollar ${one.score} %` : one.lesson ? ` · ${one.lesson}-darsdan keyin osonroq` : '')))))];
  const own = () => {
    const file = h('input', {type: 'file', hidden: true, onchange: async () => { if (file.files[0]) await addBook(file.files[0], add); if (alive(token)) reload(); }});
    const add = btn('Kitob qo‘shish', () => file.click(), {kind: 'primary', icon: 'book-plus', wide: true});
    return [file, add, h('p.small.muted', {style: 'margin:10px 4px 12px'}, `${data.kinds} fayllar. Ular shu telefonda qoladi, bulutga yuborilmaydi.`),
      !data.own.length && note('Hali kitob qo‘shilmagan. Telefoningizdagi nemischa kitob yoki darslikni qo‘shing: istalgan so‘zini bosib ma’nosini ko‘rasiz va kartochkaga olasiz.'),
      ...data.own.map(row => h('div.row', h('button.tile.book.grow', {onclick: () => go('reader', {own: row.file})}, cover(row.pdf ? 'file-text' : 'book-open', COVERS[[...row.title].reduce((sum, one) => sum + one.codePointAt(0), 0) % COVERS.length]),
        h('span.grow', h('b', row.title), h('small', [row.author, row.file.split('.').pop().toUpperCase(), row.opened_at && `${row.chapter} / ${row.total} ${row.unit}`].filter(Boolean).join(' · ')), h('div', {style: 'margin-top:8px'}, bar(row.share, row.share >= .99 ? 'good' : '')))), removeButton(row)))];
  };
  const removeButton = row => { // birinchi bosishda so‘raydi
    let sure = false;
    const node = btn('', async () => {
      if (sure) { try { await call('book_remove', {own: row.file}); } catch (error) { fail(error); } return reload(); }
      sure = true; node.classList.add('danger'); toast('Kitob javondan olinsinmi? Tasdiqlash uchun yana bir marta bosing. Asl fayl joyida qoladi.');
      setTimeout(() => { sure = false; node.classList.remove('danger'); }, 5000);
    }, {kind: 'ghost', icon: 'trash-2', label: 'O‘chirish'});
    return node;
  };
  const free = () => [note('Bu saytlar bepul va qonuniy. Yuklab olingan EPUB yoki TXT kitobni “Mening kitoblarim” ga qo‘shsangiz, so‘zlarini bosib o‘qiysiz.'),
    ...data.free.map(one => h('button.tile', {onclick: () => openUrl(one.url)}, h('b.level', one.level), h('span.grow', h('b', one.title), h('small', one.about)), icon('external-link', 'faint', 18)))];
  put(token, seg(SHELF_TABS, shelfView.tab, draw), body);
  draw(shelfView.tab);
}};

async function addBook(file, button) {
  const text = button.lastChild;
  button.disabled = true;
  try {
    for (let start = 0; start === 0 || start < file.size; start += PIECE) {
      const bytes = new Uint8Array(await file.slice(start, start + PIECE).arrayBuffer()), parts = [];
      for (let at = 0; at < bytes.length; at += 8192) parts.push(String.fromCharCode(...bytes.subarray(at, at + 8192)));
      text.textContent = `Qo‘shilmoqda… ${Math.round(start / Math.max(1, file.size) * 100)} %`;
      await call('book_upload', {name: file.name, data: btoa(parts.join('')), first: start === 0, last: start + PIECE >= file.size});
    }
    toast('Kitob javonga qo‘yildi.', 'good');
  } catch (error) { fail(error); }
}

// --- o‘qish oynasi ------------------------------------------------------------------------------
PAGES.reader = {title: 'Kitob', async show(box, ctx, token) {
  const source = ctx.own ? {own: ctx.own} : {book: ctx.book};
  root().append(busy('Kitob ochilmoqda…'));
  const book = await call('book_open', {...source, chapter: ctx.chapter || 0});
  if (!alive(token)) return;
  if (book.pdf && !book.total) book.total = window.Native ? Native.pdfPages(ctx.own) : 0;
  if (!book.total) { goBack(); return toast('Kitob ochilmadi: fayl buzilgan yoki parol bilan himoyalangan.', 'bad'); }
  const unit = book.pdf ? 'sahifa' : 'bob', seen = new Map();
  let number = Math.min(ctx.chapter || book.chapter, book.total), chapter = null, sentences = [], picked = null, zoom = 0, asText = false, reading = 0, turn = 0, saver = 0;

  // --- tepadagi asboblar
  const listen = btn('', () => reading ? stop() : read(firstSentence()), {icon: 'headphones', label: 'Ovozda o‘qish'});
  const text = h('div.book-text'), sheetBox = h('div');
  const resize = step => {
    if (book.pdf && !asText) { zoom = Math.max(0, Math.min(PDF_ZOOMS.length - 1, zoom + step)); return drawPage(); }
    book.size = Math.max(LETTER_SIZES[0], Math.min(LETTER_SIZES[1], book.size + step));
    text.style.fontSize = book.size + 'px';
    call('setting_save', {key: 'reader_size', value: String(book.size)}).catch(() => {});
  };
  const speed = seg({'0.75': 'Sekin', '1.0': 'Oddiy'}, book.speed, value => { book.speed = value; call('setting_save', {key: 'reader_speed', value}).catch(() => {}); if (reading) read(now); });
  const tools = h('div.row.reader-tools', book.pdf ? seg({page: 'Sahifa', text: 'Matn'}, 'page', mode => { asText = mode === 'text'; show(); }) : speed, h('div.grow'),
    btn('', () => resize(-1), {kind: 'ghost', icon: 'zoom-out', label: 'Kichikroq'}), btn('', () => resize(1), {kind: 'ghost', icon: 'zoom-in', label: 'Kattaroq'}));
  text.style.fontSize = book.size + 'px';

  // --- pastdagi qator
  const chapters = book.pdf ? null : Object.fromEntries(book.titles.map((title, index) => [index + 1, `${index + 1}. ${title}`]));
  const foot = () => {
    const jump = book.pdf ? h('input', {type: 'text', inputmode: 'numeric', value: String(number), 'aria-label': 'Sahifa', onchange: event => { const wanted = parseInt(event.target.value, 10); open(Math.max(1, Math.min(book.total, wanted || number))); }}) : pick(chapters, number, value => open(+value), 'Bob');
    const text = !chapter || !chapter.questions ? (book.pdf ? 'Shu yergacha o‘qidim' : 'Bobni o‘qib bo‘ldim') : `O‘qib bo‘ldim: ${chapter.questions} ta savol`;
    dock(h('div.stack', h('div.row', btn('', () => open(number - 1), {icon: 'chevron-left', disabled: number <= 1, label: 'Oldingi'}), h('div.grow', jump), book.pdf && h('span.small.muted', `/ ${book.total}`), btn('', () => open(number + 1), {icon: 'chevron-right', disabled: number >= book.total, label: 'Keyingi'})),
      btn(text, finish, {kind: 'primary', icon: chapter && chapter.questions ? 'list-checks' : 'check', wide: true})));
  };

  // --- bob yoki sahifa
  const save = place => ctx.own && call('book_place', {own: ctx.own, chapter: number, place, total: book.total}).catch(() => {});
  const place = () => { // birinchi ko‘rinib turgan xatboshi
    const page = root(), rows = [...text.querySelectorAll('p')];
    if (page.scrollTop > 0 && page.scrollTop + page.clientHeight >= page.scrollHeight - 30) return 1;
    return Math.max(0, rows.findIndex(row => row.getBoundingClientRect().bottom > page.getBoundingClientRect().top + 20)) / Math.max(1, rows.length);
  };
  async function open(wanted, start = 0) {
    if (wanted < 1 || wanted > book.total) return;
    stop();
    number = wanted; chapter = null; picked = null;
    view.ctx = {...source, chapter: number};
    save(book.pdf ? 1 : start);
    await show(start);
  }
  async function show(start = 0) {
    stop();
    sentences = []; picked = null;
    head(book.title, book.pdf ? `${number}-sahifa` : `${number}-bob`, book.pdf && !asText ? [] : listen);
    foot();
    root().scrollTop = 0;
    if (book.pdf && !asText) return drawPage();
    const wanted = number;
    text.replaceChildren(busy('Yuklanmoqda…'));
    let found;
    try { found = await call('book_chapter', {...source, chapter: number}); } catch (error) { if (alive(token)) text.replaceChildren(note(error.message, 'bad')); return; }
    if (!alive(token) || wanted !== number || (book.pdf && !asText)) return;
    chapter = found;
    if (!book.pdf) head(book.title, [book.note, `${found.size} so‘z`].filter(Boolean).join(' · '), listen);
    const rows = found.paragraphs.map(paragraph => h('p', paragraph.map(sentence => {
      const node = h('span.sentence');
      const index = sentences.push({text: sentence, node}) - 1;
      putWords(node, sentence, (word, raw, at) => look(word, raw, index, at)).append(' ');
      return node;
    })));
    text.replaceChildren(...[found.title && h('h3', found.title), ...rows, !rows.length && note('Bu sahifada matn yo‘q: u skaner qilingan rasm yoki himoyalangan. “Sahifa” ko‘rinishida o‘qing.')].filter(Boolean));
    foot();
    if (start) { const row = rows[Math.min(rows.length - 1, Math.floor(start * rows.length))]; if (row) row.scrollIntoView(); }
  }
  function drawPage() {
    const width = Math.round(root().clientWidth * PDF_ZOOMS[zoom]), address = page => `/pdf/${encodeURIComponent(ctx.own)}?page=${page}&width=${Math.round(width * Math.min(2.5, devicePixelRatio || 1))}`;
    const wait = busy('Sahifa chizilmoqda…');
    const image = h('img', {src: address(number), alt: `${number}-sahifa`, style: `width:${width}px`, onclick: () => toast('So‘zini bosib ma’nosini ko‘rish uchun tepadagi “Matn” ga o‘ting.'),
      onload: () => { wait.remove(); if (number < book.total) new Image().src = address(number + 1); }, onerror: () => wait.replaceWith(note('Bu sahifani chizib bo‘lmadi. Keyingisiga o‘tib ko‘ring.', 'bad'))});
    text.replaceChildren(wait, h('div.pdf-page', image));
  }
  async function finish() {
    stop();
    if (chapter && chapter.questions) return questions();
    try { await call('book_finish', {own: ctx.own, chapter: number}); } catch (error) { return fail(error); }
    syncAlarm();
    if (book.pdf) { toast(`Belgilandi: ${number}-sahifagacha o‘qidingiz. Keyingi safar shu yerdan ochiladi.`, 'good'); return goBack(); }
    if (number < book.total) { toast(`${number}-bob o‘qildi.`, 'good'); return open(number + 1); }
    await save(1); toast(`“${book.title}” tugadi. Tabriklaymiz!`, 'good'); clearTimeout(saver); saver = -1; goBack();
  }
  function questions() {
    const mine = number, back = chapterNumber => { guard = null; render('reader', {...source, chapter: chapterNumber}); };
    runExercise({type: 'book', book: ctx.book, number: mine}, `${mine}-bob savollari`, result => showResult(result, mine < book.total ? `${mine}-bob tugadi` : `“${book.title}” kitobini o‘qib bo‘ldingiz!`,
      `${result.total} ta savoldan ${result.good} tasiga birinchi urinishda to‘g‘ri javob berdingiz.`,
      [...(mine < book.total ? [[`${mine + 1}-bobga o‘tish`, 'arrow-right', () => back(mine + 1)]] : []), NEXT, ['Matnga qaytish', 'book-open', () => back(mine)], ['Kutubxona', 'library', () => { guard = null; view.stack = [['home', {}]]; render('library', {}); }]]));
    guard = () => { back(mine); return false; };
  }

  // --- so‘z ma’nosi
  async function look(node, raw, index, at) {
    stop();
    if (picked) { picked.node.classList.remove('picked'); picked.node.classList.add('seen'); }
    node.classList.add('picked');
    const sentence = sentences[index].text, mine = picked = {node, raw, index, sentence};
    let meanings;
    try { meanings = await call('word_look', {sentence, start: [...sentence.slice(0, at)].length, ...(ctx.book ? {book: ctx.book} : {})}); } catch (error) { return fail(error); }
    if (mine !== picked || !alive(token)) return;
    panel(mine, meanings);
    if (!meanings.length && book.ai) explain(mine);
    setTimeout(() => mine === picked && node.scrollIntoView({block: 'nearest', behavior: 'smooth'}), 60);
  }
  async function explain(mine) {
    sheetBox.querySelector('.ask')?.remove();
    const wait = h('p.small.muted.gap', 'AI tushuntirmoqda…');
    sheetBox.append(wait);
    try { const found = await call('word_explain', {raw: mine.raw, sentence: mine.sentence}); if (mine === picked && alive(token)) panel(mine, [found], true); } catch (error) { wait.textContent = error.message; wait.className = 'small warn gap'; }
  }
  const collect = async rows => { // rows: [{word, sentence, head}]
    try { await call('words_collect', {rows: rows.map(({word, sentence}) => ({word, sentence}))}); } catch (error) { fail(error); return false; }
    rows.forEach(row => { row.is_card = true; });
    toast('Bugungi kartochkalarga qo‘shildi: ' + (rows.length === 1 ? rows[0].head : `${rows.length} ta so‘z`), 'good');
    return true;
  };
  function panel(mine, meanings, explained = false) {
    const [first, ...others] = meanings, close = btn('', () => { picked?.node.classList.replace('picked', 'seen'); picked = null; foot(); }, {kind: 'ghost', icon: 'x', label: 'Yopish'});
    const speak = value => { stop(); say(value); };
    const translate = book.ai && btn('Gap tarjimasi', async () => {
      translate.disabled = true;
      try { const found = await call('sentence_translate', {sentence: mine.sentence}); if (mine === picked) translated.replaceChildren(...[h('p.small.accent', found.uz), found.note && h('p.tiny.muted', found.note)].filter(Boolean)); translate.remove(); } catch (error) { translate.disabled = false; fail(error); }
    }, {icon: 'languages'}), translated = h('div.gap');
    if (!first) sheetBox.replaceChildren(h('div.row', h('h3.grow', mine.raw), close), !book.ai && h('p.small.muted', 'Lug‘atda topilmadi. Ism yoki joy nomi bo‘lishi mumkin. Bunday so‘zlarni AI tushuntiradi: Sozlamalarda bepul kalit kiriting.') || '');
    else {
      const row = {word: first.word, sentence: mine.sentence, head: first.head, uz: first.uz, article: first.article, is_card: first.is_card};
      if (first.is_word) seen.set(first.head, row);
      const add = first.is_word && btn(row.is_card ? 'Kartochkalarda bor' : 'Kartochkaga', async () => { add.disabled = true; if (await collect([row])) add.lastChild.textContent = 'Kartochkalarda bor'; else add.disabled = false; }, {icon: row.is_card ? 'check' : 'plus', disabled: row.is_card});
      const fresh = [...seen.values()].filter(one => !one.is_card);
      sheetBox.replaceChildren(...[h('div.row', h('h3.grow' + (first.article ? '.' + first.article : ''), first.head), btn('', () => speak(first.spoken ? first.head : mine.raw), {icon: 'volume-2', label: 'Tinglash'}), close),
        first.shapes && h('p.tiny.muted', first.shapes), h('p.bold', first.uz), first.note && h('p.tiny.info', first.note), first.parts.map(one => h('p.small.muted', `${one.head} — ${one.uz}`)), others.map(one => h('p.small.muted', `yoki ${one.head} — ${one.uz}`)),
        h('div.row.wrap.gap', add, book.ai && !explained && btn('Shu gapda', () => explain(mine), {icon: 'sparkles', label: 'Shu gapdagi ma’nosi'}), translate, btn('', () => speak(mine.sentence), {icon: 'headphones', label: 'Gapni tinglash'})), translated,
        fresh.length > 1 && btn(`Qaragan ${fresh.length} ta so‘zni kartochkaga qo‘shish`, async () => { if (await collect(fresh)) panel(mine, [{...first, is_card: true}, ...others], explained); }, {kind: 'ghost', icon: 'layers'})].flat().filter(Boolean));
      sheetBox.querySelector('[aria-label^="Shu gap"]')?.classList.add('ask');
    }
    sheetBox.className = 'word-sheet';
    dock(sheetBox);
  }

  // --- ovozda o‘qish
  let now = 0;
  const firstSentence = () => {
    const page = root().getBoundingClientRect(), visible = node => { const box = node.getBoundingClientRect(); return box.bottom > page.top + 10 && box.top < page.bottom; };
    if (picked && visible(picked.node)) return picked.index;
    return Math.max(0, sentences.findIndex(one => one.node.getBoundingClientRect().top >= page.top));
  };
  const awake = on => window.Native && Native.awake(on);
  function stop() {
    if (!reading) return;
    reading = 0; Sound.stop(); awake(false);
    text.querySelector('.now')?.classList.remove('now');
    listen.replaceChildren(icon('headphones'));
  }
  async function read(from) {
    stop();
    const mine = reading = ++turn, rate = +book.speed;
    awake(true);
    listen.replaceChildren(icon('square'));
    for (now = from; now < sentences.length; now++) {
      const {node, text: line} = sentences[now];
      const done = await Sound.play(call('say', {text: line, speed: rate}), {onstart: () => {
        text.querySelector('.now')?.classList.remove('now');
        node.classList.add('now');
        node.scrollIntoView({block: 'nearest', behavior: 'smooth'});
        call('say_ahead', {texts: sentences.slice(now + 1, now + 3).map(one => one.text), speed: rate}).catch(() => {});
      }});
      if (mine !== reading) return;
      if (!done) break;
    }
    stop();
  }

  const scrolled = () => { if (saver < 0 || book.pdf) return; clearTimeout(saver); saver = setTimeout(() => alive(token) && text.isConnected && chapter && save(place()), 700); };
  root().addEventListener('scroll', scrolled);
  onLeave(() => { stop(); clearTimeout(saver); root().removeEventListener('scroll', scrolled); if (saver >= 0 && !book.pdf && chapter && text.isConnected) save(place()); });
  root().replaceChildren(tools, text);
  await open(number, book.place || 0);
}};
