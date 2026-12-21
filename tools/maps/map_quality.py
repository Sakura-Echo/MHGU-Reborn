"""Project-independent map helpers for a non-destructive HD pass.

The functions operate on plain Python lists so they can be tested without the
game, an ARC reader, or a graphics driver.  They deliberately produce masks and
displacement fields.  A game-specific adapter must apply those values to its
own terrain and material formats while preserving collision and UV seams.
"""

from __future__ import annotations

import math
from typing import Sequence


def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def terrain_relief(
    width: int, height: int, zone: int, amplitude: float = 1.0
) -> list[list[float]]:
    """Return a deterministic, clustered relief field in model units.

    The field is intentionally low frequency.  It is suitable for sampling
    inside an authored terrain envelope, never for replacing collision data.
    Zone changes the phase so neighbouring map areas do not share a visible
    repeating pattern.
    """
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    phase = 0.83 * int(zone) + 1.37
    out: list[list[float]] = []
    for row in range(height):
        z = (row + 0.5) / height * 1000.0
        line = []
        for col in range(width):
            x = (col + 0.5) / width * 1000.0
            broad = math.sin(0.00175 * x + 0.00113 * z + phase)
            broad += 0.52 * math.sin(0.00335 * x - 0.00245 * z + 1.7 * phase)
            ridge = math.sin(
                0.0107 * x + 0.0071 * z + 0.8 * math.sin(0.0021 * z + phase)
            )
            gate = _smooth(
                0.5 + 0.5 * math.sin(0.00083 * x - 0.00117 * z + 1.9 * phase)
            )
            band = max(0.0, ridge - 0.08) / 0.92
            line.append(
                amplitude
                * (
                    0.34 * broad
                    + (
                        0.46 * band
                        + 0.20
                        * math.sin(0.028 * x - 0.021 * z + phase)
                        * math.cos(0.019 * z + 0.014 * x)
                    )
                    * gate
                    - 0.10
                )
            )
        out.append(line)
    return out


def water_ripple(
    width: int, height: int, phase: float = 0.0, stream: bool = False
) -> list[list[float]]:
    """Create a tileable ripple mask for a material-only water treatment."""
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    result = []
    for row in range(height):
        y = (row + 0.5) / height * math.tau
        line = []
        for col in range(width):
            x = (col + 0.5) / width * math.tau
            warp = math.sin(3 * x + 2 * y + phase) + 0.5 * math.cos(4 * x - 5 * y)
            a = math.sin(2 * x + 9 * y + 2 * warp + phase)
            b = math.sin(-3 * x + 17 * y + 2.3 * warp - 1.37 * phase)
            fine = math.sin(7 * x + 27 * y + 3.5 * warp + 2.1 * phase)
            value = 0.43 * a + 0.33 * b + 0.26 * fine
            if not stream:
                value += (
                    0.31 * max(0.0, math.cos(5 * x + 15 * y + 1.35 * warp + phase)) ** 6
                )
            line.append(value)
        result.append(line)
    return result


def bounded_displacement(
    values: Sequence[Sequence[float]], limit: float
) -> list[list[float]]:
    """Clamp a proposed relief field before an adapter writes terrain data."""
    if limit < 0:
        raise ValueError("limit must be non-negative")
    return [[max(-limit, min(limit, float(v))) for v in row] for row in values]
