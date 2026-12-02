"""Guilloché rosettes: the engraved line patterns on banknotes and share certificates.

Each membership class gets its own rosette, generated from its permanent uid,
so the pattern is a stable visual fingerprint. When titles are tokenized, the
same rosette becomes the token's image.
"""
from __future__ import annotations

import hashlib
import math


def _params(seed: str):
    h = hashlib.sha256(seed.encode()).digest()
    lobes = (5, 7, 8, 9, 11, 12, 13)[h[0] % 7]
    turns = (3, 4, 5)[h[1] % 3]
    depth = 0.16 + (h[2] / 255) * 0.14
    twist = 0.05 + (h[3] / 255) * 0.1
    layers = 3 + h[4] % 2
    rot = (h[5] / 255) * math.pi
    return lobes, turns, depth, twist, layers, rot


def _curve(lobes, turns, radius, depth, twist, phase, steps=720):
    pts = []
    for i in range(steps + 1):
        t = 2 * math.pi * i / steps
        r = radius * (1 - depth + depth * math.cos(lobes * t)) * (1 - twist + twist * math.cos(turns * lobes * t + phase))
        a = t + 0.06 * math.sin(lobes * t + phase)
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def _path(pts, ox=0.0, oy=0.0):
    head = "M{:.2f} {:.2f}".format(pts[0][0] + ox, pts[0][1] + oy)
    return head + "".join("L{:.2f} {:.2f}".format(x + ox, y + oy) for x, y in pts[1:]) + "Z"


def rosette_paths(seed: str, size: float = 100, detail: str = "full") -> list[str]:
    lobes, turns, depth, twist, layers, rot = _params(seed)
    steps = 720 if detail == "full" else 300
    paths = []
    rings = layers * (3 if detail == "full" else 2)
    for i in range(rings):
        k = i / max(rings - 1, 1)
        radius = size * (0.42 + 0.56 * k)
        pts = _curve(lobes, turns, radius, depth * (0.7 + 0.6 * k), twist, rot + i * 0.38, steps)
        paths.append(_path(pts))
    return paths


def rosette_svg(seed: str, ink: str, px: int | None = None, cls: str = "rosette", detail: str = "full", title: str | None = None) -> str:
    paths = rosette_paths(seed, 100, detail)
    size_attr = f' width="{px}" height="{px}"' if px else ""
    label = f'<title>{title}</title>' if title else ""
    role = 'role="img"' if title else 'aria-hidden="true"'
    pl = ' pathLength="1"' if detail == "full" else ""
    body = "".join(f'<path{pl} d="{p}"/>' for p in paths)
    return (f'<svg class="{cls}" viewBox="-104 -104 208 208"{size_attr} {role} '
            f'fill="none" stroke="{ink}" stroke-width="{0.55 if detail == "full" else 1.35}" stroke-linejoin="round">'
            f'{label}<circle r="19" stroke-width="1.2"/><circle r="15" stroke-width="0.6"/>{body}</svg>')


def wave_band_data_uri(ink: str, opacity: float = 0.5, width: int = 480, height: int = 140, lines: int = 14) -> str:
    """Interlaced sine lines for the masthead texture, as a CSS-ready data URI."""
    paths = []
    for i in range(lines):
        phase = i * math.pi / lines
        pts = []
        for x in range(-12, width + 13, 6):
            t = x / width * 2 * math.pi
            y = height / 2 + (height * 0.36) * math.sin(2 * t + phase) * math.cos(t - phase / 2)
            pts.append(f"{x} {y:.1f}")
        paths.append("M" + "L".join(pts))
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' viewBox='0 0 {width} {height}'>"
           f"<g fill='none' stroke='{ink}' stroke-opacity='{opacity}' stroke-width='0.7'>"
           + "".join(f"<path d='{p}'/>" for p in paths) + "</g></svg>")
    return "data:image/svg+xml," + svg.replace("#", "%23").replace("<", "%3C").replace(">", "%3E").replace("'", "%27")
