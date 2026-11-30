"""Checks over the emitted tables -- the deliverable, not the code."""
import collections
import csv
import os

from pmcurate import calls, paths, routing, strains


def test_FR_010_no_blank_strain(observations):
    assert observations
    assert [r for r in observations if not r["strain_id"].strip()] == []


def test_FR_010_unspecified_strain_is_named(observations):
    unspecified = [r for r in observations if r["strain_role"] == "unspecified"]
    assert unspecified
    for r in unspecified:
        assert r["strain_id"] == "%s (strain unspecified)" % r["organism_name"]


def test_FR_005_emitted_calls_are_in_vocabulary(observations):
    bad = {r["call"] for r in observations} - set(calls.CALL_VOCABULARY)
    assert not bad, bad


def test_FR_011_emitted_roles_are_in_vocabulary(observations):
    bad = {r["strain_role"] for r in observations} - set(strains.STRAIN_ROLES)
    assert not bad, bad


def test_FR_008_raw_verdict_populated_where_the_source_had_one(observations):
    withv = [r for r in observations if r["raw_verdict"]]
    assert len(withv) / len(observations) > 0.9


def test_FR_012_matrix_excludes_uncalled_rows(observations, long_strain):
    called = {(r["organism_name"], r["strain_id"], r["plate_id"], r["well"])
              for r in observations if r["call"]}
    view = {(r["organism_name"], r["strain_id"], r["plate_id"], r["well"])
            for r in long_strain}
    assert called == view


def test_FR_012_differential_rows_never_reach_the_matrix(observations, long_strain):
    diff = [r for r in observations if r["readout_class"] == "differential"]
    assert diff, "expected differential rows to exist in the grain"
    assert all(not r["call"] for r in diff)


def test_FR_012_matrix_is_strain_keyed():
    with open(paths.MATRIX_STRAIN, encoding=paths.ENC) as fh:
        header = next(csv.reader(fh))
    assert header[:3] == ["organism_name", "strain_id", "strain_role"]


def test_FR_013_species_view_is_separate_and_labelled_lossy():
    assert "LOSSY" in os.path.basename(paths.MATRIX_SPECIES_LOSSY)
    with open(paths.MATRIX_SPECIES_LOSSY, encoding=paths.ENC) as fh:
        rows = list(csv.DictReader(fh))
    assert rows
    assert "n_strains" in rows[0] and "conflict" in rows[0]
    assert all("ADR-009" in r["_warning"] for r in rows)


def test_ADR_009_strain_view_beats_species_view():
    """The measurement that justified making strain the key.

    Strain-level should carry no conflicts on this data while species-level
    carries roughly a third -- if that ever inverts, ADR-009 needs revisiting.
    """
    with open(paths.MATRIX_LONG_STRAIN, encoding=paths.ENC) as fh:
        strain_rows = list(csv.DictReader(fh))
    with open(paths.MATRIX_SPECIES_LOSSY, encoding=paths.ENC) as fh:
        species_rows = list(csv.DictReader(fh))
    strain_conflict = sum(1 for r in strain_rows if r["conflict"]) / len(strain_rows)
    species_conflict = sum(1 for r in species_rows if r["conflict"]) / len(species_rows)
    assert strain_conflict == 0.0
    assert species_conflict > 0.30
    assert len(strain_rows) > len(species_rows)


def test_FR_015_coverage_totals_corpus(coverage):
    with open(paths.PUB_IDS, encoding=paths.ENC) as fh:
        corpus = list(csv.DictReader(fh))
    assert len(coverage) == len(corpus) == 1078
    assert {r["pub_id"] for r in coverage} == {r["pub_id"] for r in corpus}


def test_FR_015_reason_codes_are_closed(coverage):
    """Derived, not hardcoded: spec 003 added two codes, and a second copy of
    the vocabulary in a test is how the two drift apart."""
    allowed = set(routing.REASON_CODES)
    assert {r["reason_code"] for r in coverage} <= allowed


