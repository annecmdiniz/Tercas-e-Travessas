# -*- coding: utf-8 -*-
"""Combinações da planilha "Verificação de terças e travessas biapoiadas", esforços e verificações.
Unidades de entrada: L, s em m; cargas em kN/m² (Fmin em kN); fy em MPa. Internas: kN, cm."""
import json, math, os
from dataclasses import dataclass, asdict
from engine import Section, resist_mx, resist_my, v_rd, effective, E, KGF

HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ combinações (planilha R04)
ELU = [
    ("Comb1", "1,25PP + 1,35CP + 1,5SC + 0,84Vsob", dict(PP=1.25, CP=1.35, SC=1.5, Vsob=0.84)),
    ("Comb2", "1,25PP + 1,35CP + 1,05SC + 1,4Vsob", dict(PP=1.25, CP=1.35, SC=1.05, Vsob=1.4)),
    ("Comb3", "1,25PP + 1,35CP + 1,5Fmin", dict(PP=1.25, CP=1.35, F=1.5)),
    ("Comb4", "1,0PP + 1,0CP + 1,4Vsuc (Vsuc < 0)", dict(PP=1.0, CP=1.0, Vsuc=1.4)),
]
ELS = [
    ("CombServ1", "PP + CP + SC + 0,3Vsob", dict(PP=1, CP=1, SC=1, Vsob=0.3), 180, "vertical"),
    ("CombServ2", "PP + CP + 0,7SC + Vsob", dict(PP=1, CP=1, SC=0.7, Vsob=1), 180, "vertical"),
    ("CombServ3", "PP + CP + Fmin", dict(PP=1, CP=1, F=1), 180, "vertical"),
    ("CombServ4", "PP + CP + Vsuc (informativa)", dict(PP=1, CP=1, Vsuc=1), None, "vertical"),
    ("CombServ5", "Vsuc (somente vento de sucção)", dict(Vsuc=1), 120, "normal"),
]

CHECKS = [  # id, título, referência, grupo
    ("mx_pos", "Flexão em x — momento positivo (mesa superior comprimida)", "9.8.2.1 e 9.8.2.3", "ELU"),
    ("mx_neg", "Flexão em x — momento negativo (sucção, mesa inferior comprimida)", "9.8.2.1, 9.8.2.2 e 9.8.2.3", "ELU"),
    ("my", "Flexão em y (sentido mais desfavorável)", "9.8.2.1, 9.8.2.2 (Anexo E) e 9.8.2.3", "ELU"),
    ("vy", "Força cortante na direção y (alma)", "9.8.3", "ELU"),
    ("vx", "Força cortante na direção x (mesas)", "9.8.3", "ELU"),
    ("mxvy", "Momento Mx e cortante Vy combinados", "9.8.4", "ELU"),
    ("myvx", "Momento My e cortante Vx combinados", "9.8.4", "ELU"),
    ("biax", "Flexão oblíqua (N = 0)", "9.9", "ELU"),
    ("d_vert", "Flecha vertical — combinação rara (L/180)", "9.8.5 a) e Tabela A.1, nota e", "ELS"),
    ("d_suc", "Flecha normal — sucção isolada (L/120)", "9.8.5 a) e Tabela A.1, nota f", "ELS"),
]


@dataclass
class Inputs:
    L: float = 6.0          # m
    s: float = 1.5          # m
    theta: float = 5.71     # graus
    nt: int = 2             # linhas de tirantes
    Cb: float = 1.0
    CP: float = 0.25        # kN/m²
    SC: float = 0.25
    Vsob: float = 0.10
    Vsuc: float = -1.00
    Fmin: float = 1.00      # kN
    fy: float = 250.0       # MPa
    fu: float = 400.0
    aco: str = "ZAR 250"
    ia_lim: float = 1.00
    interacao: str = "soma"  # "soma" (soma dos máximos, planilha) | "secao" (mesma seção)

    @property
    def Lb(self):
        return self.L / (self.nt + 1)


