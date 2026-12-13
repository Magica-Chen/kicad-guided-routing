#!/usr/bin/env python3
"""Compare a saved KiCad board with an aligned KiCad readback. JSON on stdout."""

import argparse
import json
import sys
from collections import Counter
from itertools import chain
from pathlib import Path

from compare_layout import read_board, snapshot_board, xy


# All point coordinates in the existing layout helper are mm. Keep physical
# dimensions in KiCad's integer nm here, including mask margins and drills.
def land(p, pad, layer, incomplete):
    shape = pad.GetShape(layer)
    details = ()
    if shape == p.PAD_SHAPE_CHAMFERED_RECT:
        details = (pad.GetChamferPositions(layer), pad.GetChamferRectRatio(layer),
                   pad.GetRoundRectRadiusRatio(layer))
    elif shape == p.PAD_SHAPE_ROUNDRECT:
        details = (pad.GetRoundRectRadiusRatio(layer),)
    elif shape == p.PAD_SHAPE_TRAPEZOID:
        details = tuple(pad.GetDelta(layer))
    elif shape not in (p.PAD_SHAPE_CIRCLE, p.PAD_SHAPE_OVAL, p.PAD_SHAPE_RECTANGLE):
        incomplete.add("Unsupported or custom pad shape. Inspect its primitives separately.")
    return (p.LayerName(layer), int(shape), tuple(pad.GetSize(layer)),
            tuple(pad.GetOffset(layer)), details)


def items(p, board, incomplete):
    records, _ = snapshot_board(board, True)
    records["Named nets"] = Counter(str(n) for n in board.GetNetsByName().keys() if str(n))
    layers = list(board.GetEnabledLayers().CuStack())
    pads, mask, paste, tenting = Counter(), Counter(), Counter(), Counter()
    for fp in board.GetFootprints():
        for q in fp.Pads():
            key = (fp.GetReference(), q.GetNumber(), q.GetNetname(), xy(q.GetPosition()))
            lands = tuple(land(p, q, l, incomplete) for l in layers if q.IsOnLayer(l))
            drill = (int(q.GetDrillShape()), tuple(q.GetDrillSize()),
                     q.GetPrimaryDrillStartLayer(), q.GetPrimaryDrillEndLayer())
            if any(q.GetSecondaryDrillSize()) or any(q.GetTertiaryDrillSize()):
                incomplete.add("Inspect secondary and tertiary drills separately.")
            pads[key + (int(q.GetAttribute()), drill, round(q.GetOrientation().AsDegrees() % 360, 8),
                        lands, tuple(q.GetLayerSet().Seq()))] += 1
            # Preserve absent mask/paste apertures, which differ from zero expansion.
            mask[key + tuple(q.GetSolderMaskExpansion(l) if q.IsOnLayer(l) else None
                             for l in (p.F_Mask, p.B_Mask))] += 1
            paste[key + tuple(tuple(q.GetSolderPasteMargin(l)) if q.IsOnLayer(l) else None
                              for l in (p.F_Paste, p.B_Paste))] += 1
    coverage = Counter()
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            top, bottom = t.IsTented(p.F_Mask), t.IsTented(p.B_Mask)
            tenting[(t.GetNetname(), xy(t.GetPosition()), top, bottom)] += 1
            coverage[("none", "front", "back", "both")[top + 2 * bottom]] += 1
    records.update({
        "Pad geometry": pads, "Pad mask expansion": mask, "Pad paste margin": paste,
        "Board thickness": Counter([board.GetDesignSettings().GetBoardThickness()]),
        "Board mask expansion": Counter([board.GetDesignSettings().m_SolderMaskExpansion]),
        "Via tenting": tenting,
    })
    return records, coverage


