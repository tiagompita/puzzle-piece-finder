'use strict';
/* Debugger da face sem sombra: página local. Os parâmetros vivem aqui e seguem em cada pedido; o servidor não guarda
   estado de sessão além da cache das etapas (por sessão e peça). */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
function el(tag, attrs, ...filhos) {
	const e = document.createElement(tag);
	for (const [k, v] of Object.entries(attrs || {})) {
		if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v;
		else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
	}
	for (const f of filhos.flat()) if (f != null) e.append(f);
	return e;
}
const SESSAO = sessionStorage.getItem('fd-sessao') || (() => { const s = Math.random().toString(36).slice(2, 12); sessionStorage.setItem('fd-sessao', s); return s; })();
const ITEM_INICIAL = 'f:lote02_20261217_194301_lote_2_p1:4';
const DPR = () => window.devicePixelRatio || 1;
const E = {
	idx: null, spec: [], ini: {}, params: {}, item: null, peca: null, img: null, face: null, medidas: null, formas: null, motivos: [],
	camadas: null, insp: null, par: null, marc: null, V: { cx: 0, cy: 0, z: 1 }, modo: 'lado', ab: 'depois', semLinhas: false,
	liga: {}, favs: [], undo: [], redo: [], antesArrasto: null, geracao: 0, seq: 0, emVoo: false, pendente: false, querFinal: false,
	tEvento: null, tempos: [], descartadas: 0, abort: null, guardado: null, aba: 'marc', lote: null, ordenar: ['perda_mm2', -1], pronto: false, calculos: 0,
	locais: [], locaisPor: {}, ferramenta: 'ver', raio: .8, forca: .06, traco: null,
	trocos: null, trocosPor: {}, troco: null, trocoAntes: null, trocosG: 0, trocoRaio: 1.05,
};
window.fd = E;

const CAMADAS = [
	['g', 'Resultado'],
	['face', 'Face: antes (branco) e depois (vermelho)', true, '#ff3b3b'],
	['diferenca', 'Ganho (verde) e perda (magenta) face à referência', true, '#3ddc84'],
	['indice', 'Índice (o recorte com sombra, não muda)', false, '#4aa3ff'],
	['manual', 'A tua pintura (aresta manual)', true, '#ffe14a'],
	['erro_manual', 'Erro comprovado: peça comida (laranja) e sobra (azul) contra a tua pintura', false, '#ff9f1c'],
	['marcacao', 'Caixas das tuas marcações', true, '#ffffff'],
	['par', 'A mesma peça no outro papel, alinhada (botão «Outro papel»)', true, '#22d3ee'],
	['locais', 'Ajustes locais: mais peça (verde) e menos peça (magenta)', true, '#4ade80'],
	['g', 'Etapas do cálculo'],
	['semente', 'Semente (de onde parte)', false, '#b0b0b0'],
	['face_sombra', 'Face prevista só pelo deslocamento da sombra', false, '#7dd3fc'],
	['probabilidade', 'Probabilidade de ser peça (mapa na faixa)', false, '#a78bfa'],
	['limiar', 'Contorno no limiar da probabilidade', false, '#fb923c'],
	['protegida', 'Depois da proteção da tinta', false, '#f472b6'],
	['protecao', 'Onde a proteção da tinta empurrou', false, '#f9a8d4'],
	['reparada', 'Depois do reparo geométrico', false, '#c084fc'],
	['reparos', 'Sítios reparados', false, '#e879f9'],
	['ganhos', 'Manchas de tinta: aceites (verde) e rejeitadas (vermelho)', false, '#86efac'],
	['papel', 'Papel removido', false, '#d6a35c'],
	['obstaculos', 'Obstáculos: outras peças', false, '#60a5fa'],
	['limite_contacto', 'Limite de contacto', false, '#e5e7eb'],
];
const DE_ANALISE = new Set(['semente', 'face_sombra', 'probabilidade', 'limiar', 'protegida', 'protecao', 'reparada', 'reparos', 'ganhos', 'papel', 'obstaculos', 'limite_contacto']);
const COR = Object.fromEntries(CAMADAS.filter(c => c[0] !== 'g').map(c => [c[0], c[3]]));
const COR_TERMO = { canto: '#fde047', tinta: '#f472b6', orla: '#38bdf8', ponta: '#a3e635', plano: '#fb923c' };

/* ---------------------------------------------------------------- utilitários */
const casas = p => Math.min(4, (String(p.passo).split('.')[1] || '').length);
const pt = (v, n = 2) => v == null || !isFinite(v) ? '—' : Number(v).toFixed(n).replace('.', ',');
const sinal = (v, n = 2) => (v > 0 ? '+' : v < 0 ? '−' : '') + pt(Math.abs(v), n);
function lerNumero(txt) {
	const s = String(txt).trim().replace(/\s/g, '').replace(',', '.');
	return /^[+-]?(\d+\.?\d*|\.\d+)$/.test(s) ? Number(s) : NaN;
}
function aviso(txt, erro = false) {
	const a = $('#aviso'); a.textContent = txt || ''; a.title = txt || ''; a.classList.toggle('erro', !!erro);
	clearTimeout(aviso.t); if (txt) aviso.t = setTimeout(() => { a.textContent = ''; }, erro ? 12000 : 6000);
}
async function api(url, corpo, sinalAbort) {
	const r = await fetch(url, corpo === undefined ? { signal: sinalAbort } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo), signal: sinalAbort });
	if (!r.ok) {
		let d = r.statusText;
		try { const j = await r.json(); d = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch (_) { /* sem corpo */ }
		const e = new Error(d); e.status = r.status; throw e;
	}
	return r;
}
const apiJ = async (url, corpo, s) => (await api(url, corpo, s)).json();
function rotuloItem(item) {
	const p = item.split(':');
	if (p[0] === 'a') return p[1] + ' (aresta pintada)';
	const f = E.idx.folhas.find(f => f.chave === p[1]);
	return f ? `Saco ${f.saco} · folha ${f.folha} · ${f.papel} · n.º ${p[2]}` : item;
}
const alterados = (params = E.params) => Object.fromEntries(Object.entries(params).filter(([k, v]) => v !== E.ini[k]));
const iguais = (a, b) => E.spec.every(p => a[p.nome] === b[p.nome]);
/* Um estado do histórico: os valores e os ajustes locais da peça aberta (os ajustes são só dessa peça). */
const estado = () => ({ p: { ...E.params }, l: E.locais.slice(), item: E.item });
const mesmoEstado = (a, b) => iguais(a.p, b.p) && (a.item !== b.item || JSON.stringify(a.l) === JSON.stringify(b.l));

/* ---------------------------------------------------------------- sessão */
function guardarSessao() {
	if (E.item) { if (E.locais.length) E.locaisPor[E.item] = E.locais; else delete E.locaisPor[E.item]; }
	const s = JSON.stringify({ item: E.item, alterados: alterados(), modo: E.modo, liga: E.liga, V: E.V, marc: E.marc && E.marc.id, codigo: E.idx.codigo.assinatura, guardado: E.guardado,
		locais: E.locaisPor, raio: E.raio, forca: E.forca });
	sessionStorage.setItem('fd', s); localStorage.setItem('fd-ultima', s);
}
function lerSessao() {
	try {
		const s = JSON.parse(sessionStorage.getItem('fd') || localStorage.getItem('fd-ultima') || 'null');
		if (!s || typeof s !== 'object') return null;
		return s;
	} catch (_) { return null; }
}

/* ---------------------------------------------------------------- arranque */
async function arrancar() {
	for (;;) {
		let st;
		try { st = await apiJ('/api/estado'); } catch (e) { $('#arranque-passo').textContent = 'sem ligação ao servidor…'; await new Promise(r => setTimeout(r, 1000)); continue; }
		if (st.erro) { $('#arranque-passo').textContent = 'Erro na preparação: ' + st.erro; return; }
		if (st.pronto) break;
		$('#arranque-passo').textContent = `${st.passo} (${Math.round(st.segundos)} s)`;
		await new Promise(r => setTimeout(r, 700));
	}
	E.idx = await apiJ('/api/indice');
	E.spec = E.idx.parametros;
	for (const p of E.spec) E.ini[p.nome] = p.inicial;
	E.params = { ...E.ini };
	for (const c of CAMADAS) if (c[0] !== 'g') E.liga[c[0]] = c[2];
	try { E.favs = JSON.parse(localStorage.getItem('fd-favs') || '[]').filter(x => typeof x === 'string'); } catch (_) { E.favs = []; }
	const s = lerSessao();
	let item = ITEM_INICIAL, vista = null;
	if (s) {
		if (s.codigo && s.codigo !== E.idx.codigo.assinatura) aviso('O código da face mudou desde a última sessão: os resultados podem ser outros.');
		for (const [k, v] of Object.entries(s.alterados || {})) {
			const p = E.spec.find(p => p.nome === k);
			if (p && typeof v === 'number' && isFinite(v) && v >= p.min && v <= p.max) E.params[k] = v;
		}
		if (typeof s.item === 'string') item = s.item;
		if (['lado', 'tres', 'ab', 'sobre'].includes(s.modo)) E.modo = s.modo;
		for (const k of Object.keys(E.liga)) if (s.liga && typeof s.liga[k] === 'boolean') E.liga[k] = s.liga[k];
		if (s.V && [s.V.cx, s.V.cy, s.V.z].every(Number.isFinite)) vista = s.V;
		E.marc = E.idx.marcacoes.find(m => m.id === s.marc) || null;
		E.guardado = typeof s.guardado === 'string' ? s.guardado : null;
		if (s.locais && typeof s.locais === 'object') for (const [k, v] of Object.entries(s.locais)) if (Array.isArray(v) && v.every(a => Array.isArray(a) && a.length === 4 && a.every(Number.isFinite))) E.locaisPor[k] = v;
		if (Number.isFinite(s.raio) && s.raio >= .2 && s.raio <= 3) E.raio = s.raio;
		if (Number.isFinite(s.forca) && s.forca > 0 && s.forca <= .3) E.forca = s.forca;
	}
	montarFiltros(); montarCamadas(); montarControlos(); montarPaineis(); ligarEventos();
	$('#modo').value = E.modo;
	$('#arranque').remove();
	E.pronto = true;
	try { await abrir(item, { vista }); } catch (e) { await abrir(ITEM_INICIAL, {}); }
	if (E.guardado) apiJ('/api/experiencias/' + encodeURIComponent(E.guardado)).then(x => { E.guardadoParams = x.parametros; E.guardadoLocais = x.locais || []; sincronizar(); }).catch(() => { E.guardado = null; });
	listarExperiencias(); vigiarEstado();
}
async function vigiarEstado() {   // um teste a correr noutra aba, e as referências ainda em preparação
	try {
		const st = await apiJ('/api/estado');
		E.refsProntas = st.referencias >= E.idx.folhas.length;
		if (st.lote && !E.lote) seguirLote(st.lote.id);
		if (!E.refsProntas || !st.validacao_pronta) setTimeout(vigiarEstado, 3000);
	} catch (_) { setTimeout(vigiarEstado, 3000); }
}

