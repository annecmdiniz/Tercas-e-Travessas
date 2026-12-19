# -*- coding: utf-8 -*-
"""Memória de cálculo das travessas (longarinas) de fechamento lateral."""
import datetime
from engine import E
from report import f, m, pct, status, eq, APP, _props, _material, _resist, _elu, _summary
from calc_trav import ELU_T, ELS_T
import figures

T_TRAV = dict(
    t51="Flexão em x — vento de sobrepressão (mesa externa comprimida, travada pelo fechamento)", lab_pos="Mx,Rd(sobrepressão)",
    t52="Flexão em x — vento de sucção (mesa interna comprimida e livre)", lab_neg="Mx,Rd(sucção)",
    t53=("My vem do peso próprio e da telha, no plano do fechamento; nos tirantes o momento muda de sinal, "
         "de modo que os dois sentidos ocorrem ao longo da barra. Os dois sentidos são calculados e governa o mais desfavorável. "
         "Anexo E com KxLx = L e KzLz = ℓ = L/(nt+1); Cm = 1,0."),
    order=("mx_pos", "mx_neg", "my", "vy", "vx", "mxvy", "myvx", "biax"),
    mv_soma=("Soma dos quadrados dos máximos, como na planilha: Mx no meio do vão com Vy no apoio; "
             "My e Vx máximos (ambos no primeiro tirante, quando nt ≥ 1). "),
    biax_note=("Momentos em kN·m. Mx,Rd do sinal do vento (com FLT na sucção). "
               "Soma dos máximos: Mx no meio do vão com My máximo, nos tirantes (planilha, nota 1)."),
)


