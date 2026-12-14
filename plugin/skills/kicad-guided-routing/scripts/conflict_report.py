#!/usr/bin/env python3
"""Extract KiCad DRC findings as JSON. Exit 0 means read successfully, not DRC clean."""

import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

from compare_layout import mm, read_board, xy
from drc_summary import SECTIONS, SEVERITIES


# Use only labelled measurements, never distances inferred from item positions.
CLEARANCE = re.compile(
    r"\b(?:clearance|required)\s+(\d+(?:\.\d+)?)\s*mm\s*;\s*"
    r"actual\s+(-?\d+(?:\.\d+)?)\s*mm\b", re.I,
)
ITEM_LABEL = re.compile(
    r"(?:(?:Track|Arc|Via|Zone|(?:PTH |SMD )?Pad \S+) \[((?:[^\[\]]|\[[^\[\]]+\])+)\]"
    r"|Segment|Polygon)(?: of \S+)?(?: on ([^,\n]+))?(?:, length .+)?", re.I,
)


def measurements(kind, description):
    matches = CLEARANCE.findall(description or "")
    if not (kind == "clearance" or kind.endswith("_clearance")) or len(matches) != 1:
        return None, None, None
    required, actual = map(Decimal, matches[0])
    return float(required), float(actual), float(max(0, required - actual))


def route_index(board):
    """Only unique board UUIDs can identify geometry. Never match nearby points."""
    import pcbnew

    # Canonical layer names match the inspector and plans, even on renamed layers.
    copper = list(board.GetEnabledLayers().CuStack())
    routes = {}
    for item in board.GetTracks():
        uuid = item.m_Uuid.AsString().lower()
        kind = item.GetClass()
        if kind == "PCB_VIA":
            span = [layer for layer in copper if item.IsOnLayer(layer)]
            diameters = {mm(item.GetWidth(layer)) for layer in span}
            layer = None
            geometry = dict(kind="via", center_mm=xy(item.GetPosition()),
                            layers=[pcbnew.LayerName(lid) for lid in span],
                            drill_mm=mm(item.GetDrillValue()),
                            diameter_mm=diameters.pop() if len(diameters) == 1 else None)
        elif kind in ("PCB_TRACK", "PCB_ARC"):
            layer = pcbnew.LayerName(item.GetLayer())
            geometry = dict(kind="track", start_mm=xy(item.GetStart()),
                            end_mm=xy(item.GetEnd()), width_mm=mm(item.GetWidth()))
            if kind == "PCB_ARC":
                geometry.update(kind="arc", mid_mm=xy(item.GetMid()))
        else:
            continue
        routes[uuid] = None if uuid in routes else (item.GetNetname() or None, layer, geometry)
    return routes


def detail(item, routes):
    if not isinstance(item, dict):
        raise ValueError("expected a DRC item object")
    uuid, description, pos = (item.get(key) for key in ("uuid", "description", "pos"))
    if any(value is not None and not isinstance(value, str) for value in (uuid, description)):
        raise ValueError("expected text for item uuid and description")
    if pos is not None and (not isinstance(pos, dict) or any(
        type(pos.get(axis)) not in (int, float) for axis in ("x", "y")
    )):
        raise ValueError("expected numeric x and y in item pos")
    net = layer = geometry = None
    route = routes.get((uuid or "").lower())
    if route:
        net, layer, geometry = route
    elif match := ITEM_LABEL.fullmatch(description or ""):
        net, layer = match.groups()
        if net == "<no net>":
            net = None
        if layer and " - " in layer:
            layer = None  # A via span is not a single layer.
    return dict(uuid=uuid, pos=pos, description=description, net=net, layer=layer, geometry=geometry)


def extract(report, board=None, errors_only=False):
    if not isinstance(report, dict) or not any(key in report for key, _ in SECTIONS):
        raise ValueError("expected a KiCad DRC JSON report")
    routes = route_index(board) if board is not None else {}
    result = {key: report.get(key) for key in (
        "source", "coordinate_units", "included_severities", "ignored_checks",
    )}
    findings = result["findings"] = []
    for section, _ in SECTIONS:
        entries = report.get(section, [])
        if not isinstance(entries, list):
            raise ValueError(f"expected an array for {section}")
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("type"), str):
                raise ValueError(f"invalid finding in {section}")
            severity, excluded = entry.get("severity"), entry.get("excluded", False)
            if severity not in SEVERITIES or not isinstance(excluded, bool):
                raise ValueError(f"invalid severity or exclusion in {section}")
            if errors_only and (excluded or severity != "error"):
                continue
            items = entry.get("items", [])
            if not isinstance(items, list):
                raise ValueError(f"invalid items in {section}")
            kind, description = entry["type"], entry.get("description")
            if description is not None and not isinstance(description, str):
                raise ValueError(f"invalid description in {section}")
            required, actual, deficit = measurements(kind, description)
            findings.append(dict(
                section=section, type=kind, severity=severity, excluded=excluded or severity == "exclusion",
                description=description, required_mm=required, actual_mm=actual, deficit_mm=deficit,
                items=[detail(item, routes) for item in items],
            ))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="saved KiCad DRC JSON report")
    parser.add_argument("--board", type=Path, help="read track, arc and via geometry by UUID (pcbnew)")
    parser.add_argument("--errors-only", action="store_true", help="only non-excluded errors")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        board = read_board(args.board) if args.board else None
        print(json.dumps(extract(report, board, args.errors_only), ensure_ascii=False, allow_nan=False))
    except (ImportError, OSError, ValueError, TypeError, AttributeError, RuntimeError) as error:
        print(f"Cannot extract DRC findings: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
