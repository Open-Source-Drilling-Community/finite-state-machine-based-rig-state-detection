from pathlib import Path
import pandas as pd
from rig_state_fsm.io import combine_csvs

def test_combine_sorts_and_deduplicates(tmp_path: Path):
    pd.DataFrame({"ts": ["2024-01-01 00:00:01", "2024-01-01 00:00:02"], "x": [1, 2]}).to_csv(tmp_path/"a.csv", index=False)
    pd.DataFrame({"ts": ["2024-01-01 00:00:02", "2024-01-01 00:00:03"], "x": [20, 3]}).to_csv(tmp_path/"b.csv", index=False)
    report = combine_csvs([tmp_path/"b.csv", tmp_path/"a.csv"], tmp_path/"out.csv", "ts")
    out = pd.read_csv(tmp_path/"out.csv")
    assert out["x"].tolist() == [1, 2, 3]
    assert report["duplicate_timestamps_removed"] == 1



def test_zip_preserves_source_columns_and_counts_bad_timestamps(tmp_path):
    from zipfile import ZipFile

    source = tmp_path / "input.zip"
    with ZipFile(source, "w") as archive:
        archive.writestr("b.csv", "ts,__timestamp\n2024-01-01T00:00:00Z,last\n")
        archive.writestr("a.csv", "ts,__timestamp\n2024-01-01 00:00:00,first\nbad,ignored\n")
        archive.writestr("__MACOSX/noise.csv", "ignored")
    output = tmp_path / "result.csv"
    report = combine_csvs([source], output, "ts", chunksize=1)
    assert report == {"sources": 2, "rows_read": 3, "invalid_timestamps": 1,
                      "duplicate_timestamps_removed": 1, "rows_written": 1}
    assert pd.read_csv(output)["__timestamp"].tolist() == ["last"]
