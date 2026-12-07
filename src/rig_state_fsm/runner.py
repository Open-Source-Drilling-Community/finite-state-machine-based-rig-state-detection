"""File-oriented Python entry points for the three processing stages."""

from __future__ import annotations

import math
import runpy
from pathlib import Path

import pandas as pd

from .channels import RAW_CHANNELS, RAW_UNITS, REQUIRED_CHANNELS
from .engines.stage2 import PreprocessConfig, preprocess_working_dataframe

from .io import read_csv_export

ENGINE_ROOT = Path(__file__).resolve().parent / "engines"
DASHBOARD_FILENAME = "fsm_UNIFIED_linked_operational_bitrun_dashboard.html"


def read_table(input_path: Path) -> pd.DataFrame:
    path = Path(input_path)
    if path.suffix.lower() == ".csv":
        return read_csv_export(path)
    if path.suffix.lower() in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    raise ValueError("Input must be a CSV or Parquet file.")


def prepare_raw(input_path, output_dir, *, columns, units, bit_diameter=None, bit_sections=(), allow_missing_bit_diameter=False):
    """Run Stage 1 on a raw CSV with explicit channel and unit selections."""
    if set(columns) - RAW_CHANNELS.keys() or set(units) - RAW_UNITS.keys():
        raise ValueError("Unrecognized raw channel or unit setting.")
    required = REQUIRED_CHANNELS - ({"TIME"} if columns.get("DATE") else set())
    missing = sorted(key for key in required if not columns.get(key))
    if missing:
        raise ValueError(f"Map required channels: {', '.join(RAW_CHANNELS[key] for key in missing)}.")
    for key, choices in RAW_UNITS.items():
        if units.get(key) not in choices:
            raise ValueError(f"Choose a supported value for {key}.")
    if bit_diameter is not None:
        bit_diameter = float(bit_diameter)
        if not math.isfinite(bit_diameter) or bit_diameter <= 0:
            raise ValueError("Bit diameter must be a positive number in inches.")
    sections = []
    for row in bit_sections:
        try:
            top, base, size = (float(row[key]) for key in (
                "top_depth_ft", "base_depth_ft", "bit_diameter_in",
            ))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Each bit section needs numeric top, base and diameter values.") from exc
        if not all(math.isfinite(value) for value in (top, base, size)) or not (0 <= top < base and size > 0):
            raise ValueError("Each bit section needs 0 ≤ top < base and a positive diameter.")
        sections.append({"top_depth_ft": top, "base_depth_ft": base, "bit_diameter_in": size})
    sections.sort(key=lambda section: section["top_depth_ft"])
    if any(a["base_depth_ft"] > b["top_depth_ft"] for a, b in zip(sections, sections[1:])):
        raise ValueError("Bit sections must not overlap.")
    options = {
        "input": str(Path(input_path).resolve()),
        "output": Path(output_dir),
        "columns": columns,
        "units": units,
        "sections": sections,
        "diameter": bit_diameter,
        "allow_missing_bit_diameter": allow_missing_bit_diameter,
    }
    result = runpy.run_path(str(ENGINE_ROOT / "stage1.py"), init_globals={"stage1_options": options})
    return result["stage1_df"]


def preprocess_frame(frame, output_dir, selection_mode="automatic", html=True):
    """Run Stage 2 and return the processed frame and QC reports."""
    return preprocess_working_dataframe(frame, PreprocessConfig(
        output_dir=Path(output_dir), selection_mode=selection_mode, make_html=html,
    ))


def preprocess(input_path: Path, output_dir: Path, selection_mode: str = "automatic", html: bool = True):
    """Preprocess a Stage-1 CSV or Parquet file and write the Stage-2 reports."""
    frame, reports = preprocess_frame(read_table(input_path), output_dir, selection_mode, html)
    return {"processed_df": frame, "reports": reports}


def classify_frame(frame: pd.DataFrame, output_dir: Path, well_name: str | None = None, *, native_sampling=False):
    """Run Stage 3 with per-call inputs and write the classification artifacts."""
    options = {"processed_df": frame, "fsm_output_dir": Path(output_dir).resolve()}
    if native_sampling:
        options["fsm_resample_rule"] = None
    if well_name:
        options["fsm_well_name"] = well_name
    return runpy.run_path(str(ENGINE_ROOT / "stage3.py"), init_globals=options)


def classify(input_path: Path, output_dir: Path, well_name: str | None = None):
    """Run Stage 3 against a Stage-2-ready CSV or Parquet file."""
    return classify_frame(read_table(input_path), output_dir, well_name)
