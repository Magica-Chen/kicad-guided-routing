#!/usr/bin/env python3
"""Compare saved KiCad boards in the same coordinate frame. Both files are read-only."""

import argparse
import sys
from collections import Counter
from pathlib import Path


def mm(nanometres):
    return nanometres / 1_000_000


def xy(point):
    return mm(point.x), mm(point.y)


def read_board(path):
    import pcbnew

    if not path.is_file():
        raise ValueError(f"board file does not exist: {path}")
    board = pcbnew.LoadBoard(str(path.resolve()))
    if board is None:
        raise ValueError(f"KiCad could not load {path}")
    return board


def snapshot_board(board, same_routing, *, integer_nm=False):
    import pcbnew

    # The plan auditor compares native integers. Existing reports use millimetres.
    length = int if integer_nm else mm
    point = tuple if integer_nm else xy
    placements = Counter()
    landings = set()
    named_pad_records = 0
    for footprint in board.GetFootprints():
        ref = footprint.GetReference()
        origin = point(footprint.GetPosition())
        side = pcbnew.LayerName(footprint.GetLayer())
        angle = round(footprint.GetOrientation().AsDegrees(), 8) % 360
        placements[(ref, footprint.GetValue(), origin, side, angle)] += 1
        for pad in footprint.Pads():
            if pad.GetNetname():
                named_pad_records += 1
                landings.add((ref, origin, side, pad.GetNumber(), pad.GetNetname(), point(pad.GetPosition())))

    results = {"Placed footprints": placements, "Named pad locations": Counter(landings)}
    if same_routing:
        layers = list(board.GetEnabledLayers().CuStack())
        results["Copper layer stack"] = Counter([tuple(pcbnew.LayerName(layer) for layer in layers)])
        tracks, arcs, vias = Counter(), Counter(), Counter()
        for item in board.GetTracks():
            kind = item.GetClass()
            net = item.GetNetname()
            if kind == "PCB_VIA":
                span = pcbnew.LayerName(item.TopLayer()), pcbnew.LayerName(item.BottomLayer())
                diameters = tuple(
                    (pcbnew.LayerName(layer), length(item.GetWidth(layer)))
                    for layer in layers if item.IsOnLayer(layer)
                )
                vias[(net, point(item.GetPosition()), span, int(item.GetViaType()),
                      length(item.GetDrillValue()), diameters)] += 1
            elif kind in {"PCB_TRACK", "PCB_ARC"}:
                ends = tuple(sorted((point(item.GetStart()), point(item.GetEnd()))))
                common = (net, pcbnew.LayerName(item.GetLayer()), length(item.GetWidth()), ends)
                if kind == "PCB_ARC":
                    arcs[(*common, point(item.GetMid()))] += 1
                else:
                    tracks[common] += 1
            else:
                raise ValueError(f"unsupported routing item {kind}")
        results.update({"Straight tracks": tracks, "Track arcs": arcs, "Vias": vias})
    return results, named_pad_records


def snapshot(path, same_routing):
    return snapshot_board(read_board(path), same_routing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--same-routing", action="store_true",
                        help="also require matching track, arc and via geometry")
    args = parser.parse_args()
    try:
        before, before_pads = snapshot(args.before, args.same_routing)
        after, after_pads = snapshot(args.after, args.same_routing)
    except ImportError as error:
        print(f"Use Python with KiCad's pcbnew bindings installed. {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, RuntimeError, AttributeError) as error:
        print(f"Could not compare boards. {error}", file=sys.stderr)
        return 2

    print(f"Before  {args.before}\nAfter   {args.after}")
    print(f"Named pad records  {before_pads} -> {after_pads}  (coincident pin records share a landing)")
    changed = False
    for label, original in before.items():
        candidate = after[label]
        removed = original - candidate
        added = candidate - original
        print(f"{label:<21} {sum(original.values())} -> {sum(candidate.values())}"
              f"  |  removed {sum(removed.values())}, added {sum(added.values())}")
        if removed or added:
            changed = True
            for sign, delta in [("-", removed), ("+", added)]:
                for record in sorted(delta)[:3]:
                    print(f"  {sign} {delta[record]} x {record}")
    return int(changed)


if __name__ == "__main__":
    sys.exit(main())
