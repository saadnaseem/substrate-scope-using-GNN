"""FR-019 -- fault injection. An audit nobody has seen fail proves nothing.

Each test copies the real outputs, injects exactly one fault, points the audit
at the copy, and asserts it exits non-zero. The clean-data case asserts 0, so
the tests cannot pass by the audit simply always failing.
"""
import csv
import os
import shutil

import pytest

import audit
from pmcurate import paths


def _copy_outputs(tmp_path):
    """Clone out/ so a fault can be injected without touching the real files."""
    dest = tmp_path / "out"
    dest.mkdir()
    files = {}
    for attr in ("PLATE_SETUP", "OBSERVATIONS", "PUBLICATIONS", "COVERAGE_QC",
                 "MATRIX_LONG_STRAIN", "STRAIN_REVIEW", "STRAIN_REVIEW_QUEUE",
                 "CORPUS_ROUTING", "OA_REVIEW_QUEUE"):
        src = getattr(paths, attr)
        out = dest / os.path.basename(src)
        shutil.copy(src, out)
        files[attr] = str(out)
    return files


def _rewrite(path, mutate):
    with open(path, encoding=paths.ENC, newline="") as fh:
        reader = csv.DictReader(fh)
        # from the header, not from rows[0]: a header-only file is a legitimate
        # state for out/strain_review_queue.csv (spec 002 FR-016)
        fields = list(reader.fieldnames)
        rows = list(reader)
    rows = mutate(rows) or rows
    with open(path, "w", encoding=paths.ENC, newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _run(monkeypatch, files):
    for attr, path in files.items():
        monkeypatch.setattr(paths, attr, path)
    monkeypatch.setattr(audit, "FAILS", [])
    monkeypatch.setattr(audit, "WARNS", [])
    monkeypatch.setattr(audit, "CHECKS", [])
    return audit.main()


def test_clean_data_passes(monkeypatch, tmp_path):
    """The control case. Without it, every other test here is vacuous."""
    assert _run(monkeypatch, _copy_outputs(tmp_path)) == 0


def test_5_1_unknown_well_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)

    def mutate(rows):
        rows[0]["well"] = "A13"          # no plate has an A13
        return rows
    _rewrite(files["OBSERVATIONS"], mutate)
    assert _run(monkeypatch, files) == 1


def test_5_1_unknown_plate_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: [dict(r, plate_id="PM99") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_5_2_orphan_pub_id_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: [dict(r, pub_id="BPM9999") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_5_3_out_of_vocabulary_call_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: [dict(r, call="positive") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_5_4_blank_strain_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: [dict(r, strain_id="") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_5_5_unevidenced_negative_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)

    def mutate(rows):
        for r in rows:
            if r["call"] == "no_color_change":
                r["evidence_quote"] = ""
                break
        return rows
    _rewrite(files["OBSERVATIONS"], mutate)
    assert _run(monkeypatch, files) == 1


def test_duplicate_obs_id_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: rows + [dict(rows[0])])
    assert _run(monkeypatch, files) == 1


def test_coverage_row_loss_is_caught(monkeypatch, tmp_path):
    """The honest-coverage guarantee: a paper cannot quietly disappear."""
    files = _copy_outputs(tmp_path)
    _rewrite(files["COVERAGE_QC"], lambda rows: rows[:-1])
    assert _run(monkeypatch, files) == 1


def test_differential_row_with_a_call_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)

    def mutate(rows):
        for r in rows:
            if r["readout_class"] == "differential":
                r["call"] = "growth"
                break
        return rows
    _rewrite(files["OBSERVATIONS"], mutate)
    assert _run(monkeypatch, files) == 1


def test_plate_setup_row_loss_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["PLATE_SETUP"], lambda rows: rows[:-1])
    assert _run(monkeypatch, files) == 1


def test_matrix_desync_is_caught(monkeypatch, tmp_path):
    """The matrix must stay a faithful view; a stale one is a silent lie."""
    files = _copy_outputs(tmp_path)
    _rewrite(files["MATRIX_LONG_STRAIN"], lambda rows: rows[:-5])
    assert _run(monkeypatch, files) == 1


# --- spec 002: check 2.5 and warnings W5-W7 --------------------------------

def _warns(monkeypatch, files):
    """Run the audit and return (exit code, the WARN lines it emitted)."""
    code = _run(monkeypatch, files)
    return code, list(audit.WARNS)


