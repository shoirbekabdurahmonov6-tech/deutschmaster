/* Varaq surati: kamera yoki galereya, kichraytirish va burish. Hozircha faqat mashqlar kitobi ishlatadi (workbook.js). */
'use strict';
const PHOTO_SIDE = 2200; // piksel: mayda qo‘lyozma o‘qiladigan, so‘rov esa yengil bo‘ladigan o‘lcham
/* Fayl yoki tayyor varaqdan kichraytirilgan varaq (canvas). turn: soat mili bo‘yicha 90 gradusga burilsinmi. Yonbosh olingan suratni brauzerning o‘zi to‘g‘rilaydi. */
function photoSheet(image, turn = false) {
  const width = image.naturalWidth || image.width, height = image.naturalHeight || image.height, scale = Math.min(1, PHOTO_SIDE / Math.max(width, height));
  const wide = Math.round(width * scale), high = Math.round(height * scale), paper = h('canvas', {width: turn ? high : wide, height: turn ? wide : high}), pen = paper.getContext('2d');
  pen.fillStyle = '#fff'; pen.fillRect(0, 0, paper.width, paper.height); // shaffof PNG qora bo‘lib qolmasin
  if (turn) { pen.translate(high, 0); pen.rotate(Math.PI / 2); }
  pen.drawImage(image, 0, 0, wide, high);
  return paper;
}
async function photoOpen(file) {
  const address = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = address;
    await image.decode().catch(() => { throw new Error('Surat ochilmadi. Boshqa surat tanlang yoki qayta oling.'); });
    return photoSheet(image);
  } finally { URL.revokeObjectURL(address); }
}
/* Ikki tugma: kamera va galereya. ontake(varaq). */
function photoButtons(ontake, primary = true) {
  const box = h('div.row');
  const choose = camera => {
    const file = h('input', {type: 'file', accept: 'image/*', hidden: true, onchange: async () => { const [chosen] = file.files; file.remove(); if (chosen) try { ontake(await photoOpen(chosen)); } catch (error) { fail(error); } }});
    if (camera) file.setAttribute('capture', 'environment');
    box.append(file); // ba’zi WebView’lar sahifada turmagan maydonning javobini yo‘qotadi
    file.click();
  };
  box.append(h('div.grow', btn('Kamera', () => choose(true), {kind: primary ? 'primary' : '', icon: 'camera', wide: true})), h('div.grow', btn('Galereya', () => choose(false), {icon: 'image', wide: true})));
  return box;
}
