#!/usr/bin/env python3
"""Append only specified F.Cu/B.Cu segments and through vias to a NEW KiCad 10 board.

Coordinates are millimetres (±1000), dimensions (0, 100] mm, all exact to 1 nm.
No path selection, clearance checks, zone refill or project copying. Run DRC separately.
"""

import argparse
import json
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory


NM = 1_000_000


def F(net, width_mm, points):
    return {"net": net, "layer": "F.Cu", "width_mm": width_mm, "points": points}


def B(net, width_mm, points):
    return {"net": net, "layer": "B.Cu", "width_mm": width_mm, "points": points}


def V(net, at, diameter_mm, drill_mm):
    return {"net": net, "at": at, "diameter_mm": diameter_mm, "drill_mm": drill_mm}


def pad(board, ref, number):
    """Read one pad's board-space anchor (mm) and net; never pick among duplicates."""
    matches = [p for fp in board.GetFootprints() if fp.GetReference() == ref
               for p in fp.Pads() if p.GetNumber() == str(number)]
    if len(matches) != 1:
        raise ValueError(f"expected one pad {ref}.{number}, found {len(matches)}")
    p = matches[0]
    return {"at": [v / NM for v in p.GetPosition()], "net": p.GetNetname()}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def load_plan(path):
    """Parse without float rounding or duplicate-key loss. Pass the result to validate/execute."""
    with Path(path).open(encoding="utf-8-sig") as stream:
        try:
            return json.load(stream, parse_float=Decimal, object_pairs_hook=_unique)
        except InvalidOperation as error:
            raise ValueError("invalid decimal in plan") from error


def _nm(value, field, size=False):
    if type(value) not in (int, float, Decimal):
        raise ValueError(f"{field}: expected a number in mm")
    n = Decimal(str(value))
    if not n.is_finite() or not (0 < n <= 100 if size else -1000 <= n <= 1000):
        raise ValueError(f"{field}: expected finite mm in " + ("(0, 100]" if size else "[-1000, 1000]"))
    # Compare before multiplying: even Decimal multiplication may round a long input.
    if n != n.quantize(Decimal("0.000001")):
        raise ValueError(f"{field}: not an exact multiple of 0.000001 mm (1 nm)")
    return int(n * NM)


def _point(point, field):
    if not isinstance(point, (list, tuple)) or len(point) != 2:
        raise ValueError(f"{field}: expected [x, y] in mm")
    return _nm(point[0], field), _nm(point[1], field)


def validate(plan, board=None):
    """Return (tracks, vias) as ordered integer-nm tuples; optionally check against board."""
    if not isinstance(plan, dict) or plan.keys() - {"tracks", "vias"}:
        raise ValueError("expected a plan object with only tracks and/or vias")
    layers = {"F.Cu", "B.Cu"}
    if board is not None:
        import pcbnew
        layers &= {pcbnew.LayerName(i) for i in board.GetEnabledLayers().CuStack()}
        nets = {str(k) for k, n in board.GetNetsByName().items() if n.GetNetCode() > 0}

    def entries(group, keys):
        rows = plan.get(group, [])
        if not isinstance(rows, (list, tuple)):
            raise ValueError(f"{group}: expected an array")
        for i, row in enumerate(rows):
            label = f"{group}[{i}]"
            if not isinstance(row, dict) or row.keys() != set(keys):
                raise ValueError(f"{label}: expected exactly {', '.join(keys)}")
            net = row["net"]
            if not isinstance(net, str) or not net.strip() or "\0" in net:
                raise ValueError(f"{label}: expected a non-empty net name")
            if board is not None and net not in nets:
                raise ValueError(f"{label}: unknown board net {net!r}")
            yield label, row

    tracks, vias = [], []
    for label, t in entries("tracks", ("net", "layer", "width_mm", "points")):
        if not isinstance(t["layer"], str) or t["layer"] not in layers:
            raise ValueError(f"{label}: expected enabled F.Cu or B.Cu")
        width = _nm(t["width_mm"], f"{label}.width_mm", size=True)
        if not isinstance(t["points"], (list, tuple)) or len(t["points"]) < 2:
            raise ValueError(f"{label}: expected at least two points")
        points = [_point(p, f"{label}.points[{i}]") for i, p in enumerate(t["points"])]
        if any(a == b for a, b in zip(points, points[1:])):
            raise ValueError(f"{label}: zero-length segment")
        tracks.append((t["net"], t["layer"], width, points))
    for label, v in entries("vias", ("net", "at", "diameter_mm", "drill_mm")):
        if len(layers) != 2:
            raise ValueError(f"{label}: through via requires F.Cu and B.Cu")
        at = _point(v["at"], f"{label}.at")
        diameter = _nm(v["diameter_mm"], f"{label}.diameter_mm", size=True)
        drill = _nm(v["drill_mm"], f"{label}.drill_mm", size=True)
        if drill >= diameter:
            raise ValueError(f"{label}: drill must be smaller than diameter")
        vias.append((v["net"], at, diameter, drill))
    if not tracks and not vias:
        raise ValueError("plan must add at least one segment or via")
    return tracks, vias


