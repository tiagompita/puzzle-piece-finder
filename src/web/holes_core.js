/* Núcleo do molde do buraco partilhado pelas duas GUIs (F5 parte 2, 2026-11-30): rótulos da confiança, os grupos da
 * página «Buracos» (holes.js na interface completa, Diagnóstico › Buracos na nova) e a formatação dos números. Puro:
 * só usa ``fmt`` de core.js. A lógica é a de antes (só mudou de ficheiro).
 */
"use strict";

const HOLE_CONF_TXT = { alta: "confiança alta", media: "confiança média", sem: "sem candidata fiável" };
const HOLE_CONF_SHORT = { alta: "alta", media: "média", sem: "sem fiável" };
const fmtMargin = (m) => (m === null || m === undefined ? "—" : (m > 999 ? "> 999" : fmt(m, 2)));
const altaPct = (c) => (c && c.precisao !== null && c.precisao !== undefined ? `${fmt(100 * c.precisao, 0)} %` : "—");
const altaIc = (c) => (c && c.ic95 ? ` (IC 95 % ${fmt(100 * c.ic95[0], 0)}–${fmt(100 * c.ic95[1], 0)} %)` : "");
/** Rótulo da página «Buracos» (decisão de GUI, M11_CRITERIOS §8): `media` com 1 vizinha mostra-se como «baixa». */
const HOLE_GROUP_TXT = { alta_pausa: "alta · em pausa", alta_buscar: "alta · em «Vai buscar»", conflito: "alta · afetação em conflito",
  media: "média", baixa: "baixa (1 vizinha)", sem: "sem candidata fiável" };
const HOLE_GROUP_HELP = {
  alta_pausa: "≥ 3 rejeições nas últimas 20 decisões alta: estas sugestões saíram de «Vai buscar» até as reativares.",
  alta_buscar: "já estão em «Vai buscar»; ficam aqui só para referência.",
  conflito: "a candidata nº 1 ficou atribuída a outro buraco na afetação conjunta: não é sugestão.",
  media: "≥ 2 vizinhas mas margem < 1,5, ou candidata única com margem: confirma pelo encaixe físico.",
  baixa: "vizinha única: o molde não chega para decidir; nunca é alta.",
  sem: "nenhuma solta passa a rejeição com margem; as 3 mais próximas ficam só para orientar.",
};
/** O grupo de um buraco de ``GET /api/holes`` (``x``) com o estado ``alta`` (``buracos_alta`` de /api/fetch, ou null). */
function holeGroupOf(x, alta) {
  if (x.confianca === "alta") {
    const c0 = x.candidatas[0];
    if (!c0 || c0.rank !== 1 || (x.atribuida && x.atribuida !== c0.piece)) return "conflito";
    return alta && alta.em_pausa ? "alta_pausa" : "alta_buscar";
  }
  if (x.confianca === "media") return x.m === 1 ? "baixa" : "media";
  return "sem";
}
