# -*- coding: utf-8 -*-
"""Perfis Ue mais leves — terças e travessas biapoiadas conforme a ABNT NBR 14762:2010."""
import dataclasses, math, re
import pandas as pd
import altair as alt
import streamlit as st

from calc import (Inputs, load_db, search, verify, section_of, crit_of, curves_for, custom_profile, CHECKS, ELU, ELS)
from calc_trav import InputsT, verify_trav, CHECKS_T, ELU_T, ELS_T
from engine import STEELS, KGF
from report import build, f, pct, APP
from report_trav import build_trav
from export import to_docx, ranking_xlsx

NAVY, GRAY, LIGHT = "#1F2A44", "#8A94A6", "#E6E9EF"
st.set_page_config(page_title="Ue mais leve — terças e travessas", page_icon="▤", layout="wide")
st.markdown(f"""
<style>
  .block-container {{padding-top: 2.2rem; max-width: 1400px;}}
  h1, h2, h3, h4 {{color: {NAVY}; font-weight: 650; letter-spacing: -0.01em;}}
  .kpi {{border: 1px solid {LIGHT}; border-radius: 10px; padding: 14px 18px; background: #FFFFFF;}}
  .kpi .lab {{color: {GRAY}; font-size: 0.78rem; text-transform: uppercase; letter-spacing: .06em;}}
  .kpi .val {{color: {NAVY}; font-size: 1.45rem; font-weight: 700; margin-top: 2px;}}
  .kpi .sub {{color: {GRAY}; font-size: 0.82rem;}}
  .tag-ok {{color: #FFFFFF; background: {NAVY}; border-radius: 4px; padding: 1px 8px; font-size: .8rem;}}
  .tag-no {{color: {NAVY}; background: {LIGHT}; border-radius: 4px; padding: 1px 8px; font-size: .8rem;}}
  section[data-testid="stSidebar"] h3 {{font-size: 0.95rem; margin-top: .6rem;}}
  div[data-testid="stTabs"] button p {{font-size: 0.95rem;}}
</style>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ módulos
MODS = {
    "terca": dict(
        nome="Terças", peca="terça", Inputs=Inputs, verify=verify, build=build, checks=CHECKS, elu=ELU,
        els=[(n, d, (f"L/{dv}" if dv else "informativa")) for n, d, _, dv, _ in ELS],
        short={"mx_pos": "Mx+", "mx_neg": "Mx− (sucção)", "my": "My", "vy": "Vy", "vx": "Vx", "mxvy": "Mx–Vy",
               "myvx": "My–Vx", "biax": "Flexão oblíqua", "d_vert": "Flecha L/180", "d_suc": "Flecha L/120"},
        sub="Terças de cobertura em perfil U enrijecido, biapoiadas · combinações da aba “Terça biapoiada” da planilha"),
    "trav": dict(
        nome="Travessas", peca="travessa", Inputs=InputsT, verify=verify_trav, build=build_trav, checks=CHECKS_T, elu=ELU_T,
        els=[(n, d, "ℓ/180 no plano" if k == "l180" else "L/120") for n, d, _, k in ELS_T],
        short={"mx_pos": "Mx sobrepressão", "mx_neg": "Mx sucção", "my": "My", "vy": "Vy", "vx": "Vx", "mxvy": "Mx–Vy",
               "myvx": "My–Vx", "biax": "Flexão oblíqua", "d_plano": "Flecha ℓ/180", "d_vento": "Flecha L/120"},
        sub="Travessas (longarinas) de fechamento lateral em perfil U enrijecido · combinações da aba “Travessa biapoiada” da planilha"),
}


# ------------------------------------------------------------------ dados e cache
@st.cache_resource
def db_cached():
    return load_db()


@st.cache_resource
def sec_cache():
    return {}


@st.cache_data(show_spinner=False)
def custom_cached(bw, bf, D, t, ri):
    return custom_profile(bw, bf, D, t, ri, nome=f"Personalizado {bw:g}x{bf:g}x{D:g}x{t:g}".replace(".", ","))


def all_profiles(custom):
    db = list(db_cached())
    if custom: db.append(custom)
    return db


@st.cache_data(show_spinner=False)
def run_search(mod, inp_t, origens, custom):
    M = MODS[mod]
    res = search(all_profiles(custom), M["Inputs"](**dict(inp_t)), origens=origens, cache=sec_cache(), verify_fn=M["verify"])
    return [dict(nome=r["p"]["nome"], origem=r["p"]["origem"], m=r["p"]["m"], ok=r["ok"], eta_max=r["eta_max"],
                 gov=r.get("gov"), etas=r.get("etas", {}), erro=r.get("erro")) for r in res]


@st.cache_data(show_spinner=False)
def run_param(mod, inp_t, origens, custom, var, values):
    M = MODS[mod]; rows = []
    for x in values:
        d = dict(inp_t); d[var] = x
        res = search(all_profiles(custom), M["Inputs"](**d), origens=origens, stop_first=True, cache=sec_cache(),
                     verify_fn=M["verify"])
        ok = [r for r in res if r["ok"]]
        if ok:
            r = ok[0]
            rows.append(dict(valor=x, perfil=r["p"]["nome"], origem=r["p"]["origem"], m=r["p"]["m"], eta=r["eta_max"],
                             gov=M["short"].get(r["gov"], r["gov"])))
        else:
            rows.append(dict(valor=x, perfil="nenhum atende", origem="—", m=None, eta=None, gov="—"))
    return rows


@st.cache_data(show_spinner=False)
def curves_cached(nome, custom):
    p = next(p for p in all_profiles(custom) if p["nome"] == nome)
    return curves_for(p)


def detail(mod, nome, inp, custom):
    p = next(p for p in all_profiles(custom) if p["nome"] == nome)
    sec = sec_cache().get(nome) or section_of(p)
    return p, MODS[mod]["verify"](sec, crit_of(p), inp)


@st.cache_data(show_spinner=False)
def word_cached(mod, nome, inp_t, custom, obra):
    inp = MODS[mod]["Inputs"](**dict(inp_t))
    p, v = detail(mod, nome, inp, custom)
    return to_docx(MODS[mod]["build"](v, obra, curves_cached(nome, custom)))


# ------------------------------------------------------------------ entradas
def load_inputs(px, travessa):
    """Campos de carga na barra lateral. Retorna (valores em kN/m² e kN, unidade, fator, padrões)."""
    st.markdown("### Cargas")
    un = st.radio("Unidade", ["kgf/m²", "kN/m²"], horizontal=True, label_visibility="collapsed", key=px + "un")
    k = KGF if un == "kgf/m²" else 1.0
    stp = 1.0 if un == "kgf/m²" else 0.01
    if travessa:
        dflt = dict(CP=12.0, Vsob=0.0, Vsuc=-64.0) if un == "kgf/m²" else dict(CP=0.12, Vsob=0.0, Vsuc=-0.63)
    else:
        dflt = dict(CP=25.0, SC=50.0, Vsob=10.0, Vsuc=-100.0, F=100.0) if un == "kgf/m²" else dict(CP=0.25, SC=0.50, Vsob=0.10, Vsuc=-1.00, F=1.00)
    out = {}
    c1, c2 = st.columns(2)
    out["CP"] = c1.number_input(f"Telha CP ({un})", 0.0, None, dflt["CP"], stp, key=px + "CP" + un)
    if travessa:
        out["Vsob"] = c2.number_input(f"Vento sobrepressão ({un})", 0.0, None, dflt["Vsob"], stp, key=px + "Vsob" + un)
        out["Vsuc"] = st.number_input(f"Vento sucção ({un})", None, 0.0, dflt["Vsuc"], stp, key=px + "Vsuc" + un,
                                      help="Máxima pressão do vento de sucção (valor negativo).")
    else:
        out["SC"] = c2.number_input(f"Sobrecarga SC ({un})", 0.0, None, dflt["SC"], stp, key=px + "SC" + un)
        c1, c2 = st.columns(2)
        out["Vsob"] = c1.number_input(f"Vento sobrepressão ({un})", 0.0, None, dflt["Vsob"], stp, key=px + "Vsob" + un)
        out["Vsuc"] = c2.number_input(f"Vento sucção ({un})", None, 0.0, dflt["Vsuc"], stp, key=px + "Vsuc" + un,
                                      help="Máxima pressão do vento de sucção (valor negativo).")
        uf = "kgf" if un == "kgf/m²" else "kN"
        out["Fmin"] = st.number_input(f"Força vertical mínima Fmin ({uf})", 0.0, None, dflt["F"], stp * (1 if un == "kgf/m²" else 10),
                                      key=px + "F" + un)
    return out, un, k, stp, dflt


def common_inputs(px):
    st.markdown("### Aço")
    aco = st.selectbox("Aço (NBR 14762, Tabela 1)", list(STEELS) + ["Outro (informar fy e fu)"], index=0, key=px + "aco")
    if aco.startswith("Outro"):
        c1, c2 = st.columns(2)
        fy = c1.number_input("fy (MPa)", 150.0, 600.0, 250.0, 5.0, key=px + "fy"); fu = c2.number_input("fu (MPa)", 200.0, 800.0, 400.0, 5.0, key=px + "fu")
    else:
        fy, fu = STEELS[aco]
        st.caption(f"fy = {fy} MPa · fu = {fu} MPa")
    st.markdown("### Critérios")
    ia = st.slider("Limite do índice de aproveitamento (I.A.)", 50, 100, 100, 1, format="%d%%", key=px + "ia") / 100
    inter = st.radio("Interações 9.8.4 e 9.9", ["Soma dos máximos (planilha)", "Mesma seção ao longo do vão"], key=px + "int",
                     help="Soma dos máximos: esforços máximos combinados mesmo que ocorram em seções diferentes (a favor da segurança).")
    st.markdown("### Perfis")
    origens = tuple(st.multiselect("Catálogos", ["NBR 6355", "Metform"], ["NBR 6355", "Metform"], key=px + "cat"))
    custom = None
    with st.expander("Perfil personalizado"):
        use_c = st.checkbox("Incluir na pesquisa", key=px + "usec")
        c1, c2 = st.columns(2)
        cbw = c1.number_input("bw (mm)", 50.0, 400.0, 200.0, 5.0, key=px + "cbw"); cbf = c2.number_input("bf (mm)", 25.0, 150.0, 75.0, 5.0, key=px + "cbf")
        c1, c2, c3 = st.columns(3)
        cD = c1.number_input("D (mm)", 5.0, 50.0, 25.0, 1.0, key=px + "cD"); ct = c2.number_input("t (mm)", 0.8, 6.3, 2.0, 0.05, key=px + "ct")
        cri = c3.number_input("ri (mm)", 0.5, 10.0, 2.0, 0.25, key=px + "cri")
        if use_c:
            with st.spinner("Faixas finitas do perfil personalizado…"):
                custom = custom_cached(cbw, cbf, cD, ct, cri)
            origens = origens + ("Personalizado",)
    return dict(aco=aco, fy=float(fy), fu=float(fu), ia_lim=ia, interacao="soma" if inter.startswith("Soma") else "secao"), origens, custom, inter


# ------------------------------------------------------------------ página genérica
def kpi(col, lab, val, sub=""):
    col.markdown(f"<div class='kpi'><div class='lab'>{lab}</div><div class='val'>{val}</div><div class='sub'>{sub}</div></div>",
                 unsafe_allow_html=True)


def page(mod):
    M = MODS[mod]; px = mod + "_"; trav = mod == "trav"
    short = M["short"]; title = {c[0]: c[1] for c in M["checks"]}
    with st.sidebar:
        st.markdown(f"<div style='font-weight:700;color:{NAVY};font-size:1.05rem'>Dados de entrada — {M['nome'].lower()}</div>",
                    unsafe_allow_html=True)
        obra = st.text_input("Obra / descrição", "OBRA - DESCRIÇÃO", key=px + "obra")
        st.markdown("### Geometria")
        c1, c2 = st.columns(2)
        L = c1.number_input("Vão L (m)", 1.0, 20.0, 6.25 if trav else 6.0, 0.25, key=px + "L")
        s = c2.number_input(f"Espaçamento s (m)", 0.3, 5.0, 1.8 if trav else 1.0, 0.05, key=px + "s",
                            help="Distância entre " + ("travessas" if trav else "terças") + " (largura de influência).")
        if trav:
            c1, c2 = st.columns(2)
            nt = c1.number_input("Linhas de tirantes nt", 0, 4, 2, 1, key=px + "nt",
                                 help="Os tirantes são apoios da travessa no plano do fechamento (viga contínua) e travam a FLT sob sucção.")
            Cb = c2.number_input("Cb (FLT sob sucção)", 1.0, 2.3, 1.0, 0.05, key=px + "Cb")
            theta = None
        else:
            c1, c2 = st.columns(2)
            theta = c1.number_input("Inclinação θ (°)", 0.0, 45.0, 5.71, 0.5, key=px + "th")
            nt = c2.number_input("Linhas de tirantes nt", 0, 6, 2, 1, key=px + "nt")
            Cb = st.number_input("Cb (FLT sob sucção)", 1.0, 2.3, 1.0, 0.05, key=px + "Cb",
                                 help="Fator de modificação para momento não uniforme entre tirantes (9.8.2.2). 1,0 a favor da segurança.")
        ld, un, k, stp, dflt = load_inputs(px, trav)
        com, origens, custom, inter = common_inputs(px)

    args = dict(L=L, s=s, nt=int(nt), Cb=Cb, CP=ld["CP"] * k, Vsob=ld["Vsob"] * k, Vsuc=ld["Vsuc"] * k, **com)
    if not trav:
        args.update(theta=theta, SC=ld["SC"] * k, Fmin=ld["Fmin"] * (KGF if un == "kgf/m²" else 1.0))
    inp = M["Inputs"](**args)
    inp_t = tuple(sorted(dataclasses.asdict(inp).items()))

    st.markdown(f"<h1 style='margin-bottom:0'>{M['nome']} Ue mais leves</h1>"
                f"<div style='color:{GRAY};margin-bottom:1.0rem'>{M['sub']} · ABNT NBR 14762:2010</div>", unsafe_allow_html=True)
    if not origens:
        st.warning("Selecione ao menos um catálogo de perfis."); st.stop()
    with st.spinner("Verificando os perfis…"):
        res = run_search(mod, inp_t, origens, custom)
    ok = [r for r in res if r["ok"]]
    best = ok[0] if ok else None
    tab1, tab2, tab3, tab4 = st.tabs(["Resultado", "Memória do perfil", "Estudo paramétrico", "Sobre"])

    # ---------------- resultado
    with tab1:
        c = st.columns(4)
        if best:
            kpi(c[0], "Perfil mais leve", best["nome"], best["origem"])
            kpi(c[1], "Massa linear", f"{f(best['m'])} kg/m", f"{f(best['m'] * L, 1)} kg por {M['peca']}")
            kpi(c[2], "I.A. máximo", pct(best["eta_max"]), title.get(best["gov"], ""))
            kpi(c[3], "Perfis que atendem", f"{len(ok)} de {len(res)}", f"limite de I.A. {pct(com['ia_lim'])}")
        else:
            st.error("Nenhum perfil dos catálogos selecionados atende às verificações com estes dados. "
                     "Reduza o vão, o espaçamento ou as cargas, aumente o número de tirantes ou o limite de I.A.")
        st.markdown("")
        show_all = st.toggle("Mostrar também os perfis que não atendem", value=False, key=px + "all")
        rows = [r for r in res if show_all or r["ok"]]

        def table(rr, pct100=True):
            return pd.DataFrame([{
                "Perfil": r["nome"], "Catálogo": r["origem"], "Massa (kg/m)": r["m"],
                "Situação": "Atende" if r["ok"] else "Não atende",
                "I.A. máx.": r["eta_max"] if math.isfinite(r["eta_max"]) else None,
                "Determinante": short.get(r["gov"], "—"),
                **{short[kk]: ((100 if pct100 else 1) * r["etas"][kk] if r["etas"].get(kk) is not None else None) for kk in short}}
                for r in rr])
        df = table(rows)
        if len(df):
            colcfg = {"Massa (kg/m)": st.column_config.NumberColumn(format="%.2f"),
                      "I.A. máx.": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=max(1.0, com["ia_lim"]))}
            for kk in short.values():
                colcfg[kk] = st.column_config.NumberColumn(format="%.1f%%")
            sel = st.dataframe(df, hide_index=True, width="stretch", column_config=colcfg,
                               height=min(560, 38 + 35 * len(df)), on_select="rerun", selection_mode="single-row", key=px + "rank")
            if sel and sel.selection.rows:
                st.session_state[px + "sel"] = df.iloc[sel.selection.rows[0]]["Perfil"]
            st.caption("Ordenado pela massa linear. Clique em uma linha para abrir a memória do perfil na aba **Memória do perfil**. "
                       "I.A. = índice de aproveitamento (solicitação/resistência).")
            full = table(res, pct100=False)
            ent = [(kk, vv) for kk, vv in dataclasses.asdict(inp).items()]
            entradas = pd.DataFrame([("Obra/descrição", obra), ("Módulo", M["nome"])] + ent + [("Catálogos", ", ".join(origens))],
                                    columns=["Dado", "Valor"])
            entradas["Unidade"] = entradas["Dado"].map({"L": "m", "s": "m", "theta": "°", "CP": "kN/m²", "SC": "kN/m²",
                                                         "Vsob": "kN/m²", "Vsuc": "kN/m²", "Fmin": "kN", "fy": "MPa",
                                                         "fu": "MPa"}).fillna("")
            d1, d2, _ = st.columns([1, 1, 3])
            d1.download_button("Baixar ranking (Excel)", ranking_xlsx({"Ranking": full, "Entradas": entradas}),
                               f"ranking_{M['peca']}s.xlsx", width="stretch", key=px + "dx")
            d2.download_button("Baixar ranking (CSV)", full.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                               f"ranking_{M['peca']}s.csv", width="stretch", key=px + "dc")

    # ---------------- memória
    with tab2:
        nomes = [r["nome"] for r in res if r.get("erro") is None]
        padrao = st.session_state.get(px + "sel") or (best["nome"] if best else nomes[0])
        if padrao not in nomes: padrao = nomes[0]
        info = {r["nome"]: r for r in res}
        nome = st.selectbox("Perfil", nomes, index=nomes.index(padrao), key=px + "perfil",
                            format_func=lambda n: f"{n} — {f(info[n]['m'])} kg/m · I.A. {pct(info[n]['eta_max'])} · "
                                                  + ("atende" if info[n]["ok"] else "não atende"))
        with st.spinner("Montando a memória…"):
            p, v = detail(mod, nome, inp, custom)
            blocks = M["build"](v, obra, curves_cached(nome, custom))
        blocks = [("md", re.sub(r"(?m)^(#{1,4}) ", lambda mm: "#" * min(6, len(mm.group(1)) + 2) + " ", b[1])) if b[0] == "md" else b
                  for b in blocks]
        c1, c2 = st.columns([1, 4])
        with c1:
            try:
                data = word_cached(mod, nome, inp_t, custom, obra)
                st.download_button("Baixar memória (Word)", data, f"Memoria {M['peca']} - {nome}.docx".replace(",", "_"),
                                   type="primary", width="stretch", key=px + "dw")
            except Exception as ex:
                st.error(f"Exportação para Word indisponível: {ex}")
        with c2:
            g = title[v["gov"]]
            st.markdown(f"<span class='{'tag-ok' if v['ok'] else 'tag-no'}'>{'Atende' if v['ok'] else 'Não atende'}</span> "
                        f"&nbsp; I.A. máximo {pct(v['eta_max'])} — {g[0].lower() + g[1:]}", unsafe_allow_html=True)
        st.divider()
        figs = [b for b in blocks if b[0] == "img"]
        for b in blocks:
            if b[0] == "md":
                st.markdown(b[1])
            elif b is figs[0] and len(figs) > 1 and figs[1][2].startswith("Seção"):
                cc = st.columns([3, 1]); cc[0].image(b[1], caption=b[2]); cc[1].image(figs[1][1], caption=figs[1][2])
            elif len(figs) > 1 and b is figs[1] and figs[1][2].startswith("Seção"):
                continue
            else:
                st.image(b[1], caption=b[2], width=820 if "assinatura" in b[2] else 420)

    # ---------------- estudo paramétrico
    with tab3:
        st.markdown("Perfil mais leve que atende, mantidos os demais dados, para uma faixa de valores de uma variável.")
        c1, c2, c3, c4 = st.columns(4)
        var = c1.selectbox("Variável", ["Vão L (m)", "Espaçamento s (m)", "Vento de sucção", "Linhas de tirantes nt"], key=px + "var")
        key = {"Vão L (m)": "L", "Espaçamento s (m)": "s", "Vento de sucção": "Vsuc", "Linhas de tirantes nt": "nt"}[var]
        ntmax = 4 if trav else 6
        if key == "L":
            a = c2.number_input("De", 1.0, 20.0, max(1.0, L - 2), 0.5, key=px + "pa"); b_ = c3.number_input("Até", 1.0, 20.0, L + 3, 0.5, key=px + "pb")
            st_ = c4.number_input("Passo", 0.1, 5.0, 0.5, 0.1, key=px + "ps"); conv = 1.0
        elif key == "s":
            a = c2.number_input("De", 0.3, 5.0, max(0.3, s - 0.5), 0.1, key=px + "pa2"); b_ = c3.number_input("Até", 0.3, 5.0, s + 1.0, 0.1, key=px + "pb2")
            st_ = c4.number_input("Passo", 0.05, 2.0, 0.25, 0.05, key=px + "ps2"); conv = 1.0
        elif key == "Vsuc":
            a = c2.number_input(f"De ({un})", None, 0.0, dflt["Vsuc"] * 0.5, stp, key=px + "pa3")
            b_ = c3.number_input(f"Até ({un})", None, 0.0, dflt["Vsuc"] * 2, stp, key=px + "pb3")
            st_ = c4.number_input(f"Passo ({un})", stp, None, abs(dflt["Vsuc"]) * 0.25, stp, key=px + "ps3"); conv = k
        else:
            a = c2.number_input("De", 0, ntmax, 0, 1, key=px + "pa4"); b_ = c3.number_input("Até", 0, ntmax, ntmax, 1, key=px + "pb4")
            st_ = c4.number_input("Passo", 1, 3, 1, 1, key=px + "ps4"); conv = 1
        n = int(abs(b_ - a) / st_ + 1e-9) + 1 if st_ else 1
        sgn = 1 if b_ >= a else -1
        vals = [round(a + sgn * i * st_, 6) for i in range(min(n, 60))]
        vals_int = tuple(int(x) for x in vals) if key == "nt" else tuple(x * conv for x in vals)
        with st.spinner("Calculando o estudo paramétrico…"):
            prow = run_param(mod, inp_t, origens, custom, key, vals_int)
        pdf = pd.DataFrame(prow); pdf["x"] = vals
        cur = {"L": L, "s": s, "Vsuc": ld["Vsuc"], "nt": nt}[key]
        xlab = var if key != "Vsuc" else f"Vento de sucção ({un})"
        runs = (pdf["perfil"] != pdf["perfil"].shift(1)).cumsum()
        lab = pdf.dropna(subset=["m"]).groupby(runs).agg(x=("x", "first"), m=("m", "first"), perfil=("perfil", "first")).reset_index(drop=True)
        lab["acima"] = [i % 2 == 0 for i in range(len(lab))]
        xdom = [min(vals + [cur]), max(vals + [cur])]
        X = alt.X("x:Q", title=xlab, scale=alt.Scale(domain=xdom, nice=False))
        base = alt.Chart(pdf.dropna(subset=["m"]))
        line = base.mark_line(interpolate="step-after", color=NAVY, strokeWidth=2).encode(
            x=X, y=alt.Y("m:Q", title="Massa linear (kg/m)", scale=alt.Scale(zero=False, padding=30)))
        pts = base.mark_circle(size=70, color=NAVY, stroke="white", strokeWidth=2, opacity=1).encode(
            x=X, y="m:Q", tooltip=[alt.Tooltip("x:Q", title=xlab), alt.Tooltip("perfil:N", title="Perfil"),
                                   alt.Tooltip("m:Q", title="kg/m", format=".2f"), alt.Tooltip("eta:Q", title="I.A.", format=".1%"),
                                   alt.Tooltip("gov:N", title="Determinante")])
        labs = (alt.Chart(lab).transform_filter("datum.acima").mark_text(align="center", dy=-14, fontSize=10.5, color=NAVY)
                .encode(x=X, y="m:Q", text="perfil:N")
                + alt.Chart(lab).transform_filter("!datum.acima").mark_text(align="center", dy=17, fontSize=10.5, color=NAVY)
                .encode(x=X, y="m:Q", text="perfil:N"))
        rule = alt.Chart(pd.DataFrame({"x": [cur]})).mark_rule(color=GRAY, strokeDash=[4, 4]).encode(x=X)
        st.altair_chart((rule + line + pts + labs).properties(height=400, padding={"top": 20, "right": 60, "left": 10}).configure_axis(
            grid=True, gridColor=LIGHT, domainColor=GRAY, labelColor=NAVY, titleColor=NAVY).configure_view(stroke=None),
            width="stretch")
        st.caption("Linha tracejada: valor atual da variável. Os rótulos marcam os pontos em que o perfil mais leve muda.")
        c1, c2 = st.columns(2)
        xa = c1.selectbox("Comparar: valor A", vals, index=min(range(len(vals)), key=lambda i: abs(vals[i] - cur)), key=px + "xa")
        xb = c2.selectbox("valor B", vals, index=len(vals) - 1, key=px + "xb")
        ra, rb = prow[vals.index(xa)], prow[vals.index(xb)]
        if ra["m"] and rb["m"]:
            dm = rb["m"] - ra["m"]
            nmv = {"L": "vão", "s": "espaçamento", "Vsuc": "vento de sucção", "nt": "nt"}[key]
            st.info(f"Com {nmv} = {f(xa)}, o perfil mais leve é **{ra['perfil']}** ({f(ra['m'])} kg/m). "
                    f"Com {f(xb)}, passa a ser **{rb['perfil']}** ({f(rb['m'])} kg/m): "
                    f"{'+' if dm >= 0 else '−'}{f(abs(dm))} kg/m ({'+' if dm >= 0 else '−'}{pct(abs(dm) / ra['m'])}).")
        tdf = pd.DataFrame({xlab: vals, "Perfil mais leve": pdf["perfil"], "Catálogo": pdf["origem"], "Massa (kg/m)": pdf["m"],
                            "I.A. máx.": pdf["eta"] * 100, "Determinante": pdf["gov"]})
        st.dataframe(tdf, hide_index=True, width="stretch",
                     column_config={"Massa (kg/m)": st.column_config.NumberColumn(format="%.2f"),
                                    "I.A. máx.": st.column_config.NumberColumn(format="%.1f%%")})
        st.download_button("Baixar estudo (Excel)", ranking_xlsx({"Estudo paramétrico": tdf}), f"estudo_{M['peca']}s.xlsx", key=px + "de")

    # ---------------- sobre
    with tab4:
        tbl = "\n".join(f"| {short[c[0]]} | {c[1]} | {c[2]} |" for c in M["checks"])
        combs = "\n".join(f"- **{n_}**: {d_}" for n_, d_, _ in M["elu"]) + "\n" + "\n".join(f"- **{n_}**: {d_} — {l_}" for n_, d_, l_ in M["els"])
        if trav:
            metodo = """- **Vento** (perpendicular ao fechamento): flexão em torno de x, travessa biapoiada no vão L. Sobrepressão comprime a
  mesa externa, travada pela telha (sem FLT); sucção comprime a mesa interna, livre: FLT com Lb = L/(nt+1) e Cb informado.
- **Permanentes** (peso próprio + telha): flexão em torno de y, no plano do fechamento, com os tirantes como apoios —
  viga contínua de nt+1 vãos iguais (0,1·gℓ² e 0,6·gℓ para três vãos). Flecha no plano com Iy, limite ℓ/180.
- **Flechas perpendiculares**: vento característico isolado, Ief pelo MLE com a tensão de serviço, limite L/120.
- Resistências como no módulo de terças: MLE governa, MSE e MRD na memória; Mℓ e Mdist por faixas finitas validadas contra o DobraDim."""
        else:
            metodo = """- **Resistência à flexão**: método da largura efetiva (MLE, 9.8.2.1 a) governa; MSE e MRD aparecem na memória para comparação, como no DobraDim.
- **Momentos críticos Mℓ e Mdist**: faixas finitas próprias, validadas contra o DobraDim
  (Ue 150×60×20×2,65: Mx,Rd = 7,78 kN·m; My,Rd = 2,03 kN·m; Vy,Rd = 48,36 kN; Vx,Rd = 34,27 kN — reproduzidos).
- **FLT**: só sob sucção (mesa inferior livre), com Lb = L/(nt+1) e Cb informado. Sob gravidade, a mesa superior é travada pela telha.
- **Flexão em y**: os dois sentidos (bordas livres ou alma comprimidas), Anexo E para a FLT; governa o mais desfavorável.
- **Flechas**: inércia efetiva pelo MLE com a tensão de serviço (9.8.5 a).
- Cargas gravitacionais decompostas em q·cosθ (Mx) e q·senθ (My); My e Vx com o vão integral L."""
        st.markdown(f"""
#### Como o aplicativo decide
Para cada perfil Ue dos catálogos selecionados (NBR 6355:2012 e Metform), calcula as resistências pela ABNT NBR 14762:2010,
aplica as combinações da planilha e verifica todos os itens abaixo. O perfil mais leve é o de menor massa linear com
**todos** os índices de aproveitamento até o limite escolhido.

| Item | Verificação | Referência |
|---|---|---|
{tbl}

#### Combinações (planilha)
{combs}

#### Método
{metodo}

[DobraDim](https://zacariaschamberlain.com/dobradim/) · {APP}. Resultados a serem verificados por profissional legalmente habilitado.
""")


def page_tercas():
    page("terca")


def page_travessas():
    page("trav")


nav = st.navigation([st.Page(page_tercas, title="Terças", default=True),
                     st.Page(page_travessas, title="Travessas", url_path="travessas")], position="top")
nav.run()
