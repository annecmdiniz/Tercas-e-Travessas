# -*- coding: utf-8 -*-
"""Motor de verificação de terças Ue biapoiadas — ABNT NBR 14762:2010.

Unidades internas: kN, cm (tensões em kN/cm²; 1 kN/cm² = 10 MPa).
Geometria: modelo linear da NBR 6355:2012, Anexo A (linha média, cantos com u1 = 1,571 rm),
o mesmo usado nas tabelas de perfis e no DobraDim.

Origem dos eixos para a seção efetiva: x sobre a linha média da alma (positivo para os enrijecedores),
y sobre a linha média da mesa inferior (positivo para cima). "Flexão em x" = flexão em torno do eixo de
maior inércia (eixo de simetria do Ue), como na NBR 14762.
"""
import math

E, G, NU = 20000.0, 7700.0, 0.3          # kN/cm²
GAMMA = 1.10
KGF = 0.00980665                          # kN/kgf

# ============================================================== geometria e propriedades brutas
class Section:
    """Perfil Ue. Dimensões nominais externas em mm (bw, bf, D, t, ri)."""

    def __init__(self, bw, bf, D, t, ri, nome="", m=None, fonte=""):
        self.nome, self.fonte = nome or f"Ue {bw:g}x{bf:g}x{D:g}x{t:g}", fonte
        self.dim = dict(bw=bw, bf=bf, D=D, t=t, ri=ri)
        self.tc = t / 10.0
        self.rm = (ri + t / 2.0) / 10.0
        self.am, self.bm, self.cm = (bw - t) / 10.0, (bf - t) / 10.0, (D - t / 2.0) / 10.0
        self.a = self.am - 2 * self.rm                 # alma plana (h)
        self.b = self.bm - 2 * self.rm                 # mesa plana
        self.c = self.cm - self.rm                     # enrijecedor plano (d)
        self.u1 = 1.571 * self.rm
        self.flats = self._flats()
        g = props(self.pieces({}))
        self.A, self.xc, self.yc, self.Ix, self.Iy = g["A"], g["xc"], g["yc"], g["Ix"], g["Iy"]
        self.m = m if m else self.A * 0.785            # kg/m (ρ = 7850 kg/m³)
        self._torsion()
        tt = self.tc
        self.Wx = self.Ix / (self.am / 2 + tt / 2)
        self.xg = self.xc + tt / 2                     # do centróide à face externa da alma
        self.Wy_alma = self.Iy / self.xg
        self.Wy_borda = self.Iy / (self.bm + tt / 2 - self.xc)
        self.rx, self.ry = math.sqrt(self.Ix / self.A), math.sqrt(self.Iy / self.A)

    # elementos planos: p1 -> p2 ; para enrijecedor p1 = extremidade apoiada (canto), p2 = borda livre
    def _flats(self):
        rm, am, bm, c = self.rm, self.am, self.bm, self.c
        return [
            dict(id="alma", kind="web", p1=(0.0, rm), p2=(0.0, am - rm), coef=0.084),
            dict(id="mesa_inf", kind="flange", p1=(rm, 0.0), p2=(bm - rm, 0.0), coef=0.083, lip="enr_inf"),
            dict(id="mesa_sup", kind="flange", p1=(rm, am), p2=(bm - rm, am), coef=0.083, lip="enr_sup"),
            dict(id="enr_inf", kind="lip", p1=(bm, rm), p2=(bm, rm + c), coef=0.083),
            dict(id="enr_sup", kind="lip", p1=(bm, am - rm), p2=(bm, am - rm - c), coef=0.083),
        ]

    def corners(self):
        rm, am, bm, t = self.rm, self.am, self.bm, self.tc
        A = self.u1 * t; I0 = 0.149 * t * rm ** 3; o = 0.363 * rm
        return [(A, o, o, I0, I0), (A, o, am - o, I0, I0), (A, bm - o, o, I0, I0), (A, bm - o, am - o, I0, I0)]

    def pieces(self, segs):
        """segs: {id_elemento: [(s0, s1), ...]} (ausente = elemento inteiro efetivo)."""
        out = list(self.corners()); t = self.tc
        for f in self.flats:
            (x1, y1), (x2, y2) = f["p1"], f["p2"]
            L = math.hypot(x2 - x1, y2 - y1)
            for s0, s1 in segs.get(f["id"], [(0.0, L)]):
                l = s1 - s0
                if l <= 1e-12: continue
                sm = (s0 + s1) / 2 / L
                x, y = x1 + (x2 - x1) * sm, y1 + (y2 - y1) * sm
                own = f["coef"] * t * l ** 3
                vert = abs(x2 - x1) < 1e-12
                out.append((t * l, x, y, own if vert else 0.0, 0.0 if vert else own))
        return out

    def flat_len(self, f):
        (x1, y1), (x2, y2) = f["p1"], f["p2"]
        return math.hypot(x2 - x1, y2 - y1)

    def _torsion(self):
        """It, Cw, x0 (NBR 6355) e j (NBR 14762, Anexo E, E.2.1 — expressão alternativa para U enrijecido)."""
        t, am, bm, cm, rm = self.tc, self.am, self.bm, self.cm, self.rm
        a, b, c, u1 = self.a, self.b, self.c, self.u1
        self.Cw = am ** 2 * bm ** 2 * t / 12 * (2 * am ** 3 * bm + 3 * am ** 2 * bm ** 2 + 48 * cm ** 4 + 112 * bm * cm ** 3
                                                + 8 * am * cm ** 3 + 48 * am * bm * cm ** 2 + 12 * am ** 2 * cm ** 2
                                                + 12 * am ** 2 * bm * cm + 6 * am ** 3 * cm) / (
            6 * am ** 2 * bm + (am + 2 * cm) ** 3 - 24 * am * cm ** 2)
        self.It = 0.333 * t ** 3 * (a + 2 * b + 2 * c + 4 * u1)          # NBR 6355, Anexo A
        xm = self.xc                                                       # linha média da alma → CG
        x0 = bm * (3 * am ** 2 * bm + cm * (6 * am ** 2 - 8 * cm ** 2)) / (
            am ** 3 + 6 * am ** 2 * bm + cm * (8 * cm ** 2 - 12 * am * cm + 6 * am ** 2)) + xm
        self.xm, self.x0 = xm, x0                      # distâncias (positivas) alma→CG e CG→CT (NBR 6355)
        self.r0 = math.sqrt(self.Ix / self.A + self.Iy / self.A + x0 ** 2)
        # j (Anexo E, E.2.1): integrais na linha média com cantos circulares; x positivo do CG para as bordas
        from fsm import ue_nodes
        import numpy as np
        d = self.dim
        xy, tc = ue_nodes(d["bw"], d["bf"], d["D"], d["t"], d["ri"], n_lip=30, n_fl=60, n_web=150, n_corner=30)
        p0, p1 = xy[:-1], xy[1:]
        Ls = np.hypot(*(p1 - p0).T); mid = (p0 + p1) / 2; dA = Ls * tc
        xx = mid[:, 0] - (mid[:, 0] * dA).sum() / dA.sum(); yy = mid[:, 1] - (mid[:, 1] * dA).sum() / dA.sum()
        self.j_int = float((xx ** 3 * dA).sum() + (xx * yy ** 2 * dA).sum())
        self.j = self.j_int / (2 * self.Iy) + x0

    def label(self):
        d = self.dim
        f = lambda v: f"{v:g}".replace(".", ",")
        return f"Ue {f(d['bw'])} × {f(d['bf'])} × {f(d['D'])} × {f(d['t'])}"


