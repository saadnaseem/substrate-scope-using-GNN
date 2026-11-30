"""pm-curate — publication PM results into one auditable workbook.

The grain is `out/observations.csv`: one row per paper x organism x strain x
plate x well. Every other artifact -- the wide matrix, the species view, the
workbook -- is a *view* over it. See sdd/specs/001-pm-workbook-skeleton/.
"""
__version__ = "0.1.0"