/* ---------------------------------------------------------------- navegação */
function montarFiltros() {
	const sacos = [...new Set(E.idx.folhas.map(f => f.saco))].sort((a, b) => a - b);
	$('#f-saco').replaceChildren(el('option', { value: '', text: 'todos' }), ...sacos.map(s => el('option', { value: s, text: s })));
	atualizarFolhas();
}
function folhasFiltradas() {
	const s = $('#f-saco').value, p = $('#f-papel').value;
	return E.idx.folhas.filter(f => (!s || String(f.saco) === s) && (!p || f.papel === p));
}
function atualizarFolhas(chave) {
	const fs = folhasFiltradas(), sel = $('#f-folha'), antes = chave || sel.value;
	sel.replaceChildren(...fs.map(f => el('option', { value: f.chave, text: `saco ${f.saco} · folha ${f.folha} · ${f.papel} (${f.pecas.length})` })));
	if (fs.some(f => f.chave === antes)) sel.value = antes;
	if (E.aba === 'pecas') listar();
}
function ordem() {
	if (E.item && E.item.startsWith('a:')) return E.idx.arestas.map(a => a.item);
	return E.idx.folhas.flatMap(f => f.pecas.map(p => `f:${f.chave}:${p.n}`));
}
function vizinho(d) {
	const o = ordem(), i = o.indexOf(E.item);
	if (i >= 0) abrir(o[(i + d + o.length) % o.length], {});
}
function listar() {
	const L = $('#lista'), atual = E.item;
	$$('#abas button').forEach(b => b.classList.toggle('ativa', b.dataset.aba === E.aba));
	if (E.aba === 'marc') {
		L.replaceChildren(...E.idx.marcacoes.map(m => el('button', { class: 'item' + (E.marc && E.marc.id === m.id ? ' atual' : ''), 'data-marc': m.id, onclick: () => abrir(m.item, { marc: m }) },
			el('span', { class: m.prioritaria ? 'pri' : '', text: `${m.prioritaria ? '★ ' : ''}${m.id} · ${rotuloItem(m.item)}${m.verificada ? '' : ' (não confirmada)'}` }),
			el('small', { text: m.observacao }))));
	} else if (E.aba === 'pecas') {
		const f = E.idx.folhas.find(f => f.chave === $('#f-folha').value);
		L.replaceChildren(el('div', { class: 'grelha' }, ...(f ? f.pecas : []).map(p => el('button', {
			class: (p.aresta ? 'aresta ' : '') + (p.contacto ? 'contacto ' : '') + (`f:${f.chave}:${p.n}` === atual ? 'ativa' : ''), text: p.n,
			title: (p.aresta ? 'tem pintura tua · ' : '') + (p.contacto ? 'encostada a outra · ' : '') + (p.grupo ? 'grupo (sem face)' : ''), onclick: () => abrir(`f:${f.chave}:${p.n}`, {}) }))),
			el('p', { class: 'fraco', style: 'padding:0 10px', text: 'Contorno amarelo: tem pintura tua. Itálico: encostada a outra peça.' }));
	} else if (E.aba === 'arestas') {
		L.replaceChildren(el('p', { class: 'fraco', style: 'padding:6px 10px;margin:0', text: 'As tuas 133 arestas pintadas, cada uma vista por um modelo treinado sem a folha dela (fora do treino).' }),
			...E.idx.arestas.map(a => el('button', { class: 'item' + (a.item === atual ? ' atual' : ''), onclick: () => abrir(a.item, {}) }, `${a.pid} · ${a.folha.replace(/_20\d{6}_\d{6}/, '')} n.º ${a.n ?? '—'}`)));
	} else {
		L.replaceChildren(...(E.favs.length ? E.favs.map(i => el('button', { class: 'item' + (i === atual ? ' atual' : ''), onclick: () => abrir(i, {}) }, '★ ' + rotuloItem(i)))
			: [el('p', { class: 'fraco', style: 'padding:10px', text: 'Sem favoritas. Usa ☆ (ou a tecla F) na peça aberta.' })]));
	}
	const a = $('.atual', L); if (a) a.scrollIntoView({ block: 'nearest' });
}
function favorita() {
	const i = E.favs.indexOf(E.item);
	if (i >= 0) E.favs.splice(i, 1); else E.favs.push(E.item);
	localStorage.setItem('fd-favs', JSON.stringify(E.favs));
	$('#b-fav').textContent = E.favs.includes(E.item) ? '★' : '☆';
	if (E.aba === 'favs') listar();
}

async function abrir(item, { marc = null, vista = null }) {
	const g = ++E.geracao;
	if (E.abort) E.abort.abort();
	E.abort = new AbortController();
	E.emVoo = false; E.pendente = false; E.querFinal = false; E.tEvento = null;
	const sinalA = E.abort.signal;
	let peca;
	try { peca = await apiJ('/api/peca?item=' + encodeURIComponent(item), undefined, sinalA); } catch (e) {
		if (e.name === 'AbortError' || g !== E.geracao) return;
		aviso('Não consegui abrir essa peça: ' + e.message, true); throw e;
	}
	if (g !== E.geracao) return;
	if (E.item && E.item !== item) { if (E.locais.length) E.locaisPor[E.item] = E.locais; else delete E.locaisPor[E.item]; }
	if (E.item !== item) { E.locais = (E.locaisPor[item] || []).slice(); E.trocos = null; E.troco = null; }
	Object.assign(E, { item, peca, face: peca.referencia.face, motivos: peca.referencia.motivos, medidas: null, formas: null, camadas: null, insp: null, par: null, img: null });
	E.marc = marc || (E.marc && E.marc.item === item ? E.marc : null);
	const [x, y, w, h] = peca.janela;
	if (vista) E.V = { ...vista }; else if (E.marc) verZona(false); else ajustar([x, y, w, h]);
	$('#peca-titulo').textContent = rotuloItem(item) + (peca.pid && peca.tipo === 'f' ? ` · ${peca.pid}` : '');
	$('#b-fav').textContent = E.favs.includes(item) ? '★' : '☆';
	$('#b-zona').disabled = !E.marc; $('#b-par').disabled = peca.tipo !== 'f';
	if (peca.tipo === 'f') {
		const f = E.idx.folhas.find(f => f.chave === peca.folha.chave);
		if (f && !folhasFiltradas().includes(f)) { $('#f-saco').value = ''; $('#f-papel').value = ''; }
		atualizarFolhas(peca.folha.chave); $('#f-n').value = peca.n;
	}
	listar(); mostrarMedidas(); mostrarInspetor(); desenhar(); sincronizar();
	$('#b-ajustar').disabled = !peca.manual;
	const m = 70;
	api(`/api/imagem?folha=${encodeURIComponent(peca.folha.chave)}&x=${x - m}&y=${y - m}&w=${w + 2 * m}&h=${h + 2 * m}`, undefined, sinalA).then(async r => {
		const [ox, oy] = r.headers.get('X-Origem').split(',').map(Number);
		const bmp = await createImageBitmap(await r.blob());
		if (g === E.geracao) { E.img = { bmp, x: ox, y: oy }; desenhar(); }
	}).catch(e => { if (e.name !== 'AbortError') aviso('Sem imagem: ' + e.message, true); });
	if (peca.grupo) { aviso('Esta deteção é um grupo de peças: não tem face.'); return; }
	agendar(true, false);
	if (E.ferramenta === 'lado') pedirTrocos();
}

