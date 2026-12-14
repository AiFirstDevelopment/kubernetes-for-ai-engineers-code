#!/usr/bin/env python3
"""Add one line to runs/ledger.json: what a run's calls to Claude cost.

    kubectl logs -l app=chatbot --tail=-1 | python3 scripts/ledger.py ch06-ask
    python3 scripts/ledger.py ch01-ask-container --calls 1 --input 304 --output 80 --note "estimated"

Reads the chatbot's log lines ("ask model=... input_tokens=... output_tokens=...") from
standard input, or takes the counts as arguments when the log is gone.
"""
import argparse
import json
import re
import sys
from pathlib import Path

LEDGER = Path(__file__).parent.parent / "runs" / "ledger.json"
MODEL = "claude-haiku-5-5"
USD_PER_MILLION = {"input": 0.10, "output": 0.50}  # Claude Haiku 5.5, prompts up to 100K tokens
CAP_USD = 5.00

parser = argparse.ArgumentParser()
parser.add_argument("run")
parser.add_argument("--calls", type=int)
parser.add_argument("--input", type=int)
parser.add_argument("--output", type=int)
parser.add_argument("--note", default="from the chatbot's log")
args = parser.parse_args()

if args.calls is None:
    lines = re.findall(r"ask model=\S+ input_tokens=(\d+) output_tokens=(\d+)", sys.stdin.read())
    args.calls = len(lines)
    args.input = sum(int(i) for i, _ in lines)
    args.output = sum(int(o) for _, o in lines)

ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"model": MODEL, "cap_usd": CAP_USD, "runs": []}
cost = args.input * USD_PER_MILLION["input"] / 1e6 + args.output * USD_PER_MILLION["output"] / 1e6
ledger["runs"].append(
    {
        "run": args.run,
        "calls": args.calls,
        "input_tokens": args.input,
        "output_tokens": args.output,
        "cost_usd": round(cost, 6),
        "note": args.note,
    }
)
ledger["total_usd"] = round(sum(r["cost_usd"] for r in ledger["runs"]), 6)
LEDGER.write_text(json.dumps(ledger, indent=2) + "\n")
print(f"{args.run}: {args.calls} calls, ${cost:.6f}; total ${ledger['total_usd']:.6f} of ${CAP_USD:.2f}")
