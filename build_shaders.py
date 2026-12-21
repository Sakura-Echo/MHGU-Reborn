"""Assemble Forest Light V4.1 and optionally build with the Vulkan SDK."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "shaders"


def assemble(key):
    folder, name = SOURCE, key
    if key.startswith("prev_"):
        folder, name = SOURCE / "v3", key[5:]
    elif key.startswith("old_"):
        folder, name = SOURCE / "v4", key[4:]

    def read(filename):
        return (folder / filename).read_text(encoding="utf-8")

    code = read(name + ".comp")
    if name in {"ray", "path"}:
        return code
    if name in {"inject", "compose", "prefilter"}:
        marker = "layout(local_size_x="
        if code.count(marker) != 1:
            raise ValueError(f"{name}: missing or ambiguous workgroup declaration")
        helpers = read("sunfield.glsl")
        if folder.name != "v3":
            helpers += "\n" + read("transport.glsl")
        code = code.replace(marker, helpers + "\n" + marker)
    return "#version 450\n" + read("common.glsl") + "\n" + code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile", action="store_true", help="run glslc targeting Vulkan 1.2")
    parser.add_argument("--glslc", default="glslc", help="path to glslc")
    args = parser.parse_args()
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    units = sorted(SOURCE.glob("*.comp"))
    if not units:
        raise SystemExit("Missing shader sources")
    keys = [u.stem for u in units]
    keys.extend(["old_inject", "old_integrate", "old_compose", "prev_ray",
                 "prev_advect", "prev_inject", "prev_compose"])
    header = []
    for key in keys:
        target = out / (key + ".comp")
        code = assemble(key)
        target.write_bytes(code.encode("utf-8"))
        lines = "".join(json.dumps(line + "\n") + "\n" for line in code.splitlines())
        header.append("static const char grove_" + key + "[] =\n" + lines + ";\n")
        if args.compile:
            subprocess.run([args.glslc, "--target-env=vulkan1.2", str(target),
                            "-o", str(target.with_suffix(".spv"))], check=True)
    (out / "grove_glsl.inc").write_bytes("".join(header).encode("utf-8"))
    print("Compiled" if args.compile else "Assembled", len(keys), "compute shaders")


if __name__ == "__main__":
    main()
