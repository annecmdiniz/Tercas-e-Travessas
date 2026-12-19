# -*- coding: utf-8 -*-
"""Método das faixas finitas (FSM) para perfis Ue — curva de assinatura (m = 1, extremidades
simplesmente apoiadas), no espírito do CUFSM (B. W. Schafer). Unidades: kN, cm.

Seção: linha média da NBR 6355:2012 com cantos arredondados (3 faixas por canto).
Matrizes da faixa obtidas por integração da energia: dependência longitudinal analítica
(sen² e cos² → a/2) e transversal por Gauss (exata para os polinômios envolvidos)."""
import numpy as np
from scipy.linalg import eigh

E_DEF, NU_DEF, G_DEF = 20000.0, 0.3, 7700.0      # kN/cm²

# ---------------------------------------------------------------- geometria
def ue_nodes(bw, bf, D, t, ri, n_lip=1, n_fl=4, n_web=10, n_corner=3):
    """Nós da linha média (cm) de um Ue: lábio inferior → mesa inf. → alma → mesa sup. → lábio sup.
    bw, bf, D, t, ri em mm. Retorna (xy [n,2] em cm, t em cm)."""
    tc = t / 10.0; rm = (ri + t / 2.0) / 10.0
    am, bm, cm = (bw - t) / 10.0, (bf - t) / 10.0, (D - t / 2.0) / 10.0
    c = cm - rm
    pts = []
    def line(p0, p1, n, first):
        for k in range(0 if first else 1, n + 1):
            s = k / n; pts.append((p0[0] + s * (p1[0] - p0[0]), p0[1] + s * (p1[1] - p0[1])))
    def arc(cx, cy, a0, a1, n):
        for k in range(1, n + 1):
            a = a0 + (a1 - a0) * k / n; pts.append((cx + rm * np.cos(a), cy + rm * np.sin(a)))
    # lábio inferior (ponta → canto)
    line((bm, rm + c), (bm, rm), n_lip, True)
    arc(bm - rm, rm, 0.0, -np.pi / 2, n_corner)                 # canto lábio/mesa inferior
    line((bm - rm, 0.0), (rm, 0.0), n_fl, False)                 # mesa inferior
    arc(rm, rm, -np.pi / 2, -np.pi, n_corner)                    # canto mesa/alma inferior
    line((0.0, rm), (0.0, am - rm), n_web, False)                # alma
    arc(rm, am - rm, np.pi, np.pi / 2, n_corner)                 # canto alma/mesa superior
    line((rm, am), (bm - rm, am), n_fl, False)                   # mesa superior
    arc(bm - rm, am - rm, np.pi / 2, 0.0, n_corner)              # canto mesa/lábio superior
    line((bm, am - rm), (bm, am - rm - c), n_lip, False)         # lábio superior
    return np.array(pts), tc

def section_props(xy, t):
    """Propriedades da linha média discretizada (A, xc, yc, Ix, Iy) em cm."""
    p0, p1 = xy[:-1], xy[1:]
    L = np.hypot(*(p1 - p0).T); A = (L * t).sum()
    mid = (p0 + p1) / 2
    xc, yc = (mid[:, 0] * L * t).sum() / A, (mid[:, 1] * L * t).sum() / A
    dx, dy = (p1 - p0).T
    Ix = (t * L * ((p0[:, 1] - yc) ** 2 + (p0[:, 1] - yc) * (p1[:, 1] - yc) + (p1[:, 1] - yc) ** 2) / 3).sum()
    Iy = (t * L * ((p0[:, 0] - xc) ** 2 + (p0[:, 0] - xc) * (p1[:, 0] - xc) + (p1[:, 0] - xc) ** 2) / 3).sum()
    return dict(A=A, xc=xc, yc=yc, Ix=Ix, Iy=Iy)

# ---------------------------------------------------------------- matrizes da faixa
_GP, _GW = np.polynomial.legendre.leggauss(6)
_GP = (_GP + 1) / 2; _GW = _GW / 2                                # em [0,1]

def strip_matrices(b, t, a, T1, T2, E=E_DEF, nu=NU_DEF, G=G_DEF):
    """Rigidez elástica e geométrica (8×8) de uma faixa, dofs locais [u1 v1 w1 θ1 u2 v2 w2 θ2].
    u: transversal no plano (∝ sen), v: longitudinal (∝ cos), w: normal (∝ sen), θ = ∂w/∂x.
    T1, T2: tensões longitudinais nas bordas (compressão positiva)."""
    k = np.pi / a
    E1 = E / (1 - nu ** 2)
    Dm = t * np.array([[E1, nu * E1, 0], [nu * E1, E1, 0], [0, 0, G]])
    Db = t ** 3 / 12 * np.array([[E1, nu * E1, 0], [nu * E1, E1, 0], [0, 0, G]])
    K = np.zeros((8, 8)); Kg = np.zeros((8, 8))
    iu, iv, iw = [0, 4], [1, 5], [2, 3, 6, 7]
    for xi, wgt in zip(_GP, _GW):
        N = np.array([1 - xi, xi]); dN = np.array([-1.0, 1.0]) / b
        H = np.array([1 - 3 * xi ** 2 + 2 * xi ** 3, b * (xi - 2 * xi ** 2 + xi ** 3),
                      3 * xi ** 2 - 2 * xi ** 3, b * (-xi ** 2 + xi ** 3)])
        d2H = np.array([(-6 + 12 * xi), b * (-4 + 6 * xi), (6 - 12 * xi), b * (-2 + 6 * xi)]) / b ** 2
        dH = np.array([(-6 * xi + 6 * xi ** 2), b * (1 - 4 * xi + 3 * xi ** 2), (6 * xi - 6 * xi ** 2), b * (-2 * xi + 3 * xi ** 2)]) / b
        # membrana: u = N·u sen, v = N·v cos/k  ->  εx = N'u sen ; εy = -N v sen ; γxy = (k N u + N' v / k) cos
        Bm = np.zeros((3, 8))
        Bm[0, iu] = dN; Bm[1, iv] = -N
        Bm[2, iu] = k * N; Bm[2, iv] = dN / k
        # flexão: κx = -H'' w sen ; κy = k² H w sen ; κxy = -2k H' w cos
        Bb = np.zeros((3, 8))
        Bb[0, iw] = -d2H; Bb[1, iw] = k ** 2 * H; Bb[2, iw] = -2 * k * dH
        jac = b * wgt * a / 2                                    # ∫sen² = ∫cos² = a/2
        K += jac * (Bm.T @ Dm @ Bm + Bb.T @ Db @ Bb)
        sig = T1 * (1 - xi) + T2 * xi
        # geométrica: ∂u/∂y = k N u cos ; ∂v/∂y = -N v sen ; ∂w/∂y = k H w cos
        Gu = np.zeros(8); Gu[iu] = k * N
        Gv = np.zeros(8); Gv[iv] = -N
        Gw = np.zeros(8); Gw[iw] = k * H
        Kg += jac * t * sig * (np.outer(Gu, Gu) + np.outer(Gv, Gv) + np.outer(Gw, Gw))
    return K, Kg

