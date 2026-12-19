# -*- coding: utf-8 -*-
"""Figuras estáticas (PNG) da memória: seção, esquema da terça, curvas de assinatura e diagramas."""
import io, math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

NAVY, GRAY, LIGHT, INK = "#1F2A44", "#8A94A6", "#E6E9EF", "#1F2A44"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRAY, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def _png(fig):
    b = io.BytesIO(); fig.savefig(b, format="png", dpi=200, bbox_inches="tight", facecolor="white"); plt.close(fig)
    return b.getvalue()


def section_png(sec):
    """Contorno da seção (linha média com espessura) e cotas externas."""
    from fsm import ue_nodes
    d = sec.dim
    xy, _ = ue_nodes(d["bw"], d["bf"], d["D"], d["t"], d["ri"], n_lip=4, n_fl=8, n_web=20, n_corner=8)
    xy = xy * 10  # mm
    fig, ax = plt.subplots(figsize=(2.6, 3.6))
    ax.plot(xy[:, 0], xy[:, 1], color=NAVY, lw=max(1.2, d["t"] * 1.1), solid_capstyle="butt")
    am, bm = d["bw"] - d["t"], d["bf"] - d["t"]
    ax.annotate("", (-0.18 * bm, 0), (-0.18 * bm, am), arrowprops=dict(arrowstyle="<->", color=GRAY, lw=0.8))
    ax.text(-0.24 * bm, am / 2, f"bw = {d['bw']:g}", rotation=90, ha="right", va="center", color=INK)
    ax.annotate("", (0, am + 0.06 * am), (bm, am + 0.06 * am), arrowprops=dict(arrowstyle="<->", color=GRAY, lw=0.8))
    ax.text(bm / 2, am + 0.09 * am, f"bf = {d['bf']:g}", ha="center", va="bottom", color=INK)
    ax.text(bm + 0.12 * bm, am - (d["D"]) / 2, f"D = {d['D']:g}", ha="left", va="center", color=INK)
    ax.text(bm * 0.55, am * 0.12, f"t = {d['t']:g}\nri = {d['ri']:g}", ha="center", va="bottom", color=GRAY, fontsize=8)
    ax.plot([sec.xc * 10], [sec.yc * 10], "+", color=GRAY, ms=8); ax.text(sec.xc * 10 + 3, sec.yc * 10 + 3, "CG", color=GRAY, fontsize=7)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_xlim(-0.45 * bm, 1.45 * bm); ax.set_ylim(-0.08 * am, 1.2 * am)
    ax.set_title("Dimensões em mm", fontsize=8, color=GRAY)
    return _png(fig)


def scheme_png(L, nt):
    fig, ax = plt.subplots(figsize=(6.4, 1.5))
    ax.plot([0, L], [0, 0], color=NAVY, lw=3)
    for x in (0, L):
        ax.add_patch(plt.Polygon([[x, 0], [x - 0.015 * L, -0.2], [x + 0.015 * L, -0.2]],
                                 closed=True, fc="white", ec=NAVY, lw=1.2))
    for i in range(1, nt + 1):
        x = L * i / (nt + 1)
        ax.plot([x, x], [-0.12, 0.12], color=GRAY, lw=1.2, ls="--")
        ax.text(x, 0.2, "tirante", ha="center", va="bottom", fontsize=7, color=GRAY)
    ax.annotate("", (0, -0.42), (L, -0.42), arrowprops=dict(arrowstyle="<->", color=GRAY, lw=0.8))
    ax.text(L / 2, -0.5, f"L = {L:.2f} m".replace(".", ","), ha="center", va="top", color=INK)
    if nt:
        ax.text(L / (2 * (nt + 1)), 0.05, f"Lb = {L / (nt + 1):.2f} m".replace(".", ","), ha="center", va="bottom",
                fontsize=7, color=INK)
    ax.set_xlim(-0.05 * L, 1.05 * L); ax.set_ylim(-0.75, 0.45); ax.axis("off")
    return _png(fig)


def signature_png(curves):
    """curves: {titulo: (L, M, minima)} com L em cm e M em kN·m."""
    n = len(curves)
    fig, axs = plt.subplots(1, n, figsize=(2.3 * n, 2.1), sharey=False)
    axs = np.atleast_1d(axs)
    for ax, (tit, (L, M, mins)) in zip(axs, curves.items()):
        ax.semilogx(L, M, color=NAVY, lw=1.6)
        top = min(np.nanmax(M), 4 * min(m for _, m in mins)) if mins else np.nanmax(M)
        ax.set_ylim(0, top * 1.05)
        for (Lm, Mm), lab in zip(mins, ("local", "distorcional")):
            ax.plot([Lm], [Mm], "o", ms=5, mfc="white", mec=NAVY, mew=1.4)
            ax.annotate(f"{lab}\n{Mm:.2f}".replace(".", ","), (Lm, Mm), textcoords="offset points", xytext=(0, 8),
                        ha="center", fontsize=6.5, color=INK)
        ax.set_title(tit, fontsize=8, color=INK)
        ax.set_xlabel("semi-onda (cm)", fontsize=7); ax.grid(True, which="major", color=LIGHT, lw=0.6)
    axs[0].set_ylabel("Mcr (kN·m)", fontsize=7)
    fig.tight_layout()
    return _png(fig)


def diagram_png(L, q, P, title, unit="kN·m"):
    z = np.linspace(0, L, 201)
    M = q * z * (L - z) / 2 + P * np.minimum(z, L - z) / 2
    fig, ax = plt.subplots(figsize=(3.1, 1.6))
    ax.fill_between(z, 0, M, color=LIGHT, lw=0); ax.plot(z, M, color=NAVY, lw=1.6)
    ax.axhline(0, color=GRAY, lw=0.8)
    i = int(np.argmax(np.abs(M)))
    ax.annotate(f"{M[i]:.2f} {unit}".replace(".", ","), (z[i], M[i]), textcoords="offset points",
                xytext=(0, 4 if M[i] >= 0 else -10), ha="center", fontsize=7, color=INK)
    ax.set_title(title, fontsize=8, color=INK); ax.set_xlabel("z (m)", fontsize=7)
    ax.invert_yaxis() if np.nanmax(M) > 0 else None
    ax.grid(True, color=LIGHT, lw=0.6)
    return _png(fig)


def cont_diagram_png(L, n, g, cb, title, unit="kN·m"):
    """Diagrama de momentos da viga contínua de n vãos iguais (coeficientes de cont_beam)."""
    ell = L / n
    z = cb["x"] * ell; M = cb["M"] * g * ell ** 2
    fig, ax = plt.subplots(figsize=(3.1, 1.6))
    ax.fill_between(z, 0, M, color=LIGHT, lw=0); ax.plot(z, M, color=NAVY, lw=1.6)
    ax.axhline(0, color=GRAY, lw=0.8)
    for k in range(n + 1):
        ax.plot([k * ell], [0], marker="^", ms=5, color=NAVY)
    for val, idx in ((M.max(), int(np.argmax(M))), (M.min(), int(np.argmin(M)))):
        if abs(val) > 1e-12:
            ax.annotate(f"{val:.2f} {unit}".replace(".", ","), (z[idx], val), textcoords="offset points",
                        xytext=(0, 4 if val > 0 else -10), ha="center", fontsize=7, color=INK)
    ax.set_title(title, fontsize=8, color=INK); ax.set_xlabel("z (m)", fontsize=7)
    ax.invert_yaxis(); ax.grid(True, color=LIGHT, lw=0.6)
    return _png(fig)
