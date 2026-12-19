# -*- coding: utf-8 -*-
"""Travessas (longarinas) de fechamento lateral — aba "Travessa biapoiada" da planilha.
Mx: vento (normal ao fechamento), biapoiada no vão L.  My: PP + telha (no plano do fechamento),
viga contínua sobre os tirantes (nt+1 vãos iguais ℓ = L/(nt+1)).  Unidades como em calc.py."""
import math
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from engine import effective, E
from calc import resistances, KGF

ELU_T = [
    ("Comb1", "1,25PP + 1,35CP", dict(PP=1.25, CP=1.35)),
    ("Comb2", "1,25PP + 1,35CP + 1,4Vsuc (Vsuc < 0)", dict(PP=1.25, CP=1.35, Vsuc=1.4)),
    ("Comb3", "1,25PP + 1,35CP + 1,4Vsob", dict(PP=1.25, CP=1.35, Vsob=1.4)),
]
ELS_T = [
    ("CombServ1", "PP + CP (no plano do fechamento, entre tirantes)", dict(PP=1, CP=1), "l180"),
    ("CombServ2", "Vsuc (somente vento de sucção)", dict(Vsuc=1), "L120"),
    ("CombServ3", "Vsob (somente vento de sobrepressão)", dict(Vsob=1), "L120"),
]
CHECKS_T = [
    ("mx_pos", "Flexão em x — vento de sobrepressão (mesa externa comprimida)", "9.8.2.1 e 9.8.2.3", "ELU"),
    ("mx_neg", "Flexão em x — vento de sucção (mesa interna comprimida)", "9.8.2.1, 9.8.2.2 e 9.8.2.3", "ELU"),
    ("my", "Flexão em y — permanentes no plano do fechamento", "9.8.2.1, 9.8.2.2 (Anexo E) e 9.8.2.3", "ELU"),
    ("vy", "Força cortante na direção y (alma)", "9.8.3", "ELU"),
    ("vx", "Força cortante na direção x (mesas)", "9.8.3", "ELU"),
    ("mxvy", "Momento Mx e cortante Vy combinados", "9.8.4", "ELU"),
    ("myvx", "Momento My e cortante Vx combinados", "9.8.4", "ELU"),
    ("biax", "Flexão oblíqua (N = 0)", "9.9", "ELU"),
    ("d_plano", "Flecha no plano do fechamento (ℓ/180, entre tirantes)", "9.8.5 e Tabela A.1, nota b", "ELS"),
    ("d_vento", "Flecha perpendicular ao fechamento (L/120)", "9.8.5 a) e Tabela A.1, notas c e d", "ELS"),
]


@dataclass
class InputsT:
    L: float = 6.25         # m
    s: float = 1.80         # m (espaçamento entre travessas)
    nt: int = 2
    Cb: float = 1.0
    CP: float = 0.12        # kN/m² (telha de fechamento)
    Vsob: float = 0.0       # kN/m²
    Vsuc: float = -0.63     # kN/m²
    fy: float = 250.0
    fu: float = 400.0
    aco: str = "ZAR 250"
    ia_lim: float = 1.00
    interacao: str = "soma"

    @property
    def Lb(self):
        return self.L / (self.nt + 1)

    @property
    def ell(self):
        return self.L / (self.nt + 1)


# ------------------------------------------------------------------ viga contínua de vãos iguais
@lru_cache(maxsize=16)
def cont_beam(n, npt=241):
    """Viga contínua com n vãos iguais, w = ℓ = EI = 1 (três momentos). Devolve coeficientes e diagramas."""
    if n == 1:
        Ms = np.zeros(2)
    else:
        A = np.zeros((n - 1, n - 1))
        for i in range(n - 1):
            A[i, i] = 4
            if i > 0: A[i, i - 1] = 1
            if i < n - 2: A[i, i + 1] = 1
        Ms = np.concatenate([[0.0], np.linalg.solve(A, -0.5 * np.ones(n - 1)), [0.0]])
    xs, M, V, D = [], [], [], []
    for k in range(n):
        xi = np.linspace(0, 1, npt); Ma, Mb = Ms[k], Ms[k + 1]
        M.append(Ma * (1 - xi) + Mb * xi + xi * (1 - xi) / 2)
        V.append(Mb - Ma + 0.5 - xi)
        D.append((xi - 2 * xi ** 3 + xi ** 4) / 24 + (Ma * (2 * xi - 3 * xi ** 2 + xi ** 3) + Mb * (xi - xi ** 3)) / 6)
        xs.append(k + xi)
    x, M, V, D = map(np.concatenate, (xs, M, V, D))
    return dict(n=n, Ms=Ms, x=x, M=M, V=V, D=D, kMpos=float(M.max()), kMneg=float(-M.min()),
                kM=float(np.abs(M).max()), kV=float(np.abs(V).max()), kD=float(D.max()), xD=float(x[D.argmax()]))


