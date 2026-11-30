"""TG-02 checks: the call vocabulary and the readout rule (ADR-002, ADR-010)."""
import pytest

from pmcurate import calls


def test_FR_005_call_vocabulary_closed():
    assert calls.CALL_VOCABULARY == ("growth", "no_growth", "no_color_change",
                                     "weak", "")
    for good in calls.CALL_VOCABULARY:
        assert calls.validate_call(good) == good
    for bad in ("positive", "negative", "GROWTH", "yes", "1", None):
        with pytest.raises(ValueError):
            calls.validate_call(bad)


def test_FR_006_negative_by_readout():
    assert calls.negative_call("respiration") == "no_color_change"
    assert calls.negative_call("growth") == "no_growth"
    assert calls.negative_call("growth_rate") == "no_growth"
    assert calls.negative_call("differential") == ""


def test_FR_006_mapping_is_total_over_readouts():
    for rc in calls.READOUT_CLASSES:
        assert rc in calls.NEGATIVE_BY_READOUT


def test_FR_007_missing_readout_raises():
    """An undeclared table must abort, never default. This is the guard that
    stops a fabricated measurement entering the table."""
    declarations = calls.load_readout_classes()
    with pytest.raises(calls.UndeclaredTable):
        calls.readout_for("PMC0000000", "table_99", declarations)


def test_FR_007_no_silent_default_on_migration():
    with pytest.raises(KeyError):
        calls.migrate_pilot_call("negative", "not_a_readout_class")


def test_every_pilot_table_is_declared():
    """The six pilot tables, each with an evidence quote justifying its readout."""
    declarations = calls.load_readout_classes()
    expected = {
        "PMC5120136|mbo006163081st1.xlsx": "respiration",
        "PMC6510287|table_3": "respiration",
        "PMC3783153|table_3": "respiration",
        "PMC8147183|table_1": "respiration",
        "PMC10470067|table_4": "differential",
        "PMC5421757|table_3": "differential",
    }
    assert set(declarations) == set(expected)
    for key, readout in expected.items():
        assert declarations[key]["readout_class"] == readout
        assert declarations[key]["evidence"].strip(), "%s has no evidence quote" % key


def test_readout_is_declared_not_inferred_from_metric():
    """PMC8147183's metric is named growth_rate but the paper reads colour.

    Inferring from the metric string would produce no_growth for 62 rows that
    never measured growth -- the concrete reason ADR-010 requires a declaration.
    """
    declarations = calls.load_readout_classes()
    entry = declarations["PMC8147183|table_1"]
    assert entry["metric_expected"] == "growth_rate"
    assert entry["readout_class"] == "respiration"
    assert calls.negative_call(entry["readout_class"]) == "no_color_change"


def test_table_key_drops_the_cell_reference():
    assert calls.table_key("PMC1", "table_1!r3c2") == "PMC1|table_1"
    assert calls.table_key("PMC1", "file.xlsx!Sheet1!B14") == "PMC1|file.xlsx"


def test_differential_discards_positives_too():
    """A differential table cannot answer 'does it grow' in either direction.
    Keeping its positives while dropping its negatives would be worse than both.
    """
    assert calls.migrate_pilot_call("positive", "differential") == ""
    assert calls.migrate_pilot_call("negative", "differential") == ""
    assert calls.migrate_pilot_call("weak", "differential") == ""


def test_pilot_migration_directions():
    assert calls.migrate_pilot_call("positive", "respiration") == "growth"
    assert calls.migrate_pilot_call("negative", "respiration") == "no_color_change"
    assert calls.migrate_pilot_call("negative", "growth") == "no_growth"
    assert calls.migrate_pilot_call("weak", "respiration") == "weak"
    assert calls.migrate_pilot_call("not_tested", "respiration") == ""
