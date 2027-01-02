# gisBuilder

A platform for overlaying US county data on one map and testing how measures relate: work, income, drug use, overdose deaths, mental health and disease.

**[Open the interactive report](https://mdmornin.github.io/gisBuilder/)**

The first case study asks whether places built on factory piece-rate pay have more methamphetamine use today. At the county level there is little sign of it. The link seen in raw data nearly disappears when counties are compared with others in the same state. This does not rule out an effect on individual workers.

The class study asks who dies of an overdose. In 2023, people ages 25 to 64 without a college degree died at 7.9 times the rate of graduates, up from 3.7 times in 2006.

## What the report does

- **Class and overdose deaths:** 20 years of US death certificates by schooling, race and job, next to county income, drug use and upward mobility.
- **Alcohol and other drugs:** who dies of alcohol and of each drug, by schooling and job, and where people drink against where they die of it.
- **Atlas:** any measure, or two at once, on a zoomable county map that also rearranges into population bubbles or a UMAP similarity map. It has a guided tour and plays overdose deaths, unemployment, real income, home values and every presidential vote since 1868.
- **Correlation lab:** any two measures, with optional controls, within-state comparison and intervals from resampling states.
- **Split the country:** overdose deaths since 1999 for the lowest and highest fifth of counties on any measure.
- **How, and where, a link works:** build mediator models (piecework → income → meth use), moderator models (does the link depend on the kind of place?) and both at once, each explained in plain language.
- **What papers and people talk about:** local news and state subreddits, scored by state and checked against survey and death records.
- **Case study:** piece-rate pay and drug use, including an animated shuffle test.
- **Statistics, explained:** 20 short interactive lessons on the methods used here, from rates and intervals to mediators and UMAP. “Explain” links next to each chart open them in place, and `#learn-interval` style links open one directly.
- **Your own data:** load a CSV with a `fips` column in the browser. Nothing is uploaded.

## Rebuild it

Needs Python 3.11. From this folder:

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # .venv/bin/pip on Mac or Linux
.venv/Scripts/python gisbuilder/fetch.py            # downloads, and lists what is missing
.venv/Scripts/python gisbuilder/build_layers.py     # data/layers.csv
.venv/Scripts/python gisbuilder/politics.py         # county votes since 1868, only needed after a new download
.venv/Scripts/python gisbuilder/county_types.py fit 5
.venv/Scripts/python gisbuilder/casestudy.py 1000   # 1,000 shuffles, takes several minutes
.venv/Scripts/python gisbuilder/build_report.py     # report.html
.venv/Scripts/python tests/test_model.py            # checks the death model on simulated data
```

The mediator, moderator and text steps are separate:

```
.venv/Scripts/python gisbuilder/mediation.py        # reference results for the browser version
.venv/Scripts/python gisbuilder/moderation.py
.venv/Scripts/python gisbuilder/news.py             # samples 8 GB of GDELT files, keeps about 25 MB
.venv/Scripts/python gisbuilder/reddit.py           # reads titles only from a public archive
.venv/Scripts/python gisbuilder/tweets.py
.venv/Scripts/python gisbuilder/text_scores.py
.venv/Scripts/python gisbuilder/mortality.py        # death certificates and Census microdata: 13 GB, needs unzip, about 10 minutes
.venv/Scripts/python gisbuilder/class_deaths.py     # data/class.json
.venv/Scripts/python gisbuilder/substances.py scan  # the same death files again, by alcohol type and drug, about a minute
.venv/Scripts/python gisbuilder/substances.py       # data/substances.json
.venv/Scripts/python tests/test_substances.py       # checks alcohol, crash and drug counts against published totals
.venv/Scripts/python tests/test_class.py            # checks the death counts against a published study
.venv/Scripts/python tests/test_mediation.py
.venv/Scripts/python tests/test_moderation.py
node tests/test_learn.js                             # checks the statistics in the lessons, needs Node
.venv/Scripts/python gisbuilder/reel.py             # the vertical video in media/ (uses Windows fonts)
```

The lessons are in `report/learn.js` and their statistics in `report/learn-math.js`. To change only the page, edit `report/` and rerun `build_report.py`. That step still needs the downloads.

To refresh only the news, Reddit and old-newspaper results, run `text_scores.py` and then `build_report.py text`. It reuses the county data already in `report.html`, so it needs only the text downloads, the county outlines and the two overdose files. The news and Reddit scripts keep finished files, so running them again fetches only what failed.

### Files to save by hand

| Save as | Where to get it |
|---|---|
| `data/raw/wonder/stimulants.csv` | [CDC WONDER](https://wonder.cdc.gov/mcd-icd10-expanded.html), after accepting its data use terms. Group by County, 2018–2024. Underlying cause: drug poisonings (X40–X44, X60–X64, X85, Y10–Y14). Multiple cause: T43.6. Show zero and suppressed values, and export as CSV. |
| `data/raw/wonder/synthetic_opioids.csv` | The same query with multiple cause T40.4. |
| `data/raw/politics/ces.csv` | [Cooperative Election Study, 2006–2024, at SDA Berkeley](https://sda.berkeley.edu/sdaweb/analysis/?dataset=ces-cumulative-2024-v10). Choose Download Custom Subset, CSV file, all cases, and the variables `year county_fips pid3 pid3_leaner ideo5 weight weight_cumulative`. |

## Add a layer

**Quick way:** put a CSV with a `fips` column (five-digit county codes) and number columns in `data/user/`, then rerun `build_layers.py` and `build_report.py`. The columns appear under "My layers".

**Permanent way:** add a row to `catalog.csv`. `source` names an adapter in `gisbuilder/sources.py`, `field` is the column it should return, `scale` multiplies the value, and `kind` says whether it is survey, model, records or derived. A new source needs one new function there that returns values indexed by county code. The social determinants that need more than a column lookup are in `gisbuilder/sdoh.py`, the alcohol and drug layers in `gisbuilder/drugs.py`, and votes and party leaning in `gisbuilder/politics.py`.

Without the files saved by hand, run `build_layers.py --new`. It adds only the layers `data/layers.csv` lacks and leaves the rest alone. `tests/test_sdoh.py` checks the social measures against national totals, and `tests/test_politics.py` checks the votes against national and state results.

Counties follow the 2017 boundaries. `common.fips()` converts older and newer codes.

## Data

<!--SOURCES-->
| Source | Used for |
|---|---|
| [County Health Rankings 2025](https://www.countyhealthrankings.org/) | Income, poverty, schools, neighborhoods, access to care, health behaviors, life expectancy |
| [CDC PLACES](https://www.cdc.gov/places/) | Modelled disease, mental health, housing insecurity and transport estimates |
| [Census ACS 2019–23](https://www.census.gov/programs-surveys/acs) | Occupations, education, labor force, wealth, poverty, housing, family, Medicaid |
| [CDC WONDER](https://wonder.cdc.gov/) | Stimulant and synthetic opioid deaths, 2018–24 |
| [CDC county injury and overdose data](https://data.cdc.gov/d/psx4-wq38) | All overdoses, suicide, homicide, 2019–24 |
| [NCHS drug poisoning by county](https://data.cdc.gov/d/p56q-jrxg) | Overdose timeline, 1999–2016 |
| [SAMHSA NSDUH 2021–23](https://www.samhsa.gov/data/) | Alcohol, drug and tobacco use, and serious mental illness, for 391 regions |
| [Eckert, Fort, Schott and Yang](https://www.fpeckert.me/cbp/) | County jobs by industry, 1980 and 2016 |
| [Carlson, Monthly Labor Review, May 1982](https://www.bls.gov/opub/mlr/1982/05/art3full.pdf) | Share of workers on incentive pay, by industry |
| [Census SAIPE](https://www.census.gov/programs-surveys/saipe.html) and [population estimates](https://www.census.gov/programs-surveys/popest.html) | Household income and poverty 2005–23, population change, migration |
| [USDA ERS, from BLS](https://www.ers.usda.gov/data-products/county-level-data-sets) | Unemployment 2000–23 |
| [Federal Reserve](https://www.federalreserve.gov/releases/z1/dataviz/household_debt/county/map/) | Household debt to income, 1999 on |
| [Bureau of Economic Analysis](https://www.bea.gov/data/by-place-county-metro-local) | County GDP, personal income, government benefits |
| [FHFA](https://www.fhfa.gov/data/hpi) and [Zillow](https://www.zillow.com/research/data/) | House price change, typical home value |
| [HUD](https://www.huduser.gov/portal/datasets/nsp_foreclosure_data.html) and [CFPB](https://www.consumerfinance.gov/data-research/mortgage-performance-trends/) | Modelled foreclosure rate 2007–08, late mortgages |
| [Eviction Lab](https://evictionlab.org/) | Eviction filings |
| [Vera Institute](https://github.com/vera-institute/incarceration-trends) | Jail and prison population |
| [Social Capital Atlas](https://socialcapital.org/) | Friendship across class, volunteering |
| [Opportunity Atlas](https://opportunityinsights.org/data/) | Upward mobility and adult jailing of children from poor families |
| [Health Inequality Project](https://healthinequality.org/) | Life expectancy of the poorest and richest quarters, 2001–14 |
| [HUD Picture of Subsidized Households](https://www.huduser.gov/portal/datasets/assthsg.html) | Homes with federal rent help |
| [CDC/ATSDR Social Vulnerability Index](https://www.atsdr.cdc.gov/place-health/php/svi/index.html) | Combined vulnerability rank, 2022 |
| CDC opioid dispensing rates, [2012](https://archive.cdc.gov/www_cdc_gov/drugoverdose/rxrate-maps/county2012.html) and [2023 copy](https://midb.uspatial.umn.edu/hcdp/dataset/opioid-dispensing-rates-by-county-2019-2023) | Opioid prescriptions per 100 residents |
| [World Bank](https://data.worldbank.org/indicator/FP.CPI.TOTL?locations=US) | US consumer prices, for inflation |
| [GDELT](https://www.gdeltproject.org/) with the [3DLNews](https://github.com/wm-newslab/3DLNews) outlet list | Local news tone and topics |
| [Reddit archive on Hugging Face](https://huggingface.co/datasets/open-index/arctic) | State subreddit titles |
| [County Tweet Lexical Bank](https://zenodo.org/records/4895623) | County word use on Twitter, 2009–15 |
| [Library of Congress](https://www.loc.gov/collections/chronicling-america/) | Benzedrine in old newspapers |
| [NCHS death certificates, public files](https://www.cdc.gov/nchs/nvss/mortality_public_use_data.htm) | Overdose deaths by schooling, race, usual job and place of death, 2006–25 |
| [Census ACS microdata](https://www.census.gov/programs-surveys/acs/microdata.html) | Population by schooling and job, 2006–24 |
| [Wong and colleagues, 2025](https://doi.org/10.1371/journal.pgph.0004623), from CDC WONDER | Deaths caused by alcohol, by county and year, 1999–2024 |
| [CDC provisional county overdose deaths](https://data.cdc.gov/d/gb4e-yj24) | Overdose deaths in 2023 and 2025 |
| [NHTSA FARS](https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars) | Drunk-driving deaths, 2019–24 |
| [DEA pill shipments, via the Washington Post](https://github.com/wpinvestigative/arcos-api) | Oxycodone and hydrocodone pills shipped, 2006–14 |
| [Census County Business Patterns](https://www.census.gov/programs-surveys/cbp.html) | Bars, 2016 |
| [SAMHSA findtreatment.gov](https://findtreatment.gov/) | Drug and alcohol treatment centers, December 2026 |
| [Algara and Amlani, county returns 1868–2020](https://doi.org/10.7910/DVN/DGUMFI) and [county results for 2024](https://github.com/tonmcg/US_County_Level_Election_Results_08-24). The first comes from [a public copy](https://docs.google.com/spreadsheets/d/1n4JwFRICjd5jyWod3tNkXLYnlIzRAMiZ) | Presidential vote |
| [The County Project](https://docs.google.com/spreadsheets/d/12s_sAO-TPfnob1kTzluOEVB3Rfs7kbchCKnoBeHgC94) | Second source for old votes, used to check and repair |
| Wikipedia, results by state for each election, and 2024 by county for [Connecticut](https://en.wikipedia.org/wiki/2024_United_States_presidential_election_in_Connecticut) and [Alaska](https://en.wikipedia.org/wiki/2024_United_States_presidential_election_in_Alaska) | Checks on county votes; two states missing from the 2024 file |
| [Cooperative Election Study](https://doi.org/10.7910/DVN/II2DB6) | Party leaning and ideology, 2006–24 |
| [us-atlas](https://github.com/topojson/us-atlas) | County outlines |
<!--/SOURCES-->

Counties with fewer than 10 deaths are left blank wherever CDC WONDER counts are used, as its terms require. Raw WONDER exports are not in this repository. Please keep to those terms if you reuse the data.

## Read this before citing it

- These are links between places. They do not show what happens to individuals.
- Piece-rate exposure is an estimate: national pay practices by industry times local jobs. The figure for women's wear and other sewn goods (75%) is an assumption, set close to documented menswear.
- NSDUH values belong to regions, so neighbouring counties share them. They combine survey answers with other local data. "Drug use disorder" there includes cannabis, so it does not track deaths; opioid use disorder does.
- Mediator and moderator models split up a statistical link. They cannot show that one thing causes another.
- FRED does not allow scraping, so nothing here is taken from it. Series it carries were downloaded from the agencies that publish them.
- Reddit text is used only as state totals. Usernames and post bodies are never fetched, and no title is published.
- Votes are counted for counties as they were at the time, and drawn on today's map. State totals were compared with published results: 27 state results were repaired and 12 left out (`data/reference/president_repairs.csv`). In Alabama in 1948 the Democratic line was for Strom Thurmond, and in 1964 for unpledged electors.
- Party leaning comes from interviews, not a count, and is shown only for counties with 100 or more. Those are mostly larger counties.
- The social measures overlap heavily: poverty, food stamps and Medicaid largely describe the same places. Housing insecurity, utility shut-offs and lack of transport are modelled from the same survey and are nearly interchangeable (rank correlation above 0.9). Do not count them as separate evidence.
- Counties with a large prison look unusual on jobs, marriage and living alone, because the census counts prisoners where they are held.
- County alcohol death rates are estimates. CDC hides yearly counts of 1 to 9, so `drugs.py` models them and shows only counties certain to have had 10 deaths in all. Do not publish its estimates for the others.
- The class study describes people who died. It cannot show that schooling or a job prevents an overdose, since addiction can also cut both short.
- Many health measures are modelled from local demographics, so some links are partly built in.
