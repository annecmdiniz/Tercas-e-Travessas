# -*- coding: utf-8 -*-
"""Memória de cálculo em blocos (Markdown com equações LaTeX + figuras PNG).
Os mesmos blocos alimentam a tela (Streamlit) e o Word (pandoc → equações nativas do Word)."""
import datetime, math, re
import numpy as np
from engine import E, G, NU, GAMMA
from calc import ELU, ELS
import figures

APP = "Perfis Ue mais leves 1.1"


def f(x, d=2):
    if x is None: return "—"
    if isinstance(x, str): return x
    if not math.isfinite(x): return "∞"
    return f"{x:.{d}f}".replace(".", ",")


def m(x, d=2):
    if x is None: return r"\text{—}"
    return f"{x:.{d}f}".replace(".", "{,}")


def pct(x):
    return f"{100 * x:.1f}%".replace(".", ",")


def status(eta, lim):
    return "Atende" if eta <= lim + 1e-12 else "Não atende"


def eq(*lines):
    return "\n\n".join(f"$$\n{l}\n$$" for l in lines)


NOMES_EL = {"alma": "alma", "mesa_sup": "mesa sup.", "mesa_inf": "mesa inf.", "enr_sup": "enrij. sup.",
            "enr_inf": "enrij. inf."}


def mle_table(eff):
    """Tabela de elementos da seção efetiva (σ em MPa, larguras em mm)."""
    rows = ["| Elemento | Tipo | b (mm) | σ₁ (MPa) | ψ | k | λp | bef (mm) |", "|---|---|---:|---:|---:|---:|---:|---:|"]
    notes = []
    for key in ("mesa_sup", "enr_sup", "alma", "mesa_inf", "enr_inf"):
        r = eff["recs"][key]
        if r.get("tipo") == "tracionada" or r.get("tracionado"):
            rows.append(f"| {NOMES_EL[key]} | tracionado | {f(r['b'] * 10, 1)} | {f(r['s1'] * 10, 1)} | — | — | — | {f(r['b'] * 10, 1)} |")
            continue
        rows.append(f"| {NOMES_EL[key]} | {r['tipo']} | {f(r['b'] * 10, 1)} | {f(r['s1'] * 10, 1)} | {f(r.get('psi'), 3)} | "
                    f"{f(r.get('k'), 3)} | {f(r.get('lam'), 3)} | {f(r['efetivo'] * 10, 1)} |")
        if "lp0" in r and r.get("Ia") is not None and "9.2.3" in r["tipo"]:
            notes.append(f"{NOMES_EL[key]} (9.2.3): λp0 = {f(r['lp0'], 3)}; Is = {f(r['Is'] * 1e4, 1)} mm⁴; "
                         f"Ia = {f(r['Ia'] * 1e4, 1)} mm⁴; Is/Ia = {f(r['Isr'], 3)}; n = {f(r.get('n'), 3)}; "
                         f"D/b = {f(r.get('D_b'), 3)}; bef,1 = {f(r['bef1'] * 10, 1)} mm; bef,2 = {f(r['bef2'] * 10, 1)} mm; "
                         f"ds = {f(r['ds'] * 10, 1)} mm" + (" — D/b > 0,8: fora do intervalo da 9.2.3, adotado D/b = 0,8" if r.get("fora_923") else ""))
        elif "lp0" in r:
            notes.append(f"{NOMES_EL[key]}: λp0 = {f(r['lp0'], 3)}; Is = {f(r['Is'] * 1e4, 1)} mm⁴; Ia = {f(r['Ia'] * 1e4, 1)} mm⁴ "
                         f"→ gradiente tratado como AA (Is ≥ Ia), hipótese também adotada pelo DobraDim")
    txt = "\n".join(rows)
    if notes:
        txt += "\n\n" + "\n".join(f"- {n}" for n in notes)
    return txt


T_TERCA = dict(
    t51="Flexão em x — momento positivo (mesa superior travada pela telha)", lab_pos="Mx,Rd(+)",
    t52="Flexão em x — momento negativo (sucção: mesa inferior comprimida e livre)", lab_neg="Mx,Rd(−)",
    t53=("O sentido de My depende da posição dos enrijecedores (voltados para a cumeeira ou para o beiral); "
         "os dois sentidos são calculados e governa o mais desfavorável. Anexo E com KxLx = L (flexão em torno do eixo de simetria) "
         "e KzLz = Lb; Cm = 1,0."),
    order=("mx_pos", "mx_neg", "my", "vy", "vx", "mxvy", "myvx", "biax"),
    mv_soma="Soma dos quadrados dos máximos (M no meio do vão, V no apoio), como na planilha — a favor da segurança. ",
    biax_note="Momentos em kN·m. Mx,Rd do sinal de Mx (com FLT na sucção); ambos os momentos máximos no meio do vão.",
)


