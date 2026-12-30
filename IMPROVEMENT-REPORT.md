# Improvement report: distance from AI hotspots and the growth of AI jobs

| | |
|---|---|
| Study | Is Distance from Innovation a Barrier to the Adoption of Artificial Intelligence? |
| Authors | Jennifer Hunt, Iain M. Cockburn and James Bessen, 2024 |
| Version used | NBER Working Paper 33022, October 2024, https://www.nber.org/papers/w33022 |
| Census score before | 2 of 6: method described in detail; no code or data published |
| Census score after | 3 of 6: code written from the paper for the main result, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Opus 5.5 (build), under the census project's improvement protocol |
| Cost | 6.20 dollars at API list prices: 3.26 for the searches, the code and its checks and 2.94 for the second check and this repository |

## 1. Summary
The authors published no code and no data, and their two key inputs are private: job advertisements licensed from Lightcast (formerly Burning Glass Technologies) and their own database of AI publications. This improvement adds code, written from the paper, that goes from posting records and publication records to the regression of Table 2, panel A, column 6, the source of the headline that 200 km more to the closest AI hotspot goes with 17 percent lower growth in AI jobs' share of vacancies. The code has been tested on made-up files only; it has never run on the authors' data, so it neither confirms nor questions the printed number.

## 2. What the authors published
The paper (NBER, also IZA Discussion Paper 17325 and CEP Discussion Paper 2038, all of 2024) describes the method in detail, prints the AI skill list (Appendix Table 1) and all regression tables. No code, data or result file was found. Places searched when the study was scored (23 December 2026): the NBER page, the Boston University Technology and Policy Research Initiative pages, the CEP and LSE pages, GitHub, Hugging Face, Crossref and web searches; OSF, Harvard Dataverse, the NBER author pages and a column on CEPR refused the request; Zenodo and openICPSR gave server errors. Searched again on 29 December 2026: GitHub repositories and code (no result), DataCite (no candidate), a web search for a journal version or replication (none).

## 3. What was improved
Code (folder `code/`) that builds the paper's commuting-zone panel and estimates column 6 of Table 2, panel A:
- AI and IT advertisements: an advertisement is AI when a required skill is in the paper's list (Artificial Intelligence, Machine Learning, Image Processing and the names of Appendix Table 1, read at run time from a text copy of the paper); IT when a skill of the Information Technology family other than Microsoft Office is required and the advertisement is not AI (Data Appendix A.2).
- Advertisements with a missing county are given a county at random within their state, and for 2007 among the state's three counties with most advertisements (Data Appendix A.2). Advertisements go to commuting zones through the employer's county.
- AI and IT shares by commuting zone and year, for 2007 and 2010 to 2019, 722 zones (Alaska and Hawaii excluded), and four seven-year differences: 2888 rows.
- Location of each zone as the mean coordinates of its advertisements over all years; distances between zones by Vincenty's formula on the WGS84 ellipsoid, as Stata's geodist does (section 1.3).
- Hotspots: zones with at least 1000 cumulative AI publications (papers plus patents) through 2006. Distance to the closest hotspot other than the zone itself.
- All controls of column 6 (equation 1 and the row labels of Table 2), year dummies, a median regression solved exactly, and standard errors clustered by zone in the manner of Parente and Santos Silva (2016), the method of the qreg2 command the authors name.
- The output file gives the coefficient times 1000, its standard error, and the step the authors take to the headline: the coefficient divided by five for 200 km, then by the median seven-year change.

A generator of made-up files with the layout of the real ones (folder `test/`) and a test script with seven planted errors (two added by the second check).

