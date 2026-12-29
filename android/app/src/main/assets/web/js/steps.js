/* Dars va suhbat mavzusi uchun umumiy: bosqichlar ro‘yxati, video kartochkasi, konspekt va so‘zlarni yodlash bosqichi. */
'use strict';
const stepTiles = (data, open, tail = () => null) => data.steps.map(step => h('button.tile' + (step.id === data.next && !data.finished ? '.now' : ''), {onclick: () => open(step.id)},
  icon(step.done ? 'circle-check' : step.icon, step.done ? 'good' : 'muted', 22), h('span.grow', step.title), tail(step)));

/* videos: birinchisi asosiy, qolgani bitta qatordan. */
function videoCards(videos) {
  const [first, ...others] = videos;
  const image = h('img.thumb', {src: `https://i.ytimg.com/vi/${first.id}/mqdefault.jpg`, alt: '', onclick: () => openUrl(first.url), onerror: () => image.remove()});
  return [card(image, h('h3', first.title), h('p.small.muted', `${first.note} YouTube’da ochiladi. Ko‘rib bo‘lgach, shu yerga qaytib davom eting.`),
    h('div.gap', btn('Videoni ochish', () => openUrl(first.url), {kind: 'primary', icon: 'play', wide: true}))),
  ...others.map(one => h('button.tile', {onclick: () => openUrl(one.url)}, icon('square-play', 'bad', 24), h('span.grow', h('b', one.title), h('small', one.note)), icon('external-link', 'faint', 18)))];
}
/* Konspekt sahifadan chiqilganda o‘zi saqlanadi. owner.notes yangilanib turadi. */
function notesBox(owner, video) {
  const notes = area(5, {value: owner.notes, placeholder: 'Muhim joylarini yozib boring'});
  onLeave(() => {
    if (notes.value === owner.notes) return;
    owner.notes = notes.value;
    call('save_notes', {url: video.url, notes: notes.value, title: video.title, topic: owner.topic, level: owner.level}).catch(fail);
  });
  return [h('h2', 'Konspekt (o‘zi saqlanadi)'), notes];
}
/* Mavzu lug‘ati, o‘zingiz qo‘shgan so‘zlar va ularni birga kartochkada yodlash. spot: own.js dagi joy. finish(ball) bosqichni saqlaydi, days: so‘zlar qaysi kunlari qaytishi. */
function wordsStep(spot, title, days, finish, following, onward) {
  let words = [];
  root().append(topicWords(spot, data => { words = [...data.course, ...data.mine]; }));
  const learn = async () => { if (words.length) return cards(); if (await finish(100)) onward(); };
  const cards = () => runCards(words, title, async results => {
    const right = Object.values(results).filter(Boolean).length;
    await finish(Math.round(right / Math.max(1, words.length) * 100));
    cardsResult(results, words, [[following, 'arrow-right', onward], ['Yana bir marta', 'rotate-ccw', learn]], `Bu so‘zlar o‘zi qaytadi: ${days}.`);
  }, 'lesson');
  dock(h('div.stack', btn('Kartochka bilan yodlash', learn, {kind: 'primary', icon: 'layers', wide: true}), btn('Bilaman, o‘tkazib yuborish', async () => { if (await finish(100)) onward(); }, {kind: 'ghost', wide: true})));
}