def _props(md, img, v, T):
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    fy = R["fy"]; lim = inp.ia_lim; d = sec.dim; ck = v["checks"]
    md("| Símbolo | Valor | Unidade | Símbolo | Valor | Unidade |\n|---|---:|---|---|---:|---|\n"
       f"| bw | {f(d['bw'], 1)} | mm | bf | {f(d['bf'], 1)} | mm |\n"
       f"| D | {f(d['D'], 1)} | mm | t | {f(d['t'], 2)} | mm |\n"
       f"| ri | {f(d['ri'], 2)} | mm | m | {f(sec.m, 2)} | kg/m |\n"
       f"| A | {f(sec.A, 3)} | cm² | Ix | {f(sec.Ix, 2)} | cm⁴ |\n"
       f"| Wx | {f(sec.Wx, 3)} | cm³ | rx | {f(sec.rx, 3)} | cm |\n"
       f"| Iy | {f(sec.Iy, 3)} | cm⁴ | ry | {f(sec.ry, 3)} | cm |\n"
       f"| Wy,alma | {f(sec.Wy_alma, 3)} | cm³ | Wy,borda | {f(sec.Wy_borda, 3)} | cm³ |\n"
       f"| xg | {f(sec.xg, 3)} | cm | x0 | {f(sec.x0, 3)} | cm |\n"
       f"| It | {f(sec.It, 4)} | cm⁴ | Cw | {f(sec.Cw, 1)} | cm⁶ |\n"
       f"| r0 | {f(sec.r0, 3)} | cm | j (Anexo E) | {f(sec.j, 3)} | cm |\n\n"
       "Propriedades pelo modelo linear da NBR 6355:2012, Anexo A. xg: do centróide à face externa da alma; "
       "x0: distância entre centróide e centro de torção; j: integrais de E.2.1 na linha média.")

def _material(md, img, v, T):
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    fy = R["fy"]; lim = inp.ia_lim; d = sec.dim; ck = v["checks"]
    md("## 2. Material\n\n| Símbolo | Valor | Unidade | Símbolo | Valor | Unidade |\n|---|---:|---|---|---:|---|\n"
       f"| Aço | {inp.aco} | — | γ | {f(GAMMA)} | — |\n"
       f"| fy | {f(inp.fy, 0)} | MPa | fu | {f(inp.fu, 0)} | MPa |\n"
       f"| E | {f(E * 10, 0)} | MPa | G | {f(G * 10, 0)} | MPa |\n| ν | {f(NU)} | — | | | |")