def build_trav(v, obra="", curves=None, include_figs=True):
    T = dict(T_TRAV, curves=curves)
    sec, inp, R, ld = v["sec"], v["inp"], v["R"], v["loads"]
    lim = inp.ia_lim; cb = v["beam"]; n = inp.nt + 1; ell = inp.L / n
    if inp.interacao != "soma":
        T["biax_note"] = "Momentos em kN·m. Avaliado seção a seção: Mx(z) da viga biapoiada com |My(z)| da viga contínua (máximo em z)."
    B = []
    md = lambda s: B.append(("md", s))
    img = lambda data, cap: B.append(("img", data, cap)) if include_figs else None

    md(f"# Memória de cálculo — travessa {sec.label()} mm\n\n"
       f"**Obra/descrição:** {obra or '—'}  \n**Data:** {datetime.date.today():%d/%m/%Y}  \n"
       f"**Base normativa:** ABNT NBR 14762:2010 (dimensionamento), ABNT NBR 6355:2012 (propriedades)  \n"
       f"**Perfil:** {sec.nome} — {sec.fonte}  \n**Limite do índice de aproveitamento (I.A.):** {pct(lim)}")

    md("## 1. Esquema estrutural e seção")
    img(figures.scheme_png(inp.L, inp.nt), f"Travessa de vão L = {f(inp.L)} m com {inp.nt} linha(s) de tirantes "
        f"(ℓ = L/(nt+1) = {f(ell)} m). Vento: biapoiada em L. Permanentes: contínua sobre os tirantes.")
    img(figures.section_png(sec), "Seção transversal (linha média)")
    _props(md, img, v, T)
    _material(md, img, v, T)

    md("## 3. Ações e combinações\n\n"
       "| Ação | Valor | Unidade | Definição |\n|---|---:|---|---|\n"
       f"| PP | {f(ld['PP'], 3)} | kN/m | Peso próprio da travessa (no plano do fechamento) |\n"
       f"| CP | {f(ld['CP'], 3)} | kN/m | Peso próprio da telha = {f(inp.CP, 3)} kN/m² × s |\n"
       f"| Vsob | {f(ld['Vsob'], 3)} | kN/m | Vento de sobrepressão (perpendicular ao fechamento) |\n"
       f"| Vsuc | {f(ld['Vsuc'], 3)} | kN/m | Vento de sucção (perpendicular, valor negativo) |\n"
       f"| s | {f(inp.s)} | m | Espaçamento entre travessas |\n"
       f"| nt | {inp.nt} | — | Linhas de tirantes → {n} vão(s) de ℓ = {f(ell)} m em y |\n\n"
       "O vento gera flexão em torno de x (maior inércia), com a travessa biapoiada no vão L. As permanentes geram flexão "
       "em torno de y (menor inércia), no plano do fechamento, com os tirantes funcionando como apoios: viga contínua de "
       f"{n} vãos iguais. Coeficientes da viga contínua (três momentos): momento máximo {f(cb['kM'], 4)}·gℓ² "
       f"(positivo {f(cb['kMpos'], 4)}·gℓ²), cortante máximo {f(cb['kV'], 4)}·gℓ, flecha máxima {f(cb['kD'], 5)}·gℓ⁴/(EI).")
    md(eq(r"M_x = \frac{q_v L^2}{8} \qquad V_y = \frac{q_v L}{2}",
          rf"M_y = {m(cb['kM'], 4)}\, g\, \ell^2 \qquad V_x = {m(cb['kV'], 4)}\, g\, \ell \qquad \ell = \frac{{L}}{{n_t + 1}} = {m(ell, 3)}\ \mathrm{{m}}"))
    rows = ["| Comb. | Composição | g (kN/m) | qv (kN/m) | Mx (kN·m) | Vy (kN) | My (kN·m) | Vx (kN) |", "|---|---|---:|---:|---:|---:|---:|---:|"]
    for c in v["combos"]:
        if c["tipo"] != "ELU": continue
        rows.append(f"| {c['name']} | {c['desc']} | {f(c['g'], 3)} | {f(c['w'], 3)} | {f(c['Mx'])} | {f(c['Vy'])} | {f(c['My'], 3)} | {f(c['Vx'], 3)} |")
    md("**Estados-limites últimos (ELU)**\n\n" + "\n".join(rows))
    rows = ["| Comb. | Composição | g (kN/m) | qv (kN/m) | Limite |", "|---|---|---:|---:|---|"]
    for c in v["combos"]:
        if c["tipo"] != "ELS": continue
        rows.append(f"| {c['name']} | {c['desc']} | {f(c['g'], 3)} | {f(c['w'], 3)} | {'ℓ/180 (no plano)' if c['kind'] == 'l180' else 'L/120 (perpendicular)'} |")
    md("**Estados-limites de serviço (ELS)**\n\n" + "\n".join(rows))
    gneg = v["checks"]["mx_neg"]["gov"] or v["checks"]["mx_pos"]["gov"]
    if gneg:
        c = next(cc for cc in v["combos"] if cc["name"] == gneg)
        img(figures.diagram_png(inp.L, c["w"], 0.0, f"Mx — {gneg}"), f"Diagrama de Mx da combinação {gneg} (kN·m)")
    c = next(cc for cc in v["combos"] if cc["name"] == "Comb1")
    img(figures.cont_diagram_png(inp.L, n, c["g"], cb, "My — Comb1"), "Diagrama de My da combinação Comb1 (kN·m), viga contínua sobre os tirantes")

    _resist(md, img, v, T)
    _elu(md, img, v, T)

    md("## 7. Verificações — estados-limites de serviço\n\n"
       "No plano do fechamento: permanentes, viga contínua entre tirantes, inércia bruta Iy, limite ℓ/180 (Tabela A.1, nota b). "
       "Perpendicular ao fechamento: vento característico isolado, viga biapoiada, Ief pelo MLE com σn de serviço (9.8.5 a), "
       "limite L/120 (notas c e d).")
    md(eq(rf"\delta_{{plano}} = {m(cb['kD'], 5)}\, \frac{{g\, \ell^4}}{{E I_y}} \qquad \delta_{{vento}} = \frac{{5\, q_v L^4}}{{384\, E I_{{ef}}}}"))
    rows = ["| Comb. | Vão (m) | Mx (kN·m) | σn (MPa) | I (cm⁴) | δ (mm) | δlim (mm) | I.A. | Situação |", "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in v["combos"]:
        if c["tipo"] != "ELS": continue
        e, li = c["delta"], c["lim"]
        na = c["kind"] != "l180" and abs(c["w"]) < 1e-12
        rows.append(f"| {c['name']} | {f(c['vao'])} | {f(c['Mx'])} | {f(c['sig_n'] * 10, 1) if c['sig_n'] else '—'} | "
                    f"{c['Iname']} = {f(c['I'], 1)} | {f(e * 10)} | {f(li * 10)} | {'—' if na else pct(abs(e) / li)} | "
                    f"{'Não aplicável' if na else status(abs(e) / li, lim)} |")
    md("\n".join(rows))

    _summary(md, img, v, T)
    md("## 9. Premissas e pontos não verificados\n\n"
       "1. Travessa biapoiada nos pilares (vão L) para o vento; telha parafusada na mesa externa.\n"
       "2. Vento de sobrepressão comprime a mesa externa, travada pelo fechamento: sem FLT. Vento de sucção comprime a mesa "
       f"interna, livre: FLT entre tirantes com Lb = L/(nt+1) = {f(inp.Lb)} m e Cb = {f(inp.Cb)}.\n"
       f"3. Permanentes no plano do fechamento: viga contínua de {n} vão(s) sobre os tirantes, como na planilha e no material "
       "de referência (0,1·gℓ² para três vãos). Os tirantes devem ser capazes de receber essas reações.\n"
       "4. Interação 9.8.4 com MRd do 9.8.2.1; "
       + ("9.8.4 e 9.9 pela soma dos máximos, como na planilha.\n" if inp.interacao == "soma" else "9.8.4 e 9.9 avaliadas seção a seção.\n")
       + "5. Mℓ e Mdist por faixas finitas (validado contra o DobraDim); MSE e MRD apenas para comparação.\n"
       "6. Torção pela excentricidade do peso da telha em relação ao centro de torção desconsiderada (usual). Atenção a "
       "travessas altas (bw > 200 mm) ou telhas pesadas: nesses casos prefira barras rígidas no lugar de tirantes.\n"
       "7. Não verificados: esmagamento da alma (Anexo D), ligações, tirantes, contraventamentos e montagem.\n"
       "8. Resultados a serem verificados por profissional legalmente habilitado.")
    md(f"*{APP} · módulo Travessas · ABNT NBR 14762:2010*")
    return B
