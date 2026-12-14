#!/usr/bin/env python3
"""Check an additive plan against saved KiCad geometry. No DRC or provenance claims."""

import argparse
import json
import sys
from pathlib import Path

from compare_layout import read_board, snapshot_board
from explicit_geometry import load_plan, validate


def audit(baseline, plan, candidate):
    import pcbnew

    expected, _ = snapshot_board(baseline, True, integer_nm=True)
    observed, _ = snapshot_board(candidate, True, integer_nm=True)
    tracks, vias = validate(plan, baseline)
    layers = tuple(pcbnew.LayerName(layer) for layer in baseline.GetEnabledLayers().CuStack())
    for net, layer, width, points in tracks:
        for a, b in zip(points, points[1:]):
            expected['Straight tracks'][(net, layer, width, tuple(sorted((a, b))))] += 1
    for net, center, diameter, drill in vias:
        sizes = tuple((layer, diameter) for layer in layers)
        expected['Vias'][(net, center, ('F.Cu', 'B.Cu'), int(pcbnew.VIATYPE_THROUGH), drill, sizes)] += 1

    # Preserve multiplicity, even for coincident tracks. Report counts plus
    # representative deltas rather than dumping the entire board on a mismatch.
    counts, deltas = {}, {}
    for category, wanted in expected.items():
        seen = observed[category]
        counts[category] = {'expected': sum(wanted.values()), 'observed': sum(seen.values())}
        if wanted != seen:
            missing, extra = wanted - seen, seen - wanted
            deltas[category] = {
                'missing': sum(missing.values()), 'extra': sum(extra.values()),
                'missing_examples': missing.most_common(3), 'extra_examples': extra.most_common(3),
            }
    return {'matches': not deltas, 'length_units': 'nm', 'counts': counts, 'differences': deltas}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    try:
        result = audit(read_board(args.baseline), load_plan(args.plan), read_board(args.candidate))
        print(json.dumps(result, indent=2))
        return int(not result['matches'])
    except (OSError, ImportError, ValueError, RuntimeError, AttributeError, TypeError) as exc:
        print(f'Could not audit plan: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
