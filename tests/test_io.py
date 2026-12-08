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


def test_csv_export_repairs_only_empty_trailing_fields(tmp_path):
    import pytest
    from rig_state_fsm.io import read_csv_export

    source = tmp_path / "export.csv"
    source.write_text('Date,Time,Note\n2021-01-01,23:59:50,"a,b"\n2021-01-02,00:00:00,second,\n')
    with pytest.warns(UserWarning, match="1 CSV rows"):
        frame = read_csv_export(source)
    assert frame["Note"].tolist() == ["a,b", "second"]
    source.write_text("Date,Time\n2021-01-01,23:59:50\n2021-01-02,00:00:00,extra\n")
    with pytest.raises(ValueError, match="CSV line 3.*Extra fields contain data"):
        read_csv_export(source)
    source.write_text("Date,Time\n2021-01-02,00:00:00,extra\n")
    with pytest.raises(ValueError, match="CSV line 2.*Extra fields contain data"):
        read_csv_export(source)


def test_forge_memo_commas_preserve_timestamp_and_sensor_values(tmp_path):
    import pytest
    from rig_state_fsm.io import read_csv_export

    source = tmp_path / "forge.csv"
    source.write_text(
        'ROP,YYYY/MM/DD,HH:MM:SS,Memos\n'
        '25,2021/06/28,01:38:40,\n'
        '26,2021/06/28,01:38:50,first,second\n'
        '27,2021/06/28,01:39:00,"already,quoted"\n'
    )
    with pytest.warns(UserWarning, match="trailing Memos"):
        frame = read_csv_export(source)
    assert frame["ROP"].tolist() == [25, 26, 27]
    assert frame["HH:MM:SS"].tolist() == ["01:38:40", "01:38:50", "01:39:00"]
    assert frame["Memos"].iloc[1:].tolist() == ["first,second", "already,quoted"]
    source.write_text("ROP,YYYY/MM/DD,HH:MM:SS,Memos\n25,26,2021/06/28,01:38:50,note\n")
    with pytest.raises(ValueError, match="CSV line 2"):
        read_csv_export(source)
