"""Strain identity and role -- load-bearing, because strain is the matrix key.

ADR-009 made `(organism_name, strain_id, plate_id, well)` the key on measured
evidence: collapsing the pilot to species turns 33.7% of cells into `conflicted`
and discards 56% of the rows, because strains of one species genuinely differ.
C. albicans WO-1 white and opaque disagree on 285 of 759 wells -- that is the
published phenotypic switch, not noise.

Three consequences handled here:
  * a blank strain must never stay blank, or the key is broken (FR-010 of 001);
  * a knockout is not a species capability, so `strain_role` keeps mutants
    filterable rather than silently mixed in with wild types;
  * `wild_type` is EARNED, never defaulted (ADR-012/ADR-014, spec 002). A
    designation matching no rule resolves to `unreviewed` and goes to
    out/strain_review_queue.csv. Unrecognised is not wild type, for the same
    reason that absent is not negative.

Order of determination (spec 002 § 8):

    blank            -> unspecified
    registry entry   -> whatever the human recorded          (FR-008)
    variant state    -> variant_state
    mutant notation  -> mutant                               (FR-004)
    wild-type marker -> wild_type                            (FR-003)
    otherwise        -> unreviewed                           (FR-002)

The registry outranks the rules so that a misfiring rule can be corrected in a
versioned data file rather than in code -- the same seam as
data/readout_classes.json (ADR-010) and data/pm_errata_biolog_pubs.csv.

The rules are an ordered, testable list rather than one big regex. They are
written against the pilot's 25 strain strings plus ADR-012's seven probes, and
re-tested at scale in roadmap 2.5 -- an unmatched string there is a signal, not
a failure.
"""
import csv
import os
import re

WILD_TYPE = "wild_type"
MUTANT = "mutant"
VARIANT_STATE = "variant_state"
UNSPECIFIED = "unspecified"
#: ADR-014. Not "probably wild type" -- role unknown, pending a human.
UNREVIEWED = "unreviewed"

STRAIN_ROLES = (WILD_TYPE, MUTANT, VARIANT_STATE, UNSPECIFIED, UNREVIEWED)

#: Heritable phenotypic states, not genotypes. C. albicans white/opaque is the
#: motivating case; the others are the usual suspects in the PM literature.
_STATE_WORDS = (
    "white", "opaque", "grey", "gray", "smooth", "rough", "mucoid",
    "small colony variant", "scv", "filamentous", "yeast form", "hyphal",
)

#: Markers that the designation names a genetic modification. The last four
#: were added by spec 002 FR-004 for the notations ADR-012 probed:
#:   'KT2440 pcaK-'     trailing gene-minus
#:   'EGDe sigB minus'  the word spelled out
#:   'SC5314 cnaA/cnaA' homozygous diploid deletion
#:   'H37Rv Rv0678 SNP' a point mutation
#: The gene-minus pattern requires a lowercase-led gene-like token so that
#: strain names such as 'N11-1515' and 'ST221_31B' are not caught by it.
_MUTANT_PATTERNS = (
    r"\bmutant\b", r"\bknock[- ]?out\b", r"\bKO\b", r"\bdeletion\b",
    r"\bnull\b", r"\bdisrupt", r"::", r"[ΔΔ∆]", r"\bdelta[A-Za-z]",
    r"\btransposon\b", r"\bcomplement", r"\boverexpress",
    r"(?<![A-Za-z0-9])[a-z]{2,4}[A-Z0-9]?-(?![A-Za-z0-9])",
    r"(?<![A-Za-z0-9])[a-z]{2,4}[A-Z0-9]?\s+minus\b",
    r"(?<![A-Za-z0-9])([a-z]{2,4}[A-Z0-9]?)/\1(?![A-Za-z0-9])",
    r"\bSNP\b", r"\bpoint mutation\b",
)

#: An explicit wild-type claim by the authors -- a determination, not a default
#: (FR-003). Stripped from the id as well, so that 'Psi07 WT' and a later
#: paper's bare 'Psi07' resolve to the same strain instead of two.
_WT_WORDS = r"(WT|wild[- ]?type|wildtype|parent(al)?|reference)"
_WT_MARKER = re.compile(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % _WT_WORDS, re.I)
_WT_SUFFIX = re.compile(r"[\s,;(]*\b%s\b[\s)]*$" % _WT_WORDS, re.I)

#: The columns of data/strain_review.csv (FR-007). `strain_id` may be blank,
#: meaning "use the normaliser's value".
REVIEW_FIELDS = ("organism_name", "strain_verbatim", "strain_id", "strain_role",
                 "reviewed_by", "reviewed_on", "reason")
_REQUIRED_REVIEW_FIELDS = ("reviewed_by", "reviewed_on", "reason")


class RegistryError(ValueError):
    """A malformed review registry. Always fatal: a half-recorded review is
    indistinguishable from an unrecorded one, and guessing which is which is
    the exact failure this feature exists to remove."""


