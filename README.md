# Improvement of "Is Distance from Innovation a Barrier to the Adoption of Artificial Intelligence?" (Hunt, Cockburn and Bessen)

NBER Working Paper 33022, October 2024, https://www.nber.org/papers/w33022

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the
paper by the census project, that goes from job postings and AI publication records to the AI hotspots, the distance from each commuting
zone to its closest hotspot, and the median regression of Table 2, panel A, column 6, with tests on made-up files. Everything is in
`improved/`. It holds none of the authors' materials and no data.

## Where to get the original materials

- **The paper**: https://www.nber.org/papers/w33022. The authors published no code and no data.
- **Job postings**: Lightcast (formerly Burning Glass), sold.
- **AI publication records**: assembled by the authors, not public.
- **Public inputs**: the Autor and Dorn county to commuting zone crosswalk and the Census Bureau county population estimates, 2000 to 2010;
  addresses and hashes in `improved/inputs/SOURCES.tsv`.
- The code reads the AI skill list from a text copy of the paper at run time; that copy is not in this repository.

## Running

Python 3 with numpy, pandas and scipy. From `improved/`:

    python3 test/make_fake.py <public inputs folder> <paper text> <made-up folder> --scale 0.04   # made-up postings and records
    python3 test/test_all.py <made-up folder>                                                     # checks and planted errors

On real files: `python3 code/run_all.py <inputs folder>`; the layout of the inputs folder is described at the top of `code/run_all.py`.