def test_FR_015_extracted_agrees_with_observations(coverage, observations):
    extracted = {r["pub_id"] for r in coverage if r["reason_code"] == "extracted"}
    assert extracted == {r["pub_id"] for r in observations}


def test_FR_016_publications_complete(publications, observations):
    assert len(publications) == 1078
    known = {r["pub_id"] for r in publications}
    assert {r["pub_id"] for r in observations} <= known
    assert all(r["title"] for r in publications)


def test_FR_017_sheet_csv_parity():
    from openpyxl import load_workbook
    from pmcurate import workbook
    wb = load_workbook(paths.WORKBOOK, read_only=True)
    assert wb.sheetnames == [n for n, _ in workbook.SHEETS]
    for name, path in workbook.SHEETS:
        with open(path, encoding=paths.ENC, newline="") as fh:
            want = sum(1 for _ in csv.reader(fh)) - 1
        assert wb[name].max_row - 1 == want, name


def test_CON_004_absent_is_not_negative(observations):
    """No row is synthesised to complete a grid: the emitted count equals the
    measured count, and every well appears at most once per strain per paper."""
    keys = collections.Counter(
        (r["pub_id"], r["organism_name"], r["strain_id"], r["plate_id"], r["well"])
        for r in observations)
    assert max(keys.values()) == 1
    # 2,099 pilot rows in, 2,095 out, 4 explained as unresolved -- nothing added
    assert len(observations) == 2095


def test_no_growth_absent_because_every_table_is_respiration(observations):
    """Not a bug, and worth pinning: every table in scope so far reads colour,
    so every negative is no_color_change. A future OD-based paper will add
    no_growth rows and this test should then be updated, not deleted."""
    readouts = {r["readout_class"] for r in observations}
    assert readouts == {"respiration", "differential"}
    assert not [r for r in observations if r["call"] == "no_growth"]


def test_workbook_is_deterministic():
    """NFR-005 -- rebuilt twice, byte-identical, so the check is meaningful."""
    import hashlib
    from pmcurate import workbook
    before = hashlib.sha256(open(paths.WORKBOOK, "rb").read()).hexdigest()
    workbook.build()
    after = hashlib.sha256(open(paths.WORKBOOK, "rb").read()).hexdigest()
    assert before == after


def test_FR_024_species_view_is_not_a_workbook_sheet():
    """The lossy view must stay out of the workbook, not merely be named LOSSY."""
    import os
    from openpyxl import load_workbook
    from pmcurate import workbook
    wb = load_workbook(paths.WORKBOOK, read_only=True)
    assert "matrix_species_LOSSY" not in wb.sheetnames
    assert not any("species" in n.lower() for n in wb.sheetnames)
    packaged = {os.path.basename(p) for _, p in workbook.SHEETS}
    assert os.path.basename(paths.MATRIX_SPECIES_LOSSY) not in packaged


def test_FR_023_no_empty_call_reaches_the_matrix(long_strain):
    assert long_strain
    assert all(r["call"] or r["conflict"] for r in long_strain)
    assert not [r for r in long_strain if not r["call"] and not r["conflict"]]


# --- spec 002: the review queue and the wild_type backing ------------------

QUEUE_FIELDS = ["organism_name", "strain_verbatim", "proposed_strain_id",
                "n_rows", "pub_ids"]


def test_FR_014_FR_015_queue_exists_with_the_named_columns():
    with open(paths.STRAIN_REVIEW_QUEUE, encoding=paths.ENC) as fh:
        header = next(csv.reader(fh))
    assert header == QUEUE_FIELDS