def _squash(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def review_key(organism_name, strain_verbatim):
    """FR-007. Case-sensitive on the designation, because strain names are:
    'EGDe' and 'egde' are not interchangeable, and a silent case-fold would
    merge two strains. The near-miss is WARNed by the audit (FR-020)."""
    return (_squash(organism_name), _squash(strain_verbatim))


def load_review_registry(path):
    """-> {(organism_name, strain_verbatim): row}. Aborts, never tolerates.

    FR-010 a row missing reviewer, date or reason is not a review.
    FR-011 a role outside the vocabulary is a typo, not a new category.
    FR-012 two rows for one designation means the file disagrees with itself.
    FR-013 an absent registry means nothing has been reviewed -- which is not
           the same as everything being fine.
    """
    if not os.path.exists(path):
        raise RegistryError(
            "strain review registry is absent: %s -- `wild_type` cannot be "
            "earned without it (FR-013)" % path)

    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    registry = {}
    for i, row in enumerate(rows, start=2):          # 2 = first data line
        key = review_key(row.get("organism_name"), row.get("strain_verbatim"))
        if not key[0] or not key[1]:
            raise RegistryError(
                "%s line %d: organism_name and strain_verbatim are the key and "
                "neither may be blank" % (path, i))

        missing = [f for f in _REQUIRED_REVIEW_FIELDS if not _squash(row.get(f))]
        if missing:
            raise RegistryError(
                "%s line %d (%s / %s): reviewed row missing %s -- an unexplained "
                "determination is not a review (FR-010)"
                % (path, i, key[0], key[1], ", ".join(missing)))

        role = _squash(row.get("strain_role"))
        if role not in STRAIN_ROLES:
            raise RegistryError(
                "%s line %d (%s / %s): strain_role %r not in %s (FR-011)"
                % (path, i, key[0], key[1], role, list(STRAIN_ROLES)))

        if key in registry:
            raise RegistryError(
                "%s line %d: duplicate key (%s / %s) -- the registry disagrees "
                "with itself (FR-012)" % (path, i, key[0], key[1]))

        registry[key] = {
            "organism_name": key[0],
            "strain_verbatim": key[1],
            "strain_id": _squash(row.get("strain_id")),
            "strain_role": role,
            "reviewed_by": _squash(row.get("reviewed_by")),
            "reviewed_on": _squash(row.get("reviewed_on")),
            "reason": str(row.get("reason") or "").strip(),
        }
    return registry


def has_wild_type_marker(strain_verbatim):
    """FR-003. True when the authors themselves said wild type."""
    return bool(_WT_MARKER.search(_squash(strain_verbatim)))


def classify_role(strain_verbatim, organism_name="", registry=None):
    """The ordered determination. Returns UNREVIEWED rather than guessing.

    State is tested before mutant because 'WO-1 white' names no gene, and a
    variant state misfiled as a mutant would be filtered out of a default view
    it belongs in.
    """
    s = _squash(strain_verbatim)
    if not s:
        return UNSPECIFIED

    if registry:
        hit = registry.get(review_key(organism_name, s))
        if hit:
            return hit["strain_role"]                    # FR-008: the human wins

    low = s.lower()
    if any(w in low for w in _STATE_WORDS):
        return VARIANT_STATE
    if any(re.search(p, s, re.I) for p in _MUTANT_PATTERNS):
        return MUTANT
    if has_wild_type_marker(s):
        return WILD_TYPE
    return UNREVIEWED                                    # FR-002


def normalise_strain_id(strain_verbatim, organism_name, role=None, registry=None):
    """A stable, readable strain id. Never blank (FR-010 of spec 001).

    'Psi07 WT'           -> 'Psi07'
    'Psi07 phcA mutant'  -> 'Psi07 phcA'
    'WO-1 white'         -> 'WO-1 white'      (the state IS the identity)
    'H37Rv'              -> 'H37Rv'           (unreviewed, but still a key)
    ''                   -> 'Mycobacterium bovis (strain unspecified)'
    """
    s = _squash(strain_verbatim)
    role = role or classify_role(s, organism_name, registry)

    if role == UNSPECIFIED:
        return "%s (strain unspecified)" % _squash(organism_name)

    if registry:
        hit = registry.get(review_key(organism_name, s))
        if hit and hit["strain_id"]:
            return hit["strain_id"]

    s = _WT_SUFFIX.sub("", s).strip()

    if role == MUTANT:
        # drop the bare word 'mutant' but keep the gene that identifies it:
        # 'Psi07 phcA mutant' -> 'Psi07 phcA'
        s = re.sub(r"\s*\b(mutant|knock[- ]?out|strain)\b", "", s, flags=re.I)
        s = _squash(s)

    return s or "%s (strain unspecified)" % _squash(organism_name)


def resolve(strain_verbatim, organism_name, registry=None):
    """-> (strain_id, strain_role).

    `registry=None` is the degenerate case, not a flag: it means "no review has
    been recorded", so every unmatched designation comes back UNREVIEWED. It
    exists so the rules stay unit-testable without touching a file.
    """
    role = classify_role(strain_verbatim, organism_name, registry)
    return (normalise_strain_id(strain_verbatim, organism_name, role, registry),
            role)