# ------------------------------------------------------------------ banco de perfis
def load_db():
    with open(os.path.join(HERE, "data", "perfis.json"), encoding="utf-8") as f:
        db = json.load(f)
    for p in db:
        p["origem"] = "NBR 6355" if p["fonte"].startswith("NBR") else "Metform"
    return db


def crit_of(p):
    return {k: p.get(k) for k in ("Mx_l", "Mx_d", "My_lips_l", "My_lips_d", "My_web_l", "My_web_d",
                                  "Mx_Ll", "Mx_Ld", "My_lips_Ll", "My_lips_Ld", "My_web_Ll", "My_web_Ld")}


def section_of(p):
    return Section(p["bw"], p["bf"], p["D"], p["t"], p["ri"], nome=p["nome"], m=p.get("m"), fonte=p.get("fonte", ""))


# ------------------------------------------------------------------ esforços
def loads(sec, inp):
    """Cargas características por metro (kN/m) e força (kN)."""
    return dict(PP=sec.m * KGF, CP=inp.CP * inp.s, SC=inp.SC * inp.s, Vsob=inp.Vsob * inp.s,
                Vsuc=inp.Vsuc * inp.s, F=inp.Fmin)


def combo(ld, coef, theta):
    th = math.radians(theta)
    wg = sum(coef.get(k, 0) * ld[k] for k in ("PP", "CP", "SC"))
    wn = sum(coef.get(k, 0) * ld[k] for k in ("Vsob", "Vsuc"))
    P = coef.get("F", 0) * ld["F"]
    return dict(wg=wg, wn=wn, P=P, qy=wg * math.cos(th) + wn, qx=wg * math.sin(th),
                Py=P * math.cos(th), Px=P * math.sin(th))


def efforts(c, L):
    """Biapoiada, carga distribuída + força no meio do vão. L em m; saída kN·m e kN."""
    Mx = c["qy"] * L ** 2 / 8 + c["Py"] * L / 4
    My = c["qx"] * L ** 2 / 8 + c["Px"] * L / 4
    Vy = c["qy"] * L / 2 + c["Py"] / 2
    Vx = c["qx"] * L / 2 + c["Px"] / 2
    return dict(Mx=Mx, My=My, Vy=Vy, Vx=Vx, Vy_mid=c["Py"] / 2, Vx_mid=c["Px"] / 2)


def mv_same_section(q, P, L, MRd, VRd, n=101):
    """máx_z [(M(z)/MRd)² + (V(z)/VRd)²] na metade do vão (simétrico). kN, m."""
    best = (0.0, 0.0, 0.0, 0.0)
    for i in range(n):
        z = L / 2 * i / (n - 1)
        M = q * z * (L - z) / 2 + P * z / 2
        V = q * (L / 2 - z) + P / 2
        eta = (M / MRd) ** 2 + (V / VRd) ** 2
        if eta > best[0]: best = (eta, z, abs(M), abs(V))
    return best


# ------------------------------------------------------------------ resistências do perfil
def resistances(sec, crit, inp):
    fy = inp.fy / 10.0
    Lcm, Lbcm = inp.L * 100, inp.Lb * 100
    mx_pos = resist_mx(sec, fy, crit, Lb=None)
    mx_neg = resist_mx(sec, fy, crit, Lb=Lbcm, Cb=inp.Cb)
    my = resist_my(sec, fy, crit, Lcm, Lbcm)
    vy = v_rd(sec.a, sec.tc, fy)
    vx1 = v_rd(sec.b, sec.tc, fy)
    return dict(mx_pos=mx_pos, mx_neg=mx_neg, my=my, vy=vy, vx1=vx1, VxRd=2 * vx1["VRd"],
                MxRd_pos=mx_pos["MRd"] / 100, MxRd_neg=mx_neg["MRd"] / 100, MyRd=my["MRd"] / 100,
                MxRd_9821=mx_pos["MRd_mle"] / 100, MyRd_9821=my["MRd_9821"] / 100,
                VyRd=vy["VRd"], fy=fy)


