"""Strain identity and role: spec 001 TG-04 (ADR-009) and spec 002 (ADR-012/014).

The spec-002 tests are the ones that matter most here: `wild_type` must be a
determination, so a test that asserts it is a *default* -- which this file used
to contain -- was asserting the defect.
"""
from pmcurate import strains


def test_FR_005_strain_role_vocabulary_has_five_values():
    """spec 002 FR-005. `unreviewed` is a role, not a missing value."""
    assert strains.STRAIN_ROLES == ("wild_type", "mutant", "variant_state",
                                    "unspecified", "unreviewed")


def test_FR_011_mutant_detection():
    for s in ("Psi07 phcA mutant", "KT2440 ΔpcaK", "EGDe hly::Tn917",
              "MG1655 lacZ knockout", "strain X gene deletion"):
        assert strains.classify_role(s) == "mutant", s


def test_FR_011_variant_state_detection():
    """White/opaque is a heritable state, not a genotype -- and it is the case
    that motivated strain-level output in the first place."""
    assert strains.classify_role("WO-1 white") == "variant_state"
    assert strains.classify_role("WO-1 opaque") == "variant_state"
    assert strains.classify_role("SA113 small colony variant") == "variant_state"


#: The seven designations ADR-012 probed. Every one came back `wild_type` from
#: the Phase 1 resolver; every one is a mutant or an evolved variant. This
#: fixture is permanent -- it is the regression that closes CF-001.
ADR012_DESIGNATIONS = {
    "KT2440 pcaK-": "mutant",
    "BW25113 rpoS-": "mutant",
    "SC5314 cnaA/cnaA": "mutant",
    "EGDe sigB minus": "mutant",
    "H37Rv Rv0678 SNP": "mutant",
    # judgement calls: a bare allele name and an evolution experiment are not
    # mechanically decidable, so they go to a human rather than to a guess
    "strain 168 trpC2": "unreviewed",
    "MG1655 evolved clone 7": "unreviewed",
}


def test_FR_001_FR_002_adr012_designations_never_return_wild_type():
    """spec 002 FR-001/FR-002 -- the defect CF-001 named, pinned shut."""
    for s in ADR012_DESIGNATIONS:
        assert strains.classify_role(s) != "wild_type", s


def test_FR_004_adr012_notations_resolve_as_specified():
    for s, expected in ADR012_DESIGNATIONS.items():
        assert strains.classify_role(s) == expected, s


def test_FR_003_an_explicit_marker_earns_wild_type():
    """The authors said it, so it is a determination, not a default."""
    for s in ("CFBP2957 WT", "GMI1000 wild-type", "Psi07 wildtype",
              "UW551 parental", "K-12 reference"):
        assert strains.classify_role(s) == "wild_type", s
    assert strains.resolve("CFBP2957 WT", "Ralstonia solanacearum") == (
        "CFBP2957", "wild_type")


def test_FR_002_a_bare_marker_free_designation_is_unreviewed():
    """The heart of ADR-012: no marker means unknown, not wild type."""
    for s in ("H37Rv", "EGDe", "BCG", "EC1118", "ST221_31B", "CFBP2957"):
        assert strains.classify_role(s) == "unreviewed", s


def test_FR_004_notation_rules_do_not_over_match_strain_names():
    """A hyphen in a collection number is not a gene-minus notation. Without
    this, half the Listeria and Salmonella isolates become 'mutant'."""
    for s in ("N11-1515", "N14-0435", "N16-0044", "N2306", "ST221_31B",
              "SK222_32B", "Lm3136", "Cheongdo", "WO-1"):
        assert strains.classify_role(s) != "mutant", s


def test_FR_006_an_unreviewed_designation_still_has_a_usable_id():
    """`unreviewed` withholds the role, not the matrix key."""
    sid, role = strains.resolve("H37Rv", "Mycobacterium tuberculosis")
    assert (sid, role) == ("H37Rv", "unreviewed")


def test_FR_010_blank_strain_never_stays_blank():
    sid, role = strains.resolve("", "Mycobacterium bovis")
    assert sid == "Mycobacterium bovis (strain unspecified)"
    assert role == "unspecified"
    assert sid.strip()


def test_wt_suffix_stripped_so_ids_converge():
    """'Psi07 WT' and a later paper's bare 'Psi07' must be one strain, not two."""
    assert strains.resolve("Psi07 WT", "Ralstonia solanacearum")[0] == "Psi07"
    assert strains.resolve("Psi07", "Ralstonia solanacearum")[0] == "Psi07"
    assert strains.resolve("GMI1000 wild-type", "R. solanacearum")[0] == "GMI1000"


def test_mutant_keeps_the_gene_that_identifies_it():
    sid, role = strains.resolve("Psi07 phcA mutant", "Ralstonia solanacearum")
    assert sid == "Psi07 phcA"
    assert role == "mutant"


def test_variant_state_keeps_the_state_in_the_id():
    """The state IS the identity here -- dropping it would merge two strains
    that disagree on 285 of 759 wells."""
    assert strains.resolve("WO-1 white", "Candida albicans")[0] == "WO-1 white"
    assert strains.resolve("WO-1 opaque", "Candida albicans")[0] == "WO-1 opaque"


def test_state_is_tested_before_mutant():
    """A state misfiled as a mutant would be filtered out of a view it belongs in."""
    assert strains.classify_role("WO-1 white") != "mutant"
