"""Download every source that can be fetched by script. Existing files are kept; pass --force to refresh.

One source needs a browser (see README): CDC WONDER, which asks you to accept its data use terms.
"""
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW

ACS = "https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData/acsdt5y2023-{}.dat"
EFSY = "https://github.com/fpeckert/website/releases/download/cbp-data/efsy_{}.zip"
SOURCES = {
    "chr/analytic_data2025.csv": "https://www.countyhealthrankings.org/sites/default/files/media/document/analytic_data2025.csv",
    "rucc/rucc2023.csv": "https://www.ers.usda.gov/media/5768/2023-rural-urban-continuum-codes.csv",
    "geo/counties-10m.json": "https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json",
    "geo/counties-albers-10m.json": "https://cdn.jsdelivr.net/npm/us-atlas@3/counties-albers-10m.json",
    "efsy/efsy_1980.zip": EFSY.format(1980), "efsy/efsy_2016.zip": EFSY.format(2016),
    "places/places.csv": "https://data.cdc.gov/resource/swc5-untb.csv?$limit=400000&$select=year,stateabbr,locationname,locationid,"
                         "measureid,datavaluetypeid,data_value,low_confidence_limit,high_confidence_limit,totalpopulation",
    "injury/injury.csv": "https://data.cdc.gov/resource/psx4-wq38.csv?$limit=200000",
    # Not rpvx-m2md (2003-2021): there every county follows the same national trend, so it holds no local history.
    "od_history/nchs_1999_2016.csv": "https://data.cdc.gov/resource/p56q-jrxg.csv?$limit=200000",
    **{f"acs/{t}.dat": ACS.format(t) for t in ("b01003", "b15003", "b19013", "b23025", "c24010", "c24050")},
}
TRENDS = {
    "trends/unemp_income.csv": "https://www.ers.usda.gov/media/5497/unemployment-and-median-household-income-for-the-united-states-states-and-counties-2000-23.csv",
    "trends/late90.csv": "https://files.consumerfinance.gov/data/mortgage-performance/downloads/CountyMortgagesPercent-90-plusDaysLate-thru-2026-03.csv",
    "trends/hpi_county.xlsx": "https://www.fhfa.gov/hpi/download/annual/hpi_at_county.xlsx",
    "trends/nsp_foreclosure.xlsx": "https://www.huduser.gov/portal/sites/default/files/xls/Neighborhood_Foreclosure_Data.xlsx",
    "trends/evictions.csv": "https://eviction-lab-data-downloads.s3.amazonaws.com/estimating-eviction-prevalance-across-us/county_eviction_estimates_2000_2018.csv",
    "trends/social_capital.csv": "https://data.humdata.org/dataset/85ee8e10-0c66-4635-b997-79b6fad44c71/resource/ec896b64-c922-4737-b759-e4bd7f73b8cc/download/social_capital_county.csv",
    "trends/jail.csv": "https://raw.githubusercontent.com/vera-institute/incarceration-trends/main/incarceration_trends_county.csv",
    "trends/pop0010.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2000-2010/intercensal/county/co-est00int-tot.csv",
    "trends/pop1020.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2010-2020/counties/totals/co-est2020-alldata.csv",
    "trends/pop2023.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2020-2023/counties/totals/co-est2023-alldata.csv",
    "trends/cpi_worldbank.json": "https://api.worldbank.org/v2/country/US/indicator/FP.CPI.TOTL?format=json&date=2000:2025&per_page=60",
    "trends/zillow.csv": "https://files.zillowstatic.com/research/public_csvs/zhvi/County_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    "trends/fed_household_debt.zip": "https://www.federalreserve.gov/releases/z1/dataviz/download/zips/household-debt-by-county.zip",
    **{f"trends/{t}.zip": f"https://apps.bea.gov/regional/zip/{t}.zip" for t in ("CAGDP1", "CAINC1", "CAINC35")},
    **{f"saipe/est{y % 100:02d}.txt": f"https://www2.census.gov/programs-surveys/saipe/datasets/{y}/{y}-state-and-county/est{y % 100:02d}all.txt" for y in range(2005, 2024)},
}
TRENDS["text/outlets.json.gz"] = "https://raw.githubusercontent.com/wm-newslab/3DLNews/main/resources/usa_2016_2024_pu5e.json.gz"
TRENDS["text/county_tweets.zip"] = "https://zenodo.org/api/records/4895623/files/csv.zip/content"
SOURCES.update(TRENDS)
SOURCES.update({  # social determinants, see sdoh.py. acs_towns/ also keeps Connecticut towns, to rebuild its counties
    "sdoh/mobility.csv": "https://opportunityinsights.org/wp-content/uploads/2018/10/county_outcomes_simple.csv",
    "sdoh/life_by_income.csv": "https://opportunityinsights.org/wp-content/uploads/2018/04/health_ineq_online_table_11.csv",
    "sdoh/opioid_rx_2012.html": "https://archive.cdc.gov/www_cdc_gov/drugoverdose/rxrate-maps/county2012.html",
    "sdoh/opioid_rx_2023.csv": "https://midb.uspatial.umn.edu/hcdp/dataset/ba31d987-f833-4cee-bafa-230fb17d4196/resource/db5e2473-fdc6-4a13-974c-70351f9a7f4f/download/dispensingopioid_counties_2023.csv",
    "sdoh/hud_assisted_2023.xlsx": "https://www.huduser.gov/portal/datasets/pictures/files/COUNTY_2023_2020census.xlsx",
    "sdoh/svi_2022.csv": "https://svi.cdc.gov/Documents/Data/2022/csv/states_counties/SVI_2022_US_county.csv",
    "geo/ct_towns.txt": "https://www2.census.gov/geo/docs/reference/codes2020/cousub/st09_ct_cousub2020.txt",
    **{f"acs_towns/{t}.dat": ACS.format(t) for t in ("b05002", "b07003", "b11001", "b12001", "b19054", "b19082", "b21001", "b22010", "b23001", "b25002", "b25004", "b25014", "b25024", "b25034", "b25044", "c17002", "c24010", "c27007")},
})
SOURCES.update({  # alcohol and other drugs, see drugs.py
    "nsduh/2023-substate-shapefile-metadata.zip": "https://www.samhsa.gov/data/sites/default/files/reports/rpt56951/2023-sae-sub-region-shape-file/2023-substate-shapefile-metadata.zip",
    "alcohol/alcohol_deaths_county.txt": "https://raw.githubusercontent.com/kawahtony/alcohol/f3347cc50f632b37d2aed4c321add92022b4cf8b/data_raw/county_1999_2024.txt",
    "alcohol/state_1999_2024_by_gender.txt": "https://raw.githubusercontent.com/kawahtony/alcohol/f3347cc50f632b37d2aed4c321add92022b4cf8b/data_raw/state_1999_2024_by_gender.txt",
    **{f"alcohol/{n}": f"https://raw.githubusercontent.com/wpinvestigative/arcos-api/master/data/{n}" for n in ("county_annual14.csv", "pop_counties_20062014.csv")},
    "injury/provisional_od.csv": "https://data.cdc.gov/resource/gb4e-yj24.csv?$limit=200000&$where=month=12&$select=year,month,fips,provisional_drug_overdose,percentage_of_records_pending,data_as_of",
    "cbp/2016.zip": "https://www2.census.gov/programs-surveys/cbp/datasets/2016/cbp16co.zip",
    **{f"fars/{y}.zip": f"https://static.nhtsa.gov/nhtsa/downloads/FARS/{y}/National/FARS{y}NationalCSV.zip" for y in range(2019, 2025)},
    **{f"treatment/p{p}.json": f"https://findtreatment.gov/locator/exportsAsJson/v2?sType=SA&pageSize=2000&page={p}" for p in range(1, 8)},
})
SOURCES.update({  # presidential results by county, see politics.py. Public spreadsheets, because Harvard Dataverse refuses scripts
    "politics/president_1868_2024.xlsx": "https://docs.google.com/spreadsheets/d/1n4JwFRICjd5jyWod3tNkXLYnlIzRAMiZ/export?format=xlsx",
    "politics/president_2024.csv": "https://raw.githubusercontent.com/tonmcg/US_County_Level_Election_Results_08-24/master/2024_US_County_Level_Presidential_Results.csv",
    "politics/county_project.xlsx": "https://docs.google.com/spreadsheets/d/12s_sAO-TPfnob1kTzluOEVB3Rfs7kbchCKnoBeHgC94/export?format=xlsx",
})
BY_HAND = ["politics/ces.csv", "wonder/stimulants.csv", "wonder/synthetic_opioids.csv", "bls_mlr1982/art3full.pdf"]


def get(item):
    name, url = item
    out = RAW / name
    if out.exists() and "--force" not in sys.argv:
        return f"kept     {name}"
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; gisBuilder/0.1 research)"})
    tmp = out.with_suffix(out.suffix + ".part")
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as f:
        head = True
        for line in r:  # ACS files hold every geography; keep the header and the county rows
            if not name.startswith("acs") or head or line.startswith((b"0500000US", b"0600000US09") if name.startswith("acs_towns/") else b"0500000US"):
                f.write(line)
            head = False
    tmp.replace(out)
    return f"fetched  {name} ({out.stat().st_size / 1e6:.1f} MB)"


def attempt(item):
    """One refused download should not stop the rest."""
    try:
        return get(item)
    except Exception as e:
        return f"FAILED   {item[0]}: {e}"


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex:
        for msg in ex.map(attempt, SOURCES.items()):
            print(msg)
    for n in BY_HAND:
        print("present " if (RAW / n).exists() else "MISSING ", n, "" if (RAW / n).exists() else "(see README)")
