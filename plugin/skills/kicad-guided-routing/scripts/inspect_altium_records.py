#!/usr/bin/env python3
"""Inventory common Altium V6 board streams as JSON, without writing to the file."""

import argparse
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

# (record tag, number of length-prefixed blocks, minimum main block size)
# These are the legacy fields used below. Extensions stay opaque.
PRIMITIVES = {"Arcs6": (1, 1, 45), "Pads6": (2, 6, 63),
              "Vias6": (3, 1, 29), "Tracks6": (4, 1, 33)}
TABLES = ("Board6", "Nets6", "Components6", "Classes6", "Rules6", "Polygons6", *PRIMITIVES)


def rows(data, table, count):
    tag, blocks, minimum = PRIMITIVES.get(table, (None, 1, 0))
    prefix = 2 if table == "Rules6" else int(tag is not None)
    pos = 0
    for index in range(count):
        if pos + prefix > len(data) or (tag is not None and data[pos] != tag):
            raise ValueError(f"{table} record {index} has an invalid type or prefix")
        pos += prefix
        parts = []
        for _ in range(blocks):
            if pos + 4 > len(data):
                raise ValueError(f"{table} record {index} is missing a block length")
            size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            if pos + size > len(data):
                raise ValueError(f"{table} record {index} extends past the stream")
            parts.append(data[pos:pos + size])
            pos += size
        main = parts[4] if table == "Pads6" else parts[0]
        if len(main) < minimum:
            raise ValueError(f"{table} record {index} is shorter than the fields being read")
        yield parts
    if pos != len(data):
        raise ValueError(f"{table} count does not consume the stream")


def properties(raw):
    # Latin-1 keeps the original bytes reversible. This does not resolve WideStrings6.
    result = {}
    for part in raw.rstrip(b"\x00").decode("latin1").split("|"):
        key, sep, value = part.partition("=")
        if sep:
            result[key.upper()] = value
    return result


def inventory(doc):
    result = {"counts": {}, "missing": [], "rules": [], "net_classes": [], "polygons": []}
    names = []
    widths = {"Tracks6": Counter(), "Arcs6": Counter()}
    flags, pad_codes, pad_layers = Counter(), Counter(), Counter()
    for table in TABLES:
        header, data = table + "/Header", table + "/Data"
        if not doc.exists(header) and not doc.exists(data):
            if table == "Board6":
                raise ValueError("no Board6 stream pair. Expected a binary Altium board")
            result["missing"].append(table)
            continue
        if not doc.exists(header) or not doc.exists(data) or doc.get_size(header) != 4:
            raise ValueError(f"unsupported or incomplete {table} stream pair")
        count = struct.unpack("<I", doc.openstream(header).read())[0]
        if table == "Board6" and count != 1:
            raise ValueError("expected one Board6 record")
        result["counts"][table] = count
        for parts in rows(doc.openstream(data).read(), table, count):
            r = parts[0]
            if table == "Board6":
                fields = properties(r)
                if not fields:
                    raise ValueError("unrecognized Board6 properties")
                result["layer_fields"] = {
                    k: v for k, v in fields.items()
                    if re.fullmatch(r"(?:V7_)?LAYER\d+(?:NAME|PREV|NEXT|COPTHICK|DIEL\w+)", k)
                }
            elif table == "Nets6":
                names.append(properties(r).get("NAME"))
            elif table == "Classes6":
                fields = properties(r)
                if fields.get("KIND") == "0":
                    result["net_classes"].append(fields)
            elif table == "Rules6":
                fields = properties(r)
                if not fields.get("RULEKIND"):
                    raise ValueError("unrecognized Rules6 record")
                result["rules"].append(fields)
            elif table == "Polygons6":
                fields = properties(r)
                net_id = int(fields.get("NET", -1))
                result["polygons"].append({
                    "layer": fields.get("LAYER"), "net_index": net_id,
                    "net": names[net_id] if 0 <= net_id < len(names) else None,
                })
            elif table == "Vias6":
                flags[("none", "front", "back", "both")[(r[1] >> 5) & 3]] += 1
            elif table == "Pads6":
                pad = parts[4]
                pad_layers[str(pad[0])] += 1
                if pad[0] == 74 and pad[60]:
                    pad_codes[tuple(pad[49:52]) + (len(parts[5]),)] += 1
            elif table in widths and 1 <= r[0] <= 32:
                # The V6 layer byte can include copper artwork and polygon primitives.
                value = struct.unpack_from("<i", r, 29 if table == "Tracks6" else 41)[0]
                widths[table][f"{value * 0.00000254:.8f}".rstrip("0").rstrip(".")] += 1
    result.update({
        "copper_layer_widths_mm": {k: v for k, v in widths.items() if k in result["counts"]},
        "via_tent_flags": flags if "Vias6" in result["counts"] else None,
        "pad_layer_codes": pad_layers if "Pads6" in result["counts"] else None,
        "plated_multilayer_pad_codes": [
            {"top_middle_bottom": key[:3], "extension_bytes": key[3], "count": n}
            for key, n in sorted(pad_codes.items())
        ] if "Pads6" in result["counts"] else None,
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    args = parser.parse_args()
    try:
        import olefile
        # Passing a file object explicitly disallows olefile's in-memory buffer mode.
        with args.board.open("rb") as source, olefile.OleFileIO(source) as doc:
            result = inventory(doc)
    except (ImportError, OSError, ValueError, IndexError, TypeError, struct.error) as exc:
        print(f"Cannot inspect {args.board}. {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
