// Fixed light-space grid. All filters here have a footprint expressed in metres.
// Horizontal 576 x 576, vertical 24 layers, nonuniform around the stream.
ivec2 sunTile(int z){return ivec2(z%6,z/6);}
float cellY(int z){return z<16?float(z)*.5-2.:6.+float(z-16)*2.5;}
vec4 sunSample(sampler2D tex,vec3 p){
    vec2 uv=clamp(sunXZ(p)/84.+.5,.5/576.,1.-.5/576.);
    float z=clamp(p.y<=6.?(p.y+2.)*2.:16.+(p.y-6.)*.4,0.,23.);
    int i=int(z);
    vec2 dims=vec2(6.,4.);
    return mix(textureLod(tex,(uv+sunTile(i))/dims,0.),textureLod(tex,(uv+sunTile(min(23,i+1)))/dims,0.),fract(z));
}
vec4 giPlane(sampler2D tex,vec2 coord,int k,int bank){
    return textureLod(tex,(coord+vec2(k%4,k/4+4*bank))/vec2(4.,16.),0.);
}
vec4 giFetch(sampler2D tex,vec3 p,int bank){
    vec3 a=clamp(p+vec3(31.5,1.5,31.5),vec3(0),vec3(63,15,63));
    int k=int(a.y);vec2 uv=(a.xz+.5)/64.;
    return mix(giPlane(tex,uv,k,bank),giPlane(tex,uv,min(k+1,15),bank),fract(a.y));
}
float giFade(vec3 p){
    vec3 w=smoothstep(vec3(0),vec3(4.,2.,4.),vec3(31.5,7.5,31.5)-abs(p-vec3(0,6.,0)));
    return w.x*w.y*w.z;
}
vec3 bounce(sampler2D tex,vec3 p){
    // Banks are additive. Disabling deeper paths does not remove the first hit.
    vec3 v=giFetch(tex,p,0).rgb;
    if(g.cell.w>1.5)v+=giFetch(tex,p,1).rgb;
    return v;
}