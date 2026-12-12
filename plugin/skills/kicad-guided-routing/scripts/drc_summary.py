#!/usr/bin/env python3
"""Read KiCad DRC JSON reports and summarize findings and reporting coverage."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


SECTIONS = (
    ("violations", "Rule violations"),
    ("unconnected_items", "Unconnected items"),
    ("schematic_parity", "Schematic parity entries"),
)
SEVERITIES = {"error", "warning", "exclusion"}


def summarize(path, require_all):
    with path.open(encoding="utf-8-sig") as stream:
        report = json.load(stream)
    if not isinstance(report, dict) or not isinstance(report.get("source"), str):
        raise ValueError("expected a KiCad DRC JSON report with a board source")

    print(f"{path}  |  {report['source']}  |  KiCad {report.get('kicad_version', 'unspecified')}")
    coverage = report.get("included_severities")
    if coverage is not None and (
        not isinstance(coverage, list) or any(level not in SEVERITIES for level in coverage)
    ):
        raise ValueError("invalid included_severities")
    print("  Included severities  ", "not recorded" if coverage is None else ", ".join(coverage))

    active = 0
    for field, label in SECTIONS:
        entries = report.get(field)
        if not isinstance(entries, list):
            raise ValueError(f"expected an array for {field}")
        counts = Counter()
        types = Counter()
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                raise ValueError(f"invalid finding in {field}")
            severity = item.get("severity")
            excluded = item.get("excluded", False)
            if severity not in SEVERITIES or not isinstance(excluded, bool):
                raise ValueError(f"invalid severity or exclusion in {field}")
            group = "exclusion" if excluded else severity
            counts[group] += 1
            types[(group, item["type"])] += 1
        active += counts["error"] + counts["warning"]
        print(
            f"  {label:<25} errors {counts['error']}, "
            f"warnings {counts['warning']}, exclusions {counts['exclusion']}"
        )
        for (group, kind), count in types.most_common():
            print(f"    {group:<10} {kind}  {count}")

    ignored = report.get("ignored_checks")
    if ignored is None:
        print("  Ignored checks         not recorded")
    else:
        if not isinstance(ignored, list) or any(
            not isinstance(entry, dict) or not isinstance(entry.get("key"), str)
            for entry in ignored
        ):
            raise ValueError("invalid ignored_checks")
        print("  Ignored checks        ", ", ".join(entry["key"] for entry in ignored) or "none")

    if require_all and set(coverage or ()) != SEVERITIES:
        print(f"{path}: full severity coverage unverified", file=sys.stderr)
        return 2
    return int(active > 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+", help="saved KiCad DRC JSON reports")
    parser.add_argument(
        "--require-all", action="store_true",
        help="return exit code 2 if coverage of errors, warnings and exclusions is unverified",
    )
    args = parser.parse_args()
    result = 0
    for path in args.reports:
        try:
            status = summarize(path, args.require_all)
        except (OSError, ValueError, TypeError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            status = 2
        result = max(result, status)
    return result


if __name__ == "__main__":
    sys.exit(main())
