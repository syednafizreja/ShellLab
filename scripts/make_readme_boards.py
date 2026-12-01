# scripts/make_readme_boards.py
"""Draw the README board from one checked ShellForm fixture.

The picture of the app stays in docs/. This sheet draws the saved mesh in
test/fixtures/corners_15_r3_fb5.json. Nothing here changes the solver.

Run: python scripts/make_readme_boards.py
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "test" / "fixtures" / "corners_15_r3_fb5.json"
TEST = ROOT / "test" / "fdm.test.mjs"
OUT = ROOT / "assets" / "readme_board.svg"

BG = "#09090a"
INK = "#ecebe8"
MUTED = "#8d8c88"
FAINT = "#6b6a66"
RULE = "#222225"
RULE_STRONG = "#34343a"
INTERIOR = "#5a5c62"
ACCENT = "#22d3ee"
ACCENT_INK = "#67e3f5"

W, H = 1200, 520
VX, VY, VW, VH = 470, 36, 690, 430


def _load():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    case = data["case"]
    expected = {
        "span": 15.0,
        "n": 11,
        "supports": "corners",
        "rise": 3.0,
        "sa_x": 0.0,
        "sa_y": 0.05,
        "q_boundary_factor": 5.0,
    }
    if case != expected:
        raise SystemExit(f"fixture case changed: {case}")
    xyz = data["xyz"]
    if data["n_nodes"] != 121 or len(xyz) != 121 or len(data["fixed"]) != 4:
        raise SystemExit("expected 121 nodes and 4 supports")
    if len(data["edges"]) != len(data["q"]):
        raise SystemExit("edges and force densities differ in length")
    err = float(data["equilibrium_error"])
    if not err < 1e-9 or f"{err:.2e}" != "9.55e-14":
        raise SystemExit(f"equilibrium residual drifted: {err}")
    zmax = max(p[2] for p in xyz)
    if abs(zmax - case["rise"]) > 1e-9:
        raise SystemExit(f"solved rise {zmax} is not the set rise")
    magnitudes = {abs(q) for q in data["q"]}
    if len(magnitudes) != 2:
        raise SystemExit(f"expected two force densities, found {len(magnitudes)}")
    lo, hi = sorted(magnitudes)
    if abs(hi / lo - case["q_boundary_factor"]) > 1e-12:
        raise SystemExit("free-edge factor is not 5")
    test = TEST.read_text(encoding="utf-8")
    if "const TOL = 1e-9" not in test or "err < 1e-9" not in test:
        raise SystemExit("the coordinate or equilibrium tolerance moved")
    return data, err


def _project(x: float, y: float, z: float) -> tuple[float, float]:
    return (x + 0.22 * y, 0.34 * y + 2.15 * z)


def _screen(xyz, edges):
    projected = [_project(*p) for p in xyz]
    us = [u for u, _ in projected]
    vs = [v for _, v in projected]
    umin, umax = min(us), max(us)
    vmin, vmax = min(vs), max(vs)
    pad = 28

    def at(i: int) -> tuple[float, float]:
        u, v = projected[i]
        sx = VX + pad + (u - umin) / (umax - umin) * (VW - 2 * pad)
        sy = VY + pad + (vmax - v) / (vmax - vmin) * (VH - 2 * pad)
        return sx, sy

    order = sorted(range(len(edges)), key=lambda e: projected[edges[e][0]][1] + projected[edges[e][1]][1])
    return at, order


def _boundary(data) -> list[int]:
    """Walk the free edge once, from the first support back to itself."""
    hi = max(abs(q) for q in data["q"])
    adj: dict[int, list[int]] = {}
    for (a, b), q in zip(data["edges"], data["q"]):
        if abs(q) < hi * 0.5:
            continue
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    start = data["fixed"][0]
    if start not in adj or len(adj[start]) != 2:
        raise SystemExit("the free edge does not meet the first support twice")
    path = [start]
    prev, cur = start, adj[start][0]
    while cur != start:
        path.append(cur)
        nxt = [n for n in adj[cur] if n != prev]
        if len(nxt) != 1 or len(path) > data["n_nodes"]:
            raise SystemExit("the free edge did not close")
        prev, cur = cur, nxt[0]
    path.append(start)
    return path


def _path(points: list[tuple[float, float]]) -> str:
    parts = [f"M{points[0][0]:.1f} {points[0][1]:.1f}"]
    parts.extend(f"L{x:.1f} {y:.1f}" for x, y in points[1:])
    return " ".join(parts)


def build() -> str:
    data, err = _load()
    xyz = data["xyz"]
    edges = data["edges"]
    at, order = _screen(xyz, edges)
    hi = max(abs(q) for q in data["q"])
    interior = []
    boundary_segs = []
    for e in order:
        a, b = edges[e]
        segment = f"M{at(a)[0]:.1f} {at(a)[1]:.1f} L{at(b)[0]:.1f} {at(b)[1]:.1f}"
        if abs(data["q"][e]) > hi * 0.5:
            boundary_segs.append(segment)
        else:
            interior.append(segment)
    loop = _boundary(data)
    loop_path = _path([at(i) for i in loop])
    supports = []
    for i in data["fixed"]:
        x, y = at(i)
        supports.append(f'<rect x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" fill="{INK}"/>')
    crown = max(range(len(xyz)), key=lambda i: xyz[i][2])
    cx, cy = at(crown)
    if any(at(i)[1] <= cy for i in data["fixed"]):
        raise SystemExit("the crown does not sit above the supports")

    css = f"""
    text {{ font-family: "Segoe UI", system-ui, sans-serif; }}
    .mono {{ font-family: "Segoe UI Mono", ui-monospace, monospace; }}
    .kicker {{ font-size: 12px; font-weight: 600; letter-spacing: 1.6px; fill: {MUTED}; }}
    .big {{ font-size: 72px; font-weight: 600; fill: {INK}; letter-spacing: -1.5px; }}
    .sub {{ font-size: 16px; fill: {MUTED}; }}
    .row {{ font-size: 15px; fill: {INK}; }}
    .faint {{ font-size: 12px; fill: {FAINT}; }}
    .live {{ fill: {ACCENT}; }}
    .mesh {{ fill: none; stroke: {INTERIOR}; stroke-width: 1; }}
    .edge {{ fill: none; stroke: {ACCENT}; stroke-width: 1.6; }}
    .runner {{ fill: none; stroke: {ACCENT_INK}; stroke-width: 2.2; stroke-linecap: round;
      stroke-dasharray: 16 220; opacity: 0; animation: run 5.2s linear infinite backwards; }}
    .trace {{ fill: none; stroke: {RULE_STRONG}; stroke-width: 1; stroke-dasharray: 10 90;
      animation: march 9s linear infinite; }}
    @keyframes run {{
      0% {{ opacity: 0; stroke-dashoffset: 0; }}
      12% {{ opacity: 1; }}
      88% {{ opacity: 1; }}
      100% {{ opacity: 0; stroke-dashoffset: -236; }}
    }}
    @keyframes march {{ to {{ stroke-dashoffset: -100; }} }}
    @media (prefers-reduced-motion: reduce) {{
      .runner, .trace {{ animation: none; }}
      .runner, .bead {{ opacity: 0; }}
    }}
    """
    if "opacity: 0" not in css.split(".runner {", 1)[1].split("}", 1)[0] or "backwards" not in css:
        raise SystemExit("the edge runner can paint before it starts")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img">
  <title>ShellLab. A 15 metre square on four corners, risen 3 metres, with a sideways load of 0.05 g.</title>
  <desc>The mesh is the saved form in test/fixtures/corners_15_r3_fb5.json. The free edge is drawn in cyan. The equilibrium residual is 9.55 times 10 to the minus 14.</desc>
  <style>{css}</style>
  <rect width="{W}" height="{H}" fill="{BG}"/>
  <path class="trace" pathLength="100" d="M24 24 H1176 V496 H24 Z"/>
  <circle class="live" cx="40" cy="58" r="3.5">
    <animate attributeName="opacity" values="1;0.25;1" dur="2.4s" repeatCount="indefinite"/>
  </circle>
  <text class="kicker" x="52" y="62">SHELLLAB</text>
  <text class="big" x="36" y="156">3 m</text>
  <text class="sub" x="40" y="188">rise, on a 15 m square</text>
  <text class="row" x="40" y="236">Four corner supports</text>
  <text class="row" x="40" y="262">Free-edge factor 5</text>
  <text class="row" x="40" y="288">0.05 g sideways</text>
  <text class="row mono" x="40" y="330">9.55 × 10⁻¹⁴</text>
  <text class="faint" x="40" y="352">equilibrium residual</text>
  <text class="faint" x="40" y="392">The test asks for coordinates</text>
  <text class="faint" x="40" y="410">within 10⁻⁹ m, and for</text>
  <text class="faint" x="40" y="428">equilibrium below 10⁻⁹.</text>
  <text class="faint" x="40" y="468">corners_15_r3_fb5.json</text>
  <path class="mesh" d="{' '.join(interior)}"/>
  <path class="edge" d="{loop_path}"/>
  <path class="runner" pathLength="236" d="{loop_path}"/>
  {''.join(supports)}
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="none" stroke="{ACCENT}" stroke-width="1.25"/>
  <circle class="bead" r="3.2" fill="{ACCENT}">
    <animateMotion dur="9s" repeatCount="indefinite" rotate="0" path="{loop_path}"/>
  </circle>
  <text class="faint" x="{VX}" y="492">Cyan is the free edge. The square marks are the supports.</text>
</svg>
"""
    if "\u2014" in svg:
        raise SystemExit("em dash in the board")
    if boundary_segs and len(boundary_segs) < 4:
        raise SystemExit("the boundary drawing is too short")
    ET.fromstring(svg)
    return svg


def main() -> None:
    svg = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg, encoding="utf-8", newline="\n")
    print(OUT)


if __name__ == "__main__":
    main()
