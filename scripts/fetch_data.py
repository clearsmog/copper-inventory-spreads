"""Fetch every public input into data/raw/. Run once; reruns only refresh recent files."""
from copper_inventory_spreads import fetch

if __name__ == "__main__":
    for m in ("cu", "al"):
        print(m, len(fetch.westmetall(m)), "Westmetall year tables")
    for s in ("SOFR", "IR3TIB01USM156N", "DEXCHUS"):
        print(s, fetch.fred(s))
    print("CFTC", fetch.cftc_copper())
    print("SHFE CU0", fetch.shfe_cu0())
    print("SHFE weeks", len(fetch.shfe_weeks()))