/* ---------------------------------------------------------------- vista */
function tamanhoPainel() { const c = $('.painel canvas'); return c ? [c.clientWidth, c.clientHeight] : [600, 500]; }
function ajustar([x, y, w, h]) {
	const [W, H] = tamanhoPainel();
	E.V = { cx: x + w / 2, cy: y + h / 2, z: Math.max(.2, Math.min(W / w, H / h) * .94) };
}
function verZona(redesenhar = true) {
	if (!E.marc) return;
	const [x, y, w, h] = E.marc.xywh, c = Math.max(45, w, h);   // contexto à volta da caixa
	ajustar([x - c, y - c, w + 2 * c, h + 2 * c]);
	if (redesenhar) { desenhar(); guardarSessao(); }
}
function montarPaineis() {
	const tipos = { lado: ['antes', 'depois'], tres: ['scan', 'antes', 'depois'], ab: ['ab'], sobre: ['sobre'] }[E.modo];
	const nomes = { scan: 'Scan', antes: 'Antes: referência', depois: 'Depois: experiência', ab: '', sobre: 'Antes (branco) e depois (vermelho)' };
	$('#paineis').replaceChildren(...tipos.map(t => el('div', { class: 'painel', 'data-tipo': t }, el('div', { class: 'rotulo', text: nomes[t] }), el('canvas', {}))));
	$$('.painel canvas').forEach(ligarCanvas);
	$('#b-ab').hidden = E.modo !== 'ab';
	dimensionar();
}
function dimensionar() {
	const d = DPR();
	for (const c of $$('.painel canvas')) { c.width = Math.max(1, Math.round(c.clientWidth * d)); c.height = Math.max(1, Math.round(c.clientHeight * d)); }
	desenhar();
}
function ligarCanvas(c) {
	let arrasto = null;
	const pos = ev => { const r = c.getBoundingClientRect(); return [ev.clientX - r.left, ev.clientY - r.top, r.width, r.height]; };
	const scan = ev => { const [mx, my, W, H] = pos(ev); return [(mx - W / 2) / E.V.z + E.V.cx, (my - H / 2) / E.V.z + E.V.cy]; };
	c.addEventListener('wheel', ev => {
		ev.preventDefault();
		const [sx, sy] = scan(ev), [mx, my, W, H] = pos(ev);
		const z = Math.max(.2, Math.min(80, E.V.z * Math.exp(-ev.deltaY * .0015)));
		E.V = { z, cx: sx - (mx - W / 2) / z, cy: sy - (my - H / 2) / z };
		desenhar(); clearTimeout(ligarCanvas.t); ligarCanvas.t = setTimeout(guardarSessao, 300);
	}, { passive: false });
	c.addEventListener('pointerdown', ev => {
		const pincel = (E.ferramenta === 'mais' || E.ferramenta === 'menos') && ev.button === 0 && !ev.ctrlKey && !ev.metaKey && E.peca && !E.peca.grupo;
		if (pincel) { c.setPointerCapture(ev.pointerId); iniciarTraco(ev.altKey ? (E.ferramenta === 'mais' ? 'menos' : 'mais') : E.ferramenta); pincelar(...scan(ev)); return; }
		if (ev.button === 0 || ev.button === 1) { arrasto = { x: ev.clientX, y: ev.clientY, cx: E.V.cx, cy: E.V.cy, moveu: false }; c.setPointerCapture(ev.pointerId); }
	});
	c.addEventListener('pointermove', ev => {
		const [sx, sy] = scan(ev);
		$('#cursor').textContent = `x ${pt(sx, 1)} · y ${pt(sy, 1)} px do scan · zoom ${pt(E.V.z, 1)}×`;
		E.rato = [sx, sy, c];
		if (E.ferramenta === 'mais' || E.ferramenta === 'menos') desenhar();
		if (E.traco) { pincelar(sx, sy); return; }
		if (!arrasto) return;
		const dx = ev.clientX - arrasto.x, dy = ev.clientY - arrasto.y;
		if (Math.hypot(dx, dy) > 4) arrasto.moveu = true;
		if (arrasto.moveu) { E.V.cx = arrasto.cx - dx / E.V.z; E.V.cy = arrasto.cy - dy / E.V.z; desenhar(); }
	});
	c.addEventListener('pointerup', ev => {
		if (E.traco) { acabarTraco(); return; }
		if (!arrasto) return;
		const a = arrasto; arrasto = null;
		if (a.moveu) guardarSessao(); else if (E.ferramenta === 'lado') escolherTroco(...scan(ev)); else inspecionar(...scan(ev));
	});
	c.addEventListener('pointercancel', () => { arrasto = null; if (E.traco) acabarTraco(); });
	c.addEventListener('pointerleave', () => { if (E.rato && E.rato[2] === c) { E.rato = null; desenhar(); } });
	c.addEventListener('dblclick', () => { if (E.peca) { ajustar(E.peca.janela); desenhar(); guardarSessao(); } });
}

/* ---------------------------------------------------------------- desenho */
function caminho(ctx, pts, T, aberto = false) {
	ctx.beginPath();
	for (let i = 0; i < pts.length; i++) { const [x, y] = T(pts[i][0], pts[i][1]); if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); }
	if (!aberto) ctx.closePath();
}
function linha(ctx, pts, T, cor, larg = 1.25, traco, aberto = false) {
	if (!pts || pts.length < 2) return;
	caminho(ctx, pts, T, aberto); ctx.strokeStyle = cor; ctx.lineWidth = larg; ctx.setLineDash(traco || []); ctx.lineJoin = 'round'; ctx.stroke(); ctx.setLineDash([]);
}
function menos(ctx, tmp, A, B, T, cor) {   // a zona de A que não está em B, preenchida
	if (!A || !B) return;
	const d = DPR(), t = tmp.getContext('2d');
	t.setTransform(1, 0, 0, 1, 0, 0); t.globalCompositeOperation = 'source-over'; t.clearRect(0, 0, tmp.width, tmp.height); t.setTransform(d, 0, 0, d, 0, 0);
	t.fillStyle = cor; caminho(t, A, T); t.fill();
	t.globalCompositeOperation = 'destination-out'; caminho(t, B, T); t.fill();
	ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = .62; ctx.drawImage(tmp, 0, 0); ctx.restore();
}
const _imgs = new Map();
function imagemDe(url) {
	if (!_imgs.has(url)) { const i = new Image(); i.onload = desenhar; i.src = url; _imgs.set(url, i); if (_imgs.size > 6) _imgs.delete(_imgs.keys().next().value); }
	return _imgs.get(url);
}
function desenhar() {
	if (desenhar.pedido) return;
	desenhar.pedido = requestAnimationFrame(() => { desenhar.pedido = 0; for (const p of $$('.painel')) desenharPainel(p); if (desenhar.depois) { const f = desenhar.depois; desenhar.depois = null; f(); } });
}
function desenharPainel(painel) {
	const c = $('canvas', painel), ctx = c.getContext('2d'), d = DPR(), W = c.width / d, H = c.height / d, V = E.V;
	let tipo = painel.dataset.tipo;
	if (tipo === 'ab') { tipo = E.ab; $('.rotulo', painel).textContent = tipo === 'antes' ? 'A · Antes: referência' : 'B · Depois: experiência'; }
	const T = (x, y) => [(x - V.cx) * V.z + W / 2, (y - V.cy) * V.z + H / 2];
	ctx.setTransform(d, 0, 0, d, 0, 0); ctx.fillStyle = '#111'; ctx.fillRect(0, 0, W, H);
	if (!E.peca) return;
	if (E.img) {
		ctx.imageSmoothingEnabled = V.z < 2.5;
		const [sx, sy] = T(E.img.x - .5, E.img.y - .5);
		ctx.drawImage(E.img.bmp, sx, sy, E.img.bmp.width * V.z, E.img.bmp.height * V.z);
	}
	const L = E.liga, P = E.peca, ref = P.referencia.face, cam = E.camadas, mostra = tipo !== 'scan' && !E.semLinhas;
	const comDepois = tipo === 'depois' || tipo === 'sobre', comAntes = tipo === 'antes' || tipo === 'sobre';
	if (mostra) {
		if (!painel._tmp || painel._tmp.width !== c.width || painel._tmp.height !== c.height) { painel._tmp = document.createElement('canvas'); painel._tmp.width = c.width; painel._tmp.height = c.height; }
		const tmp = painel._tmp, face = comDepois ? E.face : ref;
		if (comDepois && cam) {
			const pr = cam.probabilidade;
			if (L.probabilidade && pr) { const im = imagemDe(pr.png); if (im.complete) { ctx.imageSmoothingEnabled = false; const [sx, sy] = T(pr.x - .5, pr.y - .5); ctx.globalAlpha = .75; ctx.drawImage(im, sx, sy, pr.w * V.z, pr.h * V.z); ctx.globalAlpha = 1; } }
			if (L.obstaculos) for (const o of cam.obstaculos || []) { caminho(ctx, o, T); ctx.fillStyle = 'rgba(96,165,250,.28)'; ctx.fill(); linha(ctx, o, T, COR.obstaculos, 1); }
			if (L.papel) for (const o of cam.papel || []) { caminho(ctx, o, T); ctx.fillStyle = 'rgba(214,163,92,.55)'; ctx.fill(); }
		}
		if (L.diferenca && comDepois && E.face && ref) { menos(ctx, tmp, E.face, ref, T, '#3ddc84'); menos(ctx, tmp, ref, E.face, T, '#ff4fd8'); }
		if (L.erro_manual && P.manual && face) { menos(ctx, tmp, P.manual, face, T, '#ff9f1c'); menos(ctx, tmp, face, P.manual, T, '#3b82f6'); }
		if (L.indice) linha(ctx, P.indice, T, COR.indice, 1, [5, 3]);
		if (comDepois && cam) {
			for (const k of ['semente', 'face_sombra', 'limiar', 'protegida', 'reparada', 'limite_contacto']) if (L[k]) for (const o of cam[k] || []) linha(ctx, o, T, COR[k], 1, k === 'face_sombra' || k === 'limite_contacto' ? [3, 3] : null);
			if (L.protecao) for (const q of cam.protecao || []) {
				const [x0, y0] = T(q.p[0], q.p[1]), k = (q.mm / P.mm) * V.z, [x1, y1] = [x0 + q.n[0] * k, y0 + q.n[1] * k];
				ctx.strokeStyle = COR_TERMO[q.termo] || '#fff'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
				ctx.fillStyle = ctx.strokeStyle; ctx.beginPath(); ctx.arc(x0, y0, 2, 0, 7); ctx.fill();
			}
			if (L.reparos) for (const q of cam.reparos || []) { const [x, y] = T(q[0], q[1]); ctx.strokeStyle = COR.reparos; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(x, y, 9, 0, 7); ctx.stroke(); }
			if (L.ganhos) for (const gn of cam.ganhos || []) {
				const [x, y] = T(gn.xywh[0] - .5, gn.xywh[1] - .5);
				ctx.strokeStyle = gn.aceite ? '#4ade80' : '#f87171'; ctx.lineWidth = 1.5; ctx.setLineDash(gn.aceite ? [] : [4, 3]); ctx.strokeRect(x, y, gn.xywh[2] * V.z, gn.xywh[3] * V.z); ctx.setLineDash([]);
			}
			if (L.ganhos) for (const o of cam.ganho_aceite || []) linha(ctx, o, T, '#4ade80', 1);
		}
		if (L.manual && P.manual) linha(ctx, P.manual, T, COR.manual, 1.25);
		if (L.par && comDepois && E.par && E.par.alinhado) linha(ctx, E.par.alinhado, T, COR.par, 1.25, [6, 3]);
		if (L.face) {
			if (comAntes && ref) linha(ctx, ref, T, '#ffffff', 1.25);
			if (comDepois && E.face) linha(ctx, E.face, T, '#ff3b3b', 1.25);
		}
		if (L.locais && comDepois) for (const [x, y, d, r] of E.locais) {
			const [px, py] = T(x, y), k = Math.max(2, Math.min(9, Math.abs(d) * 40)) ;
			ctx.fillStyle = d < 0 ? 'rgba(74,222,128,.85)' : 'rgba(255,79,216,.85)'; ctx.beginPath(); ctx.arc(px, py, Math.min(k, r / P.mm * V.z * .5), 0, 7); ctx.fill();
		}
		if (E.ferramenta === 'lado' && comDepois) for (const tr of trocosVisiveis()) {
			const sel = E.troco === tr.id, d = deltaDe(tr);
			for (const q of tr.partes) linha(ctx, q, T, sel ? '#ffe14a' : d ? (d < 0 ? '#4ade80' : '#ff4fd8') : COR_TROCO[tr.parte], sel ? 3.5 : 2, null, true);
		}
		if ((E.ferramenta === 'mais' || E.ferramenta === 'menos') && E.rato && E.rato[2] === c && comDepois) {
			const [px, py] = T(E.rato[0], E.rato[1]);
			ctx.strokeStyle = E.ferramenta === 'mais' ? '#4ade80' : '#ff4fd8'; ctx.lineWidth = 1; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.arc(px, py, E.raio / P.mm * V.z, 0, 7); ctx.stroke(); ctx.setLineDash([]);
		}
		if (L.marcacao) for (const m of E.idx.marcacoes) if (m.item === E.item) {
			const [x, y] = T(m.xywh[0], m.xywh[1]);
			ctx.strokeStyle = E.marc && E.marc.id === m.id ? '#fff' : 'rgba(255,255,255,.5)'; ctx.lineWidth = 1; ctx.setLineDash([2, 3]); ctx.strokeRect(x, y, m.xywh[2] * V.z, m.xywh[3] * V.z); ctx.setLineDash([]);
			ctx.fillStyle = ctx.strokeStyle; ctx.font = '11px system-ui'; ctx.fillText('#' + m.id, x + 2, y - 3);
		}
		if (E.insp && E.insp.ponto) {
			const [x, y] = T(E.insp.ponto[0], E.insp.ponto[1]), k = (1.6 / P.mm) * V.z, n = E.insp.normal;
			ctx.strokeStyle = '#fff'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x - n[0] * k, y - n[1] * k); ctx.lineTo(x + n[0] * k, y + n[1] * k); ctx.stroke();
			ctx.beginPath(); ctx.arc(x, y, 4, 0, 7); ctx.stroke();
		}
	}
	// escala em mm
	const px = V.z / P.mm, passo = [10, 5, 2, 1, .5, .2, .1].find(s => s * px <= 150) || .1;
	ctx.fillStyle = 'rgba(0,0,0,.6)'; ctx.fillRect(8, H - 26, passo * px + 12, 20);
	ctx.strokeStyle = '#ffe14a'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(14, H - 11); ctx.lineTo(14 + passo * px, H - 11); ctx.stroke();
	ctx.fillStyle = '#fff'; ctx.font = '11px system-ui'; ctx.fillText(pt(passo, passo < 1 ? 1 : 0) + ' mm', 16, H - 14);
}

