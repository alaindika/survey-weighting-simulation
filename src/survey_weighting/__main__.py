"""Command-line entry points, without import-time downloads or side effects."""

import argparse
import json
from pathlib import Path

from .data import download_data, load_data
from .experiment import run_experiment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    download = sub.add_parser("download", help="Download and verify the frozen ATUS archive")
    download.add_argument("--destination", default="data/raw")
    run = sub.add_parser("run", help="Run the paired nonresponse experiment")
    run.add_argument("--data", default="data/raw/atussum_2024.dat")
    run.add_argument("--config", default="configs/main.json")
    run.add_argument("--output", default="reports")
    report = sub.add_parser("report", help="Create charts and a results note")
    report.add_argument("--input", default="reports")
    args = parser.parse_args()
    if args.command == "download":
        print(download_data(args.destination))
    elif args.command == "run":
        config = json.loads(Path(args.config).read_text())
        frame, audit = load_data(args.data)
        print(json.dumps(audit, indent=2))
        _, summary = run_experiment(frame, config, args.output, args.data, audit)
        print(summary[["scenario", "method", "outcome", "bias", "rmse", "failures"]].to_string(index=False))
    else:
        from .report import make_report
        make_report(args.input)


if __name__ == "__main__":
    main()