def transform(plan, *, offset=(0, 0), rotate=0, mirror=False):
    """Copy a template: negate X if mirrored, turn clockwise (board Y down), then offset.

    The origin is (0, 0). Mirroring does not swap layers. All arithmetic is integer nm.
    """
    if type(rotate) is not int or rotate not in (0, 90, 180, 270) or type(mirror) is not bool:
        raise ValueError("rotate must be 0/90/180/270 degrees and mirror must be boolean")
    dx, dy = _point(offset, "offset")

    def move(x, y):
        if mirror:
            x = -x
        for _ in range(rotate // 90):
            x, y = -y, x
        if max(abs(x + dx), abs(y + dy)) > 1000 * NM:
            raise ValueError("transformed coordinate outside ±1000 mm")
        return [(x + dx) / NM, (y + dy) / NM]

    tracks, vias = validate(plan)
    return {
        "tracks": [(F if layer == "F.Cu" else B)(net, width / NM, [move(*p) for p in points])
                   for net, layer, width, points in tracks],
        "vias": [V(net, move(*at), diameter / NM, drill / NM) for net, at, diameter, drill in vias],
    }


def execute(input_path, plan, output_path):
    """Add validated geometry in memory. Publish exactly one new board, never replace a file."""
    import pcbnew

    source, target = Path(input_path), Path(output_path)
    if source.suffix.lower() != ".kicad_pcb" or target.suffix.lower() != ".kicad_pcb":
        raise ValueError("input and output must be .kicad_pcb files")
    if not source.is_file():
        raise ValueError(f"missing input board: {source}")
    if os.path.lexists(target):
        raise FileExistsError(f"refusing to overwrite {target}")
    if not pcbnew.GetMajorMinorVersion().startswith("10."):
        raise RuntimeError("requires KiCad 10 pcbnew")
    board = pcbnew.LoadBoard(str(source.resolve()))
    if board is None:
        raise ValueError(f"could not load {source}")
    tracks, vias = validate(plan, board)
    segments = 0
    for net, layer, width, points in tracks:
        for start, end in zip(points, points[1:]):
            item = pcbnew.PCB_TRACK(board)
            item.SetNet(board.FindNet(net))
            item.SetLayer(pcbnew.F_Cu if layer == "F.Cu" else pcbnew.B_Cu)
            item.SetWidth(width)
            item.SetStart(pcbnew.VECTOR2I(*start))
            item.SetEnd(pcbnew.VECTOR2I(*end))
            board.Add(item)
            segments += 1
    for net, at, diameter, drill in vias:
        via = pcbnew.PCB_VIA(board)
        via.SetNet(board.FindNet(net))
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetPosition(pcbnew.VECTOR2I(*at))
        via.SetWidth(diameter)
        via.SetDrill(drill)
        board.Add(via)

    # KiCad can overwrite paths. Stage privately, skip project settings, then link
    # atomically without replacement even if another writer won the race above.
    with TemporaryDirectory(dir=target.parent) as directory:
        staged = Path(directory) / "new.kicad_pcb"
        if not pcbnew.SaveBoard(str(staged), board, True):
            raise RuntimeError("KiCad failed to save board")
        os.link(staged, target)
    return {"segments": segments, "vias": len(vias)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", metavar="INPUT.kicad_pcb")
    parser.add_argument("plan", metavar="PLAN.json")
    parser.add_argument("output", metavar="OUTPUT.kicad_pcb")
    args = parser.parse_args()
    try:
        print(json.dumps(execute(args.input, load_plan(args.plan), args.output)))
    except (ImportError, OSError, RuntimeError, ValueError, TypeError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
