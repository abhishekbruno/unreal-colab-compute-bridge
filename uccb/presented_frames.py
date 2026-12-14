"""Summarize PresentMon v1 intervals for one operator-identified swap chain."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from uccb.benchmark import frame_statistics


def describe_swap_chains(rows, pid):
    """Inventory observed surfaces without inferring their Unreal viewport identity."""
    chains = {}
    for row in rows:
        fields = {key.casefold(): value for key, value in row.items() if key is not None}
        if fields.get("processid") != str(pid):
            continue
        address = hex(int(fields["swapchainaddress"], 16))
        if address not in chains:
            chains[address] = dict(presents=0, invalid_intervals=0,
                                   modes=Counter(), first_timestamp=fields.get("timeinseconds"))
        chain = chains[address]
        chain["presents"] += 1
        try:
            interval = float(fields["msbetweenpresents"])
        except (TypeError, ValueError):
            interval = 0
        if not 0 < interval < float("inf"):
            chain["invalid_intervals"] += 1
        chain["modes"][fields.get("presentmode") or "Unavailable"] += 1
        chain["last_timestamp"] = fields.get("timeinseconds")
    return chains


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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--swap-chain", type=lambda value: int(value, 16))
    mode.add_argument("--list-chains", action="store_true")
    args = parser.parse_args()
    with args.csv_file.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        result = (describe_swap_chains(rows, args.pid) if args.list_chains
                  else summarize_capture(rows, args.pid, args.swap_chain))
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
