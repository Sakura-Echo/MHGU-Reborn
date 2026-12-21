"""Make a new, self-contained asset lab with no game data or GPU."""

from pathlib import Path
import subprocess
import tempfile
import sys
import json
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent


def fixture():
    # Minimal skinned triangle with independent normal and UV indices.
    return """<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<library_geometries><geometry id="mesh"><mesh>
<source id="pos"><float_array>0 0 0 1 0 0 0 1 0</float_array><technique_common><accessor count="3" stride="3"/></technique_common></source>
<source id="norm"><float_array>0 0 1</float_array><technique_common><accessor count="1" stride="3"/></technique_common></source>
<source id="uv"><float_array>0 0 1 0 0 1</float_array><technique_common><accessor count="3" stride="2"/></technique_common></source>
<vertices id="v"><input semantic="POSITION" source="#pos"/></vertices>
<triangles count="1"><input semantic="VERTEX" source="#v" offset="0"/>
<input semantic="NORMAL" source="#norm" offset="1"/><input semantic="TEXCOORD" source="#uv" offset="2"/>
<p>0 0 0 1 0 1 2 0 2</p></triangles></mesh></geometry></library_geometries>
<library_controllers><controller id="rig"><skin source="#mesh">
<source id="j"><Name_array>root tip</Name_array></source>
<source id="w"><float_array>1 0.25 0.75</float_array></source>
<source id="ib"><float_array>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</float_array></source>
<joints><input semantic="JOINT" source="#j"/><input semantic="INV_BIND_MATRIX" source="#ib"/></joints>
<vertex_weights count="3"><input semantic="JOINT" source="#j" offset="0"/>
<input semantic="WEIGHT" source="#w" offset="1"/><vcount>1 2 1</vcount><v>0 0 0 1 1 2 1 0</v></vertex_weights>
</skin></controller></library_controllers></COLLADA>"""


def run(script, *args):
    subprocess.run(
        [sys.executable, "-B", str(ROOT / script), *map(str, args)], check=True
    )


def main():
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    d = Path(tempfile.mkdtemp(prefix="demo-", dir=build))
    print("Output:", d, flush=True)
    (d / "sample.dae").write_text(fixture(), encoding="utf-8")
    (d / "map.json").write_text(json.dumps({"root": 1, "tip": 4}), encoding="utf-8")
    run(
        "tools/monsters/prepare.py",
        d / "sample.dae",
        d / "mesh",
        "--map",
        d / "map.json",
        "--chart",
        "body",
    )
    img = Image.new("RGBA", (128, 128), "#51352b")
    draw = ImageDraw.Draw(img)
    for r in range(8, 64, 8):
        draw.polygon(
            [(64, 64 - r), (64 + r, 64), (64, 64 + r), (64 - r, 64)],
            outline="#e4a946",
            width=3,
        )
    img.save(d / "input.png")
    run(
        "tools/equipment/gilt.py",
        d / "input.png",
        d / "armor.png",
        "--slot",
        "helm",
        "--size",
        512,
    )
    run(
        "tools/equipment/detail_texture.py",
        d / "input.png",
        d / "metal.png",
        "--kind",
        "metal",
    )
    run(
        "tools/monsters/atlas.py",
        d / "armor.png",
        d / "metal.png",
        d / "input.png",
        d / "atlas.png",
        "--width",
        512,
        "--height",
        512,
    )
    (d / "flat.obj").write_text(
        "v 0 0 0\nv 100 0 0\nv 100 0 100\nv 0 0 100\nv 50 0 50\n"
        "g ground\nf 1 5 2\nf 2 5 3\nf 3 5 4\nf 4 5 1\n",
        encoding="utf-8",
    )
    run("tools/maps/terrain_obj.py", d / "flat.obj", d / "terrain.obj", "--zone", 6)
    run(
        "tools/equipment/stud.py",
        d / "flat.obj",
        d / "stud.obj",
        "--face",
        1,
        "--radius",
        5,
    )
    run("tools/partial_arc.py", "demo", d / "arc")
    run("tools/partial_arc.py", "verify", d / "arc/base.arc", d / "arc/patch.arc")
    run("tools/asset_manifest.py", d / "mesh", "-o", d / "manifest.json")
    run("build_shaders.py")
    print("DEMO OK |", d)


if __name__ == "__main__":
    main()