def loads_t(sec, inp):
    return dict(PP=sec.m * KGF, CP=inp.CP * inp.s, Vsob=inp.Vsob * inp.s, Vsuc=inp.Vsuc * inp.s)


def combo_t(ld, coef):
    g = coef.get("PP", 0) * ld["PP"] + coef.get("CP", 0) * ld["CP"]
    w = coef.get("Vsob", 0) * ld["Vsob"] + coef.get("Vsuc", 0) * ld["Vsuc"]
    return dict(g=g, w=w)


def verify_trav(sec, crit, inp, R=None, detail=True):
    R = R or resistances(sec, crit, inp)
    ld = loads_t(sec, inp)
    L, n = inp.L, inp.nt + 1; ell = L / n
    cb = cont_beam(n)
    res = {cid: dict(id=cid, titulo=t, ref=r, grupo=gp, rows=[], eta=0.0, gov=None) for cid, t, r, gp in CHECKS_T}

    def put(cid, comb, Sd, Rd, eta, extra=None):
        row = dict(comb=comb, Sd=Sd, Rd=Rd, eta=eta); row.update(extra or {})
        res[cid]["rows"].append(row)
        if res[cid]["gov"] is None or eta > res[cid]["eta"]:
            res[cid]["eta"], res[cid]["gov"] = eta, comb

    combos = []
    xL = np.linspace(0, 1, 241)                     # posição relativa no vão L
    for name, desc, coef in ELU_T:
        c = combo_t(ld, coef)
        Mx = c["w"] * L ** 2 / 8; Vy = c["w"] * L / 2
        My = cb["kM"] * c["g"] * ell ** 2; Vx = cb["kV"] * c["g"] * ell
        combos.append(dict(name=name, desc=desc, tipo="ELU", **c, Mx=Mx, Vy=Vy, My=My, Vx=Vx,
                           My_pos=cb["kMpos"] * c["g"] * ell ** 2, My_neg=cb["kMneg"] * c["g"] * ell ** 2))
        if abs(Mx) > 1e-12:
            if Mx > 0:
                put("mx_pos", name, Mx, R["MxRd_pos"], Mx / R["MxRd_pos"]); MxRd = R["MxRd_pos"]
            else:
                put("mx_neg", name, -Mx, R["MxRd_neg"], -Mx / R["MxRd_neg"]); MxRd = R["MxRd_neg"]
            put("vy", name, abs(Vy), R["VyRd"], abs(Vy) / R["VyRd"])
        else:
            MxRd = R["MxRd_pos"]
        put("my", name, My, R["MyRd"], My / R["MyRd"])
        put("vx", name, Vx, R["VxRd"], Vx / R["VxRd"])
        if inp.interacao == "soma":
            if abs(Mx) > 1e-12:
                e1 = (Mx / R["MxRd_9821"]) ** 2 + (Vy / R["VyRd"]) ** 2
                put("mxvy", name, None, None, e1, dict(M=abs(Mx), V=abs(Vy), MRd=R["MxRd_9821"], VRd=R["VyRd"], z=None))
            e2 = (My / R["MyRd_9821"]) ** 2 + (Vx / R["VxRd"]) ** 2
            put("myvx", name, None, None, e2, dict(M=My, V=Vx, MRd=R["MyRd_9821"], VRd=R["VxRd"], z=None))
            eb = abs(Mx) / MxRd + My / R["MyRd"]
            put("biax", name, None, None, eb, dict(Mx=abs(Mx), My=My, MxRd=MxRd, MyRd=R["MyRd"], z=None))
        else:
            z = xL * L
            Mxz = np.abs(c["w"]) * z * (L - z) / 2; Vyz = np.abs(c["w"]) * np.abs(L / 2 - z)
            Myz = np.abs(np.interp(z / ell, cb["x"], cb["M"])) * c["g"] * ell ** 2
            Vxz = np.abs(np.interp(z / ell, cb["x"], cb["V"])) * c["g"] * ell
            # nos apoios internos (tirantes) o cortante salta: usa o maior valor de cada lado
            if abs(Mx) > 1e-12:
                e1 = (Mxz / R["MxRd_9821"]) ** 2 + (Vyz / R["VyRd"]) ** 2; i = int(e1.argmax())
                put("mxvy", name, None, None, float(e1[i]), dict(M=float(Mxz[i]), V=float(Vyz[i]), MRd=R["MxRd_9821"], VRd=R["VyRd"], z=float(z[i])))
            jj = np.abs(cb["V"]) * c["g"] * ell
            e2a = (np.abs(cb["M"]) * c["g"] * ell ** 2 / R["MyRd_9821"]) ** 2 + (jj / R["VxRd"]) ** 2; i = int(e2a.argmax())
            put("myvx", name, None, None, float(e2a[i]), dict(M=float(abs(cb["M"][i]) * c["g"] * ell ** 2), V=float(jj[i]),
                                                           MRd=R["MyRd_9821"], VRd=R["VxRd"], z=float(cb["x"][i] * ell)))
            eb = Mxz / MxRd + Myz / R["MyRd"]; i = int(eb.argmax())
            put("biax", name, None, None, float(eb[i]), dict(Mx=float(Mxz[i]), My=float(Myz[i]), MxRd=MxRd, MyRd=R["MyRd"], z=float(z[i])))

    # ELS
    for name, desc, coef, kind in ELS_T:
        c = combo_t(ld, coef)
        if kind == "l180":
            lcm = ell * 100
            delta = cb["kD"] * (c["g"] / 100) * lcm ** 4 / (E * sec.Iy)
            lim = lcm / 180
            combos.append(dict(name=name, desc=desc, tipo="ELS", **c, kind=kind, Mx=0.0, I=sec.Iy, Iname="Iy",
                               sig_n=None, delta=delta, lim=lim, coef=cb["kD"], vao=ell))
            put("d_plano", name, abs(delta), lim, abs(delta) / lim, dict(I=sec.Iy))
        else:
            Mx = c["w"] * L ** 2 / 8; Mn = abs(Mx) * 100
            if Mn > 1e-9:
                eff = effective(sec, "x", "M", M=Mn); Ief = eff["I"]; sig = eff["sigma_c"]
            else:
                eff, Ief, sig = None, sec.Ix, 0.0
            Lcm = L * 100
            delta = 5 * (c["w"] / 100) * Lcm ** 4 / (384 * E * Ief)
            lim = Lcm / 120
            combos.append(dict(name=name, desc=desc, tipo="ELS", **c, kind=kind, Mx=Mx, I=Ief, Iname="Ief",
                               sig_n=sig, delta=delta, lim=lim, coef=5 / 384, vao=L, eff=eff if detail else None))
            if abs(c["w"]) > 1e-12:
                put("d_vento", name, abs(delta), lim, abs(delta) / lim, dict(I=Ief))

    eta_max = max(r["eta"] for r in res.values())
    gov = max(res.values(), key=lambda r: r["eta"])
    ok = all(r["eta"] <= inp.ia_lim + 1e-12 for r in res.values())
    return dict(sec=sec, inp=inp, R=R, loads=ld, combos=combos, checks=res, eta_max=eta_max, gov=gov["id"], ok=ok,
                beam=cb, modulo="travessa",
                eta_elu=max(r["eta"] for r in res.values() if r["grupo"] == "ELU"),
                eta_els=max(r["eta"] for r in res.values() if r["grupo"] == "ELS"))