def props(pcs):
    A = sum(p[0] for p in pcs)
    xc = sum(p[0] * p[1] for p in pcs) / A
    yc = sum(p[0] * p[2] for p in pcs) / A
    Ix = sum(p[3] + p[0] * (p[2] - yc) ** 2 for p in pcs)
    Iy = sum(p[4] + p[0] * (p[1] - xc) ** 2 for p in pcs)
    return dict(A=A, xc=xc, yc=yc, Ix=Ix, Iy=Iy)


# ============================================================== larguras efetivas (9.2.2 / 9.2.3)
def rho(lam):
    return 1.0 if lam <= 0.673 else (1 - 0.22 / lam) / lam


def lam_p(b, t, k, sig):
    return (b / t) / (0.95 * math.sqrt(k * E / sig))


def elem_AA(b, t, s1, s2):
    """Tabela 5. s1 = tensão (compressão +) na extremidade mais comprimida. Segmentos medidos a partir dela."""
    psi = s2 / s1
    k = 4 + 2 * (1 - psi) + 2 * (1 - psi) ** 3
    lam = lam_p(b, t, k, s1)
    bef = b * rho(lam)
    info = dict(tipo="AA", b=b, s1=s1, s2=s2, psi=psi, k=k, lam=lam, bef=bef)
    if psi >= 0:
        bef1 = bef / (3 - psi); bef2 = bef - bef1
        segs = [(0, b)] if bef >= b - 1e-12 else [(0, bef1), (b - bef2, b)]
    else:
        bc = b / (1 - psi)
        bef1 = bef / (3 - psi); bef2 = bef - bef1 if psi > -0.236 else 0.5 * bef
        segs = [(0, b)] if bef1 + bef2 >= bc - 1e-12 else [(0, bef1), (bc - bef2, b)]
        info["bc"] = bc
    info.update(bef1=bef1, bef2=bef2, efetivo=sum(s[1] - s[0] for s in segs))
    return segs, info


