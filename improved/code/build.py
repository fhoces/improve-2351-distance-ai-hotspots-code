"""From job-posting records and AI publication records to the commuting-zone panel of
Hunt, Cockburn and Bessen (NBER WP 33022), Table 2 panel A column 6.

Our code, written from the paper. It has never run on the authors' data.
Every open choice is read from settings.json (see out/choices.tsv after a run).
"""
import os
import re
import unicodedata

import numpy as np
import pandas as pd


# ---------- the AI skill list, read from a text copy of the paper ----------

def read_ai_skills(paper_txt, join_vowpal=False, lower=True):
    raw = open(paper_txt, "rb").read().replace(b"\x00", b"").decode("utf-8", "ignore")
    text = unicodedata.normalize("NFKC", raw)
    flat = re.sub(r"\s+", " ", text)
    m1 = re.search(r"Burning Glass keywords (.+?) or any of the more", flat)
    m2 = re.search(r"C\. Other (.+?) Skills designated as AI by", flat)
    if not m1 or not m2:
        raise SystemExit("STOP: the AI skill list was not found in " + paper_txt)
    names = [s.strip() for s in m1.group(1).split(",")]
    panel_c = m2.group(1)
    if join_vowpal:
        panel_c = panel_c.replace("Vowpal, Wabbit", "Vowpal Wabbit")
    names += [s.strip() for s in panel_c.split(",")]
    names = [n for n in names if n]
    return sorted({n.lower() for n in names}) if lower else sorted(set(names))


# ---------- public files ----------

def read_crosswalk(path, recode):
    cw = pd.read_stata(path)
    cw = cw.assign(cty_fips=cw.cty_fips.astype(int), czone=cw.czone.astype(int))
    return cw, {int(k): int(v) for k, v in recode.items()}


def read_population(path, column, cw, recode):
    p = pd.read_csv(path, encoding="latin-1")
    p = p[p.SUMLEV == 50].copy()
    p["fips"] = (p.STATE * 1000 + p.COUNTY).replace(recode)
    p = p.merge(cw, left_on="fips", right_on="cty_fips", how="inner")
    return p.groupby("czone")[column].sum().rename("pop2000")


# ---------- postings ----------

def read_year(bg_dir, year):
    main = os.path.join(bg_dir, f"main_{year}.csv")
    skills = os.path.join(bg_dir, f"skills_{year}.csv")
    for f in (main, skills):
        if not os.path.exists(f):
            raise SystemExit("STOP: input missing: " + f)
    m = pd.read_csv(main, usecols=["BGTJobId", "JobDate", "FIPSState", "FIPS", "Lat", "Lon"],
                    dtype={"BGTJobId": "int64", "FIPSState": "float64", "FIPS": "float64"})
    s = pd.read_csv(skills, usecols=["BGTJobId", "Skill", "SkillCluster", "SkillClusterFamily"],
                    dtype=str)
    s["BGTJobId"] = s.BGTJobId.astype("int64")
    return m, s


def flag_ads(m, s, ai_set, it_family, it_excl_cluster):
    is_ai = s.Skill.str.lower().isin(ai_set)
    is_it = (s.SkillClusterFamily == it_family) & (s.SkillCluster != it_excl_cluster)
    ai_ids = set(s.loc[is_ai, "BGTJobId"])
    it_ids = set(s.loc[is_it, "BGTJobId"])
    m = m.copy()
    m["ai"] = m.BGTJobId.isin(ai_ids)
    m["it"] = m.BGTJobId.isin(it_ids) & ~m.ai
    return m


def assign_missing_counties(m, year, seed, top_n_2007):
    """Data Appendix A.2: missing counties assigned at random within the state;
    for 2007 at random among the state's top_n counties by ads."""
    m = m.copy()
    rng = np.random.default_rng(seed + year)
    miss = m.FIPS.isna()
    known = m.loc[~miss]
    for st, idx in m.loc[miss].groupby("FIPSState").groups.items():
        counts = known.loc[known.FIPSState == st, "FIPS"].value_counts()
        if year == 2007:
            counts = counts.head(top_n_2007)
        pool = np.sort(counts.index.values)
        if len(pool) == 0:
            continue  # left missing; dropped and counted later
        m.loc[idx, "FIPS"] = rng.choice(pool, size=len(idx))
    return m, int(miss.sum())


def map_to_cz(m, cw, recode):
    m = m.copy()
    m["fips"] = m.FIPS.round().astype("Int64").replace(recode)
    m = m.merge(cw, left_on="fips", right_on="cty_fips", how="left")
    dropped = int(m.czone.isna().sum())
    return m.dropna(subset=["czone"]).astype({"czone": int}), dropped


