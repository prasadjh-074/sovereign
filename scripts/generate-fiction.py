"""Generate Sovereign's original map. Requires Shapely only when rebuilding art."""
import json
import math
import random
import sys
from pathlib import Path

from shapely import MultiPoint, Point, Polygon, box, voronoi_polygons
from shapely.geometry import mapping
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from sovereign.catalog import FICTION

CONTINENTS = [
    ([3, 4, 5, 8, 9, 10, 23], [
        (-153,49),(-138,55),(-127,62),(-106,65),(-97,60),(-81,62),(-74,57),(-58,54),(-49,48),
        (-55,41),(-69,37),(-74,32),(-80,30),(-80,21),(-85,14),(-81,7),(-66,7),(-53,1),(-47,-11),
        (-52,-24),(-62,-31),(-61,-38),(-73,-49),(-81,-43),(-84,-32),(-91,-24),(-90,-15),
        (-104,-12),(-110,-3),(-107,7),(-114,11),(-123,8),(-133,9),(-142,4),(-150,10),
        (-146,21),(-135,22),(-124,33),(-121,41),(-136,39),(-145,44)
    ]),
    ([1, 6, 2, 7, 11, 12, 13, 14, 15], [
        (-46,49),(-40,56),(-31,54),(-24,61),(-7,58),(5,64),(25,61),(30,56),
        (43,60),(56,59),(67,54),(65,48),(58,38),(50,35),(55,29),(44,26),(41,20),
        (49,16),(46,7),(38,2),(33,-9),(30,-20),(29,-34),(20,-42),(13,-40),(6,-30),(1,-19),
        (-13,-21),(-25,-15),(-30,-6),(-27,0),(-38,5),(-44,17),(-36,23),(-40,29),(-45,37),(-38,42)
    ]),
    ([16, 17, 18, 19, 20, 24], [
        (64,56),(76,58),(89,60),(98,56),(111,56),(114,52),(132,53),(145,46),(141,38),
        (130,38),(126,32),(135,24),(144,21),(140,9),(131,4),(121,8),(113,17),(102,19),(96,12),
        (105,3),(99,-8),(94,-14),(86,-18),(79,-13),(83,-4),(71,-1),(61,4),(56,13),(62,20),
        (67,18),(70,24),(63,32),(68,40)
    ]),
    ([21, 22], [(77,-24),(89,-22),(99,-20),(113,-23),(117,-19),(132,-19),(143,-26),(140,-33),
                (131,-40),(118,-38),(110,-46),(96,-45),(86,-41),(79,-35)]),
]
ISLANDS = [(-151,29,4,1.8),(-126,-9,4,2.4),(-116,2,3,1.3),(-107,17,2.5,1.3),
           (-46,-17,3.5,2),(-34,45,2.3,1.4),(-53,61,4,1.6),(-50,-33,3.3,2.1),
           (-22,-37,2.7,2),(36,-40,2.9,1.5),(49,-27,3.5,2.8),(54,-20,2.8,1.5),
           (56,29,3.4,1.3),(109,-7,3.5,1.3),(116,-10,2.3,2),(127,-7,3,2),
           (139,-10,4,2),(151,-18,3,1.3),(150,-38,3,2),(147,-44,3,1.3),
           (150,25,3,2),(149,33,1.45,1.5),(36,62,2.6,1.3),(107,62,2.4,1.3)]


def coastline(points, rng):
    result = []
    for i, start in enumerate(points):
        end = points[(i + 1) % len(points)]
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        cuts = max(2, int(length / 1.2))
        for k in range(cuts):
            t = k / cuts
            n = rng.uniform(-1.3, 1.3) * math.sin(math.pi * t)
            result.append((start[0] + dx * t - n * dy / length, start[1] + dy * t + n * dx / length))
    return Polygon(result).buffer(0)


def feat(geom, properties, fid=None):
    return {"type": "Feature", "geometry": mapping(geom), "properties": properties} | ({"id": fid} if fid else {})


def write(name, features):
    path = ROOT / "web" / "public" / (name + ".geojson")
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")))


def main():
    rng = random.Random(731)
    lands = [coastline(points, rng) for _, points in CONTINENTS]
    territories = {}
    for (ids, _), land in zip(CONTINENTS, lands):
        sites = [FICTION[i - 1][2:4] for i in ids]
        voronoi = voronoi_polygons(MultiPoint(sites), extend_to=box(-170,-65,165,70), ordered=True)
        territories.update({i: cell.intersection(land) for i, cell in zip(ids, voronoi.geoms)})
    for x, y, rx, ry in ISLANDS:
        coords = [(x + math.cos(a) * rx * rng.uniform(.70,1.20), y + math.sin(a) * ry * rng.uniform(.72,1.22))
                  for a in [i * math.tau / 16 for i in range(16)]]
        island = Polygon(coords).buffer(0)
        near = min(territories, key=lambda i: territories[i].distance(Point(x,y)))
        territories[near] = territories[near].union(island)
    write("fiction", [feat(geom.simplify(.15), {"name": FICTION[i - 1][0]}, f"N{i:02d}")
                      for i, geom in sorted(territories.items())])
    land = unary_union(lands)
    lines = []
    for distance in (1.1,2.1,3.4,5.0,6.8,8.4,10.1):
        contour = land.buffer(-distance, quad_segs=3).simplify(.72)
        if not contour.is_empty:
            lines.append(feat(contour.boundary, {"depth": distance}))
    write("contours", lines)


if __name__ == "__main__":
    main()
