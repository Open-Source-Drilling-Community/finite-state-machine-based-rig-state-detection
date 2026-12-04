"""Small synthetic EDR example for trying the workflow without field data."""

import numpy as np
import pandas as pd

from .channels import RAW_UNITS

EXAMPLE_UNITS = {key: choices[0] for key, choices in RAW_UNITS.items()}


def example_frame():
    seconds = np.arange(900)
    drilling = (seconds >= 180) & (seconds < 660)
    depth = 1200 + np.clip(seconds - 180, 0, 480) * 0.03
    return pd.DataFrame({
        "TIME": pd.date_range("2026-01-01", periods=len(seconds), freq="s"),
        "BIT_DEPTH": depth,
        "HOLE_DEPTH": depth,
        "HOOK_LOAD": np.where(drilling, 100, 115),
        "BLOCK_POSITION": 85 - (depth - 1200),
        "ROTARY_RPM": np.where(drilling, 95, 0),
        "ROTARY_TORQUE": np.where(drilling, 8, 0),
        "PUMP_OUTPUT": np.where(drilling, 380, 0),
        "PUMP_PRESSURE": np.where(drilling, 1600, 0),
        "DIFF_PRESSURE_ORIGINAL": np.where(drilling, 280, 0),
        "WOB_ORIGINAL": np.where(drilling, 15, 0),
        "ROP_ORIGINAL": np.where(drilling, 108, 0),
        "BIT_DIAMETER_IN": 8.5,
    })
