"""Tests of our code on made-up files, with five planted errors that must turn a test red.

    python3 test/test_all.py <made-up inputs folder>      (made by test/make_fake.py)

The only printed numbers of the paper are in test_conversion_on_printed_values, a stated step on printed values.
"""
import contextlib
import io
import json
import os
import sys
import tempfile

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "code"))
import build  # noqa: E402
import qreg  # noqa: E402
import run_all  # noqa: E402

FAKE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "fake")
TRUTH = json.load(open(os.path.join(FAKE, "truth", "truth.json")))
KNOWN = pd.read_csv(os.path.join(FAKE, "truth", "zone_known.csv"))
MISSING = pd.read_csv(os.path.join(FAKE, "truth", "state_missing.csv"))


def run():
    out = tempfile.mkdtemp()
    with contextlib.redirect_stdout(io.StringIO()):
        return run_all.main([FAKE, "--out", out])


# ---------- tests on one run ----------

def t_skill_list(res):
    names = build.read_ai_skills(os.path.join(FAKE, "paper", "paper.txt"))
    ok = all(k in names for k in ("artificial intelligence", "machine learning", "image processing", "tensorflow"))
    return ok and len(names) > 60, f"{len(names)} names, the three of the main text present: {ok}"


def t_vincenty(res):
    d = float(build.vincenty(np.array(-37.95103342), np.array(144.42486789), np.array(-37.65282114), np.array(143.92649554)))
    ok = abs(d - 54972.271) < 0.001  # Vincenty (1975) worked example, Flinders Peak to Buninyong
    msg = f"Vincenty example {d:.3f} m against 54972.271 m"
    try:
        from pyproj import Geod
        rng = np.random.default_rng(1)
        la1, la2 = rng.uniform(25, 49, 200), rng.uniform(25, 49, 200)
        lo1, lo2 = rng.uniform(-124, -67, 200), rng.uniform(-124, -67, 200)
        _, _, g = Geod(ellps="WGS84").inv(lo1, la1, lo2, la2)
        diff = np.max(np.abs(build.vincenty(la1, lo1, la2, lo2) - g))
        ok = ok and diff < 0.5
        msg += f"; largest gap to pyproj (Karney) over 200 US pairs {diff:.4f} m"
    except ImportError:
        msg += "; pyproj not installed, second comparison skipped"
    return ok, msg


def t_hotspots(res):
    got = sorted(int(z) for z in res["Z"].index[res["hot"]])
    return got == TRUTH["hotspots"], f"{len(got)} hotspots found, {len(TRUTH['hotspots'])} made; same set: {got == TRUTH['hotspots']}"


def t_counts(res):
    c = res["counts"].merge(KNOWN, on=["czone", "year"], how="outer")
    total_ok = c.n_all.sum() == KNOWN.n_known.sum() + MISSING.n_missing.sum()
    below = int((c.n_all.fillna(0) < c.n_known.fillna(0)).sum())
    return total_ok and below == 0, (f"ads counted {int(c.n_all.sum())} against made {int(KNOWN.n_known.sum() + MISSING.n_missing.sum())}; "
                                     f"zone-years with fewer ads than their known ads: {below}")


def t_shares(res):
    c = res["counts"].merge(KNOWN, on=["czone", "year"], how="inner")
    gap = float((c.share_ai - c.share_ai_made).mean())
    return abs(gap) < 0.25, f"mean gap between the AI share found and the share the generator drew from: {gap:.3f} pp (must be under 0.25)"


def t_closest_hotspot(res):
    d = res["Z"].dist_hot
    return bool((d > 0).all()), f"smallest distance to the closest hotspot {d.min():.1f} km (must be above 0)"


def t_panel(res):
    R = res["R"]
    return R["n"] == 4 * TRUTH["n_zones"] and R["n_cz"] == TRUTH["n_zones"], f"{R['n']} rows, {R['n_cz']} zones"


def t_recovery(res):
    b, se, s = res["coef"], res["se"], TRUTH["sigma_per_1000km"]
    ok = abs(b - s) < 3 * se and b / se < -3
    return ok, f"estimate {b:.3f} (se {se:.3f}) against the generator's own {s}"


def t_lp_vs_irls(res):
    from statsmodels.regression.quantile_regression import QuantReg
    P = res["P"]
    cols = run_all.COLUMN6
    d = P.dropna(subset=["dy"] + cols)
    X = d[cols].astype(float).copy()
    for yv in sorted(d.end_year.unique())[1:]:
        X[f"y{yv}"] = (d.end_year == yv).astype(float)
    X["c"] = 1.0
    Xs = X / X.std().replace(0, 1)
    b = QuantReg(d.dy.values, Xs.values).fit(q=0.5, max_iter=5000).params[0] / X.std().iloc[0] * 1000
    ok = abs(b - res["coef"]) < 0.02 * abs(res["coef"]) + 0.05
    return ok, f"linear program {res['coef']:.3f} against statsmodels IRLS {b:.3f}"


def test_conversion_on_printed_values():
    coef, median = -0.079, 0.094        # Table 2 panel A column 6; Table 1 panel A, D=7 median
    pct = 100 * coef / 5 / median        # section 4.1: divide by five for 200 km, then by the median
    ok = round(abs(pct)) == 17 and abs(abs(pct) - 17) / 17 < 0.04
    return ok, f"-0.079 / 5 / 0.094 = {pct:.1f}% (printed: 17%)"


def t_flows(res):
    """Added by the second check: the differenced own papers are differences of yearly counts, so some fall
    (equation 1; differences of cumulative stocks could never be negative)."""
    d = res["P"].d_papers
    return bool((d < 0).any()) and bool(d.notna().all()), f"rows with a fall in yearly AI papers: {int((d < 0).sum())} (must be above 0)"


