"""Extração: a peça inteira volta do limiar de cor (ronda 2026-12-18, ``segmentation._adopt_whole_components``).

Cenas sintéticas a 300 dpi em três papéis (o verde do projeto, o laranja medido nas folhas de 2026-12-18 e um rosa
que nenhuma folha teve): o que o 1.º passo cortou ou largou volta, a sombra colada ao contorno fica de fora, duas
peças encostadas por uma ponte são separadas na ponte, e a risca clara da borda do papel sai sem levar peças.
"""
import cv2
import numpy as np
import pytest
from PIL import Image

from src.leitura import segmentation as S
from synth import MMPP, PAPERS, lab_to_rgb, mask_iou, paint_lab, paper_sheet

PAPEIS = sorted(PAPERS)
MM2 = MMPP * MMPP
# seis peças em duas filas (a direção da sombra pede pelo menos cinco)
SPECS6 = [((x * MMPP, y * MMPP), k) for y in (150, 520) for x, k in ((250, "BTBT"), (800, "TBTB"), (1350, "BTBT"))]


def _contorno(mask):
    return S._largest_filled(mask.astype(np.uint8))[0]


def _registo(mask, rgb, index, cluster=False):
    r = S._scan_record(_contorno(mask), rgb, 0.02, False)
    r.update(is_cluster=cluster, refined=not cluster, index=index, touches_frame=False, touches_strip=False)
    return r


def _lab(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)


def _papel8(papel):
    px = np.array([[lab_to_rgb(PAPERS[papel])]], np.uint8)
    return cv2.cvtColor(px, cv2.COLOR_RGB2LAB)[0, 0].astype(np.float32)


def _cortada(mask, frac=0.62):
    """A máscara sem a parte de baixo (o 1.º passo cortou a peça e deitou fora o bocado mais pequeno)."""
    ys = np.nonzero(mask.any(1))[0]
    corte = int(ys[0] + frac * (ys[-1] - ys[0]))
    m = mask.copy()
    m[corte:] = False
    return m


def _adotar(pecas, thr, rgb, papel, com_cor=True):
    return S._adopt_whole_components(pecas, thr, rgb, MMPP, 0.02, False, _lab(rgb) if com_cor else None,
                                     _papel8(papel) if com_cor else None)


@pytest.mark.parametrize("papel", PAPEIS)
def test_peca_cortada_volta_inteira(papel):
    rgb, masks = paper_sheet(papel)
    thr = (np.logical_or.reduce(masks) * 255).astype(np.uint8)
    pecas = [_registo(_cortada(masks[0]), rgb, 0)] + [_registo(m, rgb, i) for i, m in enumerate(masks[1:], 1)]
    antes = [np.array(p["contour"]) for p in pecas]
    assert mask_iou(pecas[0]["contour"], masks[0]) < 0.75
    mudadas, removidas = _adotar(pecas, thr, rgb, papel)
    assert mudadas == [0] and removidas == []
    assert mask_iou(pecas[0]["contour"], masks[0]) > 0.99
    assert pecas[0]["inteira_mm2"] > 50
    for p, c in zip(pecas[1:], antes[1:]):                 # as outras ficam iguais, ponto a ponto
        assert np.array_equal(np.array(p["contour"]), c) and "inteira_mm2" not in p


@pytest.mark.parametrize("papel", PAPEIS)
def test_sombra_colada_ao_contorno_fica_de_fora(papel):
    """Uma mancha de papel escurecido (sombra) com 2,6 mm de espessura por baixo do meio do lado de baixo está no
    limiar e a banda do 1.º passo cortou-a: não entra na peça. Sem a cor (controlo) entrava: o teste morde."""
    rgb, masks = paper_sheet(papel)
    m0 = masks[0]
    ys, xs = np.nonzero(m0)
    xc = int(xs[ys > ys.max() - 3].mean())
    y1 = np.nonzero(m0[:, xc])[0].max()
    sombra = np.zeros_like(m0)
    sombra[y1 - 4:y1 + int(round(2.6 / MMPP)), xc - 26:xc + 27] = True
    sombra &= ~m0
    L, a, b = PAPERS[papel]
    paint_lab(rgb, sombra, (L * 0.5, a * 0.5, b * 0.5))
    thr = ((np.logical_or.reduce(masks) | sombra) * 255).astype(np.uint8)
    pecas = [_registo(m, rgb, i) for i, m in enumerate(masks)]
    antes = np.array(pecas[0]["contour"])
    assert _adotar(pecas, thr, rgb, papel) == ([], [])
    assert np.array_equal(np.array(pecas[0]["contour"]), antes)
    pecas = [_registo(m, rgb, i) for i, m in enumerate(masks)]
    mudadas, _ = _adotar(pecas, thr, rgb, papel, com_cor=False)
    assert mudadas == [0]