def _resist(md, img, v, T):
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    fy = R["fy"]; lim = inp.ia_lim; d = sec.dim; ck = v["checks"]
    # ---------------------------------------------------------------- 4. momentos críticos
    cr = R["mx_pos"]; my = R["my"]
    md("## 4. Momentos críticos elásticos — método das faixas finitas\n\n"
       "Curva de assinatura (m = 1, extremidades simplesmente apoiadas) com 32 faixas na linha média e cantos arredondados; "
       f"E = {f(E * 10, 0)} MPa, ν = {f(NU)}. Os mínimos da curva fornecem Mℓ (local) e Mdist (distorcional), "
       "como no DobraDim/CUFSM.\n\n"
       "| Caso | Mℓ (kN·m) | Mdist (kN·m) |\n|---|---:|---:|\n"
       f"| Mx — mesa comprimida | {f(cr['mse']['Ml'] / 100)} | {f((cr['dist']['Mdist'] or 0) / 100) if cr['dist']['Mdist'] else '—'} |\n"
       f"| My — bordas livres comprimidas | {f(my['y_lips']['mse']['Ml'] / 100)} | {f(my['y_lips']['dist']['Mdist'] / 100) if my['y_lips']['dist']['Mdist'] else 'sem mínimo'} |\n"
       f"| My — alma comprimida | {f(my['y_web']['mse']['Ml'] / 100)} | {f(my['y_web']['dist']['Mdist'] / 100) if my['y_web']['dist']['Mdist'] else 'sem mínimo'} |")
    if T.get("curves"):
        img(figures.signature_png(T["curves"]), "Curvas de assinatura (momento crítico × semi-onda)")

    # ---------------------------------------------------------------- 5. resistências
    md("## 5. Momentos e forças resistentes de cálculo")
    W = sec.Wx
    mle = cr["mle"]
    md("### 5.1 " + T["t51"] + "\n\n"
       "**9.8.2.1 — Início de escoamento da seção efetiva (MLE).** Larguras efetivas pela 9.2.2 e 9.2.3, com σ calculada "
       "na seção efetiva para fy na fibra extrema que escoa primeiro (aproximações sucessivas).\n\n" + mle_table(mle))
    md(eq(rf"I_{{ef}} = {m(mle['I'])}\ \mathrm{{cm^4}} \qquad W_{{ef}} = \frac{{I_{{ef}}}}{{y_{{max}}}} = \frac{{{m(mle['I'])}}}{{{m(max(mle['dc'], mle['dt']), 3)}}} = {m(mle['W_first'], 3)}\ \mathrm{{cm^3}}",
          rf"M_{{Rd}} = \frac{{W_{{ef}} f_y}}{{\gamma}} = \frac{{{m(mle['W_first'], 3)} \times {m(fy, 1)}}}{{1{{,}}10}} = {m(cr['MRd_mle'] / 100)}\ \mathrm{{kN \cdot m}}"))
    dist = cr["dist"]
    txt = (f"**9.8.2.3 — Flambagem distorcional.** Tabela 14: D/bw = {f(dist['D_bw'], 3)}; "
           f"mínimo para dispensa = {f(dist['tmin'], 3) if dist['tmin'] is not None else 'fora da tabela'} → "
           + ("verificação dispensada (resultado abaixo apenas informativo)." if dist["dispensa"] else "verificação necessária."))
    md(txt)
    if dist.get("Mdist"):
        md(eq(rf"\lambda_{{dist}} = \sqrt{{\frac{{W f_y}}{{M_{{dist}}}}}} = \sqrt{{\frac{{{m(W, 3)} \times {m(fy, 1)}}}{{{m(dist['Mdist'], 1)}}}}} = {m(dist['ld'], 3)} \;\Rightarrow\; \chi_{{dist}} = {m(dist['chi'], 3)}",
              rf"M_{{Rd}} = \frac{{\chi_{{dist}} W f_y}}{{\gamma}} = {m(dist['MRd'] / 100)}\ \mathrm{{kN \cdot m}}"))
    mse, mrd = cr["mse"], cr["mrd"]
    md(f"**Comparação — MSE (9.8.2.1 b) e MRD (Anexo C).** Mℓ = {f(mse['Ml'] / 100)} kN·m (faixas finitas); "
       f"pela Tabela 13, kℓ = {f(mse['kl'], 2) if mse['kl'] else 'fora da tabela'}"
       + (f" → Mℓ = {f(mse['Ml_t13'] / 100)} kN·m" if mse['Ml_t13'] else "") + ".\n\n"
       f"- MSE: λp = {f(mse['lam'], 3)} → Wef = {f(mse['Wef'], 3)} cm³ → MRd = {f(mse['MRd'] / 100)} kN·m\n"
       f"- MRD: MRe = {f(mrd['MRe'] / 100)} kN·m; λℓ = {f(mrd['ll'], 3)} → MRℓ = {f(mrd['MRl'] / 100)} kN·m; "
       f"MRdist = {f(mrd['MRdist'] / 100) if mrd['MRdist'] else '—'} kN·m → MRd = {f(mrd['MRd'] / 100)} kN·m")
    md(f"**{T['lab_pos']} = {f(R['MxRd_pos'])} kN·m** — governa {cr['gov']} (método MLE).")

    cn = R["mx_neg"]; fl = cn["flt"]
    md("### 5.2 " + T["t52"] + "\n\n"
       f"**9.8.2.2 — Flambagem lateral com torção** entre linhas de tirantes: KyLy = KzLz = Lb = {f(fl['Lb'], 1)} cm; Cb = {f(fl['Cb'])}.")
    md(eq(rf"N_{{ey}} = \frac{{\pi^2 E I_y}}{{L_b^2}} = \frac{{\pi^2 \times {m(E, 0)} \times {m(sec.Iy, 3)}}}{{{m(fl['Lb'], 1)}^2}} = {m(fl['Ney'])}\ \mathrm{{kN}}",
          rf"N_{{ez}} = \frac{{1}}{{r_0^2}}\left(\frac{{\pi^2 E C_w}}{{L_b^2}} + G I_t\right) = \frac{{1}}{{{m(sec.r0, 3)}^2}}\left(\frac{{\pi^2 \times {m(E, 0)} \times {m(sec.Cw, 1)}}}{{{m(fl['Lb'], 1)}^2}} + {m(G, 0)} \times {m(sec.It, 4)}\right) = {m(fl['Nez'])}\ \mathrm{{kN}}",
          rf"M_e = C_b r_0 \sqrt{{N_{{ey}} N_{{ez}}}} = {m(fl['Cb'])} \times {m(sec.r0, 3)} \sqrt{{{m(fl['Ney'])} \times {m(fl['Nez'])}}} = {m(fl['Me'] / 100)}\ \mathrm{{kN \cdot m}}",
          rf"\lambda_0 = \sqrt{{\frac{{W_c f_y}}{{M_e}}}} = \sqrt{{\frac{{{m(W, 3)} \times {m(fy, 1)}}}{{{m(fl['Me'], 1)}}}}} = {m(fl['l0'], 3)} \;\Rightarrow\; \chi_{{FLT}} = {m(fl['chi'], 3)}",
          rf"M_{{Rd}} = \frac{{\chi_{{FLT}} W_{{c,ef}} f_y}}{{\gamma}} = \frac{{{m(fl['chi'], 3)} \times {m(fl['Wcef'], 3)} \times {m(fy, 1)}}}{{1{{,}}10}} = {m(fl['MRd'] / 100)}\ \mathrm{{kN \cdot m}}"))
    md(f"Wc,ef pela MLE com σ = χFLT·fy = {f(fl['chi'] * fy * 10, 1)} MPa na fibra comprimida. "
       f"Escoamento (9.8.2.1) e distorcional (9.8.2.3): iguais aos do item 5.1 (seção simétrica em relação a x). "
       f"MRD (Anexo C): MRe = {f(cn['mrd']['MRe'] / 100)}; MRℓ = {f(cn['mrd']['MRl'] / 100)}; MRd = {f(cn['mrd']['MRd'] / 100)} kN·m; "
       f"MSE: MRd = {f(cn['mse']['MRd'] / 100)} kN·m.")
    md(f"**{T['lab_neg']} = {f(R['MxRd_neg'])} kN·m** — governa {cn['gov']}.")

    md("### 5.3 Flexão em y\n\n" + T["t53"])
    for side, tit in (("y_lips", "5.3.1 Bordas livres (enrijecedores) comprimidas — Cs = −1"), ("y_web", "5.3.2 Alma comprimida — Cs = +1")):
        o = my[side]; fe = o["flt"]; mle = o["mle"]
        md(f"#### {tit}\n\n**9.8.2.1 (MLE)**\n\n" + mle_table(mle))
        md(eq(rf"W_{{ef}} = \frac{{{m(mle['I'], 3)}}}{{{m(max(mle['dc'], mle['dt']), 3)}}} = {m(mle['W_first'], 3)}\ \mathrm{{cm^3}} \qquad M_{{Rd}} = \frac{{W_{{ef}} f_y}}{{\gamma}} = {m(o['MRd_mle'] / 100)}\ \mathrm{{kN \cdot m}}",
              rf"N_{{ex}} = \frac{{\pi^2 E I_x}}{{L^2}} = {m(fe['Nex'])}\ \mathrm{{kN}} \qquad N_{{ez}} = {m(fe['Nez'])}\ \mathrm{{kN}} \qquad j = {m(fe['j'], 3)}\ \mathrm{{cm}}",
              rf"M_e = \frac{{C_s N_{{ex}}}}{{C_m}}\left[j + C_s\sqrt{{j^2 + r_0^2 \frac{{N_{{ez}}}}{{N_{{ex}}}}}}\right] = {m(fe['Me'] / 100)}\ \mathrm{{kN \cdot m}}",
              rf"\lambda_0 = \sqrt{{\frac{{W_c f_y}}{{M_e}}}} = \sqrt{{\frac{{{m(o['Wc'], 3)} \times {m(fy, 1)}}}{{{m(fe['Me'], 1)}}}}} = {m(fe['l0'], 3)} \;\Rightarrow\; \chi_{{FLT}} = {m(fe['chi'], 3)} \qquad M_{{Rd}} = \frac{{\chi_{{FLT}} W_{{c,ef}} f_y}}{{\gamma}} = {m(fe['MRd'] / 100)}\ \mathrm{{kN \cdot m}}"))
        if o["dist"]["Mdist"]:
            dd = o["dist"]
            md(eq(rf"\lambda_{{dist}} = \sqrt{{\frac{{W f_y}}{{M_{{dist}}}}}} = \sqrt{{\frac{{{m(o['W'], 3)} \times {m(fy, 1)}}}{{{m(dd['Mdist'], 1)}}}}} = {m(dd['ld'], 3)} \;\Rightarrow\; M_{{Rd}} = \frac{{\chi_{{dist}} W f_y}}{{\gamma}} = {m(dd['MRd'] / 100)}\ \mathrm{{kN \cdot m}}"))
        else:
            md("9.8.2.3: a curva de assinatura não apresenta mínimo distorcional neste sentido.")
        md(f"Comparação — MSE: λp = {f(o['mse']['lam'], 3)} → MRd = {f(o['mse']['MRd'] / 100)} kN·m; "
           f"MRD: MRe = {f(o['mrd']['MRe'] / 100)}, MRℓ = {f(o['mrd']['MRl'] / 100)}, "
           f"MRdist = {f(o['mrd']['MRdist'] / 100) if o['mrd']['MRdist'] else '—'} → MRd = {f(o['mrd']['MRd'] / 100)} kN·m.  \n"
           f"**My,Rd = {f(o['MRd'] / 100)} kN·m** — governa {o['gov']}.")
    md(f"**My,Rd = {f(R['MyRd'])} kN·m** (sentido mais desfavorável: "
       f"{'bordas livres comprimidas' if my['side'] == 'y_lips' else 'alma comprimida'}).")

    vy, vx = R["vy"], R["vx1"]
    md("### 5.4 Força cortante (9.8.3), kv = 5,0")
    md(eq(rf"V_y:\ \frac{{h}}{{t}} = \frac{{{m(vy['h'] * 10, 1)}}}{{{m(vy['t'] * 10, 2)}}} = {m(vy['lam'], 1)};\quad 1{{,}}08\sqrt{{\frac{{E k_v}}{{f_y}}}} = {m(vy['l1'], 1)};\quad 1{{,}}40\sqrt{{\frac{{E k_v}}{{f_y}}}} = {m(vy['l2'], 1)}",
          rf"V_{{y,Rd}} = {m(vy['VRd'])}\ \mathrm{{kN}}\ \text{{({vy['regime']})}}",
          rf"V_x\ (\text{{duas mesas}}):\ \frac{{b}}{{t}} = {m(vx['lam'], 1)} \;\Rightarrow\; V_{{x,Rd}} = 2 \times {m(vx['VRd'])} = {m(R['VxRd'])}\ \mathrm{{kN}}"))

