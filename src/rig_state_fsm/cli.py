from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .engines.stage2 import print_preprocess_summary
from .io import combine_csvs
from .runner import classify, preprocess
from .validation import semantic_checks


def main(argv=None):
    parser = argparse.ArgumentParser(prog="rig-state-fsm")
    sub = parser.add_subparsers(dest="command", required=True)

    combine_parser = sub.add_parser("combine", help="Combine split EDR CSV/ZIP exports")
    combine_parser.add_argument("inputs", nargs="+", type=Path)
    combine_parser.add_argument("--timestamp", required=True)
    combine_parser.add_argument("--output", required=True, type=Path)

    preprocess_parser = sub.add_parser("preprocess", help="Run Stage 2 on a Stage-1 table")
    preprocess_parser.add_argument("input", type=Path)
    preprocess_parser.add_argument("--output-dir", type=Path, default=Path("stage2_outputs"))
    preprocess_parser.add_argument("--selection-mode", choices=["automatic", "original", "calculated", "ask"],
                                   default="automatic")
    preprocess_parser.add_argument("--no-html", action="store_true")

    classify_parser = sub.add_parser("classify", help="Run FSM/dashboard on Stage-2-ready data")
    classify_parser.add_argument("input", type=Path)
    classify_parser.add_argument("--output-dir", type=Path, default=Path("fsm_outputs"))
    classify_parser.add_argument("--well-name", help="Well name shown in dashboard metadata")

    validate_parser = sub.add_parser("validate", help="Run semantic checks on a labeled CSV")
    validate_parser.add_argument("input", type=Path)

    args = parser.parse_args(argv)
    if args.command == "combine":
        print(json.dumps(combine_csvs(args.inputs, args.output, args.timestamp), indent=2))
    elif args.command == "preprocess":
        result = preprocess(args.input, args.output_dir, args.selection_mode, not args.no_html)
        print_preprocess_summary(result["reports"])
    elif args.command == "classify":
        classify(args.input, args.output_dir, args.well_name)
    else:
        result = semantic_checks(pd.read_csv(args.input, low_memory=False))
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if all(value == 0 for value in result.values()) else 2)


if __name__ == "__main__":
    main()
