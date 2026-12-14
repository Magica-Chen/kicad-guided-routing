#!/usr/bin/env python3
"""Read placed pads and existing routes as JSON, optionally for selected nets."""

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

from compare_layout import read_board, xy
from conflict_report import route_index


def inspect(board, nets=()):
    import pcbnew as k

    layers = list(board.GetEnabledLayers().CuStack())
    names = {str(name) for name in board.GetNetsByName() if name}
    unknown = set(nets) - names
    if unknown:
        raise ValueError('unknown nets: ' + ', '.join(sorted(unknown)))
    attributes = {k.PAD_ATTRIB_PTH: 'PTH', k.PAD_ATTRIB_NPTH: 'NPTH',
                  k.PAD_ATTRIB_SMD: 'SMD', k.PAD_ATTRIB_CONN: 'connector'}
    shapes = {getattr(k, 'PAD_SHAPE_' + shape): shape.lower() for shape in (
        'CIRCLE', 'RECTANGLE', 'OVAL', 'TRAPEZOID', 'ROUNDRECT', 'CHAMFERED_RECT', 'CUSTOM')}
    pads, counts = [], Counter()
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            net = pad.GetNetname()
            if nets and net not in nets:
                continue
            counts[net] += 1
            # Keep duplicate pin numbers and per-layer offsets visible. Shapes
            # and sizes are descriptors, not clearance envelopes for routing.
            lands = {k.LayerName(l): {'shape': shapes.get(pad.GetShape(l)),
                                     'size_mm': xy(pad.GetSize(l)), 'center_mm': xy(pad.ShapePos(l))}
                     for l in layers if pad.IsOnLayer(l)}
            pads.append(dict(ref=fp.GetReference(), pin=pad.GetNumber(), net=net,
                             uuid=pad.m_Uuid.AsString(), at_mm=xy(pad.GetPosition()),
                             side=k.LayerName(fp.GetLayer()), footprint_deg=fp.GetOrientation().AsDegrees(),
                             pad_deg=pad.GetOrientation().AsDegrees(), attribute=attributes.get(pad.GetAttribute()),
                             drill_mm=xy(pad.GetDrillSize()), lands=lands))
    routes = []
    for uid, entry in route_index(board).items():
        if entry is None:
            raise ValueError(f'non-unique routing UUID: {uid}')
        net, layer, geometry = entry
        if not nets or net in nets:
            routes.append(dict(uuid=uid, net=net, layer=layer, **geometry))
    metrics = {}
    for item in board.GetTracks():
        net = item.GetNetname()
        if nets and net not in nets:
            continue
        row = metrics.setdefault(net, {'via_count': 0, 'length_mm_by_layer': {},
                                       'track_counts_by_width_mm': Counter()})
        if item.GetClass() == 'PCB_VIA':
            row['via_count'] += 1
        else:
            layer = k.LayerName(item.GetLayer())
            row['length_mm_by_layer'].setdefault(layer, []).append(item.GetLength())
            row['track_counts_by_width_mm'][str(item.GetWidth() / 1_000_000)] += 1
    for row in metrics.values():
        lengths = row['length_mm_by_layer']
        for layer, samples in lengths.items():
            lengths[layer] = round(math.fsum(samples) / 1_000_000, 6)
    edges = board.GetBoardEdgesBoundingBox()
    return {'copper_layers': [k.LayerName(l) for l in layers], 'metrics_by_net': metrics,
            'edge_drawing_bounds_mm': [xy(edges.GetOrigin()), xy(edges.GetEnd())],
            'rule_areas_on_board': sum(z.GetIsRuleArea() for z in board.Zones()),
            'pad_records_by_net': counts, 'pads': pads, 'routes': routes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('--net', action='append', default=[], help='exact net name, repeatable')
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(read_board(args.board), args.net), ensure_ascii=False, indent=2))
    except (OSError, ValueError, ImportError, RuntimeError, AttributeError, TypeError) as error:
        print(f'Cannot inspect board: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