def test_FR_016_queue_is_header_only_while_everything_is_reviewed():
    """Written even when empty: a missing file and an empty file mean different
    things, and only one of them is 'nothing awaits review'."""
    with open(paths.STRAIN_REVIEW_QUEUE, encoding=paths.ENC, newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert rows == []


def test_FR_017_every_emitted_wild_type_row_is_backed(observations):
    """The deliverable-level statement of ADR-012: no row claims wild type on
    the strength of nothing."""
    registry = strains.load_review_registry(paths.STRAIN_REVIEW)
    unbacked = []
    for r in observations:
        if r["strain_role"] != "wild_type":
            continue
        key = strains.review_key(r["organism_name"], r["strain_verbatim"])
        hit = registry.get(key)
        if (hit and hit["strain_role"] == "wild_type") or \
                strains.has_wild_type_marker(r["strain_verbatim"]):
            continue
        unbacked.append(r["strain_verbatim"])
    assert not unbacked, sorted(set(unbacked))


def test_FR_002_no_row_is_silently_wild_type(observations):
    """Belt and braces: the count of wild_type rows must equal the count that
    can be justified, so a future resolver cannot inflate it."""
    roles = collections.Counter(r["strain_role"] for r in observations)
    assert set(roles) <= set(strains.STRAIN_ROLES)
    assert roles["wild_type"] == 436, roles


# --- spec 003: routing, the OA bar, and the reason vocabulary --------------

ROUTING_FIELDS = ["pub_id", "biolog_record_id", "doi", "pmcid", "in_epmc",
                  "is_open_access", "license", "has_suppl", "route",
                  "route_reason", "route_source"]


def _routing():
    with open(paths.CORPUS_ROUTING, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


def test_FR_001_FR_003_routing_shape(publications):
    rows = _routing()
    with open(paths.CORPUS_ROUTING, encoding=paths.ENC) as fh:
        assert next(csv.reader(fh)) == ROUTING_FIELDS
    assert len(rows) == len(publications)
    ids = [r["pub_id"] for r in rows]
    assert len(set(ids)) == len(ids)


def test_FR_006_routing_never_marks_unentitled_text_fetchable():
    """The bar ADR-015 exists for: 89 papers Europe PMC holds but does not
    declare open access must not be readable by anything downstream."""
    bad = [r["pub_id"] for r in _routing()
           if r["route"] in routing.FETCHABLE_ROUTES
           and not (r["is_open_access"] == "Y" and r["in_epmc"] == "Y")]
    assert not bad, bad


def test_FR_007_review_queue_matches_the_routed_papers():
    with open(paths.OA_REVIEW_QUEUE, encoding=paths.ENC, newline="") as fh:
        queued = {r["pub_id"] for r in csv.DictReader(fh)}
    needed = {r["pub_id"] for r in _routing()
              if r["route"] == routing.OA_REVIEW_NEEDED}
    assert queued == needed
    assert len(needed) == 89, len(needed)


def test_FR_004_every_emitted_route_is_in_the_vocabulary():
    assert {r["route"] for r in _routing()} <= set(routing.ROUTES)


def test_FR_014_route_source_is_recorded():
    sources_seen = {r["route_source"] for r in _routing()}
    assert sources_seen <= {"manifest", "epmc_refresh"}


def test_FR_016_reason_code_follows_from_route(coverage):
    by_pub = {r["pub_id"]: r["route"] for r in _routing()}
    bad = [c["pub_id"] for c in coverage
           if c["reason_code"] != "extracted"
           and c["reason_code"] != routing.ROUTE_TO_REASON[by_pub[c["pub_id"]]]]
    assert not bad, bad[:5]


def test_FR_017_FR_019_reason_vocabulary_is_live_or_declared_reserved(coverage):
    """Phase 1 shipped nine codes of which six could never be emitted, which
    made the vocabulary read like coverage the project did not have. A code is
    now either reachable from a route or reserved, naming its future feature."""
    live = set(routing.LIVE_REASON_CODES)
    emitted = {c["reason_code"] for c in coverage}

    assert emitted <= live, emitted - live
    assert "oa_review_needed" in live and "no_identifier" in live      # FR-017
    assert routing.check_reason_vocabulary()                           # FR-018
    assert set(routing.REASON_CODES) == live | set(routing.RESERVED_REASON_CODES)
    for code, owner in routing.RESERVED_REASON_CODES.items():          # FR-019
        assert owner.strip(), code
        assert code not in emitted, "%s is reserved but was emitted" % code


def test_CON_007_coverage_still_totals_the_corpus(coverage, publications):
    assert len(coverage) == len(publications) == 1078