def assemble(xy, t, a, stress):
    """stress: tensão longitudinal em cada nó (compressão positiva)."""
    n = len(xy); K = np.zeros((4 * n, 4 * n)); Kg = np.zeros_like(K)
    for e in range(n - 1):
        (x1, y1), (x2, y2) = xy[e], xy[e + 1]
        b = np.hypot(x2 - x1, y2 - y1); c, s = (x2 - x1) / b, (y2 - y1) / b
        ke, kge = strip_matrices(b, t, a, stress[e], stress[e + 1])
        # local (u,v,w,θ) ← global (X,Y=long.,Z,Θ):  u = cX + sZ ; w = -sX + cZ
        R = np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]])
        T = np.zeros((8, 8)); T[:4, :4] = R; T[4:, 4:] = R
        idx = np.r_[4 * e:4 * e + 8]
        K[np.ix_(idx, idx)] += T.T @ ke @ T
        Kg[np.ix_(idx, idx)] += T.T @ kge @ T
    return K, Kg

def load_factor(xy, t, a, stress):
    K, Kg = assemble(xy, t, a, stress)
    mu = eigh(Kg, K, eigvals_only=True)                         # μ = 1/λ
    mu = mu[mu > 1e-12]
    return 1.0 / mu.max() if mu.size else np.inf

# ---------------------------------------------------------------- casos de carga e curva de assinatura
def ref_stress(xy, props, case):
    """Tensão (compressão +) para esforço unitário: 'N' (1 kN), 'Mx' (1 kN·cm, mesa sup. comprimida),
    'My+' / 'My-' (1 kN·cm em torno do eixo y; + comprime o lado da alma)."""
    if case == "N":
        return np.full(len(xy), 1.0 / props["A"])
    if case == "Mx":
        return (xy[:, 1] - props["yc"]) / props["Ix"]
    if case == "My+":
        return (props["xc"] - xy[:, 0]) / props["Iy"]
    if case == "My-":
        return (xy[:, 0] - props["xc"]) / props["Iy"]
    raise ValueError(case)

def signature(xy, t, props, case, lengths=None):
    if lengths is None: lengths = np.logspace(0, 3, 90)          # 1 a 1000 cm
    st = ref_stress(xy, props, case)
    lf = np.array([load_factor(xy, t, a, st) for a in lengths])
    return lengths, lf

def minima(lengths, lf):
    """Mínimos locais da curva de assinatura (posição, valor), refinados por parábola em log(L)."""
    out = []
    for i in range(1, len(lf) - 1):
        if lf[i] < lf[i - 1] and lf[i] <= lf[i + 1]:
            x = np.log(lengths[i - 1:i + 2]); y = lf[i - 1:i + 2]
            A = np.polyfit(x, y, 2)
            xv = -A[1] / (2 * A[0]) if A[0] > 0 else x[1]
            out.append((float(np.exp(xv)), float(np.polyval(A, xv))))
    return out

def critical(bw, bf, D, t, ri, case, refine=True):
    """Mℓ e Mdist (ou Nℓ, Ndist) por mínimos da curva de assinatura.
    Retorna dict com local, Llocal, dist, Ldist (esforço em kN ou kN·cm)."""
    xy, tc = ue_nodes(bw, bf, D, t, ri)
    pr = section_props(xy, tc)
    L, lf = signature(xy, tc, pr, case)
    mins = minima(L, lf)
    if refine:
        ref = []
        for Lm, _ in mins:
            Ls = np.linspace(Lm * 0.85, Lm * 1.15, 13)
            v = np.array([load_factor(xy, tc, a, ref_stress(xy, pr, case)) for a in Ls])
            j = int(v.argmin()); ref.append((Ls[j], v[j]))
        mins = ref
    res = dict(props=pr, curve=(L, lf), minima=mins)
    res["local"], res["Llocal"] = (mins[0][1], mins[0][0]) if mins else (None, None)
    res["dist"], res["Ldist"] = (mins[1][1], mins[1][0]) if len(mins) > 1 else (None, None)
    return res