def elem_AL(b, t, s_sup, s_free):
    """Tabela 6. Segmentos medidos a partir da extremidade apoiada."""
    if s_sup <= 0 and s_free <= 0:
        return [(0, b)], dict(tipo="AL", b=b, s1=max(s_sup, s_free), tracionado=True, efetivo=b)
    if s_sup >= s_free:
        s1 = s_sup; psi = s_free / s1
        if psi >= 0:
            k = 0.578 / (psi + 0.34); lam = lam_p(b, t, k, s1); bef = b * rho(lam)
            segs = [(0, min(bef, b))]
        else:
            pc = max(psi, -1.0)
            k = 1.7 - 5 * pc + 17.1 * pc ** 2; lam = lam_p(b, t, k, s1)
            bc = b / (1 - psi); bef = bc * rho(lam)
            segs = [(0, b)] if bef >= bc - 1e-12 else [(0, bef), (bc, b)]
    else:
        s1 = s_free; psi = max(s_sup / s1, -1.0)
        k = 0.57 - 0.21 * psi + 0.07 * psi ** 2; lam = lam_p(b, t, k, s1); bef = b * rho(lam)
        segs = [(0, min(bef, b))]
    return segs, dict(tipo="AL", b=b, s1=s1, s2=s_free if s_sup >= s_free else s_sup, psi=psi, k=k, lam=lam, bef=bef,
                      efetivo=sum(s[1] - s[0] for s in segs))