def test_2_5_unbacked_wild_type_is_caught(monkeypatch, tmp_path):
    """The CF-001 regression at audit level: a wild_type row whose designation
    carries no marker and no review must fail the build, even if the migration
    that wrote it was happy."""
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: [dict(r, strain_verbatim="Brand New Isolate 9",
                                strain_role="wild_type") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_2_5_a_marker_alone_is_enough_backing(monkeypatch, tmp_path):
    """The complement of the test above -- otherwise 2.5 could pass by
    rejecting every wild_type row, which would be a different bug."""
    files = _copy_outputs(tmp_path)
    _rewrite(files["OBSERVATIONS"],
             lambda rows: [dict(r, strain_verbatim="Brand New Isolate 9 WT",
                                strain_role="wild_type") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 0


def test_2_5_unusable_registry_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["STRAIN_REVIEW"],
             lambda rows: [dict(r, reason="") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_W5_warns_while_the_queue_is_non_empty(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["STRAIN_REVIEW_QUEUE"],
             lambda rows: rows + [{"organism_name": "Bacillus subtilis",
                                   "strain_verbatim": "168 trpC2",
                                   "proposed_strain_id": "168 trpC2",
                                   "n_rows": "3", "pub_ids": "BPM0001"}])
    code, warns = _warns(monkeypatch, files)
    assert code == 0, "a pending review is a WARN, not a FAIL"
    assert any("queue is empty" in w and "168 trpC2" in w for w in warns), warns


def test_W6_warns_on_a_stale_registry_entry(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["STRAIN_REVIEW"],
             lambda rows: rows + [dict(rows[0], organism_name="Nonexistent organism",
                                       strain_verbatim="ZZZ-1")])
    code, warns = _warns(monkeypatch, files)
    assert code == 0
    assert any("stale registry entry" in w and "ZZZ-1" in w for w in warns), warns


def test_W7_warns_on_a_case_only_near_miss(monkeypatch, tmp_path):
    """'wo-1 white' in the registry against 'WO-1 white' in the corpus is a
    typo, not a second strain -- and a case-fold would have hidden it."""
    files = _copy_outputs(tmp_path)

    def mutate(rows):
        for r in rows:
            if r["strain_verbatim"] == "WO-1 white":
                r["strain_verbatim"] = "wo-1 white"
                break
        return rows
    _rewrite(files["STRAIN_REVIEW"], mutate)
    code, warns = _warns(monkeypatch, files)
    assert code == 0
    assert any("near-miss" in w for w in warns), warns


# --- spec 003: section 7, the open-access bar -------------------------------

def test_7_5_oa_bar_injection_is_caught(monkeypatch, tmp_path):
    """Flip one paper to `oa_fulltext` while Europe PMC says it is not open
    access -- the exact 89-paper defect ADR-015 exists to stop. It must fail
    the build, not merely warn."""
    files = _copy_outputs(tmp_path)

    def mutate(rows):
        for r in rows:
            if r["route"] == "oa_review_needed":
                r["route"] = "oa_fulltext"
                break
        return rows
    _rewrite(files["CORPUS_ROUTING"], mutate)
    assert _run(monkeypatch, files) == 1


def test_7_4_unknown_route_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["CORPUS_ROUTING"],
             lambda rows: [dict(r, route="probably_readable") if i == 0 else r
                           for i, r in enumerate(rows)])
    assert _run(monkeypatch, files) == 1


def test_7_1_routing_row_loss_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["CORPUS_ROUTING"], lambda rows: rows[:-1])
    assert _run(monkeypatch, files) == 1


def test_7_6_reason_code_drifting_from_its_route_is_caught(monkeypatch, tmp_path):
    """coverage_qc and corpus_routing must tell one story. A reason code that
    no longer follows from the route is how the two files start disagreeing."""
    files = _copy_outputs(tmp_path)

    def mutate(rows):
        for r in rows:
            if r["reason_code"] == "no_identifier":
                r["reason_code"] = "not_yet_processed"
                break
        return rows
    _rewrite(files["COVERAGE_QC"], mutate)
    assert _run(monkeypatch, files) == 1


def test_7_7_review_queue_desync_is_caught(monkeypatch, tmp_path):
    files = _copy_outputs(tmp_path)
    _rewrite(files["OA_REVIEW_QUEUE"], lambda rows: rows[:-3])
    assert _run(monkeypatch, files) == 1
