/* Bosiladigan nemischa matn: so‘zi bosilsa, ma’nosi chiqadi. Matn to‘ldirish, tarjima va kitob oynasi ishlatadi. */
'use strict';
const WORD = /[\p{L}\p{N}]+(?:[-‐‑'’‘ʼ][\p{L}\p{N}]+)*/gu;
/* node ichiga matnni so‘zlarga bo‘lib qo‘shadi. onword(so‘z elementi, so‘z, matndagi o‘rni). */
function putWords(node, text, onword) {
  let last = 0;
  for (const match of text.matchAll(WORD)) {
    const word = h('span.w', {onclick: () => onword(word, match[0], match.index)}, match[0]);
    node.append(text.slice(last, match.index), word);
    last = match.index + match[0].length;
  }
  node.append(text.slice(last));
  return node;
}
/* Qalin joyli matn ([[bo‘lak, uslub]]): bosilgan so‘zning o‘rni belgilarsiz matn bo‘yicha beriladi. */
function putRich(node, parts, onword) {
  let start = 0;
  for (const [text, style] of parts) {
    const from = start;
    node.append(putWords(h(style === 'bold' ? 'b.shown' : style ? 'b.accent' : 'span'), text, (word, raw, at) => onword(word, raw, from + at)));
    start += text.length;
  }
  return node;
}
/* Bosilgan so‘zning ma’nosi turadigan qator. source: matnning belgisi {translation} yoki {longtext_id}, uning o‘z lug‘ati bor. */
function wordHint(source = {}) {
  const node = h('div.hint', h('p.small.faint', 'Notanish so‘zni bosing, ma’nosi shu yerda chiqadi.'));
  let picked = null;
  const look = async (word, raw, text, at) => {
    picked?.classList.remove('picked');
    picked = word; word.classList.add('picked');
    let found;
    try { found = await call('text_look', {text, start: [...text.slice(0, at)].length, ...source}); } catch (error) { return fail(error); }
    if (picked !== word) return;
    const first = found.meanings[0];
    if (!first) return node.replaceChildren(h('p.small.muted', `${raw}: lug‘atda topilmadi. Ism yoki joy nomi bo‘lishi mumkin.`));
    const add = first.is_word && !first.is_card && btn('', async () => {
      add.disabled = true;
      try { await call('words_collect', {rows: [{word: first.word, sentence: found.sentence}]}); toast(`Bugungi kartochkalarga qo‘shildi: ${first.head}`, 'good'); add.replaceChildren(icon('check', 'good')); } catch (error) { add.disabled = false; fail(error); }
    }, {kind: 'ghost', icon: 'plus', label: 'Kartochkaga qo‘shish'});
    node.replaceChildren(h('div.row', h('div.grow', h('b.' + (first.article || 'text'), first.head), first.shapes && h('span.tiny.muted', ` ${first.shapes}`), h('p.small', first.uz)),
      btn('', () => say(first.spoken ? first.head : raw), {kind: 'ghost', icon: 'volume-2', label: 'Tinglash'}), add));
  };
  return {node, look};
}