def stiff_923(sec, sf, lip_segs, lip_info):
    """9.2.3 — mesa uniformemente comprimida (sf) com enrijecedor de borda simples."""
    t, b, c = sec.tc, sec.b, sec.c
    D = sec.dim["D"] / 10.0
    lp0 = (b / t) / (0.623 * math.sqrt(E / sf))
    Is = t * c ** 3 / 12
    info = dict(tipo="AA + enrij. (9.2.3)", b=b, s1=sf, s2=sf, psi=1.0, lp0=lp0, Is=Is)
    if lp0 <= 0.673:
        info.update(Ia=0.0, Isr=1.0, n=None, k=4.0, lam=lam_p(b, t, 4.0, sf), bef=b, bef1=b / 2, bef2=b / 2,
                    ds=lip_info["efetivo"], efetivo=b, D_b=D / b)
        return [(0, b)], lip_segs, info
    Ia = min(399 * t ** 4 * (0.487 * lp0 - 0.328) ** 3, t ** 4 * (56 * lp0 + 5))
    Isr = min(Is / Ia, 1.0) if Ia > 0 else 1.0
    n = max(0.582 - 0.122 * lp0, 1 / 3)
    Db = D / b
    fora = Db > 0.8
    Dbk = min(Db, 0.8)
    k = min((3.57 if Dbk <= 0.25 else 4.82 - 5 * Dbk) * Isr ** n + 0.43, 4.0)
    lam = lam_p(b, t, k, sf); bef = b * rho(lam)
    bef1 = min(Isr * bef / 2, bef / 2); bef2 = bef - bef1
    segs = [(0, b)] if bef >= b - 1e-12 and Isr >= 1 else [(0, bef2), (b - bef1, b)]
    d_ef = lip_info["efetivo"]
    ds = min(Isr * d_ef, d_ef)
    if ds < d_ef - 1e-12:
        extra = [s for s in lip_segs if s[0] > 1e-12]          # parte tracionada (caso c) mantida
        lip_segs = [(0, ds)] + extra
    info.update(Ia=Ia, Isr=Isr, n=n, k=k, lam=lam, bef=bef, bef1=bef1, bef2=bef2, ds=ds, efetivo=bef2 + bef1,
                D_b=Db, fora_923=fora)
    return segs, lip_segs, info


# ============================================================== seção efetiva (MLE)
CASES = {
    "x": "flexão em x, mesa superior comprimida",
    "y_lips": "flexão em y, bordas livres (enrijecedores) comprimidas",
    "y_web": "flexão em y, alma comprimida",
}


def _geom(sec, case, g):
    t = sec.tc
    if case == "x":
        d = lambda p: p[1] - g["yc"]; dc = sec.am + t / 2 - g["yc"]; dt = g["yc"] + t / 2; I = g["Ix"]
    elif case == "y_lips":
        d = lambda p: p[0] - g["xc"]; dc = sec.bm + t / 2 - g["xc"]; dt = g["xc"] + t / 2; I = g["Iy"]
    else:
        d = lambda p: g["xc"] - p[0]; dc = g["xc"] + t / 2; dt = sec.bm + t / 2 - g["xc"]; I = g["Iy"]
    return d, dc, dt, I


