"""Regenerate the embedded sunrise art in src/irondome_cli/sunrise.py from an ASCII Motion export.

    python scripts/generate_sunrise.py path/to/sunrise.json

Schema (ASCII Motion "Human Readable Format", exportVersion 1.0.0): frames[0].content is a list
of row strings (trailing empty rows may be dropped), and frames[0].colors.foreground is a JSON
*string* mapping "x,y" to "#rrggbb". Cells are omitted when empty; there are no per-cell
background colours. Only the first frame is used. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "src" / "irondome_cli" / "sunrise.py"
BEGIN = "# BEGIN GENERATED ART (scripts/generate_sunrise.py)"
END = "# END GENERATED ART"
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
WIDTH_LIMIT = 96


def load_cells(path: Path) -> tuple[dict[tuple[int, int], tuple[str, str]], int, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    canvas = data["canvas"]
    frame = data["frames"][0]
    rows = frame["content"]
    colours = frame["colors"]["foreground"]
    if isinstance(colours, str):  # the export stores this mapping as an embedded JSON string
        colours = json.loads(colours)
    cells: dict[tuple[int, int], tuple[str, str]] = {}
    for key, colour in colours.items():
        x, y = (int(part) for part in key.split(","))
        if not HEX.match(colour):
            raise SystemExit(f"cell {key}: unsupported colour {colour!r} (want #rrggbb)")
        if y >= len(rows) or x >= len(rows[y]) or rows[y][x] == " ":
            continue  # a colour with no character: nothing to draw
        cells[(x, y)] = (rows[y][x], colour.lower())
    unstyled = [
        (x, y) for y, row in enumerate(rows) for x, ch in enumerate(row)
        if ch != " " and (x, y) not in cells
    ]
    if unstyled:
        raise SystemExit(f"{len(unstyled)} characters have no colour, e.g. {unstyled[0]}")
    return cells, int(canvas["width"]), int(canvas["height"])


def build_rows(cells: dict[tuple[int, int], tuple[str, str]]) -> tuple[int, list[tuple[int, list]]]:
    """Rows of (x0, cells), blank gaps inside a row as (" ", ""). Returns (horizon, rows)."""
    bottom = max(y for _, y in cells)
    rows = []
    for y in range(bottom + 1):
        xs = sorted(x for x, row in cells if row == y)
        if not xs:
            rows.append((0, []))
            continue
        row = [cells.get((x, y), (" ", "")) for x in range(xs[0], xs[-1] + 1)]
        rows.append((xs[0], row))
    return bottom + 1, rows


def render_block(horizon: int, rows: list[tuple[int, list]]) -> str:
    out = [BEGIN, f"HORIZON_ROW = {horizon}", "ART: tuple[tuple[int, tuple[Cell, ...]], ...] = ("]
    for x0, row in rows:
        if not row:
            out.append("    (0, ()),")
            continue
        out.append(f"    ({x0}, (")
        line = "        "
        for char, colour in row:
            item = f"({char!r}, {colour!r}), "
            if len(line) + len(item) > WIDTH_LIMIT:
                out.append(line.rstrip())
                line = "        "
            line += item
        out.append(line.rstrip())
        out.append("    )),")
    out += [")", END]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    cells, width, height = load_cells(Path(argv[1]))
    if not cells:
        raise SystemExit("the frame has no drawable cells")
    if (width, height) != (80, 24):
        raise SystemExit(f"canvas is {width}x{height}; sunrise.py assumes 80x24")
    if max(x for x, _ in cells) >= width:
        raise SystemExit("art extends past the canvas width")
    horizon, rows = build_rows(cells)
    source = TARGET.read_text(encoding="utf-8")
    start, finish = source.index(BEGIN), source.index(END) + len(END)
    updated = source[:start] + render_block(horizon, rows) + source[finish:]
    TARGET.write_text(updated, encoding="utf-8")
    print(f"wrote {len(cells)} cells in {len(rows)} rows (horizon row {horizon}) to {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
