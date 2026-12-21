"""Small, dependency-light reader for the user-provided Rise Collada exports.

The exporter writes one skinned controller for every material/part.  ``meshes``
returns one dictionary per controller.  Position/normal/UV indices are joined
into a renderable vertex stream while skin weights remain indexed by the
original Collada position vertex.  No asset is copied or modified by this
module.
"""

from __future__ import annotations
import xml.etree.ElementTree as ET
import numpy as np

NS = "http://www.collada.org/2005/11/COLLADASchema"


def tag(e):
    return e.tag.rsplit("}", 1)[-1]


def child(e, name):
    return next((x for x in e if tag(x) == name), None)


def children(e, name):
    return [x for x in e if tag(x) == name]


def parse_floats(e):
    if e is None:
        return np.empty(0, dtype=np.float32)
    return np.fromstring(e.text or "", sep=" ", dtype=np.float32)


def parse_ints(e):
    if e is None:
        return np.empty(0, dtype=np.int64)
    return np.fromstring(e.text or "", sep=" ", dtype=np.int64)


_SOURCE_CACHE = {}


def source(root, sid):
    key = (id(root), sid)
    if key in _SOURCE_CACHE:
        return _SOURCE_CACHE[key]
    e = root.find(".//*[@id='%s']" % sid.lstrip("#"))
    if e is None:
        raise KeyError(sid)
    arr = next(
        (x for x in e if tag(x) in ("float_array", "Name_array", "IDREF_array")), None
    )
    vals = (arr.text or "").split() if arr is not None else []
    acc = next((x for x in e.iter() if tag(x) == "accessor"), None)
    stride = int(acc.get("stride", "1")) if acc is not None else 1
    if tag(arr) == "float_array":
        data = np.asarray([float(x) for x in vals], dtype=np.float32)
    else:
        data = np.asarray(vals, dtype=object)
    count = (
        int(acc.get("count", len(data) // stride))
        if acc is not None
        else len(data) // stride
    )
    out = data.reshape((-1, stride))[:count]
    _SOURCE_CACHE[key] = out
    return out


def matrix(e):
    a = (
        parse_floats(child(e, "matrix"))
        if child(e, "matrix") is not None
        else np.eye(4, dtype=np.float32).ravel()
    )
    return a.reshape((4, 4)).astype(np.float32)


def node_world(node, parent=np.eye(4, dtype=np.float32), out=None):
    if out is None:
        out = {}
    cur = parent @ matrix(node)
    sid = node.get("sid") or node.get("id") or node.get("name")
    if sid:
        out[sid] = cur
    for n in children(node, "node"):
        node_world(n, cur, out)
    return out


def scene_transform(root):
    vs = next((x for x in root.iter() if tag(x) == "visual_scene"), None)
    if vs is None:
        return np.eye(4, dtype=np.float32), {}
    tops = children(vs, "node")
    worlds = {}
    for n in tops:
        node_world(n, np.eye(4, dtype=np.float32), worlds)
    # The supplied files use a Z-up root with centimetres.  Keep the exporter
    # transform exactly, including its 0.01 scale and axis handedness.
    rootnode = next((n for n in tops if (n.get("id") or n.get("name")) == "Root"), None)
    return (
        matrix(rootnode) if rootnode is not None else np.eye(4, dtype=np.float32)
    ), worlds


def xform_xyz(v, m):
    q = np.c_[v, np.ones(len(v), dtype=np.float32)] @ m.T
    return q[:, :3].astype(np.float32)


def xform_nrm(v, m):
    q = v @ np.linalg.inv(m[:3, :3])
    q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-20)
    return q.astype(np.float32)


def texture_map(root):
    out = {}
    for im in (x for x in root.iter() if tag(x) == "image"):
        out[im.get("id")] = (child(im, "init_from").text or "").strip()
    # material -> diffuse image filename, retaining every original map name
    mats = {}
    for eff in (x for x in root.iter() if tag(x) == "effect"):
        tex = next((x for x in eff.iter() if tag(x) == "texture"), None)
        if tex is not None:
            sam = tex.get("texture")
            samnode = next(
                (x for x in eff.iter() if tag(x) == "newparam" and x.get("sid") == sam),
                None,
            )
            surf = (
                next((x for x in samnode.iter() if tag(x) == "source"), None)
                if samnode is not None
                else None
            )
            surfid = (surf.text or "").strip() if surf is not None else ""
            surfnode = next(
                (
                    x
                    for x in eff.iter()
                    if tag(x) == "newparam" and x.get("sid") == surfid
                ),
                None,
            )
            imageid = (
                (
                    next(
                        (x for x in surfnode.iter() if tag(x) == "init_from"), None
                    ).text
                    or ""
                ).strip()
                if surfnode is not None
                and next((x for x in surfnode.iter() if tag(x) == "init_from"), None)
                is not None
                else surfid
            )
            mats[eff.get("id")] = out.get(imageid, imageid)
    matfile = {}
    for ma in (x for x in root.iter() if tag(x) == "material"):
        inst = next((x for x in ma if tag(x) == "instance_effect"), None)
        matfile[ma.get("id")] = mats.get(
            (inst.get("url") if inst is not None else "").lstrip("#"), ""
        )
    return matfile


def parse_doc(data):
    # Element ids can be recycled after the preceding XML tree is freed.
    # Never match a controller in one creature to an older creature.
    _SOURCE_CACHE.clear()
    root = ET.fromstring(data)
    rootmat, worlds = scene_transform(root)
    matfile = texture_map(root)
    geoms = {g.get("id"): g for g in root.iter() if tag(g) == "geometry"}
    ctrls = [c for c in root.iter() if tag(c) == "controller"]
    # controller-to-node mapping also gives the material symbol and node name
    inst = {}
    for n in root.iter():
        ic = next((x for x in n if tag(x) == "instance_controller"), None)
        if ic is not None:
            inst[ic.get("url", "").lstrip("#")] = (n, ic)
    # Rest positions are deliberately exposed in the exporter mesh's native
    # Y-up centimetre space.  This is the space used by the animation SMDs.
    try:
        invroot = np.linalg.inv(rootmat)
    except np.linalg.LinAlgError:
        invroot = np.eye(4, dtype=np.float32)
    rest = {
        k: (invroot @ v)[:3, 3].astype(np.float32).tolist() for k, v in worlds.items()
    }
    result = []
    all_joints = {}
    for c in ctrls:
        sk = next((x for x in c if tag(x) == "skin"), None)
        if sk is None:
            continue
        gid = sk.get("source", "").lstrip("#")
        g = geoms.get(gid)
        if g is None:
            continue
        # controller skin joint names and inverse bind matrices
        srcs = {x.get("id"): x for x in sk if tag(x) == "source"}
        jsrc = next(
            (x for x in srcs.values() if any(tag(y) == "Name_array" for y in x)), None
        )
        winput = next(
            (
                x
                for x in (list(sk.iter()))
                if tag(x) == "input" and x.get("semantic") == "WEIGHT"
            ),
            None,
        )
        wsrc = srcs.get(
            (winput.get("source", "").lstrip("#") if winput is not None else "")
        )
        names = [
            str(x)
            for x in (source(root, jsrc.get("id")).ravel() if jsrc is not None else [])
        ]
        inv = next(
            (
                x
                for x in sk.iter()
                if tag(x) == "input" and x.get("semantic") == "INV_BIND_MATRIX"
            ),
            None,
        )
        if inv is None:
            raise ValueError("Missing inverse bind matrices")
        if inv is not None:
            raw = source(root, inv.get("source"))
            ib = raw.reshape((-1, 4, 4)).astype(np.float32)
        all_joints.update({n: ib[i].tolist() for i, n in enumerate(names)})
        weights = (
            source(root, wsrc.get("id")).astype(np.float32).ravel()
            if wsrc is not None
            else np.empty(0, np.float32)
        )
        vw = next((x for x in sk if tag(x) == "vertex_weights"), None)
        vcount = parse_ints(child(vw, "vcount"))
        vv = parse_ints(child(vw, "v"))
        joff = int(
            next(
                (x for x in vw if tag(x) == "input" and x.get("semantic") == "JOINT"),
                {},
            ).get("offset", "0")
        )
        woff = int(
            next(
                (x for x in vw if tag(x) == "input" and x.get("semantic") == "WEIGHT"),
                {},
            ).get("offset", "1")
        )
        vwstride = max(joff, woff) + 1
        wb = np.zeros((len(vcount), 4), np.float32)
        bi = np.zeros((len(vcount), 4), np.int32)
        off = 0
        for i, n in enumerate(vcount):
            pairs = []
            for z in range(int(n)):
                rec = vv[off + z * vwstride : off + (z + 1) * vwstride]
                ji = int(rec[joff])
                wi = int(rec[woff])
                if (
                    not 0 <= wi < len(weights)
                    or not 0 <= ji < len(names)
                    or not np.isfinite(weights[wi])
                    or weights[wi] < 0
                ):
                    raise ValueError("invalid skin link")
                pairs.append((float(weights[wi]), ji))
            off += int(n) * vwstride
            pairs = sorted(pairs, reverse=True)[:4]
            tot = sum(x[0] for x in pairs)
            if not tot:
                raise ValueError("empty weighting")
            for z, (ww, jj) in enumerate(pairs):
                wb[i, z] = ww / tot
                bi[i, z] = jj
        mesh = child(g, "mesh")
        vert = child(mesh, "vertices")
        posid = next(
            (
                x.get("source")
                for x in children(vert, "input")
                if x.get("semantic") == "POSITION"
            ),
            None,
        )
        pos = source(root, posid).astype(np.float32)
        # each primitive creates an independent renderable stream with indexed attributes
        for prim in children(mesh, "triangles") + children(mesh, "polylist"):
            ins = children(prim, "input")
            offs = {x.get("semantic"): int(x.get("offset", "0")) for x in ins}
            stride = max(offs.values()) + 1
            nsrc = next(
                (x.get("source") for x in ins if x.get("semantic") == "NORMAL"), None
            )
            usrc = next(
                (
                    x.get("source")
                    for x in ins
                    if x.get("semantic") == "TEXCOORD" and x.get("set", "0") == "0"
                ),
                None,
            )
            if usrc:
                offs["TEXCOORD"] = int(
                    next(
                        x
                        for x in ins
                        if x.get("semantic") == "TEXCOORD" and x.get("source") == usrc
                    ).get("offset", "0")
                )
            nsrc_data = source(root, nsrc) if nsrc else None
            usrc_data = source(root, usrc) if usrc else None
            if not usrc or not nsrc:
                raise ValueError("UV0 and NORMAL inputs required")
            idx = parse_ints(child(prim, "p"))
            if np.any(idx < 0):
                raise ValueError("Negative vertex index")
            faces = []
            vvtx = []
            nrm = []
            uv = []
            orig = []
            cache = {}
            counts = (
                parse_ints(child(prim, "vcount")) if tag(prim) == "polylist" else None
            )
            cur = 0
            polys = []
            if counts is None:
                polys = [
                    idx[i : i + 3 * stride] for i in range(0, len(idx), 3 * stride)
                ]
            else:
                for n in counts:
                    cur += int(n) * stride
                    # fan triangulate the just-read polygon explicitly
                    q = idx[cur - int(n) * stride : cur].reshape(int(n), stride)
                    polys.extend(
                        [np.r_[q[0], q[i], q[i + 1]] for i in range(1, int(n) - 1)]
                    )
            for tri in polys:
                f = []
                for q in np.asarray(tri).reshape(3, stride):
                    key = (
                        int(q[offs["VERTEX"]]),
                        int(q[offs["NORMAL"]]),
                        tuple(usrc_data[int(q[offs["TEXCOORD"]])][:2]),
                    )
                    vi = cache.get(key)
                    if vi is None:
                        pi = int(q[offs.get("VERTEX", 0)])
                        vi = len(vvtx)
                        cache[key] = vi
                        vvtx.append(pos[pi])
                        orig.append(pi)
                        ni = int(q[offs["NORMAL"]]) if "NORMAL" in offs else 0
                        ui = (
                            int(q[offs.get("TEXCOORD", 0)]) if "TEXCOORD" in offs else 0
                        )
                        nrm.append(nsrc_data[ni] if nsrc else [0, 1, 0])
                        uv.append(usrc_data[ui][:2] if usrc else [0, 0])
                    f.append(vi)
                faces.append(f)
            if not faces:
                continue
            orig = np.asarray(orig, np.int32)
            rawxyz = np.asarray(vvtx, np.float32)
            rawnr = np.asarray(nrm, np.float32)
            rawuv = np.asarray(uv, np.float32)
            rawuv[:, 1] = 1.0 - rawuv[:, 1]
            xyz = xform_xyz(rawxyz, rootmat)
            nr = xform_nrm(rawnr, rootmat)
            node, ic = inst.get(c.get("id"), (None, None))
            symbol = None
            # Material symbol is taken directly from the controller instance.
            if ic is not None:
                im = next((x for x in ic.iter() if tag(x) == "instance_material"), None)
                symbol = im.get("target", "").lstrip("#") if im is not None else symbol
            result.append(
                dict(
                    name=(
                        node.get("name") if node is not None else c.get("name", "part")
                    ),
                    controller=c.get("id"),
                    geometry=gid,
                    material=symbol,
                    texture=matfile.get(symbol, ""),
                    xyz=xyz,
                    xyz_raw=rawxyz,
                    uv=rawuv,
                    normals=nr,
                    normals_raw=rawnr,
                    faces=np.asarray(faces, np.int32),
                    weights=wb[orig],
                    bones=bi[orig],
                    joint_names=names,
                    inverse_bind=ib,
                    source_position_index=orig,
                )
            )
    return result, dict(
        root_transform=rootmat,
        joints=all_joints,
        joint_rest_positions=rest,
        axis="Z_UP",
        units_meters=0.01,
        materials=matfile,
    )
