"""Where everything lives.

Inputs are read-only and live outside this tree (ADR-008: the 3.1 GB cache and
the verified plate map are reused in place, never copied). Outputs are all
regenerable, so `rm -rf out/` is the rollback.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # biolog_pubs/
GNN = os.path.dirname(ROOT)                       # the parent GNN folder

# --- read-only inputs ------------------------------------------------------
PLATE_MAPS = os.path.join(GNN, "PM data", "pm_plate_maps.csv")
PLATES = os.path.join(GNN, "PM data", "pm_plates.csv")
PM1_PM8_REF = os.path.join(ROOT, "pm_plate_reference_PM1-PM8.csv")
PILOT_OBS = os.path.join(GNN, "pm_mining", "out", "observations_pilot.csv")
CORPUS_MANIFEST = os.path.join(GNN, "pm_mining", "out", "corpus_manifest.csv")
#: ADR-008: the 3.1 GB cache is reused in place, never duplicated. Spec 003 is
#: the first time this tree WRITES into it, and only under epmc_search/.
CACHE = os.path.join(GNN, "pm_mining", "cache")
EPMC_SEARCH_CACHE = os.path.join(CACHE, "epmc_search")
CORPUS_SLIM = os.path.join(ROOT, "biolog_phenotype_microarray_publications_slim.csv")
PUB_IDS = os.path.join(ROOT, "pub_ids.csv")

# --- this tree's own data --------------------------------------------------
DATA = os.path.join(ROOT, "data")
READOUT_CLASSES = os.path.join(DATA, "readout_classes.json")
ERRATA = os.path.join(DATA, "pm_errata_biolog_pubs.csv")
#: spec 002 FR-007. Hand-maintained: the record of which strain designations a
#: human has actually judged. Absent means nothing has been reviewed, which is
#: fatal, not benign (FR-013).
STRAIN_REVIEW = os.path.join(DATA, "strain_review.csv")

# --- generated -------------------------------------------------------------
OUT = os.path.join(ROOT, "out")
PLATE_SETUP = os.path.join(OUT, "plate_setup.csv")
NAME_DISAGREEMENTS = os.path.join(OUT, "plate_name_disagreements.csv")
OBSERVATIONS = os.path.join(OUT, "observations.csv")
MATRIX_STRAIN = os.path.join(OUT, "matrix_strain.csv")
MATRIX_LONG_STRAIN = os.path.join(OUT, "matrix_long_strain.csv")
MATRIX_SPECIES_LOSSY = os.path.join(OUT, "matrix_species_LOSSY.csv")
COVERAGE_QC = os.path.join(OUT, "coverage_qc.csv")
STRAIN_REVIEW_QUEUE = os.path.join(OUT, "strain_review_queue.csv")
CORPUS_ROUTING = os.path.join(OUT, "corpus_routing.csv")
OA_REVIEW_QUEUE = os.path.join(OUT, "oa_review_queue.csv")
PUBLICATIONS = os.path.join(OUT, "publications.csv")
WORKBOOK = os.path.join(OUT, "pm_curated.xlsx")

ENC = "utf-8-sig"   # CON-002: every CSV, read and written, without exception
