#!/usr/bin/env python3
"""
CLI entry point: run the server, run one or all scenarios (place calls),
or analyze transcripts to generate a bug report.
"""

import argparse
import os
import sys

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(override=True)
except ImportError:
    pass


def cmd_run(args: argparse.Namespace) -> None:
    """Initiate one or more outbound calls with the given scenario(s)."""
    from bot.caller import initiate_call
    from scenarios.definitions import get_scenario, all_scenario_ids

    base_url = os.environ.get("BASE_URL", "").strip()
    if not base_url:
        print("Error: BASE_URL must be set (e.g. your ngrok URL)", file=sys.stderr)
        sys.exit(1)
    twilio_number = os.environ.get("TWILIO_PHONE_NUMBER", "").strip()
    test_line = os.environ.get("TEST_LINE_NUMBER", "+16156451400").strip()
    if not twilio_number:
        print("Error: TWILIO_PHONE_NUMBER must be set", file=sys.stderr)
        sys.exit(1)

    twiml_url = f"{base_url.rstrip('/')}/twiml"
    scenario_ids = all_scenario_ids() if args.all else [args.scenario]
    for sid in scenario_ids:
        if not get_scenario(sid):
            print(f"Unknown scenario: {sid}", file=sys.stderr)
            continue
        url = f"{twiml_url}?scenario={sid}"
        print(f"Calling {test_line} with scenario={sid} ...")
        try:
            call_sid = initiate_call(to_number=test_line, from_number=twilio_number, twiml_url=url)
            print(f"  Call SID: {call_sid}")
        except Exception as e:
            print(f"  Error: {e}", file=sys.stderr)
        if args.all and len(scenario_ids) > 1:
            import time
            time.sleep(2)


def cmd_analyze(_args: argparse.Namespace) -> None:
    """Run the analyzer on transcripts and write the bug report."""
    from analysis.analyzer import run_analysis
    run_analysis()


def main() -> int:
    parser = argparse.ArgumentParser(description="Voice bot for Pretty Good AI challenge")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Run scenario(s): place call(s) to the test line")
    run_p.add_argument("scenario", nargs="?", default="simple_appointment", help="Scenario id")
    run_p.add_argument("--all", action="store_true", help="Run all scenarios (10+ calls)")
    run_p.set_defaults(func=cmd_run)

    sub.add_parser("analyze", help="Analyze transcripts and generate BUG_REPORT.md").set_defaults(func=cmd_analyze)

    args = parser.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