def effective(sec, case, mode, fy=None, sigma_c=None, M=None, max_it=60, tol=1e-8):
    """Seção efetiva por aproximações sucessivas.
    mode 'yield': início de escoamento (fy na fibra extrema que escoa primeiro) — 9.8.2.1 a);
    mode 'sigma': tensão sigma_c na fibra extrema comprimida — 9.8.2.2 a) (σ = χFLT·fy);
    mode 'M'    : momento de serviço M (kN·cm) — 9.8.5 a) / 9.2.2.2 (σn)."""
    g = props(sec.pieces({}))
    Ig = g["Ix"] if case == "x" else g["Iy"]
    hist = []
    segs, recs = {}, {}
    for it in range(max_it):
        d, dc, dt, I = _geom(sec, case, g)
        if mode == "yield":
            sc = fy * min(1.0, dc / dt)
            sig = lambda p, sc=sc, dc=dc: sc * d(p) / dc
        elif mode == "sigma":
            sig = lambda p, dc=dc: sigma_c * d(p) / dc
        else:
            sig = lambda p, I=I: abs(M) * d(p) / I
        segs, recs = {}, {}
        fl = {f["id"]: f for f in sec.flats}
        # enrijecedores (AL)
        lip = {}
        for lid in ("enr_inf", "enr_sup"):
            f = fl[lid]; L = sec.flat_len(f)
            s_, r_ = elem_AL(L, sec.tc, sig(f["p1"]), sig(f["p2"]))
            lip[lid] = (s_, r_)
        # mesas
        for fid in ("mesa_inf", "mesa_sup"):
            f = fl[fid]; L = sec.flat_len(f)
            sA, sB = sig(f["p1"]), sig(f["p2"])            # A = lado da alma, B = lado do enrijecedor
            ls, lr = lip[f["lip"]]
            if max(sA, sB) <= 0:
                segs[fid] = [(0, L)]; recs[fid] = dict(tipo="tracionada", b=L, s1=max(sA, sB), efetivo=L)
            elif abs(sA - sB) <= 1e-9 * max(abs(sA), 1e-9):
                s_, ls, r_ = stiff_923(sec, sA, ls, lr)
                segs[fid] = s_; recs[fid] = r_
            elif sB > sA:
                # gradiente com a borda enrijecida mais comprimida (flexão em y, bordas livres comprimidas)
                lp0 = (L / sec.tc) / (0.623 * math.sqrt(E / sB))
                Is = sec.tc * sec.c ** 3 / 12
                Ia = 0.0 if lp0 <= 0.673 else min(399 * sec.tc ** 4 * (0.487 * lp0 - 0.328) ** 3, sec.tc ** 4 * (56 * lp0 + 5))
                if lp0 <= 0.673 or Is >= Ia:
                    s_, r_ = elem_AA(L, sec.tc, sB, sA)
                    segs[fid] = [(L - b1, L - b0) for b0, b1 in s_]
                    r_.update(tipo="AAE (gradiente, tratado como AA: Is ≥ Ia)", lp0=lp0, Is=Is, Ia=Ia)
                    recs[fid] = r_
                else:
                    s_, ls, r_ = stiff_923(sec, sB, ls, lr)
                    r_["tipo"] = "AAE (Is < Ia: 9.2.3 com σ máx. uniforme, a favor da segurança)"
                    segs[fid] = s_; recs[fid] = r_
            else:
                s_, r_ = elem_AA(L, sec.tc, sA, sB)
                segs[fid] = s_; r_["tipo"] = "AA (gradiente)" if abs(r_["psi"] - 1) > 1e-9 else "AA"; recs[fid] = r_
            lip[f["lip"]] = (ls, lr)
        for lid, (s_, r_) in lip.items():
            segs[lid] = s_
            r_ = dict(r_); r_["efetivo"] = sum(b1 - b0 for b0, b1 in s_)
            recs[lid] = r_
        # alma (AA)
        f = fl["alma"]; L = sec.flat_len(f)
        s1, s2 = sig(f["p2"]), sig(f["p1"])                # p2 = topo
        if max(s1, s2) <= 0:
            segs["alma"] = [(0, L)]; recs["alma"] = dict(tipo="tracionada", b=L, s1=max(s1, s2), efetivo=L)
        else:
            if s1 >= s2:
                s_, r_ = elem_AA(L, sec.tc, s1, s2); segs["alma"] = [(L - b1, L - b0) for b0, b1 in s_]
            else:
                s_, r_ = elem_AA(L, sec.tc, s2, s1); segs["alma"] = s_
            recs["alma"] = r_
        gn = props(sec.pieces(segs))
        In = gn["Ix"] if case == "x" else gn["Iy"]
        conv = abs(In - (g["Ix"] if case == "x" else g["Iy"])) / In < tol and abs(gn["xc"] - g["xc"]) < tol and abs(gn["yc"] - g["yc"]) < tol
        g = gn
        hist.append(In)
        if conv and it > 0:
            break
    d, dc, dt, I = _geom(sec, case, g)
    res = dict(case=case, mode=mode, A=g["A"], I=I, Ig=Ig, dc=dc, dt=dt, xc=g["xc"], yc=g["yc"], recs=recs, segs=segs,
               it=len(hist), Wc=I / dc, Wt=I / dt, W_first=I / max(dc, dt))
    if mode == "yield":
        res["sigma_c"] = fy * min(1.0, dc / dt)
    elif mode == "sigma":
        res["sigma_c"] = sigma_c
    else:
        res["sigma_c"] = abs(M) * dc / I
    return res


