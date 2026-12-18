"""Create an offline warehouse case from the upstream ROS occupancy-grid PGM."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent
# Coarse grid coordinates: (column from left, row from top).
MARKERS={"A":(5,6),"B":(55,7),"1":(16,8),"2":(9,27),"3":(23,29),
         "4":(49,13),"5":(51,32),"6":(34,36)}


def make_layout(path):
    magic, shape, maximum, pixels=path.read_bytes().split(b"\n",3)
    if (magic,shape,maximum,len(pixels))!=(b"P5",b"620 420",b"255",620*420):
        raise ValueError("not the original warehouse raster format")
    # Every pixel in a block must be free. Unknown cells are blocked.
    rows=[["." if all(min(pixels[(y+dy)*620+x:(y+dy)*620+x+10])>=240
                      for dy in range(10)) else "#"
           for x in range(0,620,10)] for y in range(0,420,10)]
    for char,(x,y) in MARKERS.items():
        if rows[y][x]!=".":
            raise ValueError(f"{char} was placed in a blocked tile")
        rows[y][x]=char
    return ["".join(row) for row in rows]


if __name__=="__main__":
    p=ROOT/"scenarios.json"
    data=json.loads(p.read_text())
    data["warehouse_nav2_map"]=make_layout(ROOT/"maps/warehouse_default.pgm")
    p.write_text(json.dumps(data,indent=2)+"\n")
