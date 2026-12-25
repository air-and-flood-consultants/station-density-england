"""The sums: developed land, street blocks and homes per hectare. Everything is in metres on the British National Grid."""

from __future__ import annotations

import numpy as np

RINGS = (400, 800)
"""Distance from the station, in a straight line."""
CELL = 5
"""Land is measured in squares of 5 m."""
REACH, TIGHT, LOOSE = 25, 15, 40
"""Land within this many metres of a building counts as developed. The other two show how much the rule matters."""
SMALLEST_BLOCK, FEWEST = 0.1, 5
"""No density is given for a block with less developed land than this, in hectares, or with fewer homes than this."""
MINIMUM, MINIMUM_FREQUENT = 35, 45
"""Homes per hectare that national policy L3 asks of a new scheme near a well-connected station, on its own net developable area. The higher one is for stations with a frequent service."""


def circle_hectares(r: float) -> float:
    return float(np.pi * r * r / 1e4)


def distance_to(mask: np.ndarray, cell: float = CELL) -> np.ndarray:
    """Metres from the middle of each square to the middle of the nearest square that is True."""
    from scipy.ndimage import distance_transform_edt

    return distance_transform_edt(~mask) * cell if mask.any() else np.full(mask.shape, np.inf)


def developed(building: np.ndarray, open_land: np.ndarray, reach: float = REACH, cell: float = CELL) -> np.ndarray:
    """Land within ``reach`` of a building that is not open water, a park, a playing field or the like."""
    return (distance_to(building, cell) <= reach) & ~open_land


def street_blocks(lines, window):
    """The pieces of land enclosed by roads, railways and the edge of the window, as polygons."""
    import shapely

    lines = np.asarray(lines, dtype=object)
    net = shapely.union_all(np.append(lines[~shapely.is_empty(lines)], shapely.boundary(window)))
    return shapely.get_parts(shapely.polygonize([net]))


def density(homes, hectares):
    """Homes per hectare, empty where there is no land."""
    homes, hectares = np.asarray(homes, float), np.asarray(hectares, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(hectares > 0, homes / hectares, np.nan)


def share_below(block_density: np.ndarray, homes: np.ndarray, line: float) -> float:
    """The share of homes that stand in a block with fewer homes per hectare than ``line``."""
    ok = np.isfinite(block_density) & (homes > 0)
    return float(homes[ok & (block_density < line)].sum() / homes[ok].sum()) if homes[ok].sum() else float("nan")


def middle_home(block_density: np.ndarray, homes: np.ndarray, q: float = 0.5) -> float:
    """The density of the block in which the middle home stands: half of the homes are in less dense blocks, half in denser ones."""
    ok = np.isfinite(block_density) & (homes > 0)
    if not ok.any():
        return float("nan")
    d, h = block_density[ok], homes[ok]
    i = np.argsort(d, kind="stable")
    c = np.cumsum(h[i])
    return float(d[i][np.searchsorted(c, q * c[-1])])


def spread(homes, new, widths) -> np.ndarray:
    """Half the width of the 80% range of a count of homes. ``widths`` holds a part that grows with the root of the homes, one that grows with the homes and one that grows with the homes in postcodes newer than the census."""
    homes, new = np.asarray(homes, float), np.asarray(new, float)
    return np.sqrt(widths[0] * homes + (widths[1] * homes) ** 2 + (widths[2] * new) ** 2)
