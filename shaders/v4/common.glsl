// hdr-less Vulkan scene, prior to HUD. All spatial coordinates are in metres.
layout(set=0,binding=0,std430) readonly buffer Frame {
    vec4 proj,eyeTime,rightDt,upGain,fwdValid;
    vec4 oldProj,oldEye,oldRight,oldUp,oldFwd;
    vec4 hero,beast,heroSpeed,beastSpeed,axes,swing,control,cell,options;
    vec4 oldSwing,oldJitter,render;
} g;
const vec3 sun=vec3(.118,.870,-.478);
const vec3 low=vec3(-28,-1.5,-28);
const float dx=.25;
const ivec3 airDim=ivec3(224,40,224);
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
vec3 rayAt(vec2 uv){
    vec2 xy=(2.*uv-1.)*vec2(1,-1)/g.proj.xy;
    return g.fwdValid.xyz+g.rightDt.xyz*xy.x+g.upGain.xyz*xy.y;
}
float eyeZ(float d){return d>.9999999?84.:clamp(.01*g.proj.w/(d+g.proj.z),.01,84.);}
vec2 sunXZ(vec3 p){return p.xz-p.y*(sun.xz/sun.y);}
ivec2 airIx(ivec3 i){i=clamp(i,ivec3(0),airDim-1);return i.xz+224*ivec2(i.y%8,i.y/8);}
vec4 airFetch(sampler2D m,vec3 p){
    vec3 q=clamp((p-low)/dx-.5,vec3(0.),vec3(airDim-1));
    int lo=int(q.y),hi=min(lo+1,39);
    vec2 x=(q.xz+.5)/224.;
    vec2 a=(x+vec2(lo%8,lo/8))/vec2(8,5),b=(x+vec2(hi%8,hi/8))/vec2(8,5);
    return mix(textureLod(m,a,0.),textureLod(m,b,0.),fract(q.y));
}
vec4 turbulence(sampler2D m,vec3 coord){
    vec3 q=fract(coord)*64.;
    int lo=int(q.y),hi=(lo+1)&63;
    vec2 x=(q.xz+1.5)/66.;
    return mix(textureLod(m,(x+vec2(lo%8,lo/8))/8.,0.),textureLod(m,(x+vec2(hi%8,hi/8))/8.,0.),fract(q.y));
}
ivec2 address(ivec2 px,int k){return px+ivec2(k%8,k/8)*ivec2(g.cell.xy);}
vec4 planeFetch(sampler2D atlas,vec2 uv,int k){
    vec2 pos=clamp(uv,.5/g.cell.xy,1.-.5/g.cell.xy);
    return textureLod(atlas,(pos+vec2(k%8,k/8))/vec2(8.,g.cell.z/8.),0.);
}
vec4 volumeFetch(sampler2D atlas,vec2 uv,float k){
    k=clamp(k,0.,g.cell.z-1.);
    int i=int(k);return mix(planeFetch(atlas,uv,i),planeFetch(atlas,uv,min(i+1,int(g.cell.z)-1)),fract(k));
}
// 0 .. 72 m, denser sampling for the water, blades and near-body wakes.
float zAt(float k){return 5.*(exp2(k*3.944858/g.cell.z)-1.);}
float layerAt(float z){return log2(1.+z*.2)*(g.cell.z/3.944858);}
float segment(vec3 p,vec3 a,vec3 b){
    vec3 l=b-a;return length(p-a-l*sat(dot(p-a,l)/max(dot(l,l),.0001)));
}