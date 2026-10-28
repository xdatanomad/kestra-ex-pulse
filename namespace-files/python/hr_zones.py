"""Heart-rate zone breakdown for a single workout.

DEMO ONLY: a standalone example script stored in the `pulse` namespace.
It is not used by any Pulse flow and does not touch the demo data.

Usage:
  python hr_zones.py --hr-max 191 --samples 96,118,141,152,155,153,149,120
"""
import argparse

ZONE_BOUNDS = [0.6, 0.7, 0.8, 0.9]  # fraction of max HR: Z1 < 60%, Z2 < 70%, Z3 < 80%, Z4 < 90%, Z5 >= 90%
SAMPLE_SECONDS = 30                 # one heart-rate sample every 30 seconds, like the Pulse watches


def zone_minutes(samples, hr_max):
    zones = {f"z{i}": 0.0 for i in range(1, 6)}
    for hr in samples:
        zone = 1 + sum(hr / hr_max >= bound for bound in ZONE_BOUNDS)
        zones[f"z{zone}"] += SAMPLE_SECONDS / 60
    return zones


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Minutes spent in each heart-rate zone")
    parser.add_argument("--hr-max", type=int, default=191)
    parser.add_argument("--samples", default="96,118,141,152,155,153,149,120",
                        help="comma-separated heart-rate samples (bpm)")
    args = parser.parse_args()

    samples = [int(s) for s in args.samples.split(",")]
    for zone, minutes in zone_minutes(samples, args.hr_max).items():
        print(f"{zone}: {minutes:4.1f} min  {'#' * int(minutes * 4)}")
