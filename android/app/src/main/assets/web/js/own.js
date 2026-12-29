/* Mening so‘zlarim: so‘z eshitilgan joyning o‘zida qo‘shiladi va mavzu lug‘ati bilan birga turadi. spot: {lesson, level} | {unit} | {video}. */
'use strict';
const POS_NAMES = {n: 'Ot', v: 'Fe’l', a: 'Sifat', d: 'Ravish', x: 'Ibora'};
/* So‘z qo‘shish kartochkasi. onchange: ro‘yxat o‘zgargach chaqiriladi. list: qo‘shilgan so‘zlar shu yerning o‘zida ko‘rinadi. */
function wordAdder(spot, {onchange = () => {}, list = true} = {}) {
  const input = field({placeholder: 'Masalan: Stau', enterkeyhint: 'done', 'aria-label': 'Yangi so‘z', onkeydown: event => { if (event.key === 'Enter') find(); }});
  const answer = h('div'), chips = h('div.chips'), box = card(h('div.row', icon('book-plus', 'accent', 22), h('b.grow', 'Yangi so‘z qo‘shish')),
    h('p.small.muted', {style: 'margin:4px 0 10px'}, 'Eshitganingizni yozing, artikli va ma’nosini ilova topadi. So‘z shu mavzu lug‘ati yonida turadi va u bilan birga so‘raladi.'),
    h('div.row', h('div.grow', input)), umlauts(input), answer, list && chips);
  const search = btn('Qo‘shish', () => find(), {kind: 'primary', icon: 'plus'});
  box.children[2].append(search);
  const changed = async () => { if (list) await draw(); onchange(); };
  const draw = async () => {
    const {mine} = await call('own_list', {spot});
    chips.style.marginTop = mine.length ? '10px' : '0';
    chips.replaceChildren(...mine.map(word => h('span.own-chip', h('button', {onclick: () => say(word.head)}, h('b.' + (word.article || 'text'), word.head), h('span.muted', ` ${word.short}`)),
      h('button', {'aria-label': `Olib tashlash: ${word.head}`, onclick: () => drop(word)}, icon('x', 'faint', 16)))));
  };
  const drop = async word => { try { toast(await call('own_remove', {spot, id: word.id})); await changed(); } catch (error) { fail(error); } };
  const add = async word => {
    try {
      const done = await call('own_add', {spot, word});
      toast(done.text, done.added ? 'good' : '');
      input.value = ''; answer.replaceChildren();
      await changed();
    } catch (error) { fail(error); }
  };
  const show = (...nodes) => { answer.replaceChildren(...nodes); answer.scrollIntoView({block: answer.offsetHeight > root().clientHeight * .6 ? 'start' : 'center'}); }; // topilgani pastda, ko‘rinmay qolmasin
  const find = async () => {
    const text = input.value;
    if (search.disabled) return;
    if (!text.trim()) return toast('Avval so‘zni yozing.');
    search.disabled = true;
    answer.replaceChildren(busy('Qidirilmoqda…'));
    try {
      const found = await call('own_find', {spot, text});
      if (!box.isConnected) return;
      answer.replaceChildren();
      if (found.how === 'exact' && found.words.length === 1) await add(found.words[0].raw);
      else if (found.words.length) choose(found);
      else form(found, text);
    } catch (error) { answer.replaceChildren(); fail(error); } finally { search.disabled = false; }
  };
  /* Bir nechta mos so‘z yoki to‘liq ishonch yo‘q: qaysi biri ekanini foydalanuvchi aytadi. */
  const choose = found => show(
    h('p.small.muted.gap', `${found.problem} ${found.how === 'close' ? 'Aynan bunday so‘z topilmadi. Balki shudir?' : found.words.length === 1 ? 'Shu so‘zmi?' : 'Qaysi biri?'}`.trim()),
    ...found.words.map(word => h('button.tile.flat', {onclick: () => add(word.raw)}, h('span.grow', h('b.' + (word.article || 'text'), word.full), h('small', word.uz)), icon('plus', 'accent', 22))),
    ...(found.draft ? [btn('Yo‘q, o‘zim yozaman', () => form(found, input.value), {kind: 'ghost', icon: 'pencil-line'})] : []));
  const form = (found, text) => {
    const word = {article: '', plural: '', uz: '', ...(found.draft || {pos: 'n', lemma: text.trim()})};
    const fields = {lemma: field({value: word.lemma, placeholder: 'Nemischasi'}), plural: field({value: word.plural, placeholder: 'Ko‘pligi (yo‘q bo‘lsa —)'}), uz: field({value: word.uz, placeholder: 'O‘zbekchasi'})};
    const noun = h('div', {hidden: word.pos !== 'n'}, seg({der: 'der', die: 'die', das: 'das'}, word.article, value => { word.article = value; }), fields.plural);
    const save = () => add({pos: word.pos, lemma: fields.lemma.value.trim(), uz: fields.uz.value.trim(), article: word.pos === 'n' ? word.article : '', plural: word.pos === 'n' ? fields.plural.value.trim() : ''});
    show(h('p.small.muted.gap', `Bu so‘z ilova lug‘atida yo‘q, ma’nosini o‘zingiz yozing. ${found.problem || (found.has_key ? '' : 'AI kalitini kiritsangiz, bunday so‘zlarni ham ilova o‘zi topadi.')}`.trim()),
      h('div.stack', {style: 'margin-top:8px'}, seg(POS_NAMES, word.pos, value => { word.pos = value; noun.hidden = value !== 'n'; }), fields.lemma, noun, fields.uz,
        h('div.row', h('div.grow', btn('Bekor qilish', () => answer.replaceChildren(), {kind: 'ghost', wide: true})), h('div.grow', btn('Saqlash', save, {kind: 'primary', icon: 'check', wide: true})))));
    fields.uz.focus({preventScroll: true});
  };
  if (list) draw().catch(fail);
  box.focusInput = () => { box.scrollIntoView({block: 'center'}); input.focus(); };
  return box;
}
/* Mavzuning ikki xil so‘zi bitta joyda: tepada o‘zingiz qo‘shganlar, tagida mavzu lug‘ati. onchange({course, mine}) har chizilganda chaqiriladi. */
function topicWords(spot, onchange = () => {}) {
  const box = h('div'), mine = h('div'), course = h('div');
  const title = (text, rows) => h('div.row', {style: 'margin:14px 4px 8px'}, h('h3.grow', text), rows.length > 0 && h('span.small.muted', `${rows.length} ta`));
  const draw = async () => {
    const data = await call('own_list', {spot});
    mine.replaceChildren(title('Mening so‘zlarim', data.mine), ...(data.mine.length ? [...data.mine].reverse().map(word => wordRow(word, async () => {
      try { toast(await call('own_remove', {spot, id: word.id})); await draw(); } catch (error) { fail(error); }
    })) : [h('p.small.muted', {style: 'margin:0 4px'}, 'Hozircha yo‘q. Videoda yoki suhbatda eshitgan so‘zingizni tepadagi oynaga yozing.')]));
    course.replaceChildren(...(data.course.length ? [title('Mavzu lug‘ati', data.course), ...data.course.map(word => wordRow(word))] : []));
    onchange(data);
  };
  box.append(wordAdder(spot, {onchange: () => draw().catch(fail), list: false}), mine, course);
  draw().catch(fail);
  return box;
}