# ============================================================== reduções (9.8.2 / Anexo C)
def chi_flt(l0):
    if l0 <= 0.6: return 1.0
    if l0 < 1.336: return 1.11 * (1 - 0.278 * l0 ** 2)
    return 1.0 / l0 ** 2


def chi_dist(ld):
    return 1.0 if ld <= 0.673 else (1 - 0.22 / ld) / ld


def mrl_factor(ll):
    return 1.0 if ll <= 0.776 else (1 - 0.15 / ll ** 0.8) / ll ** 0.8


# Tabela 13 (caso b) e Tabela 14
T13_ETA = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
T13 = {0.2: [32.0, 29.3, 24.8, 18.7, 13.6, 10.2, 7.9, 6.2, 5.1],
       0.25: [25.8, 23.8, 20.7, 17.6, 13.3, 10.1, 7.9, 6.3, 5.1],
       0.3: [21.2, 19.7, 18.2, 16.0, 13.0, 10.1, 7.9, 6.3, 5.1]}
T14_BF = [0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0]
T14_BT = [50, 100, 125, 200, 250]
T14 = [[0.25, 0.12, 0.10, 0.06, 0.05], [0.25, 0.12, 0.10, 0.06, 0.05], [0.22, 0.12, 0.09, 0.06, 0.05],
       [0.22, 0.11, 0.09, 0.06, 0.05], [0.20, 0.11, 0.09, 0.06, 0.05], [0.20, 0.10, 0.09, 0.06, 0.05],
       [0.20, 0.10, 0.09, 0.06, 0.05], [0.19, 0.10, 0.09, 0.06, 0.05], [0.19, 0.10, 0.09, 0.06, 0.05]]


def _interp(x, xs, ys):
    if x < xs[0] - 1e-12 or x > xs[-1] + 1e-12: return None
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1] + 1e-12:
            return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])
    return ys[-1]


def kl_t13(eta, mu):
    if eta < 0.2 or eta > 1.0 or mu > 0.3: return None
    col = {k: _interp(eta, T13_ETA, v) for k, v in T13.items()}
    if mu <= 0.2: return col[0.2]
    if mu <= 0.25: return col[0.2] + (col[0.25] - col[0.2]) * (mu - 0.2) / 0.05
    return col[0.25] + (col[0.3] - col[0.25]) * (mu - 0.25) / 0.05


def t14_min(bf_bw, bw_t):
    if not (0.4 <= bf_bw <= 2.0) or not (50 <= bw_t <= 250): return None
    rows = [_interp(bw_t, T14_BT, r) for r in T14]
    return _interp(bf_bw, T14_BF, rows)


# ============================================================== material
STEELS = {  # NBR 14762:2010, Tabela 1 (fy, fu em MPa)
    "ZAR 250": (250, 360), "ZAR 280": (280, 380), "ZAR 320": (320, 390), "ZAR 345": (345, 430), "ZAR 400": (400, 450),
    "CF-26 (a frio)": (260, 400), "CF-26 (a quente)": (260, 410), "CF-28": (280, 440), "CF-30 (a quente)": (300, 490),
    "F-32/Q-32": (310, 410), "F-35/Q-35": (340, 450), "Q-40": (380, 480), "Q-42": (410, 520), "Q-45": (450, 550),
    "CFR 400 (a quente)": (250, 380), "CFR 500 (a frio)": (310, 450), "CFR 500 (a quente)": (370, 490),
    "Sem qualificação estrutural (4.2)": (180, 300),
}


