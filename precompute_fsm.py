# -*- coding: utf-8 -*-
"""Pré-cálculo dos momentos críticos elásticos (FSM) de todos os perfis do banco.
Mℓ e Mdist independem de fy, vão e cargas: calculados uma vez e gravados em data/perfis.json."""
import json, sys
from multiprocessing import Pool
from fsm import critical

CASES = {"Mx": "Mx", "My_lips": "My-", "My_web": "My+"}


def run(p):
    out = dict(p)
    for key, case in CASES.items():
        r = critical(p["bw"], p["bf"], p["D"], p["t"], p["ri"], case)
        out[key + "_l"] = r["local"]; out[key + "_Ll"] = r["Llocal"]
        out[key + "_d"] = r["dist"]; out[key + "_Ld"] = r["Ldist"]
    return out


if __name__ == "__main__":
    rows = json.load(open("data/perfis_raw.json", encoding="utf-8"))
    with Pool(2) as pool:
        res = []
        for i, r in enumerate(pool.imap(run, rows)):
            res.append(r); print(i, r["nome"], round(r["Mx_l"] or 0), round(r["Mx_d"] or 0), flush=True)
    for r in res:
        for k, v in list(r.items()):
            if hasattr(v, "item"): r[k] = v.item()
    json.dump(res, open("data/perfis.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("ok", len(res))
