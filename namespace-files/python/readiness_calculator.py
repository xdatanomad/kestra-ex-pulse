"""Readiness score calculator, mirroring the formula described in the Pulse README.

DEMO ONLY: a standalone example script stored in the `pulse` namespace.
It is not used by any Pulse flow and does not touch the demo data.

  readiness = 100 - 30 x (last 3 days load / (3 x average daily load of the prior week)), clamped to 0-100

Usage:
  python readiness_calculator.py --last-3-days 34,0,64 --prior-week 38,52,0,61,45,58,40
"""
import argparse


def readiness(last_3_days, prior_week):
    acute = sum(last_3_days)
    baseline = sum(prior_week) / 7
    ratio = acute / max(3 * baseline, 1)
    return max(0, min(100, round(100 - 30 * ratio)))


def label(score):
    return "fresh" if score >= 70 else "moderate fatigue" if score >= 50 else "high fatigue"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compute a Pulse readiness score")
    parser.add_argument("--last-3-days", default="34,0,64", help="daily training load, last 3 days")
    parser.add_argument("--prior-week", default="38,52,0,61,45,58,40", help="daily training load, prior 7 days")
    args = parser.parse_args()

    score = readiness([float(x) for x in args.last_3_days.split(",")],
                      [float(x) for x in args.prior_week.split(",")])
    print(f"readiness: {score}/100 ({label(score)})")