def _elu(md, img, v, T):
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    fy = R["fy"]; lim = inp.ia_lim; d = sec.dim; ck = v["checks"]
    md("## 6. Verificações — estados-limites últimos")
    num = 0
    for cid in T["order"]:
        c = ck[cid]; num += 1
        md(f"### 6.{num} {c['titulo']} — NBR 14762:2010, {c['ref']}")
        if not c["rows"]:
            md("Nenhuma combinação produz este esforço — não aplicável."); continue
        if cid in ("mx_pos", "mx_neg", "my", "vy", "vx"):
            u = "kN" if cid in ("vy", "vx") else "kN·m"
            rows = [f"| Comb. | Sd ({u}) | Rd ({u}) | I.A. | Situação |", "|---|---:|---:|---:|---|"]
            for r in c["rows"]:
                rows.append(f"| {r['comb']} | {f(r['Sd'])} | {f(r['Rd'])} | {pct(r['eta'])} | {status(r['eta'], lim)} |")
            md("\n".join(rows))
        elif cid in ("mxvy", "myvx"):
            rows = ["| Comb. | MSd (kN·m) | MRd 9.8.2.1 (kN·m) | VSd (kN) | VRd (kN) | z (m) | I.A. | Situação |", "|---|---:|---:|---:|---:|---:|---:|---|"]
            for r in c["rows"]:
                rows.append(f"| {r['comb']} | {f(r['M'])} | {f(r['MRd'])} | {f(r['V'])} | {f(r['VRd'])} | "
                            f"{f(r['z']) if r['z'] is not None else 'máx.'} | {pct(r['eta'])} | {status(r['eta'], lim)} |")
            md("\n".join(rows))
            r = max(c["rows"], key=lambda r: r["eta"])
            md((T["mv_soma"]
                if inp.interacao == "soma" else "Avaliado seção a seção ao longo do vão (máximo em z). ")
               + "MRd conforme 9.8.2.1 (início de escoamento), como exige a 9.8.4.")
            md(eq(rf"\left(\frac{{M_{{Sd}}}}{{M_{{Rd}}}}\right)^2 + \left(\frac{{V_{{Sd}}}}{{V_{{Rd}}}}\right)^2 = \left(\frac{{{m(r['M'])}}}{{{m(r['MRd'])}}}\right)^2 + \left(\frac{{{m(r['V'])}}}{{{m(r['VRd'])}}}\right)^2 = {m(r['eta'], 3)} \le 1{{,}}0"))
            continue
        else:
            rows = ["| Comb. | Mx,Sd | Mx,Rd | My,Sd | My,Rd | I.A. | Situação |", "|---|---:|---:|---:|---:|---:|---|"]
            for r in c["rows"]:
                rows.append(f"| {r['comb']} | {f(r['Mx'])} | {f(r['MxRd'])} | {f(r['My'])} | {f(r['MyRd'])} | {pct(r['eta'])} | {status(r['eta'], lim)} |")
            md("\n".join(rows) + "\n\n" + T["biax_note"])
            r = max(c["rows"], key=lambda r: r["eta"])
            md(eq(rf"\frac{{M_{{x,Sd}}}}{{M_{{x,Rd}}}} + \frac{{M_{{y,Sd}}}}{{M_{{y,Rd}}}} = \frac{{{m(r['Mx'])}}}{{{m(r['MxRd'])}}} + \frac{{{m(r['My'])}}}{{{m(r['MyRd'])}}} = {m(r['eta'], 3)} \le 1{{,}}0"))
            continue
        r = max(c["rows"], key=lambda r: r["eta"])
        md(eq(rf"\eta = \frac{{{'V' if cid in ('vy', 'vx') else 'M'}_{{Sd}}}}{{{'V' if cid in ('vy', 'vx') else 'M'}_{{Rd}}}} = \frac{{{m(r['Sd'])}}}{{{m(r['Rd'])}}} = {m(r['eta'], 3)}"))

