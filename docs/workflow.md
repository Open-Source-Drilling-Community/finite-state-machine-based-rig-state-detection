# Rig-state workflow and data reference

The Python package implements the three-stage workflow described in Fidan Ibrahimova’s Texas A&M master’s thesis, *Development of an Open-Source Finite State Machine Model for Automated Classification of Drilling Rig Operational States Using Real-Time Surface Drilling Data*. Chapter 5 summarizes the method and validation approach. This guide describes the behavior and file contracts of the code in this repository.

## Running the browser workbench

Install the project with `python -m pip install -e .`, then run `rig-state-fsm-web`. Open [http://127.0.0.1:8765](http://127.0.0.1:8765). If that port is busy, pass `--port 8766`. Use **Try synthetic example** to check the installation without field data.

| Input type | What to supply | Stages run |
| --- | --- | --- |
| Raw EDR CSV | UTF-8 comma-delimited file, channel mapping, source units and a verified bit program | Stages 1–3 |
| Stage 1 | `stage1_original_and_calculated_parameters.csv` | Stages 2–3 |
| Stage 2 | `stage2_processed_fsm_ready.csv` from a reviewed Stage 2 run | Stage 3 |

For raw data, confirm the suggested mappings against the vendors’ channel definitions. A full timestamp belongs in **Time / timestamp column**. If the export splits date and time, also map **Date column** under **Optional channels**. Choose the native units shown in the source export. For well files with multiple bit sizes, use the mapped bit-size channel or enter each verified depth section. Section ranges include the top and exclude the base. Fill an uncovered interval with a verified single-size fallback only when that size applies.

The workbench processes files in the local Python process and binds to the loopback interface. The browser streams CSV uploads to a temporary file. Processing still needs memory for the working data and disk space for outputs. Use the CLI to combine CSV or ZIP archives or work with Parquet. Download reports before stopping the server. Workbench files are in a temporary directory for the lifetime of the server and are cleaned up on normal shutdown.

### Stage 1 · Channel mapping and derived values

| Channel | Raw mapping key | Canonical Stage 1 units | Role |
| --- | --- | --- | --- |
| Timestamp | `TIME`, optionally `DATE` | Datetime | Orders samples and computes elapsed time |
| Bit depth and hole depth | `BIT_DEPTH`, `HOLE_DEPTH` | ft | Movement, on-bottom evidence and footage |
| Hook load | `HOOK_LOAD` | klbf | Load behavior and calculated WOB |
| Rotary speed and torque | `ROTARY_RPM`, `ROTARY_TORQUE` | rpm, kft·lbf | Rotation behavior and Teale MSE |
| Pump output and standpipe pressure | `PUMP_OUTPUT`, `PUMP_PRESSURE` | gpm, psi | Circulation and calculated differential pressure |
| Block position | `BLOCK_POSITION` | ft | Optional additional movement evidence |
| Recorded WOB, ROP and differential pressure | `WOB_ORIGINAL`, `ROP_ORIGINAL`, `DIFF_PRESSURE_ORIGINAL` | klbf, ft/hr, psi | Compared with derived channels during Stage 2 |
| Bit diameter | `BIT_DIAMETER_IN` | in | MSE area calculation |

Stage 1 removes embedded unit rows, builds the timestamp, sorts samples, and keeps the first row for duplicate timestamps. It retains recorded channels and calculates WOB from a hook-load reference, ROP from depth advance over elapsed time, and differential pressure relative to a pump-pressure reference. Reference conditions in the actual data determine the coverage of these estimates. For example, an export without a usable off-bottom pressure reference may need a recorded differential-pressure channel to pass Stage 2.

The bit program covers measured hole depth. The browser allows classification without a bit program and leaves calculated MSE missing wherever bit size is unavailable. A positive mapped bit-diameter value takes priority when that channel has sufficient coverage. Stage 1 otherwise uses the verified section schedule or explicit fallback. Classical Teale MSE combines axial and rotary terms. The hydraulic variant adds a hydraulic contribution. Low ROP and physically invalid inputs are screened before reporting MSE.

### Stage 2 · Cleaning and quality checks

Stage 2 standardizes channel aliases, parses timestamps, deduplicates and by default infers the sampling interval for resampling. It replaces sentinels, filters out-of-range readings, handles short missing intervals, and checks isolated spikes. It compares recorded and calculated channels before selecting final WOB, ROP, differential pressure, and MSE inputs. Automatic source selection is the default in the workbench. Use the CLI to request original, calculated, or interactive selection.

The FSM handoff report checks timestamp parsing, unit detection, critical residual spikes, logical consistency, and valid-row coverage. The browser stops when a blocking check fails and offers the QC CSV. Select **Classify usable rows if Stage 2 flags the file** for an exploratory run with the same quality checks and their results preserved. The classifier excludes invalid rows. Inspect `stage2_detected_units.json`, the column mapping, coverage, and corresponding QC reports when diagnosing a handoff. The default valid-row coverage threshold is 95%.

Stage 3 reads the canonical columns below. `FSM_INPUT_VALID` acknowledges the quality status for each timestamp. The browser requires that column. The library also supports earlier files that lack it through compatibility mode.

| Stage 2 handoff column | Units |
| --- | --- |
| `TIMESTAMP` | Datetime |
| `BIT_DEPTH_FSM_FT`, `HOLE_DEPTH_FSM_FT` | ft |
| `HOOK_LOAD_FSM_INPUT` | klbf for canonical Stage 1 data |
| `PUMP_OUTPUT_FSM_GPM` | gpm |
| `PUMP_PRESSURE_FSM_PSI` | psi |
| `ROTARY_RPM_FSM_INPUT` | rpm |
| `ROTARY_TORQUE_FSM_KFT_LBF` | kft·lbf |
| `WOB_FSM_KLBF` | klbf |
| `ROP_FSM_FT_HR` | ft/hr |
| `FSM_INPUT_VALID` | Boolean, True/False or 1/0 |

### Stage 3 · Classification and interpretation

Stage 2 infers the sampling interval from the timestamps and aligns its grid to the first observation. The browser classifies at the Stage 2 interval automatically and shows the detected interval with the results. It smooths signals, derives movement and activity indicators, applies deterministic candidate masks, evaluates connection and movement episodes, reconciles movement states with pump and rotation semantics, and smooths eligible short state groups. Refer to `src/rig_state_fsm/engines/stage3.py` and `fsm_thresholds_corrected.csv` for the executed thresholds. The thesis describes the broader transition and persistence methodology. Use the engine and the exported threshold report as the reference for this revision.

| State family | Output labels | Evidence used by the rules |
| --- | --- | --- |
| Drilling | Drilling Rotate, Drilling Slide | Near bottom, advancing and drilling evidence, with rotary speed distinguishing rotate from slide |
| Movement with pumps and rotation | Reaming, Backreaming | Sustained movement direction, pumps and rotation |
| Movement with one active system | Run In + Pump, Pull Up + Pump, Run In + Rotate, Pull Up + Rotate | Movement direction and the active pump or rotary indicator |
| Trips | Trip-In, Trip-Out | Movement direction with pump and rotation inactive |
| Stationary activity | Circulating, Rotate + Circulate, Rotate Only, Idle | Pump and rotary indicators with stationary or low-motion evidence |
| Connections | Connection | Episode timing, near-bottom context, signal drops and stand-pattern evidence |
| Other | Data Gap, Unknown | A detected acquisition or quality discontinuity, or insufficient evidence for another state |

Rows rejected by Stage 2 are excluded before classification. A sufficiently long time jump in the retained samples is marked by the engine as a Data Gap. The labeled file therefore represents classified bins and gap markers, and cannot be joined to the original data by row number. Use timestamps to align with source data and DDR events. The workbench summarizes the percentage of labeled samples. Interval and dashboard duration statistics use their own elapsed-time calculations.

## Selecting an output

| Output | Use |
| --- | --- |
| Labeled CSV | Inspect state and operational indicators by classified timestamp |
| State intervals | Review consecutive state groups and align timestamps with DDR events |
| Stage 2 QC | Diagnose handoff issues before interpreting state labels |
| Unified dashboard | Inspect the state timeline, operational signals, MSE, stands and bit runs |
| All reports ZIP | Preserve stage artifacts for reproducibility, including the downloadable unified dashboard |

Connections and connection-validated stands should be checked against operational records. Review inferred stands and bit runs before using them for performance comparisons. MSE is a reported engineering metric and does not contribute to the state masks.

## Python example

```python
from pathlib import Path

from rig_state_fsm.runner import classify_frame, prepare_raw, preprocess_frame

raw = prepare_raw(
    Path("well.csv"),
    Path("outputs/well/stage1"),
    columns={
        "TIME": "Timestamp", "BIT_DEPTH": "DBTM", "HOLE_DEPTH": "DMEA",
        "HOOK_LOAD": "HKLD", "ROTARY_RPM": "RPMA", "ROTARY_TORQUE": "TQA",
        "PUMP_OUTPUT": "MFIA", "PUMP_PRESSURE": "SPPA",
        "DIFF_PRESSURE_ORIGINAL": "DP", "BIT_DIAMETER_IN": "Bit Size",
    },
    units={
        "Depth unit": "ft", "Hook load / WOB unit": "klbf",
        "Torque unit": "kftlbf", "Flow unit": "gpm", "Pressure unit": "psi",
        "Recorded ROP unit": "fthr", "Mapped bit diameter unit": "in",
        "Recorded MSE unit": "psi",
    },
)
processed, reports = preprocess_frame(raw, Path("outputs/well/stage2"), html=False)
if reports["handoff_readiness"].iloc[-1]["status"] != "READY FOR FSM":
    raise ValueError("Review outputs/well/stage2/stage2_handoff_readiness.csv")
classify_frame(processed, Path("outputs/well/fsm"), well_name="Well A")
```

The file-based `preprocess` and `classify` functions accept CSV and optional Parquet input. Use a distinct output directory for each run. Raw input mappings and units above are illustrative and must match the actual export.

## Validation and reproducibility

Run `python -m pytest -q` after installing `.[test]`. The suite uses synthetic measurements to verify the full workflow, deterministic example counts, CSV round trips, invalid-row behavior, data gaps, bit program and unit handling, and semantic checks. Field validation requires authorized well data and independent DDR or manually reviewed time intervals. Record the Git commit, source hash, sample interval, source units, bit schedule, QC results, and threshold report. Compare per-state and event-level results separately when the reference labels have coarser timestamps than the FSM outputs.

See the [78B-32 pilot validation](forge-validation.md) for a field example using the original export and documented DDR intervals.

### Replay a saved run

The workbench includes a **Run manifest** in the results and the report ZIP. It records the input CSV SHA-256, source fingerprints, Python and dependency versions, channel mapping, units, bit program, exploratory choice, detected interval, and quality findings. The original CSV is a separate input.

From the same software and Python environment, replay a saved run into a new directory:

```bash
python -m rig_state_fsm.replay run-manifest.json original-edr.csv --output outputs/replay
```

Replay verifies the input hash and software fingerprints before running, then checks the result summary and labeled CSV hash against the saved run. The fingerprints cover the default processing and QC rules in the implementation. When comparing wells, keep the implementation fixed, change only the site-specific input settings, and report usable coverage alongside agreement against the site's documented operations.
