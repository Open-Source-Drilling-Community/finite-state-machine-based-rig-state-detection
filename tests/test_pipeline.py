from pathlib import Path
import zipfile

import pandas as pd
import pytest

from rig_state_fsm.example import EXAMPLE_UNITS, example_frame
from rig_state_fsm.runner import classify_frame, prepare_raw
from rig_state_fsm.validation import semantic_checks
from rig_state_fsm.web import analyze


@pytest.fixture(scope="module")
def example_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("example")
    result = analyze({"mode": "example"}, root)
    return root, result


def test_raw_example_runs_all_three_stages(example_run):
    root, result = example_run
    assert result["status"] == "complete"
    assert result["samples"] == 900
    assert result["interval"] == 1
    assert {row["RigState"] for row in result["states"]} == {"Idle", "Drilling Rotate"}
    labels = pd.read_csv(root / "fsm/fsm_labeled_compact_corrected.csv")
    assert all(value == 0 for value in semantic_checks(labels).values())
    with zipfile.ZipFile(root / "reports.zip") as archive:
        assert {
            "stage1/stage1_column_mapping.csv",
            "stage2/stage2_handoff_readiness.csv",
            "fsm/fsm_labeled_compact_corrected.csv",
            "fsm/fsm_UNIFIED_linked_operational_bitrun_dashboard.html",
        } <= set(archive.namelist())


def test_stage2_csv_reproduces_raw_workflow_labels(example_run, tmp_path):
    root, expected = example_run
    csv = (root / "stage2/stage2_processed_fsm_ready.csv").read_text()
    (tmp_path / "input.csv").write_text(csv)
    result = analyze({"mode": "stage2"}, tmp_path)
    assert result["states"] == expected["states"]
    filename = Path("fsm/fsm_labeled_compact_corrected.csv")
    assert (tmp_path / filename).read_bytes() == (root / filename).read_bytes()


def test_quality_gate_keeps_report_for_inspection(tmp_path):
    frame = example_frame().drop(columns="DIFF_PRESSURE_ORIGINAL")
    frame.to_csv(tmp_path / "input.csv", index=False)
    result = analyze({
        "mode": "raw",
        "columns": {column: column for column in frame}, "units": EXAMPLE_UNITS,
    }, tmp_path)
    assert result["status"] == "review"
    assert result["interval"] == 1
    assert result["reports"] == ["qc", "sampling", "manifest"]
    check, = result["checks"]
    assert check["check"] == "FSM valid-row coverage"
    assert check["value"] < 95
    assert (tmp_path / "stage2/stage2_handoff_readiness.csv").is_file()
    assert not (tmp_path / "fsm").exists()


def test_quality_invalid_string_values_create_data_gap(example_run, tmp_path):
    root, _ = example_run
    frame = pd.read_csv(root / "stage2/stage2_processed_fsm_ready.csv")
    flags = pd.Series("true", index=frame.index)
    flags.iloc[300:420] = " false "
    frame["FSM_INPUT_VALID"] = flags
    classify_frame(frame, tmp_path)
    labels = pd.read_csv(tmp_path / "fsm_labeled_compact_corrected.csv")
    assert len(labels) == 78
    assert "Data Gap" in set(labels["RigState"])


def test_all_invalid_samples_are_rejected(example_run, tmp_path):
    root, _ = example_run
    frame = pd.read_csv(root / "stage2/stage2_processed_fsm_ready.csv")
    frame["FSM_INPUT_VALID"] = False
    with pytest.raises(ValueError, match="No rows have both a valid timestamp"):
        classify_frame(frame, tmp_path)


def test_raw_mapping_requires_core_channels(tmp_path):
    with pytest.raises(ValueError, match="Map required channels"):
        prepare_raw(tmp_path / "input.csv", tmp_path, columns={}, units=EXAMPLE_UNITS)


