def _check(value, message):
    if not value: raise ValueError(message)

def _upscale_sharpen(tex_bytes):
    """Return a conservative 2x sharpened BC3 TEX; never changes its UVs."""


    import tex      # local, user-supplied tool
    import numpy as np
    from PIL import Image, ImageFilter

    header = tex.parse(tex_bytes)
    _check(header["version"] == 0xA0, "hunter texture is not an MHGU TEX")
    _check(header["fmt"] == tex.GU_FMT["bc3"], "hunter material is not BC3")
    image = tex.decode(tex_bytes)
    _check(image.ndim == 3 and image.shape[2] == 4, "unexpected material channels")

    # Keep color/alpha semantics intact. LANCZOS is used only for the 2x
    # material upscale; the small unsharp radius preserves existing art.
    # Alpha stores material data. Process it independently so premultiplied
    # resampling cannot erase the RGB of highly reflective metallic regions.
    source = Image.fromarray(np.ascontiguousarray(image[:,:,:3]))
    size=(source.width*2,source.height*2)
    up=source.resize(size,Image.Resampling.LANCZOS)
    up=up.filter(ImageFilter.UnsharpMask(radius=1.2,percent=63,threshold=3))
    alpha=Image.fromarray(np.ascontiguousarray(image[:,:,3])).resize(size,Image.Resampling.BILINEAR)
    enhanced=np.dstack([np.asarray(up),np.asarray(alpha)])
    return preserve_maps(tex_bytes, tex.encode_gu(enhanced, "bc3", tex.full_mips(up.width, up.height)))


def preserve_maps(source, hi):
    # Reuse the entire original mip chain verbatim. Upsample each BC4 alpha
    # block by expanding the packed 3-bit selectors, with identical endpoints.
    # This preserves material ids and the emission/specular mask exactly.
    import tex,numpy as np
    a,b=map(tex.parse,(source,hi))
    fmt=tex.FMT_GU[a['fmt']]
    _check(a['fmt']==b['fmt'] and a['mips']+1==b['mips'] and (a['width']*2,a['height']*2)==(b['width'],b['height']),'mips')
    def layout(t):return tex.gu_layout(t['width'],t['height'],t['mips'],fmt)
    old,new=layout(a),layout(b)
    _check([row[:4]+row[5:] for row in old]==[row[:4]+row[5:] for row in new[1:]],'tile pitch')
    dst=bytearray(b['data'][:new[1][4]]+a['data'])
    _check(len(dst)==len(b['data']),'chain size')
    if fmt=='bc3':
        src=np.frombuffer(a['data'],dtype='u1')
        w,h,pitch,bh,_,_=old[0]
        blocks=src[tex.bl_offsets(w,h,pitch,bh)[...,None]+np.arange(8)]
        selectors=np.sum(blocks[:,:,2:].astype('u8') << (8*np.arange(6,dtype='u8')),axis=2,dtype='u8')
        vals=(selectors[:,:,None] >> (3*np.arange(16,dtype='u8')))&7
        ids=vals.reshape(h,w,4,4).transpose(0,2,1,3).reshape(h*4,w*4)
        tile=ids.repeat(2,0).repeat(2,1).reshape(h*2,4,w*2,4).transpose(0,2,1,3).reshape(h*2,w*2,16)
        q=np.sum(tile << (3*np.arange(16,dtype='u8')),axis=2,dtype='u8')
        target=blocks.repeat(2,0).repeat(2,1)
        target[:,:,2:]=q[:,:,None] >> (8*np.arange(6,dtype='u8'))
        np.frombuffer(dst,'u1')[tex.bl_offsets(*new[0][:4])[...,None]+np.arange(8)]=target
    out=hi[:-len(dst)]+bytes(dst)
    if fmt=='bc3':
        _check(np.array_equal(tex.decode(source)[:,:,3].repeat(2,0).repeat(2,1),tex.decode(out)[:,:,3]),'BC4 mask')
    return out