# ------------------------------------------------------------------ verificação completa
def verify(sec, crit, inp, R=None, detail=True):
    R = R or resistances(sec, crit, inp)
    ld = loads(sec, inp)
    L = inp.L
    res = {cid: dict(id=cid, titulo=t, ref=r, grupo=g, rows=[], eta=0.0, gov=None) for cid, t, r, g in CHECKS}

    def put(cid, comb, Sd, Rd, eta, extra=None):
        row = dict(comb=comb, Sd=Sd, Rd=Rd, eta=eta); row.update(extra or {})
        res[cid]["rows"].append(row)
        if eta >= res[cid]["eta"] - 1e-15 and (res[cid]["gov"] is None or eta > res[cid]["eta"]):
            res[cid]["eta"], res[cid]["gov"] = eta, comb

    combos = []
    for name, desc, coef in ELU:
        c = combo(ld, coef, inp.theta); f = efforts(c, L)
        combos.append(dict(name=name, desc=desc, tipo="ELU", **c, **f))
        Mx, My, Vy, Vx = f["Mx"], f["My"], f["Vy"], f["Vx"]
        if Mx >= 0:
            put("mx_pos", name, Mx, R["MxRd_pos"], Mx / R["MxRd_pos"])
            MxRd = R["MxRd_pos"]
        else:
            put("mx_neg", name, -Mx, R["MxRd_neg"], -Mx / R["MxRd_neg"])
            MxRd = R["MxRd_neg"]
        put("my", name, abs(My), R["MyRd"], abs(My) / R["MyRd"])
        put("vy", name, abs(Vy), R["VyRd"], abs(Vy) / R["VyRd"])
        put("vx", name, abs(Vx), R["VxRd"], abs(Vx) / R["VxRd"])
        if inp.interacao == "soma":
            e1 = (Mx / R["MxRd_9821"]) ** 2 + (Vy / R["VyRd"]) ** 2
            put("mxvy", name, None, None, e1, dict(M=abs(Mx), V=abs(Vy), MRd=R["MxRd_9821"], VRd=R["VyRd"], z=None))
            e2 = (My / R["MyRd_9821"]) ** 2 + (Vx / R["VxRd"]) ** 2
            put("myvx", name, None, None, e2, dict(M=abs(My), V=abs(Vx), MRd=R["MyRd_9821"], VRd=R["VxRd"], z=None))
        else:
            e1, z, M, V = mv_same_section(c["qy"], c["Py"], L, R["MxRd_9821"], R["VyRd"])
            put("mxvy", name, None, None, e1, dict(M=M, V=V, MRd=R["MxRd_9821"], VRd=R["VyRd"], z=z))
            e2, z, M, V = mv_same_section(c["qx"], c["Px"], L, R["MyRd_9821"], R["VxRd"])
            put("myvx", name, None, None, e2, dict(M=M, V=V, MRd=R["MyRd_9821"], VRd=R["VxRd"], z=z))
        eb = abs(Mx) / MxRd + abs(My) / R["MyRd"]
        put("biax", name, None, None, eb, dict(Mx=abs(Mx), My=abs(My), MxRd=MxRd, MyRd=R["MyRd"]))

    # ELS
    th = math.radians(inp.theta)
    Lcm = L * 100
    for name, desc, coef, div, kind in ELS:
        c = combo(ld, coef, inp.theta); f = efforts(c, L)
        Mn = abs(f["Mx"]) * 100                                  # kN·cm
        if Mn > 1e-9:
            eff = effective(sec, "x", "M", M=Mn)
            Ief = eff["I"]; sig_n = eff["sigma_c"]
        else:
            eff, Ief, sig_n = None, sec.Ix, 0.0
        dy = (5 * c["qy"] / 100 * Lcm ** 4 / 384 + c["Py"] * Lcm ** 3 / 48) / (E * Ief)
        dx = (5 * c["qx"] / 100 * Lcm ** 4 / 384 + c["Px"] * Lcm ** 3 / 48) / (E * sec.Iy)
        delta = dy * math.cos(th) + dx * math.sin(th) if kind == "vertical" else dy
        lim = Lcm / div if div else None
        combos.append(dict(name=name, desc=desc, tipo="ELS", **c, **f, Ief=Ief, sig_n=sig_n, dy=dy, dx=dx,
                           delta=delta, lim=lim, kind=kind, eff=eff if detail else None))
        if div is None:
            continue
        cid = "d_vert" if div == 180 else "d_suc"
        put(cid, name, abs(delta), lim, abs(delta) / lim, dict(Ief=Ief, dy=dy, dx=dx, sig_n=sig_n, Mn=Mn / 100))

    for r in res.values():
        if not r["rows"]:
            r["na"] = True
    eta_max = max(r["eta"] for r in res.values())
    gov = max(res.values(), key=lambda r: r["eta"])
    ok = all(r["eta"] <= inp.ia_lim + 1e-12 for r in res.values())
    return dict(sec=sec, inp=inp, R=R, loads=ld, combos=combos, checks=res, eta_max=eta_max, gov=gov["id"], ok=ok,
                eta_elu=max(r["eta"] for r in res.values() if r["grupo"] == "ELU"),
                eta_els=max(r["eta"] for r in res.values() if r["grupo"] == "ELS"))


