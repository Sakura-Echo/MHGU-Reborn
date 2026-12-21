// Light-space location in metres. Query hits carry event heights, not screen depths.
vec4 transmission(sampler2D src,vec2 coord,float y,float feather){
    int n=textureSize(src,0).x;
    ivec2 address=clamp(ivec2((coord/84.+.5)*float(n)),ivec2(0),ivec2(n-1));
    vec4 h=texelFetch(src,address,0);
    vec4 a=texelFetch(src,address+ivec2(0,n),0);
    vec3 leaf=a.xyz*smoothstep(vec3(.025),vec3(.20),h.yzw-y);
    float open=smoothstep(-feather,feather,y-h.x+.035);
    vec3 t=1.-leaf*vec3(.858,.839,.811);
    float beam=t.x*t.y*t.z;
    float skin=floor(a.w*.5);
    return vec4(open*beam,open*(1.-beam),skin*(1.-open),mod(a.w,2.));
}
const vec2 pattern[12]=vec2[12](vec2(.120,.19),vec2(-.299,-.05),vec2(.311,-.32),
    vec2(-.107,.49),vec2(-.265,-.486),vec2(.562,.322),vec2(-.66,.18),vec2(.40,-.678),
    vec2(.105,.837),vec2(-.781,-.38),vec2(.918,-.17),vec2(-.607,.761));
vec4 sunFilter(sampler2D src,vec3 p,float width,int taps,float edge){
    vec2 m=sunXZ(p);
    vec4 sum=vec4(0.);
    for(int i=0;i<taps;i++)
        sum+=transmission(src,m+pattern[i]*width,p.y,edge);
    return sum/float(taps);
}