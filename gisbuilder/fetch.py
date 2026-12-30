"""Download every source that can be fetched by script. Existing files are kept; pass --force to refresh.

Two sources need a browser (see README): CDC WONDER, which asks you to accept its data use terms, and the
SAMHSA shapefile, whose site refuses scripts.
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
BY_HAND = ["wonder/stimulants.csv", "wonder/synthetic_opioids.csv", "nsduh/2023-substate-shapefile-metadata.zip", "bls_mlr1982/art3full.pdf"]


def get(item):
    name, url = item
    out = RAW / name
    if out.exists() and "--force" not in sys.argv:
        return f"kept     {name}"
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "gisBuilder/0.1 (research data fetcher)"})
    tmp = out.with_suffix(out.suffix + ".part")
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as f:
        head = True
        for line in r:  # ACS files hold every geography; keep the header and the county rows
            if not name.startswith("acs/") or head or line.startswith(b"0500000US"):
                f.write(line)
            head = False
    tmp.replace(out)
    return f"fetched  {name} ({out.stat().st_size / 1e6:.1f} MB)"


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex:
        for msg in ex.map(get, SOURCES.items()):
            print(msg)
    for n in BY_HAND:
        print("present " if (RAW / n).exists() else "MISSING ", n, "" if (RAW / n).exists() else "(see README)")