def _com_sombra(rgb, masks, papel, dx=-7, dy=6):
    """Pinta a sombra de cada peça no papel: a peça deslocada (para a esquerda e para baixo), mais escura."""
    L, a, b = PAPERS[papel]
    for m in masks:
        s = np.roll(np.roll(m, dy, axis=0), dx, axis=1) & ~np.logical_or.reduce(masks)
        paint_lab(rgb, s, (L * 0.55, a * 0.8, b * 0.8))
    return rgb


@pytest.mark.parametrize("papel", PAPEIS)
def test_direcao_da_sombra_mede_se_no_papel(papel):
    rgb, masks = paper_sheet(papel, specs=SPECS6)
    pecas = [_registo(m, rgb, i) for i, m in enumerate(masks)]
    assert S._shadow_direction(pecas, _lab(rgb), _papel8(papel), MMPP) is None      # sem sombra a folha não diz
    _com_sombra(rgb, masks, papel)
    u = S._shadow_direction(pecas, _lab(rgb), _papel8(papel), MMPP)
    assert u is not None and u[0] < -0.5 and u[1] > 0.4


def _mordida(papel, lado, arte=True):
    """Folha com sombra, a peça 0 com uma mordida de 3 mm x 1 mm que a banda deixou no lado dado."""
    rgb, masks = paper_sheet(papel, specs=SPECS6)
    _com_sombra(rgb, masks, papel)
    m0 = masks[0]
    ys, xs = np.nonzero(m0)
    yc = int(ys.mean())
    linha = np.nonzero(m0[yc])[0]
    mord = np.zeros_like(m0)
    if lado == "direito":
        mord[yc - 18:yc + 18, linha.max() - 12:linha.max() + 1] = True
    else:
        mord[yc - 18:yc + 18, linha.min():linha.min() + 13] = True
    mord &= m0
    L, a, b = PAPERS[papel]
    paint_lab(rgb, mord, (L + 6, a * 0.8, b * 0.8) if arte else (L * 0.5, a * 0.5, b * 0.5))
    thr = (np.logical_or.reduce(masks) * 255).astype(np.uint8)
    pecas = [_registo(m0 & ~mord, rgb, 0)] + [_registo(m, rgb, i) for i, m in enumerate(masks[1:], 1)]
    return rgb, masks, thr, pecas


@pytest.mark.parametrize("papel", PAPEIS)
def test_mordida_pequena_volta_so_no_lado_iluminado_e_so_arte(papel, monkeypatch):
    """Com o interruptor ligado, uma mordida de ~1 mm que a banda deixou volta quando está no lado iluminado e o que
    lá está é arte (aqui da cor do papel, mais clara); no lado da sombra, ou com cor de papel em sombra, fica."""
    monkeypatch.setattr(S, "_WHOLE_BITES", True)
    rgb, masks, thr, pecas = _mordida(papel, "direito")
    assert _adotar(pecas, thr, rgb, papel)[0] == [0]
    assert mask_iou(pecas[0]["contour"], masks[0]) > 0.995
    rgb, masks, thr, pecas = _mordida(papel, "esquerdo")
    assert _adotar(pecas, thr, rgb, papel) == ([], [])
    rgb, masks, thr, pecas = _mordida(papel, "direito", arte=False)
    assert _adotar(pecas, thr, rgb, papel) == ([], [])


def test_mordida_pequena_fica_com_o_interruptor_desligado(monkeypatch):
    monkeypatch.setattr(S, "_WHOLE_BITES", False)
    rgb, masks, thr, pecas = _mordida("verde", "direito")
    antes = np.array(pecas[0]["contour"])
    assert _adotar(pecas, thr, rgb, "verde") == ([], [])
    assert np.array_equal(np.array(pecas[0]["contour"]), antes)


def test_fragmentos_de_uma_peca_sao_uma_peca():
    rgb, masks = paper_sheet("verde")
    thr = (np.logical_or.reduce(masks) * 255).astype(np.uint8)
    cima = _cortada(masks[0])
    baixo = masks[0] & ~cima
    pecas = [_registo(cima, rgb, 0), _registo(baixo, rgb, 1)] + [_registo(m, rgb, i) for i, m in enumerate(masks[1:], 2)]
    mudadas, removidas = _adotar(pecas, thr, rgb, "verde")
    assert removidas == [1] and mudadas == [0] and len(pecas) == 4
    assert [p["index"] for p in pecas] == [0, 1, 2, 3]
    assert mask_iou(pecas[0]["contour"], masks[0]) > 0.99