def t_it_rule(res):
    """Added by the second check: Data Appendix A.2, an IT ad needs an IT skill other than Microsoft Office and is not an AI ad.
    Four hand-made ads: Microsoft Office only (not IT), Java (IT), Java plus an AI skill (AI, not IT), no IT skill (neither)."""
    S, _ = run_all.load_settings(os.path.join(ROOT, "code", "settings.json"))
    ai_set = set(build.read_ai_skills(os.path.join(FAKE, "paper", "paper.txt")))
    m = pd.DataFrame({"BGTJobId": [1, 2, 3, 4]})
    s = pd.DataFrame({"BGTJobId": [1, 2, 3, 3, 4],
                      "Skill": ["Microsoft Office", "Java", "Java", "TensorFlow", "Sales"],
                      "SkillCluster": ["Microsoft Office and Productivity Tools", "Java", "Java", "Machine Learning", "General Sales"],
                      "SkillClusterFamily": ["Information Technology", "Information Technology", "Information Technology", "Analysis", "Sales"]})
    f = build.flag_ads(m, s, ai_set, S["it_family"], S["it_excluded_cluster"])
    got = (list(f.it), list(f.ai))
    want = ([False, True, False, False], [False, False, True, False])
    return got == want, f"IT flags {got[0]}, AI flags {got[1]} (want {want[0]}, {want[1]})"


TESTS = [t_skill_list, t_vincenty, t_hotspots, t_counts, t_shares, t_closest_hotspot, t_panel, t_recovery, t_lp_vs_irls,
         t_flows, t_it_rule]


# ---------- planted errors ----------

def _papers_only(pc, last_year):
    k = pc[pc.year <= last_year]
    g = k.groupby("czone")
    return pd.DataFrame({"papers_cum": g.paper.sum(), "patents_cum": g.patent.sum(), "pubs_cum": g.paper.sum()})


_orig_map = build.map_to_cz


def _state_key(m, cw, recode):
    first = cw.assign(st=cw.cty_fips // 1000).groupby("st").cty_fips.min()
    m = m.copy()
    m["FIPS"] = m.FIPSState.map(first).astype(float)
    return _orig_map(m, cw, recode)


def _drop_missing(m, year, seed, top):
    return m.dropna(subset=["FIPS"]), int(m.FIPS.isna().sum())


_orig_closest = build.closest


def _self_closest(D, mask, exclude_self=True):
    return _orig_closest(D, mask, False)


def _ai_over_ai_it(counts):
    c = counts.copy()
    c["share_ai"] = 100.0 * c.n_ai / (c.n_ai + c.n_it).where(lambda s: s > 0)
    c["share_it"] = 100.0 * c.n_it / c.n_all
    return c


_orig_panel = run_all.make_panel


def _stock_diffs(Z, counts, pc, S):
    """Planted by the second check: own papers and patents differenced as cumulative stocks, not yearly counts."""
    P = _orig_panel(Z, counts, pc, S)
    for col, name, lag in (("paper", "d_papers", 0), ("patent", "d_patents", S["patent_lag"])):
        tab = pc.pivot_table(index="czone", columns="year", values=col, aggfunc="sum", fill_value=0).cumsum(axis=1)
        def stock(z, y):
            return tab.loc[z, y] if z in tab.index and y in tab.columns else 0
        P[name] = [stock(z, y - lag) - stock(z, y - lag - 7) for z, y in zip(P.czone, P.end_year)]
    return P


_orig_flag = build.flag_ads


def _office_is_it(m, s, ai_set, fam, excl):
    """Planted by the second check: Microsoft Office skills make an ad IT."""
    return _orig_flag(m, s, ai_set, fam, "(no cluster excluded)")


PLANTED = [("hotspot from papers only (wrong aggregation)", "hotspot_publications", _papers_only),
           ("zones by the state code (wrong merge key)", "map_to_cz", _state_key),
           ("ads with a missing county dropped (wrong filter)", "assign_missing_counties", _drop_missing),
           ("a hotspot is its own closest hotspot (wrong distance)", "closest", _self_closest),
           ("AI share over AI plus IT ads (wrong denominator)", "shares", _ai_over_ai_it),
           ("own papers and patents differenced as stocks (wrong aggregation; second check)", "make_panel", _stock_diffs, run_all),
           ("Microsoft Office makes an ad IT (wrong filter; second check)", "flag_ads", _office_is_it)]


def main():
    lines, all_ok = [], True
    res = run()
    for t in TESTS:
        ok, msg = t(res)
        all_ok &= ok
        lines.append(f"{'PASS' if ok else 'FAIL'}  {t.__name__}: {msg}")
    ok, msg = test_conversion_on_printed_values()
    all_ok &= ok
    lines.append(f"{'PASS' if ok else 'FAIL'}  conversion on printed values: {msg}")
    lines.append("")
    lines.append("Planted errors (each must turn at least one test red):")
    for label, fname, fake, *mod in PLANTED:
        mod = mod[0] if mod else build
        orig = getattr(mod, fname)
        setattr(mod, fname, fake)
        try:
            r = run()
            red = []
            for t in TESTS:
                try:
                    if not t(r)[0]:
                        red.append(t.__name__)
                except Exception as e:  # a test that cannot run on the output is red too
                    red.append(f"{t.__name__} ({type(e).__name__})")
        except Exception as e:  # a crash also counts as caught
            red = [f"run stopped: {type(e).__name__}"]
        finally:
            setattr(mod, fname, orig)
        caught = len(red) > 0
        all_ok &= caught
        lines.append(f"{'CAUGHT' if caught else 'MISSED'}  {label}: red tests {red}")
    lines.append("")
    lines.append("ALL PASS" if all_ok else "SOME FAILED")
    print("\n".join(lines))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
