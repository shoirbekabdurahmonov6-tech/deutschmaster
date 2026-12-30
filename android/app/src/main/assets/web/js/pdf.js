/* Lug‘at PDF: fayl tayyorlanadi, keyin ochish, ulashish yoki telefonga saqlash mumkin. */
'use strict';
/* action: open | share | save (MainActivity.java) */
const pdfSend = (name, action) => { if (!window.Native) toast(`Tayyor: ${name}`, 'good'); else if (!Native.pdfSend(name, action)) toast(action === 'open' ? 'Telefonda PDF ochadigan ilova yo‘q. “Ulashish” yoki “Saqlash”ni bosing.' : 'Bu amal uchun ilova topilmadi.', 'bad'); };
/* level(): “Bitta daraja” uchun tanlangan daraja. Fayl tayyor bo‘lgach, tugma o‘rnida uchta amal chiqadi. */
function pdfButton(scope, {level = () => '', primary = false, disabled = false} = {}) {
  const box = h('div.gap');
  const make = btn('PDF qilib saqlash', async () => {
    box.replaceChildren(busy('PDF tayyorlanmoqda…'));
    try {
      const name = await call('pdf_make', {scope, level: level()});
      box.replaceChildren(h('p.small.good.bold', {style: 'margin-bottom:8px'}, 'PDF tayyor'), h('div.stack', btn('Telefonga saqlash', () => pdfSend(name, 'save'), {kind: 'primary', icon: 'save', wide: true}),
        h('div.row', h('div.grow', btn('Ochish', () => pdfSend(name, 'open'), {icon: 'file-text', wide: true})), h('div.grow', btn('Ulashish', () => pdfSend(name, 'share'), {icon: 'send', wide: true})))));
    } catch (error) { box.replaceChildren(make); fail(error); }
  }, {kind: primary ? 'primary' : '', icon: 'save', wide: true, disabled});
  box.append(make);
  return box;
}
/* Lug‘at bo‘limining “PDF” varag‘i. */
const PDF_ICONS = {opened: 'graduation-cap', level: 'book-open', all: 'library', mistakes: 'target', own: 'user'};
async function pdfSheet(body, token) {
  const draw = async level => {
    const data = await call('pdf_choices', {level});
    if (!alive(token)) return;
    body.replaceChildren(h('p.small.muted', {style: 'margin:0 4px 12px'}, 'So‘zlar artikli, ko‘pligi, tarjimasi va misoli bilan jadval bo‘lib chiqadi. Faylni chop etish yoki birovga yuborish mumkin.'),
      ...data.choices.map(one => card(h('div.row.top', icon(PDF_ICONS[one.scope], 'accent', 26), h('div.grow', h('b', one.title), h('p.small.muted', one.count ? `${one.count} ta so‘z. ${one.note}.` : `Hozircha so‘z yo‘q. ${one.note}.`))),
        one.scope === 'level' && h('div.gap', seg(Object.fromEntries(data.levels.map(name => [name, name])), data.level, name => draw(name).catch(fail))),
        pdfButton(one.scope, {level: () => one.scope === 'level' ? data.level : '', primary: one.scope === 'opened', disabled: !one.count}))));
  };
  await draw('');
}
