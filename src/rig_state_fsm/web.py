"""Local browser interface for the rig-state Python library."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tempfile
import traceback
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pandas as pd

from .channels import RAW_CHANNELS, RAW_UNITS, REQUIRED_CHANNELS
from .example import EXAMPLE_UNITS, example_frame
from .replay import MANIFEST, write_manifest
from .runner import DASHBOARD_FILENAME, classify_frame, prepare_raw, preprocess_frame, read_table

TRANSFER_CHUNK_BYTES = 1024 * 1024
MAX_OPTIONS_BYTES = 32 * 1024
STATE_COUNTS = "fsm_state_counts_corrected.csv"
LABELS = "fsm_labeled_compact_corrected.csv"
READY_COLUMNS = {
    "TIMESTAMP", "FSM_INPUT_VALID", "BIT_DEPTH_FSM_FT", "HOLE_DEPTH_FSM_FT",
    "HOOK_LOAD_FSM_INPUT", "PUMP_OUTPUT_FSM_GPM", "PUMP_PRESSURE_FSM_PSI",
    "ROTARY_RPM_FSM_INPUT", "ROTARY_TORQUE_FSM_KFT_LBF",
    "WOB_FSM_KLBF", "ROP_FSM_FT_HR",
}
REPORTS = {
    "dashboard": ("fsm", DASHBOARD_FILENAME, "text/html; charset=utf-8"),
    "labels": ("fsm", LABELS, "text/csv; charset=utf-8"),
    "intervals": ("fsm", "fsm_state_intervals_corrected.csv", "text/csv; charset=utf-8"),
    "qc": ("stage2", "stage2_handoff_readiness.csv", "text/csv; charset=utf-8"),
    "sampling": ("stage2", "stage2_sort_resample_qc.csv", "text/csv; charset=utf-8"),
    "manifest": ("", MANIFEST, "application/json"),
    "archive": ("", "reports.zip", "application/zip"),
}


def analyze(options: dict, run_dir: Path) -> dict:
    mode = options.get("mode")
    if mode not in {"example", "raw", "stage1", "stage2"}:
        raise ValueError("Choose an input type.")
    well = options.get("well") or ("Synthetic example" if mode == "example" else "My well")
    if not isinstance(well, str) or len(well) > 120:
        raise ValueError("Enter a well name up to 120 characters.")

    input_path = run_dir / "input.csv"
    if mode == "example":
        frame = example_frame()
        frame.to_csv(input_path, index=False)
        options = {"units": EXAMPLE_UNITS}
        options["columns"] = {column: column for column in frame.columns}
    elif not input_path.is_file() or not input_path.stat().st_size:
        raise ValueError("Choose a CSV file containing data.")

    if mode in {"raw", "example"}:
        columns = options.get("columns")
        units = options.get("units")
        sections = options.get("sections", [])
        if not isinstance(columns, dict) or not isinstance(units, dict) or not isinstance(sections, list):
            raise ValueError("Provide a channel mapping, units and a list of bit sections.")
        frame = prepare_raw(input_path, run_dir / "stage1", columns=columns, units=units,
                            bit_diameter=options.get("diameter"), bit_sections=sections,
                            allow_missing_bit_diameter=True)
    else:
        frame = read_table(input_path)
    if frame.empty:
        raise ValueError("The CSV contains column headers but no data rows.")

    settings = {"mode": mode, "well": well, "exploratory": options.get("exploratory") is True}
    if mode == "raw":
        settings.update(columns=columns, units=units, sections=sections, diameter=options.get("diameter"))

    interval = None
    failed_checks = []
    if mode == "stage2":
        missing = READY_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"Stage-2 CSV is missing: {', '.join(sorted(missing))}.")
    else:
        frame, reports = preprocess_frame(frame, run_dir / "stage2", html=False)
        observed = reports["sort_resample_qc"].iloc[0]["observed_median_sample_interval_sec"]
        if pd.notna(observed):
            interval = float(observed)
        checks = reports["handoff_readiness"]
        if checks.iloc[-1]["status"] != "READY FOR FSM":
            failed = checks.loc[checks["status"].eq("FAIL"), ["check", "value", "criterion"]]
            failed_checks = failed.to_dict("records")
            if options.get("exploratory") is not True:
                result = {"status": "review", "checks": failed_checks, "interval": interval}
                write_manifest(run_dir, input_path, settings, result)
                return {**result, "reports": ["qc", "sampling", "manifest"]}

    classification_name = f"{well} (exploratory, Stage 2 QC flagged)" if failed_checks else well
    classification = classify_frame(frame, run_dir / "fsm", classification_name, native_sampling=True)
    if mode == "stage2" and len(classification["df"]) > 1:
        interval = float(classification["med_dt"])
    counts = pd.read_csv(run_dir / "fsm" / STATE_COUNTS)
    result = {
        "status": "exploratory" if failed_checks else "complete",
        "well": classification_name, "checks": failed_checks, "samples": int(counts["Count"].sum()),
        "states": counts.to_dict("records"), "interval": interval,
    }
    write_manifest(run_dir, input_path, settings, result)
    with tempfile.TemporaryDirectory() as bundle_dir:
        shutil.copyfile(run_dir / MANIFEST, Path(bundle_dir) / MANIFEST)
        for stage in ("stage1", "stage2", "fsm"):
            if (run_dir / stage).is_dir():
                shutil.copytree(run_dir / stage, Path(bundle_dir) / stage)
        shutil.make_archive(str(run_dir / "reports"), "zip", bundle_dir)
    return {
        **result,
        "reports": [key for key, (stage, name, _) in REPORTS.items() if (run_dir / stage / name).is_file()],
    }



class WorkbenchHandler(BaseHTTPRequestHandler):
    def send_data(self, body, content_type, status=HTTPStatus.OK, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, body, status=HTTPStatus.OK):
        self.send_data(json.dumps(body).encode(), "application/json", status)

    def valid_host(self):
        return self.headers.get("Host") in {
            f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"
        }

    def do_GET(self):
        if not self.valid_host():
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        path = urlsplit(self.path).path
        if path == "/":
            html = files("rig_state_fsm").joinpath("workbench.html").read_bytes()
            self.send_data(html, "text/html; charset=utf-8")
        elif path == "/settings":
            self.send_json({"channels": RAW_CHANNELS, "units": RAW_UNITS, "required": sorted(REQUIRED_CHANNELS)})
        else:
            match = re.fullmatch(r"/runs/([0-9a-f]{32})/([a-z]+)", path)
            if not match or match[2] not in REPORTS:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            stage, name, content_type = REPORTS[match[2]]
            report = self.server.output_root / match[1] / stage / name
            if not report.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            self.send_data(report.read_bytes(), content_type, filename=None if match[2] == "dashboard" else name)

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.valid_host() or (origin and origin != f"http://{self.headers['Host']}"):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.path != "/analyze":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = self.headers.get_content_type()
        if content_type not in {"application/json", "text/csv"}:
            self.send_json({"error": "Send a CSV file or an example request."}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self.send_json({"error": "Choose a nonempty CSV file."}, HTTPStatus.BAD_REQUEST)
            return
        run_dir = self.server.output_root / uuid.uuid4().hex
        run_dir.mkdir()
        try:
            if content_type == "text/csv":
                metadata = self.headers.get("X-FSM-Options", "")
                if len(metadata) > MAX_OPTIONS_BYTES:
                    raise ValueError("Channel and unit settings are too large.")
                options = json.loads(unquote(metadata))
                if not isinstance(options, dict) or options.get("mode") not in {"raw", "stage1", "stage2"}:
                    raise ValueError("Choose a CSV input type.")
                with (run_dir / "input.csv").open("wb") as destination:
                    remaining = length
                    while remaining:
                        chunk = self.rfile.read(min(remaining, TRANSFER_CHUNK_BYTES))
                        if not chunk:
                            raise ValueError("The CSV upload ended early. Choose the file and try again.")
                        destination.write(chunk)
                        remaining -= len(chunk)
            else:
                if length > MAX_OPTIONS_BYTES:
                    raise ValueError("Example request is too large.")
                options = json.loads(self.rfile.read(length))
                if not isinstance(options, dict) or options.get("mode") != "example":
                    raise ValueError("Choose a CSV file or try the synthetic example.")
            result = analyze(options, run_dir)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            shutil.rmtree(run_dir)
            self.send_json({"error": str(exc)}, HTTPStatus.UNPROCESSABLE_ENTITY)
            return
        except Exception:
            shutil.rmtree(run_dir)
            traceback.print_exc()
            self.send_json({"error": "Analysis failed. See the terminal for details."}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        (run_dir / "input.csv").unlink(missing_ok=True)
        self.send_json({**result, "run": run_dir.name})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Open the local rig-state browser workbench.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="rig-fsm-") as output_dir:
        with HTTPServer(("127.0.0.1", args.port), WorkbenchHandler) as server:
            server.output_root = Path(output_dir)
            print(f"Open http://127.0.0.1:{server.server_port} in your browser. Press Ctrl+C to stop.", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