/* ---------------------------------------------------------------- cálculo em tempo real */
function agendar(final, medirTempo = true) {
	if (!E.peca || E.peca.grupo) return;
	if (medirTempo) E.tEvento = performance.now();
	E.querFinal = E.querFinal || final;
	if (E.emVoo) { E.pendente = true; return; }
	enviar();
}
async function enviar() {
	const g = E.geracao, item = E.item, seq = ++E.seq, t0 = E.tEvento, final = E.querFinal;
	E.emVoo = true; E.pendente = false; E.querFinal = false; E.tEvento = null;
	const enviados = { ...E.params }, locais = E.locais;
	let r = null;
	try { r = await apiJ('/api/calcular', { item, parametros: enviados, locais, seq, medir: true, final, sessao: SESSAO }, E.abort.signal); } catch (e) {
		if (e.name !== 'AbortError' && g === E.geracao) aviso('O cálculo falhou: ' + e.message, true);
	}
	if (g !== E.geracao) { if (r) E.descartadas++; return; }   // resposta de uma peça que já não está aberta
	E.emVoo = false;
	if (r && r.seq === seq && r.item === E.item) {
		E.face = r.face; E.motivos = r.motivos; E.medidas = r.medidas || null; E.ultimo = { tempos: r.tempos_ms, servidor: r.servidor_ms, etapa: r.etapa, params: enviados }; E.calculos++;
		if (final && r.medidas) E.formas = r.medidas;
		if (final) { E.finalDe = enviados; E.finalLocais = locais; }
		mostrarMedidas();
		desenhar.depois = () => { if (t0 != null) { E.tempos.push(performance.now() - t0); if (E.tempos.length > 400) E.tempos.shift(); } mostrarTempo(); };
		desenhar();
		if (final && !E.pendente) { guardarSessao(); pedirCamadas(); if (E.par) pedirPar(false); if (E.insp && E.insp.ponto) inspecionar(E.insp.clique[0], E.insp.clique[1]); }
	}
	if (E.pendente) enviar();
}
function mostrarTempo() {
	const t = [...E.tempos].sort((a, b) => a - b), q = f => t.length ? t[Math.min(t.length - 1, Math.floor(f * t.length))] : null, u = E.ultimo;
	$('#tempo').textContent = t.length ? `resposta: mediana ${Math.round(q(.5))} ms · p95 ${Math.round(q(.95))} ms (${t.length})` : 'resposta: —';
	if (u) $('#tempo').title = `Do gesto ao desenho. Último cálculo no servidor: ${pt(u.servidor, 0)} ms` + (u.etapa ? ` a partir da etapa «${u.etapa}» (${Object.entries(u.tempos).map(([k, v]) => `${k} ${pt(v, 0)}`).join(', ')})` : ' (nada refeito)');
}
async function pedirCamadas() {
	if (!Object.keys(E.liga).some(k => DE_ANALISE.has(k) && E.liga[k])) { return; }
	const g = E.geracao, params = { ...E.params }, locais = E.locais;
	try {
		const c = await apiJ('/api/camadas', { item: E.item, parametros: params, locais, sessao: SESSAO }, E.abort.signal);
		if (g === E.geracao && iguais(params, E.params) && locais === E.locais) { E.camadas = c; desenhar(); }
	} catch (e) { if (e.name !== 'AbortError') aviso('Sem camadas: ' + e.message, true); }
}
async function pedirPar(avisar = true) {
	const g = E.geracao;
	try {
		const p = await apiJ('/api/par', { item: E.item, parametros: E.params, sessao: SESSAO }, E.abort.signal);
		if (g !== E.geracao) return;
		if (p.erro) { E.par = null; if (avisar) aviso(p.erro); } else { E.par = p; E.liga.par = true; montarCamadas(); }
		mostrarMedidas(); desenhar();
	} catch (e) { if (e.name !== 'AbortError' && avisar) aviso(e.status === 503 ? 'Ainda a preparar a referência das folhas: tenta daqui a pouco.' : e.message, true); }
}
async function inspecionar(x, y) {
	if (!E.peca || E.peca.grupo) return;
	const g = E.geracao;
	try {
		const r = await apiJ('/api/inspecionar', { item: E.item, parametros: E.params, locais: E.locais, x, y, sessao: SESSAO }, E.abort.signal);
		if (g !== E.geracao) return;
		E.insp = r.erro ? null : { ...r, clique: [x, y] };
		if (r.erro) aviso(r.erro);
		mostrarInspetor(); desenhar();
	} catch (e) { if (e.name !== 'AbortError') aviso(e.message, true); }
}