def regions(p, board, incomplete):
    outline = p.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outline, False) or outline.IsEmpty():
        incomplete.add("Cannot establish a closed board outline without inferring edges.")
    result = {("board", "", ""): outline}

    def union(key, shape):
        if key not in result:
            result[key] = p.SHAPE_POLY_SET()
        result[key].BooleanAdd(shape)

    # Rule areas may be split by face, restriction, or by footprint ownership.
    local = (z for fp in board.GetFootprints() for z in fp.Zones())
    for z in chain(board.Zones(), local):
        for layer in z.GetLayerSet().CuStack():
            side = p.LayerName(layer)
            if z.GetIsRuleArea():
                for name in ("Tracks", "Vias", "Pads", "ZoneFills", "Footprints"):
                    if getattr(z, "GetDoNotAllow" + name)():
                        union(("keepout", side, name), z.Outline())
            else:
                net = z.GetNetname()
                union(("zone", side, net), z.Outline())
                fill = z.GetFilledPolysList(layer)
                if not z.IsFilled() or z.NeedRefill() or fill is None or fill.IsEmpty():
                    incomplete.add(f"Missing, stale or empty saved fill on {side} for {net!r}.")
                else:
                    union(("fill", side, net), fill)
    return result


def difference(left, right, limit):
    removed, added = left - right, right - left
    # Bag semantics matter for duplicate numbers, coincident pads and vias.
    def examples(bag):
        return [{"record": k, "count": v} for k, v in sorted(
            bag.items(), key=lambda item: repr(item[0]))[:limit]]

    return {"before": sum(left.values()), "after": sum(right.values()),
            "removed": sum(removed.values()), "added": sum(added.values()),
            "removed_examples": examples(removed), "added_examples": examples(added)}


def compare(p, before, after, limit):
    incomplete = set()
    (a, coverage_a), (b, coverage_b) = [items(p, board, incomplete) for board in (before, after)]
    objects = {k: difference(a[k], b[k], limit) for k in a}
    changed = any(x["removed"] or x["added"] for x in objects.values())
    first, second = [regions(p, board, incomplete) for board in (before, after)]
    areas = []
    for key in sorted(first.keys() | second.keys()):
        x = first.get(key, p.SHAPE_POLY_SET())
        y = second.get(key, p.SHAPE_POLY_SET())
        delta = p.SHAPE_POLY_SET()
        delta.BooleanXor(x, y)
        changed |= key not in first or key not in second or not delta.IsEmpty()
        entry = {"kind": key[0], "layer": key[1], "net_or_restriction": key[2],
                 "before_mm2": x.Area() / 1e12, "after_mm2": y.Area() / 1e12,
                 "xor_mm2": delta.Area() / 1e12}
        if key[0] == "fill":
            # Use the source restrictions for both measurements. A lost keepout
            # cannot produce a DRC error on the readback that no longer has it.
            excluded = first.get(("keepout", key[1], "ZoneFills"))
            for name, fill in (("before", x), ("after", y)):
                overlap = p.SHAPE_POLY_SET()
                if excluded is not None:
                    overlap.BooleanIntersection(excluded, fill)
                entry[name + "_in_source_keepouts_mm2"] = overlap.Area() / 1e12
        areas.append(entry)
    return {"kicad": p.GetBuildVersion(), "different": changed, "incomplete": sorted(incomplete),
            "tenting_counts": {"before": coverage_a, "after": coverage_b},
            "objects": objects, "regions": areas}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("readback", type=Path)
    parser.add_argument("--samples", type=int, default=3, help="examples per added or removed group")
    args = parser.parse_args()
    if args.samples < 0:
        parser.error("--samples must be nonnegative")
    try:
        import pcbnew
        report = compare(pcbnew, read_board(args.source), read_board(args.readback), args.samples)
    except (ImportError, OSError, RuntimeError, ValueError, AttributeError, TypeError) as exc:
        print(f"Cannot compare boards with KiCad 10 pcbnew. {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 2 if report["incomplete"] else int(report["different"])


if __name__ == "__main__":
    sys.exit(main())
