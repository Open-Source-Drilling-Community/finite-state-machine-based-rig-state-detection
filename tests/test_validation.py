import pandas as pd
from rig_state_fsm.validation import semantic_checks

def test_clean_state_semantics():
    df = pd.DataFrame({"RigState": ["Trip In", "Reaming", "Rotary Drilling"],
                       "PUMP_ON": [False, True, True], "RPM_ON": [False, True, True]})
    assert semantic_checks(df) == {"trip_with_pump": 0, "trip_with_rpm": 0,
                                   "ream_without_pump": 0, "ream_without_rpm": 0}

def test_detects_contradiction():
    df = pd.DataFrame({"RigState": ["Trip Out"], "PUMP_ON": [True], "RPM_ON": [False]})
    assert semantic_checks(df)["trip_with_pump"] == 1



def test_text_booleans_do_not_turn_false_into_true():
    frame = pd.DataFrame({"RigState": ["Trip-Out", "Reaming"],
                          "PUMP_ON": [" false ", " TRUE "], "RPM_ON": ["0", "1"]})
    assert all(value == 0 for value in semantic_checks(frame).values())


def test_invalid_boolean_is_reported():
    import pytest

    frame = pd.DataFrame({"RigState": ["Trip-Out"], "PUMP_ON": ["unknown"], "RPM_ON": [False]})
    with pytest.raises(ValueError, match="PUMP_ON"):
        semantic_checks(frame)