def test_peca_que_o_primeiro_passo_largou_e_acrescentada():
    rgb, masks = paper_sheet("laranja")
    thr = (np.logical_or.reduce(masks) * 255).astype(np.uint8)
    pecas = [_registo(m, rgb, i) for i, m in enumerate(masks[1:])]
    mudadas, removidas = _adotar(pecas, thr, rgb, "laranja")
    assert removidas == [] and mudadas == [3] and len(pecas) == 4
    assert pecas[3]["nova"] is True and pecas[3]["refined"] and not pecas[3]["is_cluster"]
    assert mask_iou(pecas[3]["contour"], masks[0]) > 0.99
    assert abs(pecas[3]["inteira_mm2"] - masks[0].sum() * MM2) < 2.0


def _encostadas():
    """Duas peças uma por cima da outra, encaixe contra encaixe, ligadas por uma ponte de 1,5 mm (sombra)."""
    from synth import L0
    specs = [((300 * MMPP, 60 * MMPP), "FFTF"), ((300 * MMPP, 60 * MMPP + L0 + 11.0), "TFFF"),
             ((900 * MMPP, 200 * MMPP), "BTBT"), ((1300 * MMPP, 200 * MMPP), "TBTB"), ((1300 * MMPP, 520 * MMPP), "BTBT")]
    rgb, masks = paper_sheet("verde", specs=specs)
    a, b = masks[0], masks[1]
    ya, yb = np.nonzero(a.any(1))[0].max(), np.nonzero(b.any(1))[0].min()
    xc = int(np.nonzero(a[ya - 3])[0].mean())
    ponte = np.zeros_like(a)
    w = int(round(0.75 / MMPP))
    ponte[ya - 2:yb + 3, xc - w:xc + w + 1] = True
    ponte &= ~(a | b)
    L, aa, bb = PAPERS["verde"]
    paint_lab(rgb, ponte, (L * 0.45, aa * 0.45, bb * 0.45))
    thr = ((np.logical_or.reduce(masks) | ponte) * 255).astype(np.uint8)
    return rgb, masks, thr


def test_pecas_encostadas_por_uma_ponte_sao_separadas_na_ponte():
    rgb, masks, thr = _encostadas()
    pecas = [_registo(_cortada(masks[0], 0.5), rgb, 0)] + [_registo(m, rgb, i) for i, m in enumerate(masks[1:], 1)]
    mudadas, removidas = _adotar(pecas, thr, rgb, "verde")
    assert removidas == [] and 0 in mudadas
    assert mask_iou(pecas[0]["contour"], masks[0]) > 0.97     # inteira, com o seu encaixe
    assert mask_iou(pecas[1]["contour"], masks[1]) > 0.97     # e a vizinha não ganhou nada dela


def test_cluster_do_primeiro_passo_passa_a_peca_quando_a_parte_tem_forma_de_peca():
    rgb, masks, thr = _encostadas()
    mau = _cortada(masks[0], 0.5)
    pecas = [_registo(mau, rgb, 0, cluster=True)] + [_registo(m, rgb, i) for i, m in enumerate(masks[1:], 1)]
    pecas[0]["piece_type"] = "cluster"
    mudadas, _ = _adotar(pecas, thr, rgb, "verde")
    assert 0 in mudadas and pecas[0]["is_cluster"] is False and pecas[0]["refined"] and "piece_type" not in pecas[0]
    assert mask_iou(pecas[0]["contour"], masks[0]) > 0.97


def test_cluster_sozinho_fica_como_estava():
    rgb, masks = paper_sheet("verde")
    thr = (np.logical_or.reduce(masks) * 255).astype(np.uint8)
    pecas = [_registo(_cortada(masks[0]), rgb, 0, cluster=True)] + [_registo(m, rgb, i) for i, m in enumerate(masks[1:], 1)]
    assert _adotar(pecas, thr, rgb, "verde") == ([], [])