/* ---------------------------------------------------------------- medidas e inspetor */
function mostrarMedidas() {
	const M = E.medidas, F = E.formas, P = E.peca, D = $('#medidas');
	if (!P) { D.textContent = ''; return; }
	const linhas = [];
	if (P.grupo) linhas.push('Grupo de peças: sem face.');
	else if (!M) linhas.push('<span class="fraco">a calcular…</span>');
	else {
		const cab = M.sem_face ? '<b class="mau">Sem face com estes valores</b>' : `Área ${pt(M.area_mm2, 1)} mm² (antes ${pt(M.area_mm2_ref, 1)})`;
		const dif = M.sem_face || M.sem_face_ref ? '' : M.igual ? ' · <b>igual à referência</b>'
			: ` · alteração face à referência: <b class="bom">+${pt(M.ganho_mm2)}</b> / <b class="mau">−${pt(M.perda_mm2)}</b> mm² (até +${pt(M.ganho_fundo_mm)} / −${pt(M.perda_fundo_mm)} mm de fundo)`;
		linhas.push(cab + dif);
		const atual = F && E.finalDe && iguais(E.finalDe, E.params) && E.finalLocais === E.locais;
		if (F && F.estreitos != null) {
			const cmp = (a, b) => `<b class="${a > b ? 'mau' : a < b ? 'bom' : ''}">${a}</b> (antes ${b})`;
			linhas.push(`<span${atual ? '' : ' class="fraco"'}>Forma: estreitos impossíveis ${cmp(F.estreitos, F.estreitos_ref)} · curvas a mais ${cmp(F.curvas ?? 0, F.curvas_ref ?? 0)} · classe ${F.classe || '—'}${F.classe !== F.classe_ref ? ` <b class="mau">(antes ${F.classe_ref || '—'})</b>` : ''}`
				+ ` · revisão: ${M.motivos.length ? M.motivos.join(', ') : 'nenhum motivo'}${String(M.motivos) !== String(M.motivos_ref) ? ` <b class="mau">(antes: ${M.motivos_ref.join(', ') || 'nenhum'})</b>` : ''}${atual ? '' : ' · a medir ao largar…'}</span>`);
		}
		if (M.gt) {
			const g = M.gt, r = M.gt_ref || {}, c = (a, b, n = 2) => `<b class="${a > b + 1e-9 ? 'mau' : a < b - 1e-9 ? 'bom' : ''}">${pt(a, n)}</b> (antes ${pt(b, n)})`;
			linhas.push(`Erro comprovado contra a tua pintura: médio ${c(g.d_mean, r.d_mean, 3)} mm · p95 ${c(g.d_p95, r.d_p95, 3)} mm · peça comida até ${c(g.missing_depth_mm, r.missing_depth_mm)} mm (${c(g.missing_mm2, r.missing_mm2)} mm²) · sobra ${c(g.excess_mm2, r.excess_mm2)} mm²`
				+ (P.fora_do_treino ? ' · <span class="fraco">vista fora do treino, em janela isolada</span>' : ' · <span class="fraco">atenção: esta pintura entrou no treino do modelo</span>'));
		} else linhas.push('<span class="fraco">Sem referência manual: não há pintura tua desta peça. O ganho e a perda acima são alteração face à referência, não erro provado.</span>');
		if (E.par) linhas.push(`Outro papel (${rotuloItem(E.par.item)}): depois de alinhada, desvio p95 ${pt(E.par.d_p95_mm)} mm · falta aqui até ${pt(E.par.falta_aqui_mm)} mm · falta lá até ${pt(E.par.falta_la_mm)} mm · <a href="#" id="abrir-par">abrir essa peça</a>`);
	}
	D.innerHTML = linhas.map(l => `<div>${l}</div>`).join('');
	const a = $('#abrir-par'); if (a) a.onclick = ev => { ev.preventDefault(); abrir(E.par.item, {}); };
}
function grafico(c, I, series) {
	const ctx = c.getContext('2d'), W = c.width, H = c.height, n = series.length, hh = H / n, d = I.d_mm, X = v => 30 + (v - d[0]) / (d[d.length - 1] - d[0]) * (W - 40);
	ctx.clearRect(0, 0, W, H); ctx.font = '10px system-ui';
	series.forEach(([nome, vals, cor, lo, hi, limiar], k) => {
		if (!vals) return;
		const y0 = k * hh + 4, y1 = (k + 1) * hh - 4;
		lo = lo ?? Math.min(...vals); hi = hi ?? Math.max(...vals); if (hi - lo < 1e-6) hi = lo + 1;
		const Y = v => y1 - (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo) * (y1 - y0);
		ctx.strokeStyle = '#3a3f45'; ctx.lineWidth = 1; ctx.strokeRect(30, y0, W - 40, y1 - y0);
		ctx.beginPath(); ctx.moveTo(X(0), y0); ctx.lineTo(X(0), y1); ctx.stroke();
		if (limiar != null) { ctx.strokeStyle = '#fb923c'; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.moveTo(30, Y(limiar)); ctx.lineTo(W - 10, Y(limiar)); ctx.stroke(); ctx.setLineDash([]); }
		ctx.strokeStyle = cor; ctx.lineWidth = 1.5; ctx.beginPath(); vals.forEach((v, i) => { if (i) ctx.lineTo(X(d[i]), Y(v)); else ctx.moveTo(X(d[i]), Y(v)); }); ctx.stroke();
		const meio = vals[Math.floor(vals.length / 2)];
		ctx.fillStyle = '#e6e8ea'; ctx.fillText(`${nome}: ${pt(meio, 2)}`, 34, y0 + 11);
		ctx.fillStyle = '#9aa1a8'; ctx.fillText(pt(hi, hi > 10 ? 0 : 1), 2, y0 + 9); ctx.fillText(pt(lo, hi > 10 ? 0 : 1), 2, y1);
	});
	ctx.fillStyle = '#9aa1a8'; ctx.fillText('← dentro da peça', 34, H - 1); ctx.fillText('fora →', W - 44, H - 1);
}
function mostrarInspetor() {
	const D = $('#inspetor'), I = E.insp;
	if (!I) { D.replaceChildren(el('div', { class: 'fraco', text: 'Clica num ponto do contorno para ver o que o programa mediu ali (perfis ao longo da normal, 1,6 mm para cada lado).' })); return; }
	const c1 = el('canvas', { width: 300, height: 176 }), c2 = el('canvas', { width: 300, height: 176 });
	const dl = (pares) => el('dl', {}, ...pares.filter(Boolean).flatMap(([a, b]) => [el('dt', { text: a }), el('dd', { text: b })]));
	const pr = I.protecao, m = I.mancha, p = E.params;
	const txt = el('div', { class: 'txt' }, dl([
		['ponto', `x ${pt(I.ponto[0], 1)} · y ${pt(I.ponto[1], 1)} px`],
		['sombra estimada', `${pt(I.sombra_mm)} mm nesta direção`],
		['erro contra a tua pintura', I.erro_manual_mm == null ? 'sem referência manual' : `${pt(I.erro_manual_mm, 3)} mm`],
		['limiar da probabilidade', Array.isArray(I.limiar) ? `${pt(I.limiar[Math.floor(I.limiar.length / 2)], 3)} aqui (ajuste local; geral ${pt(E.params.prob_limiar, 3)})` : pt(I.limiar, 3)],
		pr && ['proteção da tinta', `canto ${pt(pr.canto)} · tinta ${pt(pr.tinta)} · orla ${pt(pr.orla)} · ponta ${pt(pr.ponta)} · plano ${pt(pr.plano)} → ${sinal(pr.deslocamento_mm, 3)} mm`],
		'obstaculo_mm' in I && ['outra peça', I.obstaculo_mm == null ? 'nenhuma a 1,6 mm' : `a ${pt(I.obstaculo_mm)} mm`],
		'limite_mm' in I && ['limite de contacto', I.limite_mm == null ? 'não tocado aqui' : `a ${pt(I.limite_mm)} mm`],
	]));
	const blocos = [c1, c2, txt];
	if (m) blocos.push(el('div', { class: 'txt' }, el('strong', { text: m.aceite ? 'Mancha de tinta ACEITE' : 'Mancha de tinta REJEITADA' }), dl([
		['motivo', m.motivo || '—'],
		['área', `${pt(m.area_mm2)} mm² (aceita ${pt(p.ref_area_min)} a ${pt(p.ref_area_max)})`],
		m.fundo_mm != null && ['distância à peça', `${pt(m.fundo_mm)} mm (máx. ${pt(p.ref_fundo_max)})`],
		m.textura != null && ['textura', `${pt(m.textura)} (larga se ≥ ${pt(p.ac_tex_larga)})`],
		m.espessura_mm != null && ['espessura', `${pt(m.espessura_mm)} mm (mín. ${pt(p.ac_larg_min)})`],
		m.luminancia != null && ['luminância', `${pt(m.luminancia, 0)} (clara se ≥ ${pt(p.ac_claro_lum, 0)})`],
		['condição', `larga ${m.larga ? 'sim' : 'não'} · coerente ${m.coerente ? 'sim' : 'não'} · clara ${m.clara ? 'sim' : 'não'}`],
	])));
	D.replaceChildren(...blocos);
	grafico(c1, I, [['luminância', I.luminancia, '#e5e7eb', 0, 255], ['distância à cor do papel', I.papel, '#fbbf24', 0, null], ['textura de impressão', I.textura, '#34d399', 0, null, E.params.ref_textura]]);
	grafico(c2, I, [['probabilidade (mistura)', I.probabilidade, '#f87171', 0, 1, I.limiar], ['floresta 1', I.floresta1, '#a78bfa', 0, 1], ['floresta 2', I.floresta2, '#60a5fa', 0, 1]]);
}