def test_bit_sections_must_not_overlap(tmp_path):
    frame = example_frame()
    columns = {column: column for column in frame}
    with pytest.raises(ValueError, match="must not overlap"):
        prepare_raw(tmp_path / "input.csv", tmp_path, columns=columns, units=EXAMPLE_UNITS,
                    bit_sections=[{"top_depth_ft": 0, "base_depth_ft": 1500, "bit_diameter_in": 12.25},
                                  {"top_depth_ft": 1000, "base_depth_ft": 2000, "bit_diameter_in": 8.5}])


def test_metric_mapping_is_converted_before_classification(tmp_path):
    frame = example_frame().drop(columns=["BIT_DIAMETER_IN"])
    frame["BIT_DEPTH"] /= 3.280839895
    frame["HOLE_DEPTH"] /= 3.280839895
    frame["BLOCK_POSITION"] /= 3.280839895
    frame["ROP_ORIGINAL"] /= 3.280839895
    source = tmp_path / "metric.csv"
    frame.to_csv(source, index=False)
    result = prepare_raw(source, tmp_path / "out", columns={column: column for column in frame},
                         units={**EXAMPLE_UNITS, "Depth unit": "m", "Recorded ROP unit": "mhr"},
                         bit_sections=[{"top_depth_ft": 1000, "base_depth_ft": 1500, "bit_diameter_in": 8.5}])
    assert result["HOLE_DEPTH"].iloc[0] == pytest.approx(1200)
    assert result["ROP_ORIGINAL"].max() == pytest.approx(108)
    assert result["BIT_DIAMETER_IN"].eq(8.5).all()


@pytest.mark.parametrize("csv,error", [
    ("TIMESTAMP,BIT_DEPTH_FSM_FT\n", "no data rows"),
    ("TIMESTAMP,BIT_DEPTH_FSM_FT\n2026-01-01,500\n", "Stage-2 CSV is missing"),
])
def test_invalid_stage2_upload(csv, error, tmp_path):
    (tmp_path / "input.csv").write_text(csv)
    with pytest.raises(ValueError, match=error):
        analyze({"mode": "stage2"}, tmp_path)


@pytest.mark.parametrize("pumping_and_rotating,expected", [(False, "Trip-In"), (True, "Reaming")])
def test_same_downward_movement_changes_state_with_pump_and_rpm(
    example_run, tmp_path, pumping_and_rotating, expected,
):
    root, _ = example_run
    frame = pd.read_csv(root / "stage2/stage2_processed_fsm_ready.csv")
    travel = frame.index.to_numpy() * 0.6
    frame["BIT_DEPTH_FSM_FT"] = 230 + travel
    frame["HOLE_DEPTH_FSM_FT"] = 1200
    frame["BLOCK_POSITION_FSM_FT"] = 85 - travel % 60
    frame["PUMP_OUTPUT_FSM_GPM"] = 360 if pumping_and_rotating else 0
    frame["PUMP_PRESSURE_FSM_PSI"] = 1300 if pumping_and_rotating else 0
    frame["ROTARY_RPM_FSM_INPUT"] = 95 if pumping_and_rotating else 0
    frame["WOB_FSM_KLBF"] = 0
    frame["ROP_FSM_FT_HR"] = 0
    result = classify_frame(frame, tmp_path)
    assert result["state_counts"].iloc[0]["RigState"] == expected
    labels = pd.read_csv(tmp_path / "fsm_labeled_compact_corrected.csv")
    assert all(value == 0 for value in semantic_checks(labels).values())


def test_single_valid_record_is_supported(example_run, tmp_path):
    root, _ = example_run
    frame = pd.read_csv(root / "stage2/stage2_processed_fsm_ready.csv", nrows=1)
    result = classify_frame(frame, tmp_path)
    assert result["state_counts"][["RigState", "Count"]].to_dict("records") == [
        {"RigState": "Idle", "Count": 1},
    ]


