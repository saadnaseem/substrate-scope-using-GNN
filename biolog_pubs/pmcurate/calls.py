"""The call vocabulary, and the one rule that decides a negative's meaning.

A PM well reports tetrazolium dye reduction -- respiration -- not optical
density. So "did not grow" and "never changed colour" are different claims, and
which one a table supports depends on what that table measured (ADR-002).

ADR-010: the readout is a property of the TABLE, declared once in
data/readout_classes.json, never inferred from the row and never defaulted.
Inferring it from the `metric` string looks tempting and is wrong -- PMC8147183
names its metric `growth_rate` while its Methods describe a colour reading.
"""
import json

from . import paths

GROWTH = "growth"
NO_GROWTH = "no_growth"
NO_COLOR_CHANGE = "no_color_change"
WEAK = "weak"
NO_CALL = ""

#: FR-005 -- the closed set. Anything else aborts the build.
CALL_VOCABULARY = (GROWTH, NO_GROWTH, NO_COLOR_CHANGE, WEAK, NO_CALL)

READOUT_CLASSES = ("respiration", "growth", "growth_rate", "differential")

#: FR-006 -- what a *negative* means, per readout. This mapping is the whole
#: point of ADR-010: it is the only place the question is answered.
NEGATIVE_BY_READOUT = {
    "respiration": NO_COLOR_CHANGE,
    "growth": NO_GROWTH,
    "growth_rate": NO_GROWTH,
    "differential": NO_CALL,
}

#: The pilot's three-value vocabulary, which had no way to express the
#: distinction. `negative` is the one that needs the readout to resolve.
_PILOT_DIRECT = {"positive": GROWTH, "weak": WEAK, "not_tested": NO_CALL, "": NO_CALL}


class UndeclaredTable(KeyError):
    """Raised when a table has no readout declaration (FR-007).

    Deliberately fatal. A defaulted call would be a fabricated measurement.
    """


def load_readout_classes(path=None):
    """`{'PMC123|table_1': {...}}`, comment keys stripped."""
    with open(path or paths.READOUT_CLASSES, encoding="utf-8") as fh:
        raw = json.load(fh)
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def table_key(pmcid, evidence_locator):
    """`('PMC8147183', 'table_1!r3c2')` -> `'PMC8147183|table_1'`.

    The locator's `!`-suffixed cell reference is dropped: the readout belongs to
    the table, not the cell.
    """
    return "%s|%s" % (pmcid, str(evidence_locator or "").split("!")[0])


def readout_for(pmcid, evidence_locator, declarations):
    key = table_key(pmcid, evidence_locator)
    if key not in declarations:
        raise UndeclaredTable(
            "no readout_class declared for %s -- add it to %s with an evidence "
            "quote from the paper's Methods. Refusing to default the call "
            "(FR-007)." % (key, paths.READOUT_CLASSES))
    rc = declarations[key]["readout_class"]
    if rc not in READOUT_CLASSES:
        raise ValueError("%s declares unknown readout_class %r" % (key, rc))
    return rc


def negative_call(readout_class):
    """FR-006. The single place a negative acquires its meaning."""
    return NEGATIVE_BY_READOUT[readout_class]


def migrate_pilot_call(pilot_call, readout_class):
    """The pilot's `positive`/`negative`/`weak` -> the four-value vocabulary.

    A `differential` table answers "which genotype did better", so *no* value
    from it becomes a growth call -- positives included. Keeping the positive
    while dropping the negative would be worse than either.
    """
    if readout_class == "differential":
        return NO_CALL
    if pilot_call == "negative":
        return negative_call(readout_class)
    if pilot_call in _PILOT_DIRECT:
        return _PILOT_DIRECT[pilot_call]
    raise ValueError("unmapped pilot call %r" % pilot_call)


def validate_call(value):
    if value not in CALL_VOCABULARY:
        raise ValueError(
            "call %r is outside the vocabulary %s (FR-005)"
            % (value, list(CALL_VOCABULARY)))
    return value