/* ---------------------------------------------------------------- controlos */
function montarCamadas() {
	const D = $('#camadas');
	D.replaceChildren(...CAMADAS.map(c => c[0] === 'g' ? el('h3', { text: c[1] }) : el('label', {}, el('input', { type: 'checkbox', 'data-camada': c[0], checked: E.liga[c[0]], onchange: ev => {
		E.liga[c[0]] = ev.target.checked; if (DE_ANALISE.has(c[0]) && ev.target.checked) pedirCamadas(); desenhar(); guardarSessao(); } }), el('i', { style: 'background:' + c[3] }), c[1])));
}
function montarControlos() {
	const feito = p => {
		const n = casas(p);
		const d = el('div', { class: 'ctl', 'data-nome': p.nome },
			el('div', { class: 'ctl-top' }, el('label', { text: p.rotulo, title: p.ajuda, for: 'c-' + p.nome }), el('span', { class: 'dif' }),
				el('button', { class: 'rst', title: `Repor este valor (${pt(p.inicial, n)})`, text: '↺', onclick: () => definir(p.nome, p.inicial, true) })),
			el('div', { class: 'ctl-row' },
				el('button', { class: 'fino', title: `Passo fino: −${pt(p.passo, n)}`, text: '−', onclick: () => definir(p.nome, E.params[p.nome] - p.passo, true) }),
				el('input', { type: 'range', id: 'c-' + p.nome, min: p.min, max: p.max, step: p.passo, value: p.inicial,
					oninput: ev => definir(p.nome, Number(ev.target.value), false), onchange: ev => definir(p.nome, Number(ev.target.value), true) }),
				el('button', { class: 'fino', title: `Passo fino: +${pt(p.passo, n)}`, text: '+', onclick: () => definir(p.nome, E.params[p.nome] + p.passo, true) }),
				el('input', { type: 'text', class: 'num', inputmode: 'decimal', 'aria-label': p.rotulo + ' (valor)', title: `De ${pt(p.min, n)} a ${pt(p.max, n)}. Aceita vírgula.`,
					onchange: ev => { const v = lerNumero(ev.target.value); if (!isFinite(v) || v < p.min || v > p.max || (p.inteiro && !Number.isInteger(v))) { ev.target.classList.add('invalido'); aviso(`${p.rotulo}: escreve um número de ${pt(p.min, n)} a ${pt(p.max, n)}.`, true); } else definir(p.nome, v, true); },
					onkeydown: ev => { if (ev.key === 'Enter') ev.target.blur(); } }),
				el('span', { class: 'un', text: p.unidade || '' })),
			el('div', { class: 'ctl-aj', text: `${p.ajuda} Inicial: ${pt(p.inicial, n)}${p.unidade ? ' ' + p.unidade : ''}.` }));
		return d;
	};
	$('#ctl-principais').append(...E.spec.filter(p => p.principal).map(feito));
	const nomes = ['1 · Modelo e faixa', '2 · Limiar e proteção da tinta', '3 · Reparo geométrico', '4 · Refino: tinta, papel e alisamento'];
	for (let e = 0; e < E.idx.etapas.length; e++) {
		const ps = E.spec.filter(p => p.etapa === e && !p.principal), det = el('details', { class: 'etapa' }, el('summary', { text: `${nomes[e] || E.idx.etapas[e]} (${ps.length})` }));
		for (const g of [...new Set(ps.map(p => p.grupo))]) det.append(el('h3', { text: g }), ...ps.filter(p => p.grupo === g).map(feito));
		$('#ctl-avancados').append(det);
	}
	sincronizar();
}
function sincronizar() {
	for (const p of E.spec) {
		const d = $(`.ctl[data-nome="${p.nome}"]`); if (!d) continue;
		const v = E.params[p.nome], n = casas(p), dif = v - p.inicial, mudou = Math.abs(dif) > 1e-12;
		$('input[type=range]', d).value = v;
		const num = $('.num', d); if (document.activeElement !== num || !num.classList.contains('invalido')) { num.value = pt(v, n); num.classList.remove('invalido'); }
		$('.dif', d).textContent = mudou ? sinal(dif, n) : ''; d.classList.toggle('mudou', mudou);
	}
	const alt = Object.keys(alterados()).length, nl = E.locais.length, ch = $('#versao');
	const guard = E.guardado && E.guardadoParams && iguais(E.guardadoParams, E.params) && JSON.stringify(E.guardadoLocais || []) === JSON.stringify(E.locais);
	const loc = nl ? ` · ${nl} ${nl === 1 ? 'ajuste local' : 'ajustes locais'} nesta peça` : '';
	ch.textContent = guard ? `Candidato guardado: ${E.guardado}` : alt || nl ? `Experiência atual: ${alt} ${alt === 1 ? 'valor alterado' : 'valores alterados'}${loc}` : 'Referência congelada (valores iniciais)';
	ch.className = 'chip ' + (guard ? 'guardado' : alt || nl ? 'alterado' : '');
	$('#b-anular').disabled = !E.undo.length; $('#b-refazer').disabled = !E.redo.length; $('#b-repor').disabled = !alt && !nl;
	$('#b-limpar').disabled = !nl; $('#b-limpar').textContent = nl ? `Limpar ajustes (${nl})` : 'Limpar ajustes';
	$$('#ferramentas [data-ferr]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.ferr === E.ferramenta)));
	$('#paineis').dataset.ferramenta = E.ferramenta;
	$('#troco-ctl').hidden = E.ferramenta !== 'lado';
	const tr = trocoAtual();
	$('#troco-nome').textContent = tr ? tr.nome : E.trocos === null && E.ferramenta === 'lado' ? 'A ler os lados…' : 'Clica num lado da peça';
	$('#troco-v').disabled = $('#troco-repor').disabled = !tr;
	if (tr && document.activeElement !== $('#troco-v')) $('#troco-v').value = -deltaDe(tr);
	if (!tr) $('#troco-v').value = 0;
}
function arredondar(p, v) {
	v = Math.min(p.max, Math.max(p.min, v));
	return p.inteiro ? Math.round(v) : Number(v.toFixed(6));
}
function definir(nome, valor, final) {
	const p = E.spec.find(p => p.nome === nome); valor = arredondar(p, valor);
	if (!E.antesArrasto) E.antesArrasto = estado();
	const mudou = E.params[nome] !== valor;
	E.params[nome] = valor;
	if (final) {
		if (!mesmoEstado(E.antesArrasto, estado())) { E.undo.push(E.antesArrasto); if (E.undo.length > 200) E.undo.shift(); E.redo = []; }
		E.antesArrasto = null;
	}
	sincronizar();
	if (mudou || final) agendar(final);
}
function aplicarEstado(st, comHistorico = true) {
	const novo = { p: { ...st.p }, l: st.item === E.item ? st.l.slice() : E.locais.slice(), item: E.item };
	if (comHistorico && !mesmoEstado(novo, estado())) { E.undo.push(estado()); if (E.undo.length > 200) E.undo.shift(); E.redo = []; }
	E.params = novo.p; E.locais = novo.l; E.antesArrasto = null; sincronizar(); E.camadas = null; agendar(true, false); guardarSessao();
}
const aplicar = (params, comHistorico = true) => aplicarEstado({ p: params, l: E.locais, item: E.item }, comHistorico);
function anular() { if (E.undo.length) { E.redo.push(estado()); aplicarEstado(E.undo.pop(), false); } }
function refazer() { if (E.redo.length) { E.undo.push(estado()); aplicarEstado(E.redo.pop(), false); } }

/* ---------------------------------------------------------------- um lado de cada vez (troços do vetor) */
/* O servidor divide a face em troços (canto, lateral e encaixe/buraco de cada lado). Mexer num troço põe o mesmo
   ajuste do limiar em pontos a cada mm ao longo dele: só esse lado muda. Um troço já escolhido guarda as suas
   âncoras, para não mudarem de sítio quando a face muda; o valor lê-se sempre dos ajustes locais (anular funciona). */
const COR_TROCO = { canto: '#a78bfa', lateral: '#60a5fa', curva: '#f59e0b' };
const chaveP = (x, y) => `${Number(x).toFixed(1)},${Number(y).toFixed(1)}`;
function trocosVisiveis() {
	const guard = E.trocosPor[E.item] || {}, lista = (E.trocos || []).map(t => guard[t.id] || t);
	for (const t of Object.values(guard)) if (!lista.some(q => q.id === t.id)) lista.push(t);
	return lista;
}
function trocoAtual() { return E.troco ? trocosVisiveis().find(t => t.id === E.troco) || null : null; }
function prepararTroco(tr) { if (!tr._chaves) tr._chaves = new Set(tr.ancoras.map(a => chaveP(a[0], a[1]))); return tr; }
function eDoTroco(tr, a) { prepararTroco(tr); return Math.abs(a[3] - E.trocoRaio) < 1e-6 && tr._chaves.has(chaveP(a[0], a[1])); }
function deltaDe(tr) { const a = E.locais.find(a => eDoTroco(tr, a)); return a ? a[2] : 0; }
async function pedirTrocos() {
	if (E.ferramenta !== 'lado' || !E.item || !E.peca || E.peca.grupo) return;
	const g = ++E.trocosG, item = E.item;
	try {
		const r = await apiJ('/api/trocos', { item, parametros: E.params, locais: E.locais, sessao: SESSAO }, E.abort && E.abort.signal);
		if (g !== E.trocosG || item !== E.item) return;
		if (r.erro) { E.trocos = []; aviso(r.erro, true); } else { E.trocos = r.trocos.map(prepararTroco); E.trocoRaio = r.raio_mm; }
		sincronizar(); desenhar();
	} catch (e) { if (e.name !== 'AbortError') aviso('Não consegui ler os lados: ' + e.message, true); }
}
function escolherTroco(x, y) {
	const P = E.peca; if (!P) return;
	let melhor = null, dm = Infinity;
	for (const t of trocosVisiveis()) for (const p of t.partes.flat()) { const d = Math.hypot(p[0] - x, p[1] - y); if (d < dm) { dm = d; melhor = t; } }
	E.troco = melhor && dm * P.mm < 2.5 ? melhor.id : null;
	if (E.troco) (E.trocosPor[E.item] ||= {})[melhor.id] = prepararTroco(melhor);
	sincronizar(); desenhar();
}
function definirTroco(tr, v) {
	const d = Number((-v).toFixed(4)), L = E.locais.filter(a => !eDoTroco(tr, a));
	if (Math.abs(d) > 1e-6) for (const a of tr.ancoras) L.push([a[0], a[1], d, E.trocoRaio]);
	if (L.length > 3000) { aviso('Demasiados ajustes nesta peça: limpa alguns.', true); return; }
	E.locais = L; E.tEvento = performance.now(); desenhar(); agendar(false);
}

/* ---------------------------------------------------------------- ajustes locais do limiar (pincel) */
/* Cada ponto do pincel move o limiar só à volta dele (raio em mm): a borda continua a ser a linha onde a
   probabilidade do modelo cruza o limiar, por isso segue a imagem em vez de ser desenhada à mão. */
function iniciarTraco(tipo) { E.traco = { tipo, antes: estado(), ultimo: null }; }
function pincelar(x, y) {
	const t = E.traco, P = E.peca; if (!t || !P) return;
	if (t.ultimo && Math.hypot(x - t.ultimo[0], y - t.ultimo[1]) * P.mm < E.raio * .5) return;   // um ponto a cada meio raio
	t.ultimo = [x, y];
	const d = (t.tipo === 'mais' ? -1 : 1) * E.forca, lim = E.idx.ajuste_max;
	const L = E.locais.slice(), perto = L.findIndex(a => Math.hypot(a[0] - x, a[1] - y) * P.mm < E.raio * .25 && Math.abs(a[3] - E.raio) < 1e-6);
	if (perto >= 0) { const a = L[perto]; L[perto] = [a[0], a[1], Math.max(-lim, Math.min(lim, Number((a[2] + d).toFixed(4)))), a[3]]; if (Math.abs(L[perto][2]) < 1e-6) L.splice(perto, 1); }
	else L.push([Number(x.toFixed(1)), Number(y.toFixed(1)), d, E.raio]);
	if (L.length > 3000) { aviso('Demasiados ajustes nesta peça: limpa alguns.', true); return; }
	E.locais = L; E.tEvento = performance.now(); sincronizar(); desenhar(); agendar(false);
}
function acabarTraco() {
	const t = E.traco; E.traco = null; if (!t) return;
	if (!mesmoEstado(t.antes, estado())) { E.undo.push(t.antes); if (E.undo.length > 200) E.undo.shift(); E.redo = []; }
	sincronizar(); agendar(true, false); guardarSessao();
}
function limparLocais() { if (E.locais.length) aplicarEstado({ p: E.params, l: [], item: E.item }); }
async function ajustarSozinho() {
	if (!E.peca || !E.peca.manual) return aviso('Esta peça não tem pintura tua.', true);
	const g = E.geracao, b = $('#b-ajustar'); b.disabled = true; aviso('A ajustar à tua pintura…');
	try {
		const r = await apiJ('/api/ajustar', { item: E.item, parametros: E.params, locais: E.locais, sessao: SESSAO }, E.abort.signal);
		if (g !== E.geracao) return;
		if (r.erro) return aviso(r.erro, true);
		aplicarEstado({ p: E.params, l: r.locais, item: E.item });
		aviso(`Ajustado com ${r.locais.length} ajustes locais: o erro contra a tua pintura está em baixo. Onde ainda falta, o modelo não vê a peça.`);
	} catch (e) { if (e.name !== 'AbortError') aviso('Não ajustou: ' + e.message, true); } finally { if (g === E.geracao) b.disabled = !E.peca.manual; }
}

/* ---------------------------------------------------------------- experiências */
async function listarExperiencias() {
	let L = [];
	try { L = await apiJ('/api/experiencias'); } catch (_) { /* fica vazia */ }
	$('#exp-lista').replaceChildren(...L.map(x => el('div', { class: 'exp' },
		el('span', { text: x.nome, title: `${x.criado || ''} · ${x.item ? rotuloItem(x.item) : ''}\n${Object.entries(x.alterados || {}).map(([k, v]) => `${k} = ${v}`).join(', ') || 'sem alterações'}${x.locais ? ` · ${x.locais} ajustes locais` : ''}\n${x.notas || ''}` }),
		el('button', { text: 'Abrir', onclick: () => abrirExperiencia(x.nome) }),
		el('button', { text: '✕', title: 'Apagar esta experiência', onclick: async () => { if (confirm(`Apagar a experiência «${x.nome}»?`)) { await fetch('/api/experiencias/' + encodeURIComponent(x.nome), { method: 'DELETE' }); listarExperiencias(); } } }))));
}
async function receberExperiencia(x, nome) {
	for (const a of x.avisos || []) aviso(a);
	const locais = Array.isArray(x.locais) ? x.locais : [];
	E.guardado = nome || null; E.guardadoParams = nome ? { ...x.parametros } : null; E.guardadoLocais = nome ? locais : null;
	$('#exp-nome').value = x.nome || ''; $('#exp-notas').value = x.notas || '';
	if (x.item && x.item !== E.item) {
		E.undo.push(estado()); E.redo = []; E.params = { ...x.parametros };
		if (locais.length) E.locaisPor[x.item] = locais.slice(); else delete E.locaisPor[x.item];
		sincronizar(); await abrir(x.item, {});
	} else aplicarEstado({ p: x.parametros, l: locais, item: E.item });
}
async function abrirExperiencia(nome) {
	try { await receberExperiencia(await apiJ('/api/experiencias/' + encodeURIComponent(nome)), nome); } catch (e) { aviso('Não abre: ' + e.message, true); }
}
async function guardarExperiencia(extra = {}) {
	const nome = $('#exp-nome').value.trim();
	if (!nome) { aviso('Dá um nome à experiência.', true); $('#exp-nome').focus(); return null; }
	const corpo = { nome, notas: $('#exp-notas').value, item: E.item, parametros: E.params, locais: E.locais, ...extra };
	try { return await apiJ('/api/experiencias', corpo); } catch (e) {
		if (e.status === 409 && confirm(`Já existe «${nome}». Substituir?`)) return apiJ('/api/experiencias', { ...corpo, substituir: true }).catch(e2 => { aviso(e2.message, true); return null; });
		if (e.status !== 409) aviso('Não guardou: ' + e.message, true);
		return null;
	}
}
function descarregar(blob, nome) { const a = el('a', { href: URL.createObjectURL(blob), download: nome }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }

/* ---------------------------------------------------------------- lotes */
async function iniciarLote(tipo) {
	if (tipo === 'fixadas') return ladoALado();
	try { const l = await apiJ('/api/lote', { tipo, parametros: E.params }); E.loteParams = { ...E.params }; seguirLote(l.id); } catch (e) { aviso(e.message, true); }
}
async function seguirLote(id) {
	E.lote = { id, linhas: [], estado: null };
	for (;;) {
		let st;
		try { st = await apiJ(`/api/lote/${id}?desde=${E.lote.linhas.length}`); } catch (e) { aviso('Perdi o teste: ' + e.message, true); E.lote = null; mostrarLote(); return; }
		if (!E.lote || E.lote.id !== id) return;
		E.lote.linhas.push(...st.linhas); E.lote.estado = st; mostrarLote();
		if (st.terminado) { E.loteFim = E.lote; E.lote = null; mostrarLote(); return; }
		await new Promise(r => setTimeout(r, 600));
	}
}
const COLS = [['item', 'Peça', ''], ['ganho_mm2', '+mm²', 'Área ganha face à referência'], ['perda_mm2', '−mm²', 'Área perdida face à referência'], ['perda_fundo_mm', 'fundo', 'Profundidade máxima da perda, em mm'],
	['estreitos', 'estr.', 'Estreitos impossíveis: antes → depois'], ['curvas', 'curv.', 'Curvas a mais: antes → depois'], ['comida', 'comida', 'Peça comida contra a tua pintura, em mm: antes → depois']];
function mostrarLote() {
	const L = E.lote || E.loteFim, D = $('#lote-estado');
	$$('[data-lote]').forEach(b => { b.disabled = !!E.lote && b.dataset.lote !== 'fixadas'; });
	if (!L || !L.estado) { D.textContent = ''; return; }
	const st = L.estado, nomes = { marcadas: 'peças marcadas', todas: 'todas as peças', arestas: 'arestas pintadas', fixadas: 'favoritas' };
	D.replaceChildren(el('div', { text: `${nomes[st.tipo] || st.tipo}: ${st.feitas} de ${st.total} · ${pt(st.segundos, 0)} s${st.cancelado ? ' · cancelado' : st.terminado ? ' · terminado' : ''}${st.erro ? ' · erro: ' + st.erro : ''}` }),
		el('progress', { max: st.total, value: st.feitas }),
		...(st.terminado ? [] : [el('button', { id: 'lote-cancelar', text: 'Cancelar', onclick: () => fetch(`/api/lote/${st.id}/cancelar`, { method: 'POST' }) })]));
	const R = $('#lote-resumo'); R.replaceChildren();
	const lig = itens => itens.slice(0, 40).flatMap((i, k) => [k ? ', ' : '', el('a', { text: rotuloItem(i).replace(/Saco (\d+) · folha (\d+) · (\w)\w+ · n.º /, 'S$1f$2$3 #'), onclick: () => abrir(i, {}) })]);
	if (st.resumo) {
		const s = st.resumo, li = (...f) => el('li', {}, ...f), m = s.manual;
		R.append(el('ul', {},
			li(`${s.pecas} peças, ${s.mudaram} mudaram · ganho ${pt(s.ganho_mm2, 1)} mm² · perda ${pt(s.perda_mm2, 1)} mm²`),
			li(`estreitos impossíveis: ${s.estreitos_ref} → ${s.estreitos} peças`, s.estreitos_novas.length ? [' · aparecem: ', ...lig(s.estreitos_novas)] : '', s.estreitos_resolvidas.length ? [' · desaparecem: ', ...lig(s.estreitos_resolvidas)] : ''),
			li(`curvas a mais: ${s.curvas_ref} → ${s.curvas} peças`, s.curvas_novas.length ? [' · aparecem: ', ...lig(s.curvas_novas)] : '', s.curvas_resolvidas.length ? [' · desaparecem: ', ...lig(s.curvas_resolvidas)] : ''),
			s.motivos_mudaram.length ? li('motivos de revisão mudaram: ', ...lig(s.motivos_mudaram)) : null,
			s.classe_mudou.length ? li('classe da forma mudou: ', ...lig(s.classe_mudou)) : null,
			m ? li(`contra a tua pintura (${m.n}): médio ${pt(m.d_media_ref, 4)} → ${pt(m.d_media, 4)} mm · p95 ${pt(m.p95_ref, 3)} → ${pt(m.p95, 3)} mm · falta ${pt(m.falta_mm2_ref, 2)} → ${pt(m.falta_mm2, 2)} mm² · sobra ${pt(m.sobra_mm2_ref, 2)} → ${pt(m.sobra_mm2, 2)} mm²`) : null,
			m ? li(`peça comida > 0,3 mm: ${m.mordidas_03_ref} → ${m.mordidas_03}`, m.mordidas_03_novas.length ? [' · aparecem: ', ...lig(m.mordidas_03_novas)] : '', m.mordidas_03_resolvidas.length ? [' · desaparecem: ', ...lig(m.mordidas_03_resolvidas)] : '') : null,
			m ? li(`peça comida > 0,5 mm: ${m.mordidas_05_ref} → ${m.mordidas_05}`, m.mordidas_05_novas.length ? [' · aparecem: ', ...lig(m.mordidas_05_novas)] : '', m.mordidas_05_resolvidas.length ? [' · desaparecem: ', ...lig(m.mordidas_05_resolvidas)] : '') : null));
	}
	const [col, dir] = E.ordenar, val = (l, c) => c === 'comida' ? (l.gt ? l.gt.missing_depth_mm : null) : c === 'item' ? l.item : l[c];
	const linhas = [...L.linhas].sort((a, b) => { const x = val(a, col), y = val(b, col); return (x == null) - (y == null) || (typeof x === 'string' ? x.localeCompare(y) : x - y) * dir; }).slice(0, 300);
	const cel = (l, c) => {
		if (c === 'item') return el('td', { text: rotuloItem(l.item).replace(/Saco (\d+) · folha (\d+) · (\w)\w+ · n.º /, 'S$1 f$2 $3 #').replace(' (aresta pintada)', '') });
		if (c === 'estreitos' || c === 'curvas') { const a = l[c] ?? 0, b = l[c + '_ref'] ?? 0; return el('td', { class: a > b ? 'mau' : a < b ? 'bom' : '', text: a === b ? String(a) : `${b} → ${a}` }); }
		if (c === 'comida') { if (!l.gt) return el('td', { text: '' }); const a = l.gt.missing_depth_mm, b = (l.gt_ref || {}).missing_depth_mm; return el('td', { class: a > b + .005 ? 'mau' : a < b - .005 ? 'bom' : '', text: `${pt(b)} → ${pt(a)}` }); }
		return el('td', { text: l[c] == null ? '' : pt(l[c]) });
	};
	$('#lote-tabela').replaceChildren(L.linhas.length ? el('table', {},
		el('thead', {}, el('tr', {}, ...COLS.map(([c, n, t]) => el('th', { title: t, text: n + (c === col ? (dir < 0 ? ' ▼' : ' ▲') : ''), onclick: () => { E.ordenar = [c, c === col ? -dir : -1]; mostrarLote(); } })))),
		el('tbody', {}, ...linhas.map(l => el('tr', { 'data-item': l.item, onclick: () => abrir(l.item, {}) }, ...COLS.map(([c]) => cel(l, c)))))) : '');
}
async function ladoALado() {
	if (!E.favs.length) { aviso('Marca primeiro algumas peças como favoritas (☆).'); return; }
	const G = $('#ll-grelha'); G.replaceChildren(); $('#lado-a-lado').hidden = false;
	const params = { ...E.params }, vez = ++ladoALado.vez || (ladoALado.vez = 1);
	for (const item of E.favs.slice(0, 24)) {
		if (vez !== ladoALado.vez || $('#lado-a-lado').hidden) return;
		try {
			const [P, R] = await Promise.all([apiJ('/api/peca?item=' + encodeURIComponent(item)), apiJ('/api/calcular', { item, parametros: params, medir: true, final: true, sessao: SESSAO + 'll' })]);
			const [x, y, w, h] = P.janela, bmp = await createImageBitmap(await (await api(`/api/imagem?folha=${encodeURIComponent(P.folha.chave)}&x=${x}&y=${y}&w=${w}&h=${h}`)).blob());
			const k = 2, c = el('canvas', { width: w * k, height: h * k }), ctx = c.getContext('2d'), T = (a, b) => [(a - x + .5) * k, (b - y + .5) * k], M = R.medidas || {};
			ctx.drawImage(bmp, 0, 0, w * k, h * k);
			if (P.referencia.face) linha(ctx, P.referencia.face, T, '#fff', 1.5);
			if (R.face) linha(ctx, R.face, T, '#ff3b3b', 1.5);
			G.append(el('figure', { onclick: () => { $('#lado-a-lado').hidden = true; abrir(item, {}); } }, c, el('figcaption', { text: `${rotuloItem(item)} · ${M.igual ? 'igual' : `+${pt(M.ganho_mm2)} / −${pt(M.perda_mm2)} mm²`} · estreitos ${M.estreitos ?? '—'} · curvas ${M.curvas ?? '—'}` })));
		} catch (e) { G.append(el('figure', {}, el('figcaption', { text: `${rotuloItem(item)}: ${e.message}` }))); }
	}
}

/* ---------------------------------------------------------------- eventos */
function escolherFerr(f) { E.ferramenta = f; if (f === 'lado' && E.trocos === null) pedirTrocos(); sincronizar(); desenhar(); }
function ligarEventos() {
	new ResizeObserver(dimensionar).observe($('#paineis'));
	$('#f-saco').onchange = $('#f-papel').onchange = () => atualizarFolhas();
	$('#f-folha').onchange = () => { if (E.aba !== 'pecas') { E.aba = 'pecas'; } listar(); };
	const ir = () => {
		const n = lerNumero($('#f-n').value), f = E.idx.folhas.find(f => f.chave === $('#f-folha').value);
		if (!f) return aviso('Escolhe uma folha.', true);
		if (!f.pecas.some(p => p.n === n)) return aviso(`Essa folha não tem a posição ${$('#f-n').value} (vai de ${f.pecas[0].n} a ${f.pecas[f.pecas.length - 1].n}).`, true);
		abrir(`f:${f.chave}:${n}`, {});
	};
	$('#b-ir').onclick = ir; $('#f-n').onkeydown = ev => { if (ev.key === 'Enter') ir(); };
	$('#b-ant').onclick = () => vizinho(-1); $('#b-seg').onclick = () => vizinho(1); $('#b-fav').onclick = favorita;
	$$('#abas button').forEach(b => { b.onclick = () => { E.aba = b.dataset.aba; listar(); }; });
	$('#modo').onchange = ev => { E.modo = ev.target.value; montarPaineis(); guardarSessao(); };
	$('#b-ab').onclick = () => { E.ab = E.ab === 'antes' ? 'depois' : 'antes'; desenhar(); };
	$('#b-inteira').onclick = () => { ajustar(E.peca.janela); desenhar(); guardarSessao(); };
	$('#b-zona').onclick = () => verZona();
	$('#sem-linhas').onchange = ev => { E.semLinhas = ev.target.checked; desenhar(); };
	$('#b-par').onclick = () => pedirPar(true);
	$('#b-anular').onclick = anular; $('#b-refazer').onclick = refazer;
	$('#b-repor').onclick = () => aplicarEstado({ p: E.ini, l: [], item: E.item });
	$$('#ferramentas [data-ferr]').forEach(b => { b.onclick = () => escolherFerr(b.dataset.ferr); });
	$('#troco-v').addEventListener('input', ev => { const tr = trocoAtual(); if (!tr) return; if (!E.trocoAntes) E.trocoAntes = estado(); definirTroco(tr, Number(ev.target.value)); sincronizar(); });
	$('#troco-v').addEventListener('change', () => {
		const a = E.trocoAntes; E.trocoAntes = null;
		if (a && !mesmoEstado(a, estado())) { E.undo.push(a); if (E.undo.length > 200) E.undo.shift(); E.redo = []; }
		sincronizar(); agendar(true, false); guardarSessao();
	});
	$('#troco-repor').onclick = () => { const tr = trocoAtual(); if (tr && deltaDe(tr)) aplicarEstado({ p: E.params, l: E.locais.filter(a => !eDoTroco(tr, a)), item: E.item }); };
	$('#b-limpar').onclick = limparLocais; $('#b-ajustar').onclick = ajustarSozinho;
	const lerAj = (id, lo, hi, campo) => { const i = $(id); i.value = pt(E[campo], 2); i.onchange = () => { const v = lerNumero(i.value); if (!isFinite(v) || v < lo || v > hi) { i.classList.add('invalido'); aviso(`Escreve um número de ${pt(lo)} a ${pt(hi)}.`, true); return; } i.classList.remove('invalido'); E[campo] = v; guardarSessao(); desenhar(); }; };
	lerAj('#aj-raio', .2, 3, 'raio'); lerAj('#aj-forca', .01, .3, 'forca');
	$('#b-png').onclick = async () => {
		const [W, H] = tamanhoPainel(), V = E.V, [x, y, w, h] = E.peca.janela, zona = [V.cx - W / 2 / V.z, V.cy - H / 2 / V.z, W / V.z, H / V.z];
		const dentro = zona[2] < w * .9 || zona[3] < h * .9;
		try { const r = await api('/api/png', { item: E.item, parametros: E.params, locais: E.locais, zona: dentro ? zona : null, sessao: SESSAO }); descarregar(await r.blob(), (r.headers.get('Content-Disposition') || '').match(/filename="?([^";]+)/)?.[1] || 'face.png'); aviso('Imagem guardada (também fica na pasta de trabalho do debugger).'); } catch (e) { aviso('Sem imagem: ' + e.message, true); }
	};
	$('#exp-guardar').onclick = async () => { const d = await guardarExperiencia(); if (d) { E.guardado = d.nome; E.guardadoParams = { ...E.params }; E.guardadoLocais = E.locais.slice(); sincronizar(); guardarSessao(); listarExperiencias(); aviso(`Guardada «${d.nome}». Os valores do programa não mudaram.`); } };
	$('#exp-exportar').onclick = async () => { if (!$('#exp-nome').value.trim()) $('#exp-nome').value = 'experiencia'; const d = await guardarExperiencia({ so_devolver: true }); if (d) descarregar(new Blob([JSON.stringify(d, null, 1)], { type: 'application/json' }), d.nome.replace(/\s+/g, '_') + '.json'); };
	$('#exp-importar').onclick = () => $('#exp-ficheiro').click();
	$('#exp-ficheiro').onchange = async ev => {
		const f = ev.target.files[0]; ev.target.value = ''; if (!f) return;
		let d;
		try { d = JSON.parse(await f.text()); } catch (_) { return aviso('Esse ficheiro não é JSON válido (NaN e infinitos não são aceites).', true); }
		try { await receberExperiencia(await apiJ('/api/validar', d), null); aviso('Importada. Guarda-a com um nome se a quiseres manter.'); } catch (e) { aviso('Recusada: ' + e.message, true); }
	};
	$$('[data-lote]').forEach(b => { b.onclick = () => iniciarLote(b.dataset.lote); });
	$('#ll-fechar').onclick = () => { $('#lado-a-lado').hidden = true; };
	document.addEventListener('click', ev => { const m = $('#camadas-menu'); if (m.open && !m.contains(ev.target)) m.open = false; });
	document.addEventListener('keydown', ev => {
		const escrever = /^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName) && ev.target.type !== 'range' && ev.target.type !== 'checkbox';
		if ((ev.ctrlKey || ev.metaKey) && !escrever) {
			const k = ev.key.toLowerCase();
			if (k === 'z' && !ev.shiftKey) { ev.preventDefault(); anular(); } else if (k === 'y' || (k === 'z' && ev.shiftKey)) { ev.preventDefault(); refazer(); }
			return;
		}
		if (escrever || ev.altKey) return;
		if (ev.key === ',') vizinho(-1); else if (ev.key === '.') vizinho(1);
		else if (ev.key.toLowerCase() === 'b') { if (E.modo !== 'ab') { E.modo = 'ab'; $('#modo').value = 'ab'; montarPaineis(); } else { E.ab = E.ab === 'antes' ? 'depois' : 'antes'; desenhar(); } }
		else if (ev.key.toLowerCase() === 'h' && !ev.repeat) { E.semLinhas = true; desenhar(); }
		else if (ev.key.toLowerCase() === 'f') favorita();
		else if (ev.key === '1' || ev.key === '2' || ev.key === '3' || ev.key === '4') escolherFerr(['ver', 'mais', 'menos', 'lado'][Number(ev.key) - 1]);
		else if (ev.key === 'Escape') $('#lado-a-lado').hidden = true;
	});
	document.addEventListener('keyup', ev => { if (ev.key.toLowerCase() === 'h') { E.semLinhas = $('#sem-linhas').checked; desenhar(); } });
}
arrancar().catch(e => { const p = $('#arranque-passo'); if (p) p.textContent = 'Erro: ' + e.message; else aviso(e.message, true); });