def _summary(md, img, v, T):
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    fy = R["fy"]; lim = inp.ia_lim; d = sec.dim; ck = v["checks"]
    md("## 8. Resumo e conclusão")
    rows = ["| Situação | Verificação | Item | Comb. | I.A. |", "|---|---|---|---|---:|"]
    for cid, c in ck.items():
        if not c["rows"]:
            rows.append(f"| Não aplicável | {c['titulo']} | {c['ref']} | — | — |"); continue
        rows.append(f"| {status(c['eta'], lim)} | {c['titulo']} | {c['ref']} | {c['gov']} | {pct(c['eta'])} |")
    gov = ck[v["gov"]]
    rows.append(f"| **{status(v['eta_max'], lim)}** | **I.A. máximo (determinante)** | {gov['ref']} | {gov['gov']} | **{pct(v['eta_max'])}** |")
    md("\n".join(rows))
    md(f"O perfil **{sec.label()} mm** ({sec.nome}, {f(sec.m)} kg/m) "
       + ("**atende**" if v["ok"] else "**não atende**")
       + f" a todas as verificações com o limite de aproveitamento de {pct(lim)}. "
       f"I.A. máximo: ELU = {pct(v['eta_elu'])}; ELS = {pct(v['eta_els'])}. Verificação determinante: {gov['titulo'][0].lower() + gov['titulo'][1:]}.")