def test_crescer_pela_largura_da_o_encaixe_ao_corpo_do_seu_pescoco():
    """Um botão ligado a um corpo por um pescoço de 3 mm e a outro por uma ponte de 1 mm vai com o do pescoço."""
    m = np.zeros((200, 120), np.uint8)
    m[10:80, 20:100] = 1                                   # corpo A
    m[80:100, 42:78] = 1                                   # pescoço de A (36 px = 3 mm)
    cv2.circle(m, (60, 112), 24, 1, -1)                    # botão de A
    m[134:142, 54:66] = 1                                  # ponte (12 px = 1 mm)
    m[140:195, 20:100] = 1                                 # corpo B
    dt = cv2.distanceTransform(np.pad(m, 1), cv2.DIST_L2, 5)
    seeds = np.zeros(dt.shape, np.int32)
    seeds[20:70, 30:90] = 1
    seeds[155:185, 30:90] = 2
    lab = S._grow_by_width(dt, seeds, 20.0)[1:-1, 1:-1]
    assert (lab[m > 0] > 0).all()
    assert (lab[100:130, 45:75][m[100:130, 45:75] > 0] == 1).all()
    assert (lab[150:190, 25:95] == 2).all()


# ---------------------------------------------------------------- risca da borda do papel
def _risca(papel="verde", presa=True, clara=True):
    rgb, masks = paper_sheet(papel, specs=[((1600 * MMPP, 300 * MMPP), "BTBT"), ((300 * MMPP, 300 * MMPP), "TBTB"),
                                           ((700 * MMPP, 300 * MMPP), "BTBT"), ((1100 * MMPP, 300 * MMPP), "TBTB")])
    H, W = rgb.shape[:2]
    risca = np.zeros((H, W), bool)
    x0 = W - 30
    risca[40:H - 40, x0:x0 + 12] = True                    # 1 mm de largura, a 1,5 mm da borda direita
    if presa:                                              # a peça da direita encosta à risca
        ys, xs = np.nonzero(masks[0])
        liga = np.zeros_like(risca)
        liga[int(ys.mean()) - 60:int(ys.mean()) + 60, xs.max() - 2:x0 + 1] = True
        masks[0] = masks[0] | (liga & ~risca)
        paint_lab(rgb, liga & ~risca, (30.0, 10.0, -45.0), noise=6.0)
    L, a, b = PAPERS[papel]
    paint_lab(rgb, risca, (min(98.0, L + 16), a * 0.35, b * 0.35) if clara else (L * 0.45, a * 0.2, b * 0.2))
    thr = ((np.logical_or.reduce(masks) | risca) * 255).astype(np.uint8)
    return rgb, masks, risca, thr


@pytest.mark.parametrize("papel", PAPEIS)
def test_risca_clara_da_borda_sai_e_a_peca_fica(papel):
    rgb, masks, risca, thr = _risca(papel)
    m = S._frame_line_mask(thr, MMPP, _lab(rgb), _papel8(papel))
    assert m is not None
    assert (m[risca] > 0).mean() > 0.95
    assert ((m > 0) & masks[0]).sum() * MM2 < 1.5          # da peça encostada só sai a costura


def test_risca_escura_fica_como_estava():
    rgb, masks, risca, thr = _risca("verde", clara=False)
    assert S._frame_line_mask(thr, MMPP, _lab(rgb), _papel8("verde")) is None
    assert S._frame_line_mask(thr, MMPP) is not None        # sem a cor, a geometria sozinha via a risca


def test_pecas_encostadas_a_borda_nao_sao_risca():
    """Uma coluna de peças encostadas umas às outras, com o lado liso na borda da folha, é larga: não é uma risca;
    a mesma coluna reduzida a 1,7 mm de largura, um pouco dentro da folha, é."""
    H, W = 1200, 900
    thr = np.zeros((H, W), np.uint8)
    thr[100:1100, W - 219:W] = 255                         # 18,5 mm de largura, 85 mm de comprimento
    thr[300:520, 200:420] = 255
    assert S._frame_line_mask(thr, MMPP) is None
    thr[100:1100, W - 219:W] = 0
    thr[100:1100, W - 30:W - 10] = 255
    assert S._frame_line_mask(thr, MMPP) is not None


# ---------------------------------------------------------------- de ponta a ponta, em qualquer papel
@pytest.mark.parametrize("papel", PAPEIS)
def test_segment_scan_da_as_mesmas_pecas_em_qualquer_papel(papel):
    """As mesmas 4 peças em três papéis: 4 peças, cada uma com a sua forma (IoU), e a mesma área de papel para
    papel (nenhuma regra depende da cor do papel)."""
    rgb, masks = paper_sheet(papel)
    r = S.segment_scan(Image.fromarray(rgb), dpi=300, normalize_rotation=False)
    assert "error" not in r and r["count"] == 4
    for m in masks:
        best = max(r["pieces"], key=lambda p: mask_iou(p["contour"], m))
        assert mask_iou(best["contour"], m) > 0.97
        assert abs(best["area_px"] - m.sum()) * MM2 < 4.0
