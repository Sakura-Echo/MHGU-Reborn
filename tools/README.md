# Public tools

These small utilities are original project tooling. They operate on files that
the user already owns and do not include game executables, game data, extracted
models, textures, saves, third-party shaders, or subscription plug-ins.

## Authoring tools
See the [beginner guide](../docs/START-HERE.md) and [workflow](../docs/WORKFLOW.md) for monsters, maps, equipment, Partial ARC and local staging.

## `asset_manifest.py`

Build a deterministic SHA-256 manifest for one or more local asset folders.
The manifest records each relative path, byte size, and digest. This is useful
for checking whether a mod package changed before rebuilding or testing it.

```powershell
python tools/asset_manifest.py path\to\mod -o manifest.json
python tools/asset_manifest.py path\to\mod
```

The script reads files in 1 MiB chunks and should write its output outside the input folders.
