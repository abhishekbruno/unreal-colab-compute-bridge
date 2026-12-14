"""Summarize PresentMon v1 intervals for one operator-identified swap chain."""
import argparse
import csv
import json
from pathlib import Path

from uccb.benchmark import frame_statistics


def summarize_capture(rows, pid, swap_chain):
    intervals = []
    displayed = []
    dropped = 0
    matched = 0
    for row in rows:
        fields = {key.casefold(): value for key, value in row.items() if key is not None}
        if not fields["processid"] or int(fields["processid"]) != pid:
            continue
        if int(fields["swapchainaddress"], 16) != swap_chain:
            continue
        matched += 1
        if matched > 1:
            intervals.append(float(fields["msbetweenpresents"]))
        disposition = fields["dropped"]
        if disposition not in ("0", "1"):
            raise ValueError("PresentMon Dropped column must contain 0 or 1")
        if disposition == "1":
            dropped += 1
        elif matched > 1 and fields.get("msbetweendisplaychange") not in (None, "", "NA", "N/A"):
            value = float(fields["msbetweendisplaychange"])
            if value > 0:
                displayed.append(value)
    return dict(source="PresentMon v1 CSV", pid=pid, swap_chain=hex(swap_chain),
                matched_presents=matched, dropped_presents=dropped,
                presented=frame_statistics(intervals),
                displayed=frame_statistics(displayed) if len(displayed) >= 100 else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--pid", required=True, type=int)
    parser.add_argument("--swap-chain", type=lambda value: int(value, 16), required=True)
    args = parser.parse_args()
    with args.csv_file.open(encoding="utf-8-sig", newline="") as stream:
        print(json.dumps(summarize_capture(csv.DictReader(stream), args.pid, args.swap_chain), indent=2))


if __name__ == "__main__":
    main()
