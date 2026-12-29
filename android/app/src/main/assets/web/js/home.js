/* Bosh sahifa: hozirgi vazifa, bugungi reja, yo‘l xaritasi va yaqin takrorlar. Tanlovni core/plan.py qiladi. */
'use strict';
PAGES.home = {title: 'DeutschMaster AI', async show(box, ctx, token) {
  const data = await call('home');
  if (data.notice) toast(data.notice, 'good');
  const clock = h('div.clock');
  const tick = () => { const now = new Date(); clock.textContent = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`; };
  tick();
  const {now, stats, road} = data, all = !now;
  const start = now
    ? h('div.card.now', h('div.row', icon(now.icon, 'accent'), h('b.small.accent.grow', `Hozir: ${data.groups.find(group => group.id === now.group).title.toLowerCase()}`), h('span.tiny.muted', `${now.minutes} daqiqa`)),
      h('h3', {style: 'margin-top:8px'}, now.title), h('p.small.muted', now.note),
      h('div.row.gap', h('div.grow', btn(now.started ? 'Davom etish' : 'Boshlash', () => openTask(now), {kind: 'primary', icon: 'arrow-right', wide: true})),
        data.can_wait && btn('Keyinroq', async () => { try { await call('task_later', {id: now.id}); reload(); } catch (error) { fail(error); } }, {kind: 'ghost'})))
    : card(h('h3.good', 'Bugungi reja bajarildi!'), h('p.small.muted', data.tomorrow), data.more > 0 && h('div.gap', btn('Yana o‘rganish', () => go('lesson', {number: data.more}), {icon: 'arrow-right', wide: true})));
  const row = task => h('button.tile.flat' + (now && task.id === now.id ? '.now' : ''), {onclick: () => openTask(task)}, icon(task.finished ? 'circle-check' : task.icon, task.finished ? 'good' : now && task.id === now.id ? 'accent' : 'muted', 22),
    h('span.grow', h('b' + (task.finished ? '.muted' : ''), task.title), h('small', task.note)), task.goal > 1 && !task.finished && h('span.small.muted', `${task.done}/${task.goal}`));
  if (!put(token,
    h('div.row', {style: 'margin:4px 4px 14px;gap:16px'}, clock, h('div.grow', h('b', data.date), h('p.small.muted', data.german_date))),
    updateCard(token),
    start,
    h('button.tile', {onclick: () => go('settings', {section: 'alarm'})}, icon('alarm-clock', 'accent', 22), h('span.grow', `Eslatma: ${data.alarm}`), icon('arrow-right', 'faint', 18)),
    !data.has_key && note('AI bo‘limlari ishlashi uchun bepul kalit kiriting. Darslar, kartochkalar va o‘yinlar kalitsiz ham ochiladi.', 'warn', 'Kalit kiritish', () => go('settings')),
    !data.signed_in && h('button.tile', {onclick: () => go('settings', {section: 'google'})}, icon('log-in', 'accent', 22), h('span.grow', h('b', 'Google bilan kirish'),
      h('small', stats.learned || stats.streak ? 'Natijalaringiz saqlanadi va kompyuter bilan birlashadi' : 'Kompyuterda ham o‘qiganmisiz? Natijalaringiz shu yerga keladi')), icon('arrow-right', 'faint', 18)),
    card(h('div.row', h('h3.grow', 'Bugungi reja'), h('b.' + (all ? 'good' : 'accent'), `${data.done} / ${data.total}`)), h('div', {style: 'margin:8px 0 4px'}, bar(data.done / Math.max(1, data.total), all ? 'good' : '')),
      data.groups.filter(group => group.tasks.length).map(group => [h('p.tiny.muted', {style: 'margin:12px 0 6px'}, group.title), ...group.tasks.map(row)])),
    road && h('h2', 'Yo‘l xaritasi'),
    road && card(h('div.road', road.lessons.map(one => h('button.stop.' + one.state, {disabled: one.state === 'locked', onclick: () => go('lesson', {number: one.number})}, one.number))),
      road.exam && h('button.stop.exam.' + (road.exam.ready ? 'now' : 'locked'), {disabled: !road.exam.ready, onclick: () => go('checkpoint', {level: road.exam.level, number: road.exam.number})}, 'Oraliq imtihon'),
      h('p.small.muted.gap', road.text), btn('Hammasini ko‘rish', () => openTab('course'), {kind: 'ghost', icon: 'route', wide: true})),
    data.coming.length > 0 && h('h2', 'Yaqin kunlarda takrorlanadi'),
    data.coming.length > 0 && card(data.coming.map(comingRow), btn('To‘liq jadval', () => go('vocabulary', {tab: 'plan'}), {kind: 'ghost', icon: 'calendar-days', wide: true})),
    h('div.facts',
      h('button', {onclick: () => openTab('course')}, icon('flame', 'accent', 24), h('b', stats.streak ? `${stats.streak} kun` : 'Boshlang'), h('small', 'Ketma-ket')),
      h('button', {onclick: () => go('vocabulary', {tab: 'list'})}, icon('book-open', 'info', 24), h('b', `${stats.learned} / ${stats.total}`), h('small', 'O‘tilgan so‘z')),
      h('button', {onclick: () => go('vocabulary', {tab: 'mistakes'})}, icon('bookmark-x', 'bad', 24), h('b', `${stats.mistakes} ta`), h('small', 'Xatolar banki'))),
    data.results.length > 0 && h('h2', 'Oxirgi natijalar'),
    data.results.length > 0 && card(data.results.map(one => h('div.row', {style: 'padding:6px 0'}, h('span.grow.small', `${one.kind}: ${one.title}`), h('span.tiny.faint', one.when), one.own ? h('b.small.good', 'O‘qildi') : h('b.small.' + tone(one.score), `${one.score}`)))),
  )) return;
  const day = new Date().getDate();
  const timer = setInterval(() => { tick(); if (new Date().getDate() !== day) reload(); }, 5000); // yarim tunda yangi kunning rejasi chiqadi
  onLeave(() => clearInterval(timer));
  syncAlarm();
}};
const comingRow = one => h('div.row.top', {style: 'padding:4px 0'}, h('b.small.accent', {style: 'width:92px;flex:none'}, one.day), h('span.small.grow', one.text));