# ------------------------------------------------------------------ busca
def search(db, inp, origens=("NBR 6355", "Metform"), stop_first=False, cache=None, verify_fn=None):
    """Retorna lista (ordenada por massa) de dicionários com o resultado de cada perfil."""
    cands = sorted([p for p in db if p["origem"] in origens], key=lambda p: (p["m"], p["nome"]))
    out = []
    for p in cands:
        key = p["nome"]
        sec = cache.get(key) if cache is not None else None
        if sec is None:
            sec = section_of(p)
            if cache is not None: cache[key] = sec
        try:
            v = (verify_fn or verify)(sec, crit_of(p), inp, detail=False)
        except Exception as ex:                                 # perfil fora do escopo das expressões
            out.append(dict(p=p, ok=False, erro=str(ex), eta_max=float("inf"), etas={}))
            continue
        etas = {k: (c["eta"] if c["rows"] else None) for k, c in v["checks"].items()}
        out.append(dict(p=p, ok=v["ok"], eta_max=v["eta_max"], gov=v["gov"], etas=etas, eta_elu=v["eta_elu"],
                        eta_els=v["eta_els"]))
        if stop_first and v["ok"]:
            break
    return out


def curves_for(p):
    """Curvas de assinatura (L em cm, M em kN·m) dos três casos de flexão — para a memória."""
    from fsm import ue_nodes, section_props, signature, minima
    import numpy as np
    xy, tc = ue_nodes(p["bw"], p["bf"], p["D"], p["t"], p["ri"])
    pr = section_props(xy, tc)
    out = {}
    for tit, case, key in (("Mx", "Mx", "Mx"), ("My — bordas comprimidas", "My-", "My_lips"), ("My — alma comprimida", "My+", "My_web")):
        L, lf = signature(xy, tc, pr, case, lengths=np.logspace(0, 3, 60))
        mins = [(p[key + "_Ll"], p[key + "_l"] / 100)]
        if p.get(key + "_d"): mins.append((p[key + "_Ld"], p[key + "_d"] / 100))
        out[tit] = (L, lf / 100, mins)
    return out


def custom_profile(bw, bf, D, t, ri, nome="Personalizado"):
    """Perfil fora do banco: momentos críticos calculados na hora pelo FSM (≈ 3 s)."""
    from fsm import critical
    p = dict(nome=nome, bw=bw, bf=bf, D=D, t=t, ri=ri, m=None, fonte="Personalizado (NBR 6355, Anexo A)", origem="Personalizado")
    for key, case in (("Mx", "Mx"), ("My_lips", "My-"), ("My_web", "My+")):
        r = critical(bw, bf, D, t, ri, case)
        p[key + "_l"] = float(r["local"]) if r["local"] is not None else None
        p[key + "_Ll"] = float(r["Llocal"]) if r["Llocal"] is not None else None
        p[key + "_d"] = float(r["dist"]) if r["dist"] is not None else None
        p[key + "_Ld"] = float(r["Ldist"]) if r["Ldist"] is not None else None
    p["m"] = Section(bw, bf, D, t, ri).A * 0.785
    return p