def build(v, obra="", curves=None, include_figs=True):
    T = dict(T_TERCA, curves=curves)
    """v: resultado de calc.verify. curves: {titulo: (L_cm, M_kNm, minima)}."""
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    fy = R["fy"]; lim = inp.ia_lim
    B = []
    md = lambda s: B.append(("md", s))
    img = lambda data, cap: B.append(("img", data, cap)) if include_figs else None
    d = sec.dim

    md(f"# Memória de cálculo — terça {sec.label()} mm\n\n"
       f"**Obra/descrição:** {obra or '—'}  \n**Data:** {datetime.date.today():%d/%m/%Y}  \n"
       f"**Base normativa:** ABNT NBR 14762:2010 (dimensionamento), ABNT NBR 6355:2012 (propriedades)  \n"
       f"**Perfil:** {sec.nome} — {sec.fonte}  \n**Limite do índice de aproveitamento (I.A.):** {pct(lim)}")

    # ---------------------------------------------------------------- 1. esquema e seção
    md("## 1. Esquema estrutural e seção")
    img(figures.scheme_png(inp.L, inp.nt), f"Terça biapoiada de vão L = {f(inp.L)} m com {inp.nt} linha(s) de tirantes "
        f"(Lb = L/(nt+1) = {f(inp.Lb)} m). Mesa superior travada pela telha.")
    img(figures.section_png(sec), "Seção transversal (linha média)")
    _props(md, img, v, T)

    # ---------------------------------------------------------------- 2. material
    _material(md, img, v, T)

    # ---------------------------------------------------------------- 3. ações e combinações
    md("## 3. Ações e combinações\n\n"
       "| Ação | Valor | Unidade | Definição |\n|---|---:|---|---|\n"
       f"| PP | {f(ld['PP'], 3)} | kN/m | Peso próprio da terça (vertical) |\n"
       f"| CP | {f(ld['CP'], 3)} | kN/m | Peso próprio da telha (vertical) = {f(inp.CP, 3)} kN/m² × s |\n"
       f"| SC | {f(ld['SC'], 3)} | kN/m | Sobrecarga (vertical) = {f(inp.SC, 3)} kN/m² × s |\n"
       f"| Vsob | {f(ld['Vsob'], 3)} | kN/m | Vento de sobrepressão (normal à cobertura) |\n"
       f"| Vsuc | {f(ld['Vsuc'], 3)} | kN/m | Vento de sucção (normal, valor negativo) |\n"
       f"| Fmin | {f(ld['F'], 3)} | kN | Força vertical mínima no meio do vão |\n"
       f"| s | {f(inp.s)} | m | Espaçamento entre terças |\n"
       f"| θ | {f(inp.theta)} | ° | Inclinação da cobertura |\n\n"
       "Cargas gravitacionais decompostas nos eixos da seção: $q_y = q\\cos\\theta$ (normal à cobertura, gera Mx e Vy) e "
       "$q_x = q\\,\\mathrm{sen}\\,\\theta$ (no plano da cobertura, gera My e Vx). O vento atua apenas em y. "
       "Esforços de barra biapoiada no vão L, inclusive para My e Vx (decisão de projeto: tirantes não reduzem o vão em y).")
    md(eq(r"M_x = \frac{q_y L^2}{8} + \frac{P_y L}{4} \qquad V_y = \frac{q_y L}{2} + \frac{P_y}{2}",
          r"M_y = \frac{q_x L^2}{8} + \frac{P_x L}{4} \qquad V_x = \frac{q_x L}{2} + \frac{P_x}{2}"))
    rows = ["| Comb. | Composição | qy (kN/m) | qx (kN/m) | Py (kN) | Px (kN) | Mx (kN·m) | My (kN·m) | Vy (kN) | Vx (kN) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in v["combos"]:
        if c["tipo"] != "ELU": continue
        rows.append(f"| {c['name']} | {c['desc']} | {f(c['qy'], 3)} | {f(c['qx'], 3)} | {f(c['Py'], 3)} | {f(c['Px'], 3)} | "
                    f"{f(c['Mx'])} | {f(c['My'])} | {f(c['Vy'])} | {f(c['Vx'])} |")
    md("**Estados-limites últimos (ELU)**\n\n" + "\n".join(rows))
    rows = ["| Comb. | Composição | qy (kN/m) | qx (kN/m) | Py (kN) | Px (kN) | Mx (kN·m) | Limite |", "|---|---|---:|---:|---:|---:|---:|---|"]
    for name, desc, coef, div, kind in ELS:
        c = next(cc for cc in v["combos"] if cc["name"] == name)
        rows.append(f"| {name} | {desc} | {f(c['qy'], 3)} | {f(c['qx'], 3)} | {f(c['Py'], 3)} | {f(c['Px'], 3)} | {f(c['Mx'])} | "
                    f"{('L/' + str(div) + (' (vertical)' if kind == 'vertical' else ' (normal)')) if div else 'informativa'} |")
    md("**Estados-limites de serviço (ELS)**\n\n" + "\n".join(rows))
    gpos = v["checks"]["mx_pos"]["gov"]; gneg = v["checks"]["mx_neg"]["gov"]
    for gname in [g for g in (gpos, gneg) if g]:
        c = next(cc for cc in v["combos"] if cc["name"] == gname)
        img(figures.diagram_png(inp.L, c["qy"], c["Py"], f"Mx — {gname}"), f"Diagrama de Mx da combinação {gname} (kN·m)")
    gmy = v["checks"]["my"]["gov"]
    if gmy:
        c = next(cc for cc in v["combos"] if cc["name"] == gmy)
        img(figures.diagram_png(inp.L, c["qx"], c["Px"], f"My — {gmy}"), f"Diagrama de My da combinação {gmy} (kN·m)")

    _resist(md, img, v, T)

    # ---------------------------------------------------------------- 6/7. verificações
    _elu(md, img, v, T)

    md("## 7. Verificações — estados-limites de serviço\n\n"
       "Inércia efetiva pelo MLE (9.8.5 a): larguras efetivas da 9.2.2/9.2.3 com σn = tensão de serviço na fibra comprimida, "
       "por aproximações sucessivas. Em y, a inércia bruta Iy.")
    md(eq(r"\delta_y = \frac{5 q_y L^4}{384 E I_{ef}} + \frac{P_y L^3}{48 E I_{ef}} \qquad \delta_x = \frac{5 q_x L^4}{384 E I_y} + \frac{P_x L^3}{48 E I_y}",
          r"\delta_{vertical} = \delta_y \cos\theta + \delta_x\,\mathrm{sen}\,\theta \qquad \delta_{normal} = \delta_y"))
    rows = ["| Comb. | Mx (kN·m) | σn (MPa) | Ief (cm⁴) | Ief/Ig | δy (mm) | δx (mm) | δ (mm) | δlim (mm) | I.A. | Situação |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in v["combos"]:
        if c["tipo"] != "ELS": continue
        e = c["delta"]; li = c["lim"]
        rows.append(f"| {c['name']} | {f(c['Mx'])} | {f(c['sig_n'] * 10, 1)} | {f(c['Ief'], 1)} | {f(c['Ief'] / sec.Ix, 3)} | "
                    f"{f(c['dy'] * 10)} | {f(c['dx'] * 10)} | {f(e * 10)} | {f(li * 10) if li else '—'} | "
                    f"{pct(abs(e) / li) if li else '—'} | {status(abs(e) / li, lim) if li else 'informativa'} |")
    md("\n".join(rows) + "\n\nCombServ1 a 3: limite L/180 para a flecha vertical (Tabela A.1, nota e). CombServ5: L/120 para a flecha "
       "normal sob vento de sucção isolado (nota f). CombServ4: apenas informativa.")

    # ---------------------------------------------------------------- 8. resumo
    _summary(md, img, v, T)

    md("## 9. Premissas e pontos não verificados\n\n"
       "1. Barra biapoiada de vão L; apoios verticais apenas nas extremidades. Mesa superior travada pela telha "
       "(sem FLT sob momento positivo).\n"
       f"2. Sob sucção, FLT entre linhas de tirantes com Lb = L/(nt+1) = {f(inp.Lb)} m e Cb = {f(inp.Cb)} informado. "
       "A contenção parcial da mesa tracionada pela telha (Anexo F) não foi considerada.\n"
       "3. My e Vx calculados com vão integral L (a favor da segurança); os tirantes entram apenas no comprimento de FLT.\n"
       "4. Interação 9.8.4 com MRd do 9.8.2.1, como prescreve a norma e como faz o DobraDim; "
       + ("soma dos quadrados dos máximos, como na planilha.\n" if inp.interacao == "soma" else "avaliada seção a seção.\n")
       + "5. Mℓ e Mdist por faixas finitas (modelo próprio validado contra o DobraDim); MSE e MRD apenas para comparação.\n"
       "6. Flexão em y com gradiente nas mesas e bordas comprimidas: mesa tratada como AA quando Is ≥ Ia (hipótese também "
       "adotada pelo DobraDim); se Is < Ia, aplica-se a 9.2.3 com a tensão máxima, a favor da segurança.\n"
       "7. Força pontual Fmin no meio do vão, vertical. Cargas por metro = carga por área × espaçamento s.\n"
       "8. Não verificados: esmagamento da alma no apoio (Anexo D), flecha no plano da cobertura, ligações, tirantes, "
       "estabilidade global da cobertura, empoçamento e montagem.\n"
       "9. Resultados a serem verificados por profissional legalmente habilitado.")
    md(f"*{APP} · ABNT NBR 14762:2010*")
    return B


def _widths(md):
    """Ajusta a linha separadora das tabelas: o pandoc usa a quantidade de traços como largura relativa."""
    lines = md.split("\n"); out = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\|[\s:\-|]+\|", lines[i + 1].strip()):
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"): j += 1
            body = [lines[i]] + lines[i + 2:j]
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in body]
            n = len(cells[0])
            seps = [c.strip() for c in lines[i + 1].strip().strip("|").split("|")]
            wid = []
            for k in range(n):
                L = max(len(r[k]) if k < len(r) else 0 for r in cells)
                wid.append(max(7, min(40, L)))
            new = []
            for k in range(n):
                s = seps[k] if k < len(seps) else "---"
                left, right = s.startswith(":"), s.endswith(":")
                d = "-" * wid[k]
                new.append((":" if left else "") + d + (":" if right else ""))
            out.append(lines[i]); out.append("|" + "|".join(new) + "|")
            out.extend(lines[i + 2:j]); i = j
            continue
        out.append(ln); i += 1
    return "\n".join(out)


def to_markdown(blocks, img_dir=None):
    """Concatena blocos em Markdown; imagens gravadas em img_dir (para o pandoc)."""
    import os
    out = []
    for i, b in enumerate(blocks):
        if b[0] == "md":
            out.append(_widths(b[1]) if img_dir else b[1])
        elif img_dir:
            p = os.path.join(img_dir, f"fig{i}.png")
            with open(p, "wb") as fh: fh.write(b[1])
            out.append(f"![{b[2]}]({p})")
    return "\n\n".join(out)