def cz_year_counts(m, year):
    g = m.groupby("czone")
    out = pd.DataFrame({"n_all": g.size(), "n_ai": g.ai.sum(), "n_it": g.it.sum()})
    out["year"] = year
    return out.reset_index()


def coord_sums(m):
    k = m.dropna(subset=["Lat", "Lon"])
    g = k.groupby("czone")
    return pd.DataFrame({"lat_sum": g.Lat.sum(), "lon_sum": g.Lon.sum(), "n_ll": g.size()})


def shares(counts):
    c = counts.copy()
    c["share_ai"] = np.where(c.n_all > 0, 100.0 * c.n_ai / c.n_all.where(c.n_all > 0), np.nan)
    c["share_it"] = np.where(c.n_all > 0, 100.0 * c.n_it / c.n_all.where(c.n_all > 0), np.nan)
    return c


# ---------- publications ----------

def read_publications(path, cw, recode):
    if not os.path.exists(path):
        raise SystemExit("STOP: input missing: " + path)
    p = pd.read_csv(path, dtype={"county_fips": "float64"})
    n0 = len(p)
    p = p.dropna(subset=["county_fips"])
    p["fips"] = p.county_fips.astype(int).replace(recode)
    p = p.merge(cw, left_on="fips", right_on="cty_fips", how="inner")
    return p, n0 - len(p)


def pub_counts(p):
    t = p.groupby(["czone", "year", "doc_type"]).size().unstack("doc_type", fill_value=0)
    for col in ("paper", "patent"):
        if col not in t:
            t[col] = 0
    return t[["paper", "patent"]].reset_index()


def hotspot_publications(pc, last_year):
    """Cumulative papers plus patents through last_year, by zone."""
    k = pc[pc.year <= last_year]
    g = k.groupby("czone")
    return pd.DataFrame({"papers_cum": g.paper.sum(), "patents_cum": g.patent.sum(),
                         "pubs_cum": g.paper.sum() + g.patent.sum()})


# ---------- distances ----------

def vincenty(lat1, lon1, lat2, lon2, iters=200, tol=1e-12):
    """Vincenty inverse on WGS84, metres (Stata geodist default). Arrays broadcast."""
    a, f = 6378137.0, 1 / 298.257223563
    b = (1 - f) * a
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    L = np.radians(lon2) - np.radians(lon1)
    U1, U2 = np.arctan((1 - f) * np.tan(phi1)), np.arctan((1 - f) * np.tan(phi2))
    sU1, cU1, sU2, cU2 = np.sin(U1), np.cos(U1), np.sin(U2), np.cos(U2)
    lam = L.copy() if isinstance(L, np.ndarray) else np.array(L, dtype=float)
    for _ in range(iters):
        sl, cl = np.sin(lam), np.cos(lam)
        ss = np.sqrt((cU2 * sl) ** 2 + (cU1 * sU2 - sU1 * cU2 * cl) ** 2)
        cs = sU1 * sU2 + cU1 * cU2 * cl
        sig = np.arctan2(ss, cs)
        with np.errstate(invalid="ignore", divide="ignore"):
            sa = np.where(ss == 0, 0.0, cU1 * cU2 * sl / ss)
            c2a = 1 - sa ** 2
            c2sm = np.where(c2a == 0, 0.0, cs - 2 * sU1 * sU2 / c2a)
        C = f / 16 * c2a * (4 + f * (4 - 3 * c2a))
        lam_new = L + (1 - C) * f * sa * (sig + C * ss * (c2sm + C * cs * (-1 + 2 * c2sm ** 2)))
        done = np.all(np.abs(lam_new - lam) < tol)
        lam = lam_new
        if done:
            break
    u2 = c2a * (a ** 2 - b ** 2) / b ** 2
    A = 1 + u2 / 16384 * (4096 + u2 * (-768 + u2 * (320 - 175 * u2)))
    B = u2 / 1024 * (256 + u2 * (-128 + u2 * (74 - 47 * u2)))
    ds = B * ss * (c2sm + B / 4 * (cs * (-1 + 2 * c2sm ** 2)
                                   - B / 6 * c2sm * (-3 + 4 * ss ** 2) * (-3 + 4 * c2sm ** 2)))
    return np.where(ss == 0, 0.0, b * A * (sig - ds))


def distance_matrix_km(lat, lon):
    la1, la2 = np.meshgrid(lat, lat, indexing="ij")
    lo1, lo2 = np.meshgrid(lon, lon, indexing="ij")
    return vincenty(la1, lo1, la2, lo2) / 1000.0


def closest(D, target_mask, exclude_self=True):
    """Index of and distance to the closest zone in target_mask, for every zone."""
    M = np.where(target_mask[None, :], D, np.inf)
    if exclude_self:
        np.fill_diagonal(M, np.inf)
    j = np.argmin(M, axis=1)
    return j, M[np.arange(len(j)), j]
