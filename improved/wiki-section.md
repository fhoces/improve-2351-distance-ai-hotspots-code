## Improvement log (2026-12-29)

- Build (Opus 5.5), route 3: key data private (Lightcast postings, the authors' MAG publication database); method described in detail.
- Search for new materials: GitHub repositories and code, DataCite, one web search: nothing new.
- Gate passed: the hotspot rule (at least 1000 papers plus patents through 2006), the zone location (mean coordinates of ads), the distance (Vincenty, geodist) and the regression (median, controls of column 6, clustered by zone) are all stated; only parameters are open.
- Code of ours from records to Table 2 panel A column 6 and the 200 km conversion; 20 settings switches plus 7 fixed choices, each with its place in the paper.
- Public inputs fetched: Autor-Dorn county to CZ crosswalk (741 zones), Census 2000-2010 intercensal county population. The AI skill list is read from the paper's text at run time.
- Made-up files (722 zones, 573,618 ads, about 528,000 publication records): every test passes; the generator's own effect -4.0 is found as -4.22 (se 0.64); 5 of 5 planted errors caught; clean-copy run identical.
- Conversion on printed values (test only): -0.079 / 5 / 0.094 = 16.8 percent, rounds to the printed 17.
- Proposed level 4, mark "our code, never run on the authors' data". Waits for the second check.
- Least sure: qreg2's default kernel and bandwidth (standard error only); "Vowpal, Wabbit" read as printed; D AI papers as differences of yearly flows.

## Second check (2026-12-29)

- New agent (Opus 5.5), own code from the paper and the frozen note before opening ours (mine.txt, 03:17:24). On the full made-up set it gave -4.58 (se 0.72); with our seed for the random counties, -4.2248, equal to ours to four decimals. Every zone-level variable of the panel equal (largest gap 3e-12 km); the only differences came from the random county of ads with a missing county. Other seeds: -4.45 to -4.73.
- Clean copy of ours: outputs identical to those on file. Frozen note: the one dated addition (03:07:27) came before any code file; every value in settings.json matches the note.
- Weak points: D AI papers as differences of yearly counts is our reading (Table 1 panel G minimum -49), listed; log population of the closest zone is the paper's word (Table 2 rows, not equation 1), listed; qreg2 kernel and bandwidth our reading, standard error only, listed; crosswalk not named by the paper, Autor-Dorn fits 741, listed; AI list read from the paper at run time, nothing copied; "Microsoft Office" read as its whole cluster (Excel too) is our reading, listed.
- Two choices were not in out/choices.tsv: distances over the 722 sample zones, and the Epanechnikov form ([-1,1], Stata's epan2; the [-sqrt5,sqrt5] form gives se 0.72 instead of 0.65). Added.
- Planted errors: own papers and patents differenced as cumulative stocks (-3.97 to -3.77) and Microsoft Office counted as IT (-3.97 to -3.07) both passed all nine tests. Added t_flows and t_it_rule; both now caught, 7 of 7. Chain code unchanged, number did not move.
- Level 4 with the mark "our code, never run on the authors' data" holds. Not public: inputs/paper/, fake/ (holds a copy of the paper), inputs/dl/ and inputs/public/ (third-party files).
