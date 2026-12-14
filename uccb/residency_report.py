"""Extract fixture texture residency from Unreal's ListTextures CSV log blocks."""
import argparse
import csv
import json
from pathlib import Path
import re

MARKER = re.compile(r"UCCB resource diagnostic (start|end): (baseline|memory_saving|restored)\s*$")
ROW = re.compile(r"(?<![0-9,])[0-9]+,[0-9]+,[0-9]+,[^,]+,[0-9]+,[0-9]+,[0-9]+,.*$")


def summarize(lines):
    profile = None
    current = {}
    result = {}
    for line in lines:
        marker = MARKER.search(line)
        if marker:
            phase, mode = marker.groups()
            if phase == "start":
                profile, current = mode, {}
            elif profile == mode:
                result[mode] = dict(textures=list(current.values()),
                                    resident_kib=sum(row["resident_kib"] for row in current.values())
                                    if current else None)
                profile = None
            continue
        if profile is None or "/Game/UCCBResidency/" not in line:
            continue
        row = ROW.search(line)
        if not row:
            continue
        fields = next(csv.reader([row[0]]))
        if len(fields) != 16 or not fields[9].startswith("/Game/UCCBResidency/"):
            continue
        texture = fields[9]
        current[texture] = dict(name=texture, max_size=[int(fields[0]), int(fields[1])],
                                resident_size=[int(fields[4]), int(fields[5])],
                                resident_kib=int(fields[6]), format=fields[7],
                                streaming=fields[10] == "YES", mip_count=int(fields[14]))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unreal_log", type=Path)
    args = parser.parse_args()
    with args.unreal_log.open(encoding="utf-8-sig", errors="replace") as stream:
        print(json.dumps(summarize(stream), indent=2))