# ============================================================== resistências
def v_rd(h, t, fy, kv=5.0):
    lam = h / t; l1 = 1.08 * math.sqrt(E * kv / fy); l2 = 1.4 * math.sqrt(E * kv / fy)
    if lam <= l1: VR, reg = 0.6 * fy * h * t, "escoamento (h/t ≤ 1,08√(Ekv/fy))"
    elif lam <= l2: VR, reg = 0.65 * t ** 2 * math.sqrt(kv * fy * E), "inelástico"
    else: VR, reg = 0.905 * E * kv * t ** 3 / h, "elástico (h/t > 1,40√(Ekv/fy))"
    return dict(h=h, t=t, lam=lam, l1=l1, l2=l2, kv=kv, VR=VR, VRd=VR / GAMMA, regime=reg)


def resist_mx(sec, fy, crit, Lb=None, Cb=1.0):
    """Flexão em torno de x. Lb=None: mesa comprimida travada (sem FLT). crit: Mℓ e Mdist (kN·cm) do FSM."""
    W = sec.Wx
    out = dict(W=W, fy=fy)
    mle = effective(sec, "x", "yield", fy=fy)
    out["mle"] = mle; out["MRd_mle"] = mle["W_first"] * fy / GAMMA
    # FLT 9.8.2.2
    if Lb:
        Ney = math.pi ** 2 * E * sec.Iy / Lb ** 2
        Nez = (math.pi ** 2 * E * sec.Cw / Lb ** 2 + G * sec.It) / sec.r0 ** 2
        Me = Cb * sec.r0 * math.sqrt(Ney * Nez)
        l0 = math.sqrt(W * fy / Me); chi = chi_flt(l0)
        eff = effective(sec, "x", "sigma", sigma_c=chi * fy) if chi < 1 else mle_c(sec, fy)
        flt = dict(Lb=Lb, Cb=Cb, Ney=Ney, Nez=Nez, Me=Me, l0=l0, chi=chi, Wcef=eff["Wc"], eff=eff,
                   MRd=chi * eff["Wc"] * fy / GAMMA)
        out["flt"] = flt
    else:
        Me, chi = None, 1.0
        out["flt"] = None
    # distorcional 9.8.2.3 e Tabela 14
    d = sec.dim
    tmin = t14_min(d["bf"] / d["bw"], d["bw"] / d["t"])
    dispensa = tmin is not None and d["D"] / d["bw"] >= tmin
    Md = crit.get("Mx_d")
    dist = dict(D_bw=d["D"] / d["bw"], tmin=tmin, dispensa=dispensa, Mdist=Md)
    if Md:
        ld = math.sqrt(W * fy / Md); cd = chi_dist(ld)
        dist.update(ld=ld, chi=cd, MRd=cd * W * fy / GAMMA)
    out["dist"] = dist
    # MSE (Mℓ do FSM; kℓ da Tabela 13 para comparação)
    Ml = crit.get("Mx_l")
    kl = kl_t13(d["bf"] / d["bw"], d["D"] / d["bw"])
    Ml_t13 = kl * math.pi ** 2 * E / (12 * (1 - NU ** 2) * (d["bw"] / d["t"]) ** 2) * W if kl else None
    lp = math.sqrt(chi * W * fy / Ml)
    out["mse"] = dict(Ml=Ml, kl=kl, Ml_t13=Ml_t13, chi=chi, lam=lp, Wef=W * rho(lp), MRd=chi * W * rho(lp) * fy / GAMMA)
    # MRD — Anexo C.4
    MRe = (chi_flt(math.sqrt(W * fy / Me)) if Me else 1.0) * W * fy
    ll = math.sqrt(MRe / Ml); MRl = mrl_factor(ll) * MRe
    if Md:
        ldd = math.sqrt(W * fy / Md); MRdist = chi_dist(ldd) * W * fy
    else:
        ldd, MRdist = None, None
    vals = [MRe, MRl] + ([MRdist] if MRdist else [])
    out["mrd"] = dict(MRe=MRe, ll=ll, MRl=MRl, ld=ldd, MRdist=MRdist, MRd=min(vals) / GAMMA)
    # governante (MLE)
    cand = [("9.8.2.1 (escoamento, MLE)", out["MRd_mle"])]
    if out["flt"]: cand.append(("9.8.2.2 (FLT)", out["flt"]["MRd"]))
    if Md and not dispensa: cand.append(("9.8.2.3 (distorcional)", dist["MRd"]))
    gov = min(cand, key=lambda c: c[1])
    out["MRd"], out["gov"], out["cand"] = gov[1], gov[0], cand
    return out


