/* Sozlamalar: AI kalitlari, budilnik, takrorlash kunlari, Google akkaunt va o‘rganish. */
'use strict';
const KEY_TEXT = {gemini: 'Asosiy kalit: o‘zbekcha nutqni tushunadi, suhbatlashadi, yozma ishlarni tekshiradi.', groq: 'Zaxira kalit: Gemini’ning kunlik limiti tugaganda ishlaydi.'};
PAGES.settings = {title: 'Sozlamalar', async show(box, ctx, token) {
  const data = await call('settings'), values = data.values;
  const save = (key, value) => { values[key] = value; return call('setting_save', {key, value}).catch(fail); };
  const flag = (text, key, after) => toggle(text, values[key] === '1', async on => { await save(key, on ? '1' : '0'); after && after(); });

  // --- kalitlar
  const keys = data.keys.map(one => {
    const status = h('span.small.' + (one.saved ? 'good' : 'warn'), one.saved ? 'Kalit saqlangan' : 'Kalit yo‘q'), input = h('input', {type: 'password', placeholder: one.saved ? 'Yangi kalit bilan almashtirish' : 'Kalitni shu yerga joylang', autocomplete: 'off'});
    const paint = (text, color) => { status.textContent = text; status.className = 'small ' + color; };
    const store = btn('Saqlash va tekshirish', async () => {
      if (!input.value.trim() && !one.saved) return toast('Avval kalitni joylang.');
      store.disabled = true; paint('Tekshirilmoqda…', 'info');
      try { const model = await call(input.value.trim() ? 'key_save' : 'key_test', {provider: one.id, ...(input.value.trim() ? {value: input.value} : {})}); one.saved = true; input.value = ''; paint(`Ishlayapti: ${model}`, 'good'); toast(`${one.title} kaliti ishlayapti.`, 'good'); } catch (error) { paint('Kalit tekshiruvdan o‘tmadi', 'bad'); fail(error); }
      store.disabled = false;
    }, {kind: 'primary', wide: true});
    return card(h('div.row', h('b.grow', one.title), status), h('p.small.muted', {style: 'margin:4px 0 10px'}, `${KEY_TEXT[one.id] || ''} Google hisobingiz bilan kiring, “Create API key” tugmasini bosing va kalitni nusxalab, shu yerga joylang.`), h('div.stack', btn('Kalit olish', () => openUrl(one.url), {icon: 'external-link', wide: true}), input, store));
  });

  // --- budilnik
  let rows = data.alarms.rows;
  const alarmBox = h('div'), next = h('p.small.muted'), permits = h('div');
  const showNext = text => { next.textContent = text === 'yoqilmagan' ? 'Eslatma yoqilmagan.' : `Keyingi eslatma: ${text}. Ilova yopiq va ekran o‘chiq bo‘lsa ham chaladi.`; };
  const store = async () => { try { const reply = await call('alarms_save', {rows}); rows = reply.rows; showNext(reply.next); await syncAlarm(); } catch (error) { fail(error); } drawAlarms(); };
  const drawAlarms = () => alarmBox.replaceChildren(...rows.map((alarm, index) => h('div', {style: 'background:var(--raised);border-radius:12px;padding:12px;margin-top:10px'},
    h('div.row', h('div.grow', h('input', {type: 'time', value: alarm.time, 'aria-label': 'Vaqt', style: 'font-size:22px;font-weight:700', onchange: event => { if (event.target.value) { alarm.time = event.target.value; store(); } }})), h('div', {style: 'width:58px'}, toggle('', alarm.on, on => { alarm.on = on; store(); })),
      btn('', () => { rows.splice(index, 1); store(); }, {kind: 'ghost danger', icon: 'trash-2', label: 'O‘chirish'})),
    h('div.days.gap', data.days.map((day, number) => h('button' + (alarm.days.includes(number + 1) ? '.on' : ''), {onclick: () => {
      const days = alarm.days.includes(number + 1) ? alarm.days.filter(one => one !== number + 1) : [...alarm.days, number + 1].sort((a, b) => a - b);
      if (!days.length) return toast('Kamida bitta kun qolsin. Kerak bo‘lmasa, eslatmani o‘chiring.');
      alarm.days = days; store();
    }}, day))))));
  const drawPermits = () => {
    if (!window.Native) return;
    const state = JSON.parse(Native.alarmPermits());
    permits.replaceChildren(...[!state.notify && note('Eslatma chiqishi uchun bildirishnomaga ruxsat bering.', 'warn', 'Ruxsat berish', () => Native.askPermit('notify')),
      !state.exact && note('Aniq vaqtda chalishi uchun “Budilnik va eslatmalar” ruxsatini yoqing.', 'warn', 'Ochish', () => Native.askPermit('exact')),
      !state.screen && note('Ekran qulflanganda ham budilnik oynasi chiqishi uchun to‘liq ekranli bildirishnomaga ruxsat bering.', 'warn', 'Ochish', () => Native.askPermit('screen')),
      !state.battery && note('Ayrim telefonlar (Xiaomi, Oppo, Vivo, Huawei) yopiq ilovani to‘xtatib qo‘yadi. Batareya cheklovini olib tashlasangiz, eslatma ishonchli chaladi.', '', 'Cheklovni olib tashlash', () => Native.askPermit('battery'))].filter(Boolean));
  };
  view.resumed = () => alive(token) && drawPermits();
  const alarmTitle = h('h2', 'Eslatma (budilnik)');
  const alarmCard = card(next, permits, alarmBox, h('div.stack.gap', btn('Vaqt qo‘shish', () => { rows.push({time: '19:00', days: [1, 2, 3, 4, 5, 6, 7], on: true}); store(); }, {icon: 'alarm-clock-plus', wide: true}),
    h('p.tiny.muted', 'Ohang'), h('div.row', h('div.grow', pick(data.sounds, values.alarm_sound, async value => { await save('alarm_sound', value); syncAlarm(); listen(); }, 'Ohang')), btn('', () => listen(), {icon: 'volume-2', label: 'Tinglash'})),
    h('p.tiny.muted', '“Keyinroq” tugmasi necha daqiqaga suradi'), pick({5: '5 daqiqa', 10: '10 daqiqa', 15: '15 daqiqa', 30: '30 daqiqa'}, values.alarm_snooze, async value => { await save('alarm_snooze', value); syncAlarm(); }, 'Keyinroq'),
    flag('Bugungi vazifalar bajarilgan bo‘lsa, chalmasin', 'alarm_skip_done', syncAlarm), btn('10 soniyadan keyin sinab ko‘rish', () => { if (!window.Native) return; Native.testAlarm(); toast('Ekranni o‘chirib kuting: 10 soniyadan keyin chaladi.'); }, {icon: 'alarm-clock', wide: true})));
  const listen = () => Sound.play([{url: `/res/assets/sounds/${values.alarm_sound}.wav`, rate: 1}]);

  // --- takrorlash kunlari
  const repeatTitle = h('h2', 'Takrorlash kunlari');
  const daysRow = (key, title) => {
    const input = field({value: values[key], inputmode: 'text', 'aria-label': title, onkeydown: event => { if (event.key === 'Enter') input.blur(); }, onchange: async () => {
      try { values[key] = await call('repeat_save', {setting: key, text: input.value}); toast('Takrorlash jadvali yangi kunlar bo‘yicha qayta hisoblandi.', 'good'); syncAlarm(); } catch (error) { fail(error); }
      input.value = values[key];
    }});
    return [h('p.tiny.muted.gap', title), input];
  };
  const repeatCard = card(h('p.small.muted', 'Dars o‘tilgandan keyin nechanchi kunlari o‘zi qaytishini yozing. Oxirgi kundan keyin dars boshqa so‘ralmaydi.'),
    daysRow('repeat_words', 'Dars va suhbat lug‘ati'), daysRow('repeat_topic', 'Dars mavzusi: savollar va matn'));

  // --- Google
  const cloudTitle = h('h2', 'Google akkaunt va bulutga saqlash'), cloudBox = h('div.card');
  let watcher = 0, drawnStep = null;
  const connect = async (afresh = false) => { try { drawCloud(await call('cloud_connect', {afresh})); } catch (error) { fail(error); } };
  const watch = async () => { // ulash fonda boradi: qadam o‘zgarsa, yo‘riqnoma almashadi
    watcher = 0;
    let state;
    try { state = await call('cloud'); } catch (error) { return fail(error); }
    if (!alive(token)) return state.outcome.text && toast(state.outcome.text, state.outcome.ok ? 'good' : 'bad');
    drawCloud(state);
  };
  onLeave(() => clearTimeout(watcher));
  const file = h('input', {type: 'file', hidden: true, onchange: async () => {
    if (file.files[0]) { try { await call('cloud_client', {text: await file.files[0].text()}); toast('Fayl qabul qilindi. Endi Google sahifasi ochiladi.', 'good'); } catch (error) { fail(error); } }
    file.value = '';
  }});
  const steps = lines => h('ol.steps', lines.map(line => h('li', line)));
  const reopen = text => btn(text, () => call('cloud_page').catch(fail), {icon: 'external-link', wide: true});
  const GUIDE = {
    start: () => [busy('Ulanmoqda…')],
    save: () => [busy('Natijalar Google Drive bilan birlashtirilmoqda…')],
    file: () => [h('h3', 'Ulanish faylini tanlang'), h('p.small.muted', 'Kompyuterda Google’ni ulagan bo‘lsangiz, o‘sha yerdagi fayl kerak, shunda natijalar ikkalasida bir xil bo‘ladi:'),
      steps(['Kompyuterdagi ilovada Sozlamalar → “Ulanish fayli” ni bosib, faylni saqlang.', 'Uni Telegram’da o‘zingizga yuboring.', 'Telefonda o‘sha faylni bosib, “DeutschMaster” ni tanlang. Chiqmasa, faylni saqlab, pastdagi tugma bilan tanlang.']),
      btn('Faylni tanlash', () => file.click(), {kind: 'primary', icon: 'folder-open', wide: true}),
      h('details', h('summary', 'Kompyuterda hali ulamaganman'), steps(['Google sahifasini ochib, shaxsiy Gmail akkauntingiz bilan kiring.', 'Shartlar (Terms of Service) katagini belgilab, “Continue” ni bosing. Qolganiga tegmang.', '“Download JSON” ni bosing, keyin ilovaga qaytib, yuklangan faylni tanlang.']), reopen('Google sahifasini ochish'))],
    sign_in: one => [h('h3', one ? 'Google akkauntingizni tanlang' : 'Google’da ruxsat bering'), steps([one ? 'Ochilgan sahifada Gmail akkauntingizni tanlang.' : 'Akkauntingizni tanlang: fayl qaysi Gmail bilan olingan bo‘lsa, o‘shani.', '“Continue” yoki “Allow” ni bosing. Katakcha chiqsa, belgilang.', 'Keyin ilova o‘zi ochiladi. Ochilmasa, unga qayting.']), one && h('p.small.muted', 'Google “Access blocked” desa, emailingiz hali sinov ro‘yxatida yo‘q: ilova muallifidan qo‘shishni so‘rang.'), reopen('Sahifani qayta ochish')],
    drive: () => [h('h3', 'Google Drive’ni yoqing'), steps(['Ochilgan sahifada “Enable” tugmasini bosing.', 'Ilovaga qayting va 1–2 daqiqa kuting.']), reopen('Sahifani qayta ochish')],
  };
  const keysFlag = state => toggle('AI kalitlarim ham saqlansin, boshqa qurilmada qayta kiritmayman', state.keys, async on => {
    try { const next = await call('cloud_keys_switch', {on}); toast(on ? 'AI kalitlari Drive’ga saqlandi.' : 'AI kalitlari Drive’dan o‘chirildi.', 'good'); if (alive(token)) drawCloud(next); } catch (error) { fail(error); }
  });
  const drawCloud = state => {
    clearTimeout(watcher);
    if (state.notice) { toast(state.notice, 'good'); return reload(); } // kalitlar ro‘yxati ham yangilansin
    watcher = state.step ? setTimeout(watch, 1000) : 0;
    if (state.outcome.text) toast(state.outcome.text, state.outcome.ok ? 'good' : 'bad');
    if (state.step && state.step === drawnStep) return; // yo‘riqnoma o‘zgarmagan
    drawnStep = state.step;
    if (state.step) return cloudBox.replaceChildren(h('div.stack', GUIDE[state.step](state.one_step), state.step !== 'save' && btn('Bekor qilish', () => call('cloud_cancel').catch(fail), {kind: 'ghost', icon: 'x', wide: true})));
    if (!state.signed_in) return cloudBox.replaceChildren(h('p', 'Natijalaringiz Google Drive’ga o‘zi saqlanadi va kompyuterdagi ilova bilan birlashadi. Bepul, karta so‘ralmaydi.'),
      h('p.small.muted.gap', 'Ilova faqat o‘zining yashirin papkasini ko‘radi, Drive’dagi boshqa fayllaringizga kira olmaydi.'),
      h('div.stack.gap', btn('Google bilan kirish', () => connect(), {kind: 'primary', icon: 'log-in', wide: true}), state.has_client && !state.one_step && btn('Yangi fayl bilan ulash', () => connect(true), {kind: 'ghost', icon: 'refresh-cw', wide: true})));
    const status = h('p.small.muted', state.saved ? `Oxirgi saqlash: ${state.saved}` : 'Hali saqlanmagan');
    const store = btn('Hozir saqlash', async () => {
      store.disabled = true; status.textContent = 'Google Drive bilan birlashtirilmoqda…';
      try { const fresh = await call('cloud_save'); toast('Natijalaringiz Google Drive’ga saqlandi.', 'good'); if (alive(token)) drawCloud(fresh); } catch (error) {
        fail(error);
        if (alive(token)) { drawCloud(await call('cloud')); if (error.kind === 'drive_api') cloudBox.append(h('div.gap', btn('Drive API ni yoqish', () => connect(), {icon: 'external-link', wide: true}))); }
      }
    }, {kind: state.outdated ? '' : 'primary', icon: 'cloud-upload', wide: true});
    cloudBox.replaceChildren(...[h('div.row', icon('cloud', 'good', 26), h('div.grow', h('b', state.email || 'Google akkaunt'), status)), h('p.small.muted.gap', 'Budilnik va kitob fayllari saqlanmaydi.'), state.outdated && note('Kirish endi bitta tugma bilan bo‘ladi. Telefon va kompyuter bitta nusxani ko‘rishi uchun bir marta qayta kiring. Natijalaringiz joyida qoladi.', 'warn', 'Qayta kirish', () => connect()), flag('Avtomatik saqlash', 'cloud_auto'), keysFlag(state),
      h('p.tiny.muted', {style: 'margin:0 0 12px'}, 'Kalitlar o‘zingizning Drive’ingizda, faqat ilova ko‘radigan yashirin papkada turadi. O‘chirsangiz, Drive’dagi nusxasi ham o‘chadi.'),
      h('div.stack', store, btn('Akkauntni uzish', async () => { try { drawCloud(await call('cloud_sign_out')); toast('Akkaunt uzildi. Telefondagi natijalar joyida qoladi.', 'good'); } catch (error) { fail(error); } }, {kind: 'danger', icon: 'log-out', wide: true}))].filter(Boolean));
  };

  // --- yangilanish
  const news = updateCard(token);
  const seek = btn('Tekshirish', async () => {
    seek.disabled = true;
    try { if (!(await news.check(true)).version) toast('Sizda eng yangi versiya.', 'good'); } catch (error) { fail(error); }
    seek.disabled = false;
  }, {icon: 'refresh-cw'});

  if (!put(token, h('h2', {style: 'margin-top:4px'}, 'Bepul AI kalitlari'), keys, alarmTitle, alarmCard, repeatTitle, repeatCard, cloudTitle, cloudBox, file,
    h('h2', 'O‘rganish va ovoz'), card(h('div.stack', h('p.tiny.muted', 'Tushuntirish tili'), pick(data.languages, values.explain_lang, value => save('explain_lang', value), 'Tushuntirish tili'), h('p.tiny.muted', 'AI tanlovi'), pick({auto: 'Avtomatik (tavsiya)', gemini: 'Avval Gemini', groq: 'Avval Groq'}, values.ai_preference, value => save('ai_preference', value), 'AI tanlovi'),
      flag('Mashq va kartochkada javobni ovozda o‘qish', 'speak_cards'), h('p.tiny.muted', 'Ustozlar ovozini tinglab ko‘ring'), h('div.chips', data.tutors.map(one => h('button.chip.small', {onclick: () => Sound.play(call('say_tutor', {tutor: one.id, segments: [{lang: 'uz', text: `Salom, men ${one.name}. Birga nemischa gaplashamiz!`}, {lang: 'de', text: 'Hallo! Schön, dass du da bist.'}]}))}, one.name))))),
    h('h2', 'Ilova versiyasi'), news, card(h('div.row', h('span.grow.small.muted', `DeutschMaster AI ${data.version}, Android`), seek), flag('Yangi versiyani o‘zi tekshirsin va bosh sahifada aytsin', 'update_auto')))) return;
  drawAlarms(); showNext(data.alarms.next); drawPermits(); drawCloud(data.cloud);
  if (ctx.section === 'alarm') alarmTitle.scrollIntoView();
  if (ctx.section === 'repeat') repeatTitle.scrollIntoView();
  if (ctx.section === 'google') cloudTitle.scrollIntoView();
}};
