"""Inspect GU v17 archives and make replacement-only patches from edited copies."""

import argparse
import hashlib
import struct
import zlib
from pathlib import Path

HEADER = struct.Struct("<4sHHI")
ROW = struct.Struct("<64sIIII")
LIMIT = 512 * 1024 * 1024


def read(path):
    entries = {}
    size = path.stat().st_size
    total = 0
    with path.open("rb") as stream:
        magic, version, count, _ = HEADER.unpack(stream.read(HEADER.size))
        start = HEADER.size + count * ROW.size
        if magic != b"ARC\0" or version != 17 or not count or start > size:
            raise ValueError("Expected a nonempty MHGU ARC v17")
        table = stream.read(count * ROW.size)
        for field, kind, packed, flags, offset in ROW.iter_unpack(table):
            key = (field.partition(b"\0")[0].decode("ascii"), kind)
            length = flags & 0x1FFFFFFF
            total += length
            if not key[0] or key in entries or total > LIMIT:
                raise ValueError(
                    "Empty/duplicate key or decoded archive exceeds 512 MiB"
                )
            if offset < start or offset + packed > size or packed > LIMIT:
                raise ValueError("Invalid entry range")
            stream.seek(offset)
            data = stream.read(packed)
            if packed != length or data.startswith(b"\x78"):
                dec = zlib.decompressobj()
                data = dec.decompress(data, length + 1)
                if not dec.eof or dec.unused_data:
                    raise ValueError("Invalid compressed stream")
            if len(data) != length:
                raise ValueError("Invalid uncompressed length")
            entries[key] = data
    return entries


def write(path, entries):
    if not entries or len(entries) > 65535 or sum(map(len, entries.values())) > LIMIT:
        raise ValueError("Invalid entry count or total size")
    header = HEADER.pack(b"ARC\0", 17, len(entries), 0)
    start = (len(header) + ROW.size * len(entries) + 32767) // 32768 * 32768
    buf = bytearray(start)
    buf[: len(header)] = header
    for i, ((name, kind), payload) in enumerate(entries.items()):
        name = name.encode("ascii")
        if not 0 < len(name) < 64 or b"\0" in name or len(payload) >= 2**29:
            raise ValueError("Invalid GU name or payload")
        packed = zlib.compress(payload, 9)
        ROW.pack_into(
            buf,
            len(header) + i * ROW.size,
            name,
            kind,
            len(packed),
            (2 << 29) | len(payload),
            len(buf),
        )
        buf.extend(packed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(buf)
    if read(path) != entries:
        raise ValueError("Read-back mismatch")


def diff(base, edited):
    if base.keys() != edited.keys():
        raise ValueError("Full edited copy must retain all original names and types")
    return {k: v for k, v in edited.items() if base[k] != v}


def verify(base, patch):
    if not patch.keys() <= base.keys():
        raise ValueError("Patch contains unknown entries")
    changed = diff(base, base | patch)
    if changed != patch:
        raise ValueError("Redundant unchanged entries")
    return len(changed)


def demo(folder):
    base = {("sample", 1): b"triangle", ("sample", 2): b"blue"}
    edited = base | {("sample", 2): b"indigo"}
    for name, data in [
        ("base", base),
        ("edited", edited),
        ("patch", diff(base, edited)),
    ]:
        write(folder / (name + ".arc"), data)
    verify(base, read(folder / "patch.arc"))
    print("OK: 1 changed, 1 preserved. Synthetic files only.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for name, params in {
        "demo": ["folder"],
        "list": ["archive"],
        "diff": ["base", "edited", "output"],
        "replace": ["base", "payload", "output"],
        "verify": ["base", "patch"],
    }.items():
        cmd = modes.add_parser(name)
        for param in params:
            cmd.add_argument(param, type=Path)
        if name == "replace":
            cmd.add_argument("--index", type=int, required=True)
    a = parser.parse_args()
    if a.mode == "demo":
        return demo(a.folder)
    if a.mode == "list":
        for i, ((name, kind), data) in enumerate(read(a.archive).items()):
            print(i, name, f"{kind:08x}", len(data), hashlib.sha256(data).hexdigest())
        return
    base = read(a.base)
    if a.mode == "verify":
        print("Changed entries:", verify(base, read(a.patch)))
        return
    if a.mode == "diff":
        patch = diff(base, read(a.edited))
    else:
        if not 0 <= a.index < len(base) or not 0 < a.payload.stat().st_size < LIMIT:
            parser.error("Invalid index or payload size")
        patch = {list(base)[a.index]: a.payload.read_bytes()}
    if not patch:
        parser.error("No changes")
    verify(base, patch)
    write(a.output, patch)
    print("Verified replacement entries:", len(patch))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, struct.error, zlib.error) as exc:
        raise SystemExit(str(exc))
