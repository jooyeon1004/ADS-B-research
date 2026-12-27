"""Reproduce the ADS-B study from a single cumulative snapshot (Python 3.10+)."""
import argparse
import csv
import json
import math
import statistics as st
from datetime import datetime, timedelta, timezone
from pathlib import Path

from charts import draw

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9), "KST")
FIELDS = ("timestamp", "aircraft_count", "accepted", "bad", "signal", "noise")


def extract(stats):
    """Allow-list counters only, never copy aircraft identifiers or coordinates."""
    local = stats["last1min"]["local"]
    return dict(timestamp=stats["now"],
                aircraft_count=stats["aircraft_with_pos"] + stats["aircraft_without_pos"],
                accepted=sum(local["accepted"]), bad=local["bad"],
                signal=local.get("signal"), noise=local.get("noise"))


def normalize(rows):
    unique = {}
    for row in rows:
        clean = {}
        for name in FIELDS:
            value = row[name]
            if name in ("signal", "noise") and value in ("", None):
                clean[name] = None
                continue
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(f"Non-finite {name}")
            if name in ("aircraft_count", "accepted", "bad"):
                if number < 0 or not number.is_integer():
                    raise ValueError(f"Invalid {name}: {number}")
                number = int(number)
            clean[name] = number
        t = clean["timestamp"]
        if t in unique and clean != unique[t]:
            raise ValueError(f"Conflicting rows at {t}")
        unique[t] = clean
    if not unique:
        raise ValueError("No observations")
    return [unique[t] for t in sorted(unique)]


def load(path):
    if path.is_dir():
        files = sorted(p for p in path.rglob("*.json")
                       if p.name == "stats.json" or p.name.startswith("stats_"))
        return normalize(extract(json.loads(p.read_text(encoding="utf-8-sig"))) for p in files)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return normalize(csv.DictReader(f))


def split_sessions(rows, max_gap=120):
    sessions = []
    for row in rows:
        if not sessions or row["timestamp"] - sessions[-1][-1]["timestamp"] > max_gap:
            sessions.append([])
        sessions[-1].append(row)
    return sessions


def clock(row, tz=KST):
    return datetime.fromtimestamp(row["timestamp"], tz)


def pearson(rows):
    if len(rows) < 2:
        return None
    try:
        return st.correlation([r["aircraft_count"] for r in rows], [r["bad"] for r in rows])
    except st.StatisticsError:  # constant input
        return None


def hourly(rows):
    groups = [[] for _ in range(24)]
    for r in rows:
        groups[clock(r).hour].append(r)
    def avg(group, key):
        values = [r[key] for r in group if r[key] is not None]
        return round(st.fmean(values), 6) if values else None
    return [dict(hour_kst=h, n=len(g), mean_aircraft=avg(g, "aircraft_count"),
                 mean_bad=avg(g, "bad"), mean_noise=avg(g, "noise"),
                 mean_signal=avg(g, "signal"), n_signal=sum(r["signal"] is not None for r in g))
            for h, g in enumerate(groups)]


def overview(rows):
    return dict(start_kst=clock(rows[0]).isoformat(), end_kst=clock(rows[-1]).isoformat(),
                n=len(rows), pearson_r=pearson(rows),
                accepted=sum(r["accepted"] for r in rows), bad=sum(r["bad"] for r in rows),
                signal_missing=sum(r["signal"] is None for r in rows),
                mean_noise=st.fmean(r["noise"] for r in rows if r["noise"] is not None)
                if any(r["noise"] is not None for r in rows) else None)


def save_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "observations.csv",
                        help="One CSV snapshot or a directory containing readsb stats*.json")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    rows = load(args.input)
    sessions = split_sessions(rows)
    hours = hourly(rows)
    summary = dict(all=overview(rows), sessions=[overview(g) for g in sessions])
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    if args.input.is_dir():
        save_csv(out / "observations.csv", rows)
    save_csv(out / "hourly_kst.csv", hours)
    report = json.dumps(summary, indent=2, allow_nan=False)
    (out / "summary.json").write_text(report + "\n", encoding="utf-8")
    draw(out, rows, hours, sessions, clock, summary["all"]["pearson_r"])
    print(report)


if __name__ == "__main__":
    main()
