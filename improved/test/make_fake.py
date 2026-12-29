"""Made-up input files with the layout of the real ones (Burning Glass main and skill files by
year, author-publication records), for testing only. No number printed in the paper is used.

    python3 test/make_fake.py <public folder> <paper text> <out folder> [--seed N] [--sigma S] [--scale F]

The generator's own truth (zones, hotspots, its own distance effect) goes to <out>/truth/.
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code"))
import build  # noqa: E402

YEARS = [2007, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019]
OTHER_SKILLS = [("Communication Skills", "Communication Skills", "Common Skills"),
                ("Customer Service", "Customer and Client Support", "Customer and Client Support"),
                ("Scheduling", "Administration", "Administration"),
                ("Budgeting", "Budget Management", "Finance"),
                ("Sales", "General Sales", "Sales"),
                ("Microsoft Excel", "Microsoft Office and Productivity Tools", "Information Technology"),
                ("Microsoft Office", "Microsoft Office and Productivity Tools", "Information Technology")]
IT_SKILLS = [("SQL", "Database Administration", "Information Technology"),
             ("Java", "Java", "Information Technology"),
             ("Linux", "Operating Systems", "Information Technology")]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("public")
    ap.add_argument("paper")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--sigma", type=float, default=-4.0, help="generator's own effect, pp per 1000 km over 7 years")
    ap.add_argument("--scale", type=float, default=0.12, help="ads per thousand people per year")
    a = ap.parse_args(argv)
    rng = np.random.default_rng(a.seed)
    for sub in ("bg", "pubs", "public", "paper", "truth"):
        os.makedirs(os.path.join(a.out, sub), exist_ok=True)
    for f in ("cw_cty_czone.dta", "co-est00int-tot.csv"):
        shutil.copy(os.path.join(a.public, f), os.path.join(a.out, "public", f))
    shutil.copy(a.paper, os.path.join(a.out, "paper", "paper.txt"))
    ai_names = build.read_ai_skills(a.paper, lower=False)

    cw = pd.read_stata(os.path.join(a.public, "cw_cty_czone.dta")).astype(int)
    cw = cw[~(cw.cty_fips // 1000).isin([2, 15])]
    pop = pd.read_csv(os.path.join(a.public, "co-est00int-tot.csv"), encoding="latin-1")
    pop = pop[pop.SUMLEV == 50]
    pop["fips"] = (pop.STATE * 1000 + pop.COUNTY).replace({12086: 12025, 8014: 8013})
    cw = cw.merge(pop.groupby("fips", as_index=False).ESTIMATESBASE2000.sum(), left_on="cty_fips", right_on="fips", how="left")
    cw["ESTIMATESBASE2000"] = cw.ESTIMATESBASE2000.fillna(1000)
    zones = np.sort(cw.czone.unique())
    nz = len(zones)
    zpop = cw.groupby("czone").ESTIMATESBASE2000.sum().reindex(zones).values

    # made-up zone centres in the box of the contiguous states
    lat = rng.uniform(26, 48.5, nz)
    lon = rng.uniform(-123, -68, nz)

    # publications: 31 hotspots, two of them just above the threshold with many patents
    hot_idx = rng.choice(nz, 31, replace=False)
    cum = np.where(rng.random(nz) < 0.5, 0, rng.integers(1, 900, nz)).astype(int)
    cum[hot_idx] = rng.integers(1100, 6800, 31)
    cum[hot_idx[:2]] = [1012, 1025]
    pat_share = np.full(nz, 0.03)
    pat_share[hot_idx[:2]] = 0.06
    rows = []
    pid = 0
    for zi, z in enumerate(zones):
        cty = cw.loc[cw.czone == z, "cty_fips"].values
        n_pre = cum[zi]
        n_pat = int(round(n_pre * pat_share[zi]))
        types = ["patent"] * n_pat + ["paper"] * (n_pre - n_pat)
        yrs = rng.integers(1985, 2007, n_pre)
        post = rng.poisson(max(1, n_pre) * 0.08, 13) if n_pre > 0 else rng.poisson(0.3, 13)
        for yy, k in zip(range(2007, 2020), post):
            types += ["patent" if rng.random() < 0.03 else "paper" for _ in range(k)]
            yrs = np.append(yrs, [yy] * k)
        for t, yy in zip(types, yrs):
            pid += 1
            rows.append((pid, int(yy), t, "", "", int(rng.choice(cty))))
    pubs = pd.DataFrame(rows, columns=["pub_id", "year", "doc_type", "city", "state", "county_fips"])
    # blanks of the kind the paper reports (missing city), never in the two near-threshold zones' pre-2007 rows
    blank = rng.random(len(pubs)) < 0.003
    blank &= ~(pubs.county_fips.isin(cw.loc[cw.czone.isin(zones[hot_idx[:2]]), "cty_fips"]))
    pubs["county_fips"] = pubs.county_fips.astype("Int64").astype(str).where(~blank, "")
    pubs.to_csv(os.path.join(a.out, "pubs", "ai_publications.csv"), index=False)
    kept = pubs[~blank]
    kept_cum = kept[kept.year <= 2006].county_fips.astype(int).map(cw.set_index("cty_fips").czone).value_counts()
    hot_true = sorted(int(z) for z in kept_cum[kept_cum >= 1000].index)

    # the generator's own distance effect, from its own centres (haversine, km)
    hl, ho = np.radians(lat[hot_idx]), np.radians(lon[hot_idx])
    la, lo = np.radians(lat)[:, None], np.radians(lon)[:, None]
    hv = 2 * 6371 * np.arcsin(np.sqrt(np.sin((hl - la) / 2) ** 2 + np.cos(la) * np.cos(hl) * np.sin((ho - lo) / 2) ** 2))
    for k, zi in enumerate(hot_idx):
        hv[zi, k] = np.inf
    dist = hv.min(axis=1)
    base = rng.uniform(1.0, 4.0, nz)
    growth7 = 6.0 + a.sigma * dist / 1000.0 + rng.normal(0, 1.0, nz)
    it_rate = rng.uniform(0.04, 0.15, nz)

    jid = 10_000_000
    truth_counts, truth_missing = [], []
    for y in YEARS:
        months = range(2, 13) if y == 2007 else (range(1, 8) if y == 2019 else range(1, 13))
        months = list(months)
        share = np.clip(base + growth7 * (y - 2007) / 7.0, 0.05, 60) / 100.0
        n = np.maximum(30, rng.poisson(zpop / 1000 * a.scale * (1 + 0.05 * (y - 2007)) * len(months) / 12))
        mains, skills = [], []
        for zi, z in enumerate(zones):
            cty = cw.loc[cw.czone == z, ["cty_fips"]].values[:, 0]
            k = n[zi]
            ids = np.arange(jid, jid + k)
            jid += k
            fips = rng.choice(cty, k)
            st = fips // 1000
            miss = rng.random(k) < 0.01
            la_ = lat[zi] + rng.normal(0, 0.08, k)
            lo_ = lon[zi] + rng.normal(0, 0.08, k)
            dates = [f"{y}-{rng.choice(months):02d}-{rng.integers(1, 29):02d}" for _ in range(k)]
            mains.append(pd.DataFrame({
                "BGTJobId": ids, "JobDate": dates, "SOC": "15-1132", "Sector": rng.integers(11, 93, k),
                "Employer": "", "City": "", "State": "",
                "FIPSState": st, "FIPSCounty": np.where(miss, -1, fips % 1000),
                "FIPS": np.where(miss, -1, fips), "Lat": np.where(miss, np.nan, la_), "Lon": np.where(miss, np.nan, lo_)}))
            is_ai = rng.random(k) < share[zi]
            is_it = (rng.random(k) < it_rate[zi]) & ~is_ai
            for i in range(k):
                picks = [OTHER_SKILLS[j] for j in rng.choice(len(OTHER_SKILLS), 2, replace=False)]
                if is_ai[i]:
                    nm = ai_names[rng.integers(len(ai_names))]
                    picks.append((nm, "Machine Learning", "Analysis"))
                if is_it[i]:
                    picks.append(IT_SKILLS[rng.integers(len(IT_SKILLS))])
                for sk in picks:
                    skills.append((ids[i], dates[i]) + sk)
            truth_counts.append((int(z), y, int((~miss).sum()), round(100 * share[zi], 6)))
            for stv, cnt in zip(*np.unique(st[miss], return_counts=True)):
                truth_missing.append((int(stv), y, int(cnt)))
        M = pd.concat(mains, ignore_index=True)
        for c in ("FIPSCounty", "FIPS"):
            M[c] = M[c].astype("Int64").astype(str).replace("-1", "")
        M.to_csv(os.path.join(a.out, "bg", f"main_{y}.csv"), index=False)
        pd.DataFrame(skills, columns=["BGTJobId", "JobDate", "Skill", "SkillCluster", "SkillClusterFamily"]).to_csv(
            os.path.join(a.out, "bg", f"skills_{y}.csv"), index=False)

    pd.DataFrame(truth_counts, columns=["czone", "year", "n_known", "share_ai_made"]).to_csv(
        os.path.join(a.out, "truth", "zone_known.csv"), index=False)
    pd.DataFrame(truth_missing, columns=["state", "year", "n_missing"]).groupby(["state", "year"]).sum().to_csv(
        os.path.join(a.out, "truth", "state_missing.csv"))
    json.dump({"sigma_per_1000km": a.sigma, "hotspots": hot_true, "near_threshold": [int(z) for z in zones[hot_idx[:2]]],
               "n_zones": int(nz)}, open(os.path.join(a.out, "truth", "truth.json"), "w"), indent=1)
    print("made-up inputs in", a.out)


if __name__ == "__main__":
    main()