## 4. How it was checked
All checks were run by the builder on made-up files (seed 7); none uses real data.
- The AI skill list read from the paper: 68 names, including the three named in the main text.
- Distance: Vincenty's own worked example (54,972.271 m) is met to the millimetre; over 200 pairs of US points the gap to an independent geodesic library is below a millimetre.
- Hotspots found are the 31 the generator made, including two just above the threshold that are hotspots only when patents count.
- Every advertisement is counted once (573,618 made, 573,618 counted); the AI shares found agree with the shares the generator drew from (mean gap -0.08 percentage point).
- The panel has 2888 rows and 722 zones. The regression finds the generator's own distance effect: -4.22 (standard error 0.64) against -4.0 put in. An independent solver (iteratively reweighted least squares) gives the same coefficient.
- The step from the printed coefficient to the headline: -0.079 / 5 / 0.094 = -16.8 percent, which rounds to the printed 17 percent. This is arithmetic on printed values and adds nothing to the level.
- Five planted errors each turn at least one test red: hotspots counted from papers only, zones assigned by state instead of county, advertisements with a missing county dropped, a hotspot taken as its own closest hotspot, and the AI share computed over AI plus IT advertisements.
- A run from a clean copy gave identical made-up files and identical outputs.
- Second check (a new agent, 29 December 2026): its own code, written from the paper and the frozen note, gives the same panel variable by variable and the same coefficient (-4.22) with the same seed for the random counties; other seeds give -4.45 to -4.73 on these made-up files. Two errors it planted (own papers and patents differenced as cumulative stocks; Microsoft Office counted as an IT skill) passed every test, so it added two tests (yearly papers must fall in some rows; four hand-made advertisements for the IT rule). Both errors are now caught. The coefficient did not move.
- `out/checks.txt` is from the full-size made-up run, before the second check added two tests. Those two tests, and all others, pass on a smaller made-up set (`python3 test/make_fake.py ... --scale 0.04`), run again from a clean copy of this repository.

## 5. What it does not do
It does not reproduce the printed coefficient of -0.079 or the 17 percent: that needs the licensed advertisements and the authors' publication database. It does not rebuild the publication database itself: the choice of Microsoft Academic Graph fields of study (not printed), the geocoding of affiliations, and the matching of cities to counties (a paid file and 750 matches by hand). It does not cover the other tables (paper and patent hotspots, industries, occupations, state borders, travel times).

## 6. Choices the paper does not state
Each choice is a named switch in `code/settings.json` or a fixed line in `out/choices.tsv`, with its place in the paper. The ones that could move the estimate: the county to commuting zone crosswalk (Autor and Dorn, 1990 zones, which gives the paper's 741); the population file for 2000 (Census Bureau intercensal base); the seed of the random county; the cluster name that marks Microsoft Office skills; the AI skill names read as printed ("Vowpal, Wabbit" as two names); the change in own AI papers and patents as differences of yearly counts (Table 1 has negative minimums, which cumulative counts cannot have); populous zones as the 31 most populous, excluding the zone itself; the log population of the closest zone, which the row labels of Table 2 include and equation 1 does not. The kernel and bandwidth of the clustered standard error follow common practice; whether they are the defaults of qreg2 was not checked, and they change the standard error only.

## 7. How to get the data
- Job advertisements: Lightcast (formerly Burning Glass Technologies), by licence. Not obtained. The code expects yearly main files and skill files with Lightcast's column names.
- AI publications: the authors' own database built from the January 2020 release of Microsoft Academic Graph; not public. The code expects one row per author and publication with year, type (paper or patent) and county code.
- County to commuting zone crosswalk: https://www.ddorn.net/data/cw_cty_czone.zip (public).
- County population 2000: https://www2.census.gov/programs-surveys/popest/datasets/2000-2010/intercensal/county/co-est00int-tot.csv (public).
- A text copy of the paper, for the AI skill list.
The repository holds no data.

## 8. How to run it
Python 3.11 with numpy, pandas, scipy and statsmodels (pyproj optional, for one test).
- Made-up files: `python3 test/make_fake.py <folder with the two public files> <paper text> fake`
- The chain: `python3 code/run_all.py <inputs folder> --out out`
- The tests: `python3 test/test_all.py fake`

## 9. Files
- `original/`: nothing; the authors published no files.
- `improved/code/`: `run_all.py` (the chain), `build.py` (records to panel), `qreg.py` (median regression and clustered errors), `settings.json` (every open choice).
- `improved/test/`: `make_fake.py` (made-up files) and `test_all.py` (tests and planted errors).
- `improved/out/`: the outputs of a run on made-up files, with every check and every choice.
