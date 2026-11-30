"""Biolog Phenotype MicroArray plate maps + organism phenotype library.

    import pm
    pm.plate_map()                      # 960-row DataFrame, all PM1-PM10 wells
    pm.plate_map("PM1")                 # one plate
    pm.grid("PM1", "compound")          # 8x12 DataFrame, printed like the PDF
    pm.phenotypes()                     # organism x well fact table
    pm.matrix()                         # organism x well pivot (wide, for ML)
    pm.lookup("PM1", "A02")             # one well
    pm.find("trehalose")                # which plates/wells hold a compound
"""
from pathlib import Path
import pandas as pd

DIR = Path(__file__).resolve().parent
ROWS = list("ABCDEFGH")
COLS = list(range(1, 13))

# Text columns keep '' for "empty" (so `df.smiles != ""` works as expected);
# genuinely numeric columns are cast, with NaN meaning "not applicable".
_INT   = ("col", "plate_number", "n_wells", "n_test_wells")
_INT64 = ("substrate_id", "substrate_id_min", "substrate_id_max")
_FLOAT = ("conc_pct", "conc_mM", "ph")

def _read(name, **kw):
    df = pd.read_csv(DIR / name, dtype=str, keep_default_na=False, na_values=[], **kw)
    for c in df.columns:
        if c in _INT:     df[c] = df[c].astype(int)
        elif c in _INT64: df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
        elif c in _FLOAT: df[c] = pd.to_numeric(df[c], errors="coerce")
    return df

def plate_map(plate_id=None):
    df = _read("pm_plate_maps.csv")
    return df if plate_id is None else df[df.plate_id == plate_id].reset_index(drop=True)

def plates():
    return _read("pm_plates.csv")

def organisms():
    return pd.read_csv(DIR / "organisms.csv")

def phenotypes(organism_id=None, plate_id=None):
    df = _read("phenotypes.csv")
    if organism_id: df = df[df.organism_id == organism_id]
    if plate_id:    df = df[df.plate_id == plate_id]
    return df.reset_index(drop=True)

def lookup(plate_id, well):
    """well accepts 'A2' or 'A02'."""
    w = f"{well[0].upper()}{int(well[1:]):02d}"
    hit = plate_map(plate_id).query("well == @w")
    if hit.empty: raise KeyError(f"{plate_id} {w}")
    return hit.iloc[0]

def grid(plate_id, column="compound"):
    """8x12 layout of any plate-map column - reads like the printed plate map."""
    df = plate_map(plate_id)
    return (df.pivot(index="row", columns="col", values=column)
              .reindex(index=ROWS, columns=COLS))

def find(substring, case=False):
    df = plate_map()
    m = df.compound_full.str.contains(substring, case=case, na=False, regex=False)
    return df.loc[m, ["plate_id", "well", "substrate_id", "compound_full",
                      "base_condition", "assay_category"]].reset_index(drop=True)

def annotated(organism_id=None):
    """phenotypes joined onto the full plate-map annotation."""
    return phenotypes(organism_id).merge(
        plate_map().drop(columns=["compound", "substrate_id"]),
        on=["plate_id", "well"], how="left", validate="many_to_one")

def matrix(value="call", plates=None):
    """organism x (plate_id, well) wide matrix. Missing = organism untested there."""
    df = phenotypes()
    if plates: df = df[df.plate_id.isin(plates)]
    if value == "call":
        df = df.assign(_v=df.call.map({"positive": 1, "negative": 0}))
    else:
        df = df.assign(_v=pd.to_numeric(df[value], errors="coerce"))
    return df.pivot_table(index="organism_id", columns=["plate_id", "well"],
                          values="_v", aggfunc="first")

def coverage():
    """which organism x plate combinations exist, and how complete each is."""
    n = plate_map().groupby("plate_id").size().rename("wells_on_plate")
    got = phenotypes().groupby(["organism_id", "plate_id"]).size().rename("wells_measured")
    return got.reset_index().merge(n.reset_index(), on="plate_id")

if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_colwidth", 26)
    print(plates().to_string(index=False), "\n")
    print("PM1 compounds:\n", grid("PM1").to_string(), "\n")
    print("coverage:\n", coverage().to_string(index=False), "\n")
    print("find('trehalose'):\n", find("trehalose").to_string(index=False))
