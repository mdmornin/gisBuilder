# gisBuilder

A platform for overlaying US county data on one map and testing how measures relate: work, income, drug use, overdose deaths, mental health and disease.

**[Open the interactive report](https://mdmornin.github.io/gisBuilder/)**

The first case study asks whether places built on factory piece-rate pay have more methamphetamine use today. At the county level there is little sign of it. The link seen in raw data nearly disappears when counties are compared with others in the same state. This does not rule out an effect on individual workers.

## What the report does

- **Atlas:** any measure, or two at once, on a zoomable county map that also rearranges into population bubbles or a UMAP similarity map. It has a guided tour and an overdose timeline for 1999–2024.
- **Correlation lab:** any two measures, with optional controls, within-state comparison and intervals from resampling states.
- **Case study:** piece-rate pay and drug use, including an animated shuffle test.
- **Your own data:** load a CSV with a `fips` column in the browser. Nothing is uploaded.

## Rebuild it

Needs Python 3.11. From this folder:

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # .venv/bin/pip on Mac or Linux
.venv/Scripts/python gisbuilder/fetch.py            # downloads, and lists what is missing
.venv/Scripts/python gisbuilder/build_layers.py     # data/layers.csv
.venv/Scripts/python gisbuilder/county_types.py fit 5
.venv/Scripts/python gisbuilder/casestudy.py 1000   # 1,000 shuffles, takes several minutes
.venv/Scripts/python gisbuilder/build_report.py     # report.html
.venv/Scripts/python tests/test_model.py            # checks the death model on simulated data
```

To change only the page, edit `report/` and rerun `build_report.py`. That step still needs the downloads.

### Files to save by hand

| Save as | Where to get it |
|---|---|
| `data/raw/wonder/stimulants.csv` | [CDC WONDER](https://wonder.cdc.gov/mcd-icd10-expanded.html), after accepting its data use terms. Group by County, 2018–2024. Underlying cause: drug poisonings (X40–X44, X60–X64, X85, Y10–Y14). Multiple cause: T43.6. Show zero and suppressed values, and export as CSV. |
| `data/raw/wonder/synthetic_opioids.csv` | The same query with multiple cause T40.4. |
| `data/raw/nsduh/2023-substate-shapefile-metadata.zip` | [SAMHSA](https://www.samhsa.gov/data/), 2021–2023 NSDUH substate region shapefile. |

## Add a layer

**Quick way:** put a CSV with a `fips` column (five-digit county codes) and number columns in `data/user/`, then rerun `build_layers.py` and `build_report.py`. The columns appear under "My layers".

**Permanent way:** add a row to `catalog.csv`. `source` names an adapter in `gisbuilder/sources.py`, `field` is the column it should return, `scale` multiplies the value, and `kind` says whether it is survey, model, records or derived. A new source needs one new function there that returns values indexed by county code.

Counties follow the 2017 boundaries. `common.fips()` converts older and newer codes.

## Data

<!--SOURCES-->
| Source | Used for |
|---|---|
| [County Health Rankings 2025](https://www.countyhealthrankings.org/) | Income, poverty, housing, health behaviors, life expectancy |
| [CDC PLACES](https://www.cdc.gov/places/) | Modelled disease and mental health estimates |
| [Census ACS 2019–23](https://www.census.gov/programs-surveys/acs) | Occupations, education, labor force |
| [CDC WONDER](https://wonder.cdc.gov/) | Stimulant and synthetic opioid deaths, 2018–24 |
| [CDC county injury and overdose data](https://data.cdc.gov/d/psx4-wq38) | All overdoses, suicide, homicide, 2019–24 |
| [NCHS drug poisoning by county](https://data.cdc.gov/d/p56q-jrxg) | Overdose timeline, 1999–2016 |
| [SAMHSA NSDUH 2021–23](https://www.samhsa.gov/data/) | Drug use and serious mental illness, for 391 regions |
| [Eckert, Fort, Schott and Yang](https://www.fpeckert.me/cbp/) | County jobs by industry, 1980 and 2016 |
| [Carlson, Monthly Labor Review, May 1982](https://www.bls.gov/opub/mlr/1982/05/art3full.pdf) | Share of workers on incentive pay, by industry |
| [us-atlas](https://github.com/topojson/us-atlas) | County outlines |
<!--/SOURCES-->

Counties with fewer than 10 deaths are left blank wherever CDC WONDER counts are used, as its terms require. Raw WONDER exports are not in this repository. Please keep to those terms if you reuse the data.

## Read this before citing it

- These are links between places. They do not show what happens to individuals.
- Piece-rate exposure is an estimate: national pay practices by industry times local jobs. The figure for women's wear and other sewn goods (75%) is an assumption, set close to documented menswear.
- NSDUH values belong to regions, so neighbouring counties share them.
- Many health measures are modelled from local demographics, so some links are partly built in.