def test_raw_date_and_clock_preserve_midnight_transition(tmp_path):
    frame = example_frame()
    times = pd.date_range("2021-07-26 23:58:00", periods=len(frame), freq="s")
    frame["YYYY/MM/DD"] = times.strftime("%Y/%m/%d")
    frame["HH:MM:SS"] = times.strftime("%H:%M:%S")
    frame = frame.drop(columns="TIME")
    source = tmp_path / "raw.csv"
    frame.to_csv(source, index=False)
    columns = {key: key for key in frame if key not in {"YYYY/MM/DD", "HH:MM:SS"}}
    columns["TIME"] = "HH:MM:SS"
    with pytest.raises(ValueError, match="needs a source date"):
        prepare_raw(source, tmp_path / "missing-date", columns=columns, units=EXAMPLE_UNITS)
    columns["DATE"] = "YYYY/MM/DD"
    result = prepare_raw(source, tmp_path / "stage1", columns=columns, units=EXAMPLE_UNITS)
    assert result["TIMESTAMP"].tolist() == times.tolist()


@pytest.mark.parametrize("seconds", [1, 2, 3, 5, 10])
def test_native_sampling_preserves_offset_timestamps(example_run, tmp_path, seconds):
    from rig_state_fsm.engines.stage2 import PreprocessConfig, sort_deduplicate_resample

    root, _ = example_run
    frame = pd.read_csv(root / "stage2/stage2_processed_fsm_ready.csv", nrows=30)
    times = pd.date_range("2021-06-28 00:00:01", periods=len(frame), freq=f"{seconds}s")
    frame["TIMESTAMP"] = times
    processed, _ = sort_deduplicate_resample(frame, PreprocessConfig())
    assert processed["TIMESTAMP"].tolist() == times.tolist()
    assert processed["BIT_DEPTH_FSM_FT"].notna().all()
    result = classify_frame(processed, tmp_path, native_sampling=True)
    assert result["state_counts"]["Count"].sum() == len(times)


def test_weight_on_bit_alone_does_not_turn_circulation_into_drilling(example_run, tmp_path):
    root, _ = example_run
    frame = pd.read_csv(root / "stage2/stage2_processed_fsm_ready.csv", nrows=120)
    frame["HOLE_DEPTH_FSM_FT"] = 2699.7
    frame["BIT_DEPTH_FSM_FT"] = 2697.7
    frame["WOB_FSM_KLBF"] = 5.5
    frame["ROP_FSM_FT_HR"] = 0
    frame["PUMP_OUTPUT_FSM_GPM"] = 497.6
    frame["PUMP_PRESSURE_FSM_PSI"] = 1000
    frame["ROTARY_RPM_FSM_INPUT"] = 20
    result = classify_frame(frame, tmp_path, native_sampling=True)
    assert result["state_counts"]["RigState"].tolist() == ["Rotate + Circulate"]


def test_exploratory_run_keeps_failed_checks_and_excludes_invalid_rows(tmp_path):
    frame = example_frame().drop(columns="DIFF_PRESSURE_ORIGINAL")
    frame.to_csv(tmp_path / "input.csv", index=False)
    result = analyze({
        "mode": "raw",
        "exploratory": True,
        "columns": {column: column for column in frame},
        "units": EXAMPLE_UNITS,
    }, tmp_path)
    assert result["status"] == "exploratory"
    assert "Stage 2 QC flagged" in result["well"]
    assert 0 < result["samples"] < len(frame)
    assert any(check["check"] == "FSM valid-row coverage" for check in result["checks"])
    assert {"qc", "dashboard", "archive"} <= set(result["reports"])


def test_saved_manifest_replays_labels_and_rejects_wrong_input(example_run, tmp_path):
    from rig_state_fsm.replay import replay

    root, _ = example_run
    source = root / "stage2/stage2_processed_fsm_ready.csv"
    original = tmp_path / "original"
    original.mkdir()
    (original / "input.csv").write_bytes(source.read_bytes())
    analyze({"mode": "stage2"}, original)
    manifest = original / "run-manifest.json"
    output = tmp_path / "replay"
    replay(manifest, source, output)
    labels = Path("fsm/fsm_labeled_compact_corrected.csv")
    assert (original / labels).read_bytes() == (output / labels).read_bytes()
    with pytest.raises(ValueError, match="does not match"):
        replay(manifest, manifest, tmp_path / "bad")
