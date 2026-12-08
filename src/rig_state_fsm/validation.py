from __future__ import annotations
import pandas as pd

MOVEMENT = {"Trip In", "Trip Out", "Trip-In", "Trip-Out"}
REAM = {"Reaming", "Backreaming"}


def parse_boolean_flags(series: pd.Series, *, allow_missing: bool = False) -> pd.Series:
    """Interpret CSV booleans explicitly, including case and whitespace."""
    values = series.astype("string").str.strip().str.lower()
    flags = values.map({"true": True, "false": False, "1": True, "0": False,
                        "1.0": True, "0.0": False})
    invalid = flags.isna()
    if allow_missing:
        invalid = invalid & series.notna()
    if invalid.any():
        raise ValueError(f"{series.name} has invalid boolean values. Use True/False or 1/0.")
    return flags.eq(True)


def semantic_checks(df: pd.DataFrame) -> dict[str, int]:
    state = df["RigState"].astype(str)
    pump = parse_boolean_flags(df["PUMP_ON"])
    rpm = parse_boolean_flags(df["RPM_ON"])
    return {
        "trip_with_pump": int((state.isin(MOVEMENT) & pump).sum()),
        "trip_with_rpm": int((state.isin(MOVEMENT) & rpm).sum()),
        "ream_without_pump": int((state.isin(REAM) & ~pump).sum()),
        "ream_without_rpm": int((state.isin(REAM) & ~rpm).sum()),
    }
