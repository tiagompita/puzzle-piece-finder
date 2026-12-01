(() => {
  document.querySelector('#app').classList.add('compacto');
  const mk = (tag, id, cls, ico, lab) => { const b = document.createElement(tag); b.id = id; b.className = cls; b.type = 'button'; b.setAttribute('aria-label', lab);
    const s = document.createElement('span'); s.className = 'ico i-' + ico; b.append(s); return b; };
  document.querySelector('#search').prepend(mk('button', 'lupa-tel', 'icon-btn', 'search', 'Procurar'));
  document.querySelector('#hist-btn').before(mk('button', 'vista-tel', 'icon-btn', 'layout-dashboard', 'Grupos soltos'));
  document.querySelector('#board-wrap').append(mk('button', 'lg-tel', 'icon-btn', 'eye', 'Mostrar a legenda'));
  const c = document.querySelector('#tab-montar .card');
  const m = mk('button', 'b-mais-cartao', 'icon-btn', 'chevron-up', 'Mais sobre esta peça'); c.append(m);
})();
