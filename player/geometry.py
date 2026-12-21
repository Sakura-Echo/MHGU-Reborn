import struct, zlib
import numpy as np

def mats(m,r):
 nmat,nt,_,t0,m0=struct.unpack_from('<5I',r,8)
 tex=['-']+[r[t0+76*i+12:t0+76*i+76].split(b'\0')[0].decode().split('-')[-1] for i in range(nt)]
 lut={}
 for i in range(nmat):
    o=m0+i*60; row=struct.unpack_from('<15I',r,o);start=row[13];q=row[6]&0xfff
    names=[tex[struct.unpack_from('<I',r,start+j*12+4)[0]] for j in range(q) if (r[start+12*j]&0xf)==3]
    lut[row[1]]=next((s for s in names if s.endswith('_BM')),'?')
 return [lut.get(zlib.crc32(n.encode())^0xffffffff,'?') for n in m['material_names']]

def geo(m,i):
 w=m['mesh_list'][i];st=w['stride'];nv=w['numVertices'];lo=w['vertexStart']
 v=np.frombuffer(m['vb'],'u1',st*nv,w['streamOff']+lo*st).reshape(-1,st)
 p=v[:,:12].view('<f4')
 ix=np.frombuffer(m['ib'],'<u2',w['numIndices']+1,w['indexStart']*2)
 return p,v,ix
def strips(ix,lo):
 return [s[:-1].astype('i4')-lo for s in np.split(ix,np.flatnonzero(ix==65535)+1) if len(s)>1]

def faces(ix,lo):
 parts=[]
 for s in strips(ix,lo):
  if len(s)<3:continue
  ix=np.stack((s[:-2],s[1:-1],s[2:]),1)
  ix[1::2,:2]=ix[1::2,:2][:,::-1]
  parts.append(ix)
 return np.concatenate(parts)
