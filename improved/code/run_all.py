"""One command for the whole chain:

    python3 code/run_all.py <inputs folder> [--out <folder>] [--settings <settings.json>]

<inputs folder> holds:
  bg/main_<year>.csv, bg/skills_<year>.csv   Burning Glass / Lightcast postings (licensed; not in this repository)
  pubs/ai_publications.csv                  the authors' AI publication records (author-publication pairs; not public)
  public/cw_cty_czone.dta                   Autor-Dorn county to commuting zone crosswalk
  public/co-est00int-tot.csv                Census Bureau county population, 2000-2010 intercensal file
  paper/paper.txt                           a text copy of the paper (the AI skill list is read from it)

Writes panel.csv, table2_A6.txt, checks.txt and choices.tsv to the out folder.
Our code from the paper; it has never run on the authors' data.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import qreg  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

COLUMN6 = ["dist_hot", "any_paper", "papers", "papers_sq", "any_patent", "patents",
           "hot_pubs", "hot_pubs_sq",
           "log_ads2007", "log_pop2000", "it_share2007",
           "dist_pop", "pop_pop", "pop_pop_sq",
           "avg_dist", "min_dist", "log_pop_closest",
           "d_log_ads", "d_it_share", "d_papers", "d_patents"]


def load_settings(path):
    raw = json.load(open(path))
    return {k: v["value"] for k, v in raw.items() if not k.startswith("_")}, raw


def zone_table(inp, S, checks):
    pub = os.path.join(inp, "public")
    cw, recode = build.read_crosswalk(os.path.join(pub, "cw_cty_czone.dta"), S["fips_recode"])
    cw = cw[~(cw.cty_fips // 1000).isin(S["excluded_states"])]
    pop = build.read_population(os.path.join(pub, "co-est00int-tot.csv"), S["population_column"], cw, recode)
    ai_set = set(build.read_ai_skills(os.path.join(inp, "paper", "paper.txt"), S["join_vowpal_wabbit"]))
    checks.append(("AI skill names read from the paper", len(ai_set), ""))

    counts, coords = [], []
    for y in S["years"]:
        m, s = build.read_year(os.path.join(inp, "bg"), y)
        m = build.flag_ads(m, s, ai_set, S["it_family"], S["it_excluded_cluster"])
        m, n_miss = build.assign_missing_counties(m, y, S["missing_county_seed"], S["missing_county_2007_top_n"])
        m, n_drop = build.map_to_cz(m, cw, recode)
        checks.append((f"{y}: ads read / missing county reassigned / dropped (county outside the sample)",
                       f"{len(m) + n_drop} / {n_miss} / {n_drop}", ""))
        counts.append(build.cz_year_counts(m, y))
        coords.append(build.coord_sums(m))
    counts = build.shares(pd.concat(counts, ignore_index=True))
    cs = pd.concat(coords).groupby(level=0).sum()
    loc = pd.DataFrame({"lat": cs.lat_sum / cs.n_ll, "lon": cs.lon_sum / cs.n_ll})

    p, n_nocounty = build.read_publications(os.path.join(inp, "pubs", "ai_publications.csv"), cw, recode)
    checks.append(("publication records without a county in the sample (dropped)", n_nocounty, ""))
    pc = build.pub_counts(p)
    hp = build.hotspot_publications(pc, S["hotspot_last_year"])

    zones = sorted(set(cw.czone))
    Z = pd.DataFrame(index=pd.Index(zones, name="czone"))
    Z = Z.join(loc).join(pop).join(hp).fillna({"papers_cum": 0, "patents_cum": 0, "pubs_cum": 0})
    no_loc = Z.lat.isna().sum()
    checks.append(("zones without any located ad (left out)", int(no_loc), ""))
    Z = Z.dropna(subset=["lat", "lon"])

    D = build.distance_matrix_km(Z.lat.values, Z.lon.values)
    hot = (Z.pubs_cum >= S["hotspot_threshold"]).values
    checks.append(("hotspots (zones at or above the threshold)", int(hot.sum()), ""))
    excl = S["exclude_self_closest"]
    j, d = build.closest(D, hot, excl)
    Z["dist_hot"] = d
    Z["hot_pubs"] = Z.pubs_cum.values[j]
    npop = int(hot.sum()) if S["populous_n"] == "n_hotspots" else int(S["populous_n"])
    popular = np.zeros(len(Z), bool)
    popular[np.argsort(-Z.pop2000.values)[:npop]] = True
    jp, dp = build.closest(D, popular, excl)
    Z["dist_pop"] = dp
    Z["pop_pop"] = Z.pop2000.values[jp] / 1000.0
    Doff = D.copy()
    np.fill_diagonal(Doff, np.nan)
    Z["avg_dist"] = np.nanmean(Doff, axis=1)
    jc, dc = build.closest(D, np.ones(len(Z), bool), True)
    Z["min_dist"] = dc
    Z["log_pop_closest"] = np.log(Z.pop2000.values[jc])
    Z["any_paper"] = (Z.papers_cum > 0).astype(float)
    Z["any_patent"] = (Z.patents_cum > 0).astype(float)
    Z["papers"] = Z.papers_cum
    Z["patents"] = Z.patents_cum
    Z["log_pop2000"] = np.log(Z.pop2000)
    return Z, counts, pc, hot


def make_panel(Z, counts, pc, S):
    c = counts.set_index(["czone", "year"])
    pcs = pc.set_index(["czone", "year"])
    first = S["years"][0]
    base = c.xs(first, level="year")
    Z = Z.join(np.log(base.n_all).rename("log_ads2007")).join(base.share_it.rename("it_share2007"))
    lag = S["patent_lag"]
    rows = []
    for s0, s1 in S["diff_pairs"]:
        a, b = c.xs(s0, level="year"), c.xs(s1, level="year")
        k = s1 - s0

        def flow(col, yr):
            try:
                return pcs.xs(yr, level="year")[col]
            except KeyError:
                return pd.Series(dtype=float)
        dpap = flow("paper", s1).reindex(Z.index, fill_value=0) - flow("paper", s0).reindex(Z.index, fill_value=0)
        dpat = (flow("patent", s1 - lag).reindex(Z.index, fill_value=0)
                - flow("patent", s1 - lag - k).reindex(Z.index, fill_value=0))
        r = Z.copy()
        r["end_year"] = s1
        r["dy"] = (b.share_ai - a.share_ai).reindex(Z.index)
        r["d_log_ads"] = (np.log(b.n_all) - np.log(a.n_all)).reindex(Z.index)
        r["d_it_share"] = (b.share_it - a.share_it).reindex(Z.index)
        r["d_papers"] = dpap
        r["d_patents"] = dpat
        rows.append(r)
    P = pd.concat(rows).reset_index()
    P["papers_sq"] = P.papers ** 2
    P["hot_pubs_sq"] = P.hot_pubs ** 2
    P["pop_pop_sq"] = P.pop_pop ** 2
    return P


def estimate(P, S, cols=None):
    cols = list(cols or COLUMN6)
    if not S["include_log_pop_closest"] and "log_pop_closest" in cols:
        cols.remove("log_pop_closest")
    finite = np.isfinite(P[["dy"] + cols].astype(float)).all(axis=1)
    d = P[finite]
    years = sorted(d.end_year.unique())
    X = d[cols].astype(float).copy()
    for yv in years[1:]:
        X[f"year_{yv}"] = (d.end_year == yv).astype(float)
    X["const"] = 1.0
    y = d.dy.values.astype(float)
    Xv = X.values
    q = S["quantile"]
    b = qreg.fit(y, Xv, q)
    V = qreg.cluster_vcov(y, Xv, b, d.czone.values, q, S["vce_kernel"], S["vce_bandwidth"])
    se = np.sqrt(np.diag(V))
    return {"names": list(X.columns), "b": b, "se": se, "n": len(y), "n_cz": d.czone.nunique(),
            "pseudo_r2": qreg.pseudo_r2(y, Xv, b, q), "median_dy": float(np.median(y)),
            "dropped": len(P) - len(d)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out"))
    ap.add_argument("--settings", default=os.path.join(HERE, "settings.json"))
    a = ap.parse_args(argv)
    S, raw = load_settings(a.settings)
    os.makedirs(a.out, exist_ok=True)
    checks = []
    Z, counts, pc, hot = zone_table(a.inputs, S, checks)
    P = make_panel(Z, counts, pc, S)
    try:
        R = estimate(P, S)
    except RuntimeError as e:  # the median regression did not solve: report it, keep the counts
        print("STOP: the median regression did not solve:", e)
        nan = float("nan")
        R = {"names": ["dist_hot"], "b": np.array([nan]), "se": np.array([nan]), "n": 0, "n_cz": 0,
             "pseudo_r2": nan, "median_dy": nan, "dropped": len(P)}
    i = R["names"].index("dist_hot")
    coef, se = R["b"][i] * 1000, R["se"][i] * 1000
    eff200 = coef / 5
    pct = 100 * eff200 / R["median_dy"] if R["median_dy"] != 0 else float("nan")
    P.to_csv(os.path.join(a.out, "panel.csv"), index=False)
    with open(os.path.join(a.out, "table2_A6.txt"), "w") as f:
        f.write("Table 2 panel A column 6, our code (coefficient on distance to the closest hotspot x 1000)\n")
        f.write(f"coefficient {coef:.4f}\nstandard error (clustered by zone) {se:.4f}\n")
        f.write(f"observations {R['n']}\nzones {R['n_cz']}\npseudo R2 {R['pseudo_r2']:.3f}\n")
        f.write(f"rows left out for a missing value {R['dropped']}\n")
        f.write(f"effect of 200 km (coefficient / 5) {eff200:.4f} percentage point\n")
        f.write(f"median seven-year change in the AI share {R['median_dy']:.4f}\n")
        f.write(f"effect of 200 km as a percent of the median {pct:.1f}\n")
        f.write("\nall coefficients\n")
        for nme, bb, ss in zip(R["names"], R["b"], R["se"]):
            f.write(f"{nme}\t{bb:.6g}\t{ss:.6g}\n")
    checks.append(("panel rows used / zones", f"{R['n']} / {R['n_cz']}", ""))
    with open(os.path.join(a.out, "checks.txt"), "w") as f:
        f.write("Counts from the run (no printed target is compared here; see test/ for tests)\n")
        for name, val, note in checks:
            f.write(f"{name}: {val} {note}\n")
    with open(os.path.join(a.out, "choices.tsv"), "w") as f:
        f.write("switch\tvalue\twhere in the paper\n")
        for k, v in raw.items():
            if not k.startswith("_"):
                f.write(f"{k}\t{json.dumps(v['value'])}\t{v['where']}\n")
        f.write(open(os.path.join(HERE, "fixed_choices.tsv")).read())
    print(open(os.path.join(a.out, "table2_A6.txt")).read().split("\nall")[0])
    return {"R": R, "P": P, "Z": Z, "hot": hot, "counts": counts, "coef": coef, "se": se}


if __name__ == "__main__":
    main()
