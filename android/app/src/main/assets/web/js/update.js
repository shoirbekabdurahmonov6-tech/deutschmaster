/* Yangi versiya xabari: bosh sahifada va sozlamalarda. Yuklash fonda boradi, tayyor bo‘lgach Android’ning o‘rnatish oynasi ochiladi. */
'use strict';
const install = file => { const problem = window.Native ? Native.installUpdate(file) : `Tayyor: ${file}`; if (problem) toast(problem, window.Native ? 'bad' : 'good'); };
/* Bo‘sh joy qaytaradi: yangi versiya topilsa, xabar o‘sha yerda chiqadi. */
function updateCard(token) {
  const box = h('div');
  let timer = 0, waiting = false;
  onLeave(() => clearTimeout(timer));
  const act = method => async () => { try { draw(await call(method)); } catch (error) { fail(error); } };
  const load = async () => { waiting = true; await act('update_load')(); };
  const draw = state => {
    clearTimeout(timer);
    if (!alive(token)) return;
    if (state.error) toast(state.error, 'bad');
    if (!state.version) return box.replaceChildren();
    if (state.step === 'load') timer = setTimeout(act('update_state'), 700);
    if (state.step === 'ready' && waiting && !document.hidden) { waiting = false; install(state.file); }
    box.replaceChildren(card(h('div.row.top', icon('refresh-cw', 'accent', 26), h('div.grow', h('b', `Yangi versiya keldi: ${state.version}`),
      h('p.small.muted', state.step === 'ready' ? 'Yuklandi. Android so‘rasa, shu ilovadan o‘rnatishga ruxsat bering.' : `Sizda ${state.now}. Natijalaringiz joyida qoladi.`),
      state.step !== 'ready' && state.notes.length > 0 && h('ul.small', {style: 'margin:8px 0 0;padding-left:18px'}, state.notes.map(line => h('li', line))))),
    h('div.gap', state.step === 'load'
      ? [bar(state.percent / 100), h('div.row', {style: 'margin-top:8px'}, h('span.small.muted.grow', `Yuklanmoqda: ${state.percent}%`), btn('Bekor qilish', act('update_cancel'), {kind: 'ghost'}))]
      : state.step === 'ready' ? btn('O‘rnatish', () => install(state.file), {kind: 'primary', icon: 'arrow-right', wide: true})
        : btn(state.size ? `Yangilash (${state.size} MB)` : 'Yangilash', load, {kind: 'primary', icon: 'refresh-cw', wide: true}))));
  };
  box.check = async force => { const state = await call('update_check', {force}); draw(state); return state; };
  box.check(false).catch(() => {}); // indamay: internet bo‘lmasligi mumkin
  return box;
}