def mle_c(sec, fy):
    """Seção efetiva com σ = fy na fibra comprimida (χFLT = 1) — Wc,ef de 9.8.2.2 a)."""
    return effective(sec, "x", "sigma", sigma_c=fy)


def resist_my(sec, fy, crit, L, Lb):
    """Flexão em torno de y nos dois sentidos; governa o mais desfavorável."""
    res = {}
    Nex = math.pi ** 2 * E * sec.Ix / L ** 2
    Nez = (math.pi ** 2 * E * sec.Cw / Lb ** 2 + G * sec.It) / sec.r0 ** 2
    Wfirst = min(sec.Wy_alma, sec.Wy_borda)                     # fibra extrema que escoa primeiro (bruta)
    for side, Cs, Wc in (("y_lips", -1, sec.Wy_borda), ("y_web", +1, sec.Wy_alma)):
        o = dict(Cs=Cs, Wc=Wc, W=Wfirst)
        mle = effective(sec, side, "yield", fy=fy)
        o["mle"] = mle; o["MRd_mle"] = mle["W_first"] * fy / GAMMA
        j, r0 = sec.j, sec.r0
        Me = Cs * Nex * (j + Cs * math.sqrt(j ** 2 + r0 ** 2 * Nez / Nex))
        l0 = math.sqrt(Wc * fy / Me); chi = chi_flt(l0)
        eff = effective(sec, side, "sigma", sigma_c=chi * fy)
        o["flt"] = dict(L=L, Lb=Lb, Nex=Nex, Nez=Nez, j=j, Me=Me, l0=l0, chi=chi, Wcef=eff["Wc"], eff=eff,
                        MRd=chi * eff["Wc"] * fy / GAMMA)
        key = "My_lips" if side == "y_lips" else "My_web"
        Md, Ml = crit.get(key + "_d"), crit.get(key + "_l")
        if Md:
            ld = math.sqrt(Wfirst * fy / Md); cd = chi_dist(ld)
            o["dist"] = dict(Mdist=Md, ld=ld, chi=cd, MRd=cd * Wfirst * fy / GAMMA)
        else:
            o["dist"] = dict(Mdist=None)
        lp = math.sqrt(Wfirst * fy / Ml)
        o["mse"] = dict(Ml=Ml, lam=lp, Wef=Wfirst * rho(lp), MRd=Wfirst * rho(lp) * fy / GAMMA)
        MRe = chi_flt(math.sqrt(Wfirst * fy / Me)) * Wfirst * fy
        ll = math.sqrt(MRe / Ml); MRl = mrl_factor(ll) * MRe
        MRdist = chi_dist(math.sqrt(Wfirst * fy / Md)) * Wfirst * fy if Md else None
        o["mrd"] = dict(MRe=MRe, ll=ll, MRl=MRl, MRdist=MRdist,
                        MRd=min([MRe, MRl] + ([MRdist] if MRdist else [])) / GAMMA)
        cand = [("9.8.2.1 (escoamento, MLE)", o["MRd_mle"]), ("9.8.2.2 / Anexo E (FLT)", o["flt"]["MRd"])]
        if Md: cand.append(("9.8.2.3 (distorcional)", o["dist"]["MRd"]))
        gov = min(cand, key=lambda c: c[1])
        o["MRd"], o["gov"], o["cand"] = gov[1], gov[0], cand
        res[side] = o
    side = min(res, key=lambda s: res[s]["MRd"])
    res["MRd"] = res[side]["MRd"]; res["side"] = side
    res["MRd_9821"] = min(res["y_lips"]["MRd_mle"], res["y_web"]["MRd_mle"])
    return res
