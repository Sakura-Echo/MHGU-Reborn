// Standalone forest lighting experiment. No changes to game shaders or game data.
#include "frontier_probe.h"
#include "grove_glsl.inc"
#include <stdio.h>
#include <SDL3/SDL_keyboard.h>

typedef struct {
    VkBuffer buf;
    VmaAllocation mem;
    void *mapped;
    uint64_t seq, frame, bytes;
    unsigned w,h;
} GroveReadback;
extern int forest_swing(float xyzr[4]);
#include "rt_core.inc"
enum GroveImage { TRACE,IMPACT,BLADE, CANOPY,BED,NOISE,AIR,TMPFLOW,DIVG,PRESS0,PRESS1,CASTER,HOT,FLARE,VOL0,VOL1,SUMMED,ALT_SCENE,ORIG_MAP,ORIG_GRID,ALT_AIR,ALT_VOL0,ALT_VOL1,OLDTRACE,GI,BEAMS,CANDIDATE,HISTORY0,HISTORY1,REF0,REF1,PREDICT,OMEGA,GROVE_COUNT };
static struct {
    bool failed,was5,was6,disabled,split,init;
    unsigned frames;
    VkDescriptorSetLayout set[19];
    VkPipelineLayout layout[19];
    VkPipeline pipe[19];
    TexBackend img[GROVE_COUNT],thumb;
    bool ready, ultra, interactive, glow,legacy,wake,rttest,airtest,bladetest,onetest,exposure,softSun;
    uint32_t width,height,layers;
    uint64_t lastFrame;
    unsigned tick,missing;
    IcePose previousPose;
    float last[88];
    float clock;
    VkSpan ubo;
    GroveReadback rb[3];
    const char *stills;
    unsigned first,endShot,step;
    float strength;
} forest;

// Only the test launcher opts in. Save the exact input and output of the same scene
// before the user interface, and touch mapped memory only after its submission retires.
static void forest_retire(void){
    for(int i=0;i<3;i++){
        GroveReadback *r=&forest.rb[i];
        if(!r->seq || vk_completed_seq()<r->seq)continue;
        vmaInvalidateAllocation(g_vk.vma,r->mem,0,VK_WHOLE_SIZE);
        char path[128];
        snprintf(path,sizeof path,"shots/pair_%05llu_%ux%u.rgba",(unsigned long long)r->frame,r->w,r->h);
        FILE *fp=fopen(path,"wb");
        if(fp){if(fwrite(r->mapped,1,r->bytes,fp)!=r->bytes)LOG("[grove] incomplete pair %s\n",path);fclose(fp);}
        snprintf(path,sizeof path,"shots/fluid_%05llu.f16",(unsigned long long)r->frame);
        FILE *diag=fopen(path,"wb");
        if(diag){
            fwrite((unsigned char*)r->mapped+r->bytes,1,8+224*224*8*(forest.wake?2:1),diag);
            fclose(diag);
        }
        if(rt.initialized&&!rt.failed){
            uint32_t *v=(uint32_t*)((unsigned char*)r->mapped+r->bytes+RT_OFFSET);
            LOG("[forest-hit] frame=%llu rays=%u solid=%u actor=%u leaf_test=%u holes=%u leaves=%u multi=%u tri16=%u blade=%u blade_moving=%u drift16=%u beast16=%u armour16=%u\n",(unsigned long long)r->frame,v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],v[9],v[10],v[11],v[12]);
            LOG("[forest-path] frame=%llu paths=%u hit1=%u hit2=%u hit3=%u nee=%u light1=%u light23=%u light3=%u\n",(unsigned long long)r->frame,v[13],v[14],v[15],v[16],v[17],v[18],v[19],v[20]);
        }
        r->seq=0;
    }
}
static void forest_reset(void){
    for(int i=0;i<3;i++){
        GroveReadback *r=&forest.rb[i];
        if(r->buf)vk_defer_buffer(r->buf,r->mem);
        *r=(GroveReadback){0};
    }
    if(forest.thumb.image){
        vk_views_forget(&forest.thumb);vk_defer_image(forest.thumb.image,forest.thumb.mem);
        forest.thumb=(TexBackend){0};
    }
    for(int i=0;i<GROVE_COUNT;++i){
        TexBackend *b=&forest.img[i];if(b->image){vk_views_forget(b);vk_defer_image(b->image,b->mem);}
        *b=(TexBackend){0};
    }
    rt.image=VK_NULL_HANDLE;rt.set=rt.prevSet=VK_NULL_HANDLE;
    forest.failed=false;forest.ready=false;forest.lastFrame=0;forest.tick=0;forest.missing=0;
}
static GroveReadback *forest_pair(uint64_t fr){
    if(!forest.stills)return NULL;
    forest_retire();
    bool full=false;
    const char *s=forest.stills;
    while(*s){
        char *tail;unsigned long at=strtoul(s,&tail,10);
        if(tail==s)break;
        if(at==fr){full=true;break;}s=tail+(*tail==',');
    }
    if(!full && !(forest.step&&fr>=forest.first&&fr<=forest.endShot&&(fr-forest.first)%forest.step==0))return NULL;
    unsigned w=full?ow:1280,h=full?oh:720;
    if(!full&&!forest.thumb.image&&!own_image(&forest.thumb,VK_FORMAT_R8G8B8A8_UNORM,w,h,
       VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_SAMPLED_BIT))return NULL;
    for(int i=0;i<3;i++){
        GroveReadback *r=&forest.rb[i];if(r->seq)continue;
        if(!r->buf){
            VkBufferCreateInfo bi={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=(uint64_t)ow*oh*8+1024*1024,.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT};
            VmaAllocationCreateInfo ai={.usage=VMA_MEMORY_USAGE_AUTO,.flags=VMA_ALLOCATION_CREATE_HOST_ACCESS_RANDOM_BIT|VMA_ALLOCATION_CREATE_MAPPED_BIT};
            VmaAllocationInfo info;
            if(vmaCreateBuffer(g_vk.vma,&bi,&ai,&r->buf,&r->mem,&info)!=VK_SUCCESS)return NULL;
            r->mapped=info.pMappedData;
        }
        if(w>ow||h>oh)return NULL;
        r->frame=fr;r->w=w;r->h=h;r->bytes=(uint64_t)w*h*8;r->seq=vk_pending_seq();
        return r;
    }
    return NULL;
}
static void forest_save(VkCommandBuffer cb,TexBackend *scene,GroveReadback *r,int after){
    if(!r)return;
    VkImageSubresourceLayers layer={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
    VkImage src=scene->image;
    vk_full_barrier(cb);
    if(r->w!=ow){
        VkImageBlit b={.srcSubresource=layer,.dstSubresource=layer,.srcOffsets={{0,0,0},{(int)ow,(int)oh,1}},
            .dstOffsets={{0,0,0},{(int)r->w,(int)r->h,1}}};
        vkCmdBlitImage(cb,src,VK_IMAGE_LAYOUT_GENERAL,forest.thumb.image,VK_IMAGE_LAYOUT_GENERAL,1,&b,VK_FILTER_LINEAR);
        vk_full_barrier(cb);
        src=forest.thumb.image;
    }
    VkBufferImageCopy copy={.bufferOffset=after?r->bytes/2:0,.imageSubresource=layer,.imageExtent={r->w,r->h,1}};
    vkCmdCopyImageToBuffer(cb,src,VK_IMAGE_LAYOUT_GENERAL,r->buf,1,&copy);
    vk_full_barrier(cb);
}
static bool grove_tex(int i,uint32_t w,uint32_t h,VkFormat fmt,const char *file){
    TexBackend *im=&forest.img[i];
    if(!own_image(im,fmt,w,h,VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_STORAGE_BIT|
                  VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT))return false;
    if(!file)return true;
    FILE *fp=fopen(file,"rb");if(!fp)return false;
    const uint64_t bytes=(uint64_t)w*h*8;
    VkSpan staging=vk_transient(bytes,256);
    bool ok=staging.ptr && fread(staging.ptr,1,bytes,fp)==bytes && fgetc(fp)==EOF;
    fclose(fp);if(!ok)return false;
    VkBufferImageCopy region={.bufferOffset=staging.off,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={w,h,1}};
    VkCommandBuffer up=vk_upload_cmd();
    vkCmdCopyBufferToImage(up,staging.buf,im->image,VK_IMAGE_LAYOUT_GENERAL,1,&region);
    vk_full_barrier(up);
    return true;
}
static bool forest_prepare(void){
    if(forest.ready)return true;
    const VkFormat hf=VK_FORMAT_R16G16B16A16_SFLOAT,f=VK_FORMAT_R32_SFLOAT;
    uint32_t w=forest.width*8,h=forest.height*(forest.layers/8);
    if(!grove_tex(PREDICT,1792,1120,hf,NULL)||!grove_tex(OMEGA,1792,1120,hf,NULL))return false;
    if(!grove_tex(GI,256,1024,hf,NULL)||!grove_tex(BEAMS,576*6,576*4,hf,NULL))return false;
    if(forest.legacy&&!grove_tex(OLDTRACE,RT_DIM,RT_DIM*2,hf,NULL))return false;
    for(int i=CANDIDATE;i<=((forest.wake&&!forest.legacy)?REF1:HISTORY1);i++)if(!grove_tex(i,ow,oh,hf,NULL))return false;
    if(!grove_tex(BLADE,1792,1120,VK_FORMAT_R32_UINT,NULL))return false;
    if(!grove_tex(TRACE,RT_DIM,RT_DIM*2,hf,NULL)||!grove_tex(IMPACT,1792,1120,VK_FORMAT_R32_UINT,NULL))return false;
    if(!grove_tex(CANOPY,2048,2048,hf,"canopy.bin")||!grove_tex(BED,1024,1024,hf,"river.bin")||
       !grove_tex(NOISE,528,528,hf,"curl.bin")||!grove_tex(CASTER,1536,1536,VK_FORMAT_R32_UINT,NULL)||
       !grove_tex(HOT,(rw+7)/8,(rh+7)/8,hf,NULL)||!grove_tex(FLARE,1,1,hf,NULL))return false;
    for(int i=AIR;i<=PRESS1;i++)if(!grove_tex(i,1792,1120,i<DIVG?hf:f,NULL))return false;
    for(int i=VOL0;i<=SUMMED;i++)if(!grove_tex(i,w,(i==SUMMED?h:h*2),hf,NULL))return false;
    if((forest.legacy||forest.wake)&&!grove_tex(ALT_SCENE,ow,oh,VK_FORMAT_R8G8B8A8_UNORM,NULL))return false;
    if(forest.wake&&(!grove_tex(ALT_AIR,1792,1120,hf,NULL)||!grove_tex(ALT_VOL0,w,forest.exposure||forest.legacy?h:h*2,hf,NULL)||!grove_tex(ALT_VOL1,w,forest.exposure||forest.legacy?h:h*2,hf,NULL)))return false;
    forest.ready=true;
    LOG("[forest4] initialized version=4.1 solar=separate froxels=%ux%ux%u air=224x40x224 shadows=2048+1536 depth=%ux%u out=%ux%u interact=%d fire=%d\n",
        forest.width,forest.height,forest.layers,rw,rh,ow,oh,(int)forest.interactive,(int)forest.glow);
    return true;
}
static bool grove_stage(VkCommandBuffer cb,int pass,uint32_t gx,uint32_t gy,uint32_t gz,Bind *args,int n){
    const char *src[]={grove_casters,grove_ember,grove_advect,grove_divergence,grove_pressure,grove_project,grove_inject,grove_integrate,grove_compose,grove_skin,grove_prev_advect,grove_prev_inject,grove_prev_compose,grove_prefilter,grove_resolve,grove_predict,grove_old_inject,grove_old_integrate,grove_old_compose};
    const char *names[]={"forest_casters","forest_ember","forest_advect","forest_divergence","forest_pressure","forest_project","forest_inject","forest_integrate","forest_compose","forest_skin","forest_prev_advect","forest_prev_inject","forest_prev_compose","forest4_prefilter","forest4_resolve","forest4_predict","forest4_old_inject","forest4_old_integrate","forest4_old_compose"};
    Bind all[12]={{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,NULL,forest.ubo.buf,forest.ubo.off,sizeof(forest.last)}};
    memcpy(all+1,args,n*sizeof(Bind));
    VkDescriptorType types[12];for(int i=0;i<=n;i++)types[i]=all[i].type;
    if(!make_compute(src[pass],names[pass],types,n+1,0,&forest.set[pass],&forest.layout[pass],&forest.pipe[pass]))return false;
    VkDescriptorSet set=make_set(forest.set[pass],all,n+1);if(!set)return false;
    vk_full_barrier(cb);
    vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,forest.pipe[pass]);
    vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,forest.layout[pass],0,1,&set,0,NULL);
    vkCmdDispatch(cb,gx,gy,gz);
    return true;
}
#define FL_S(i) SAMPLED(&forest.img[(i)])
#define FL_L(i) LINEAR(&forest.img[(i)])
#define FL_U(i) STORAGE(&forest.img[(i)])
#define FL_RUN(pass,x,y,z,...) do{Bind binds[]={__VA_ARGS__};if(!grove_stage(cb,pass,x,y,z,binds,sizeof binds/sizeof *binds))return false;}while(0)
// Diagnostic runs only. Work on a private copy of this exact frame.
static void scene_duplicate(VkCommandBuffer cb,TexBackend *scene,TexBackend *target){
    VkImageSubresourceLayers plane={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
    VkImageCopy copy={.srcSubresource=plane,.dstSubresource=plane,.extent={ow,oh,1}};
    vk_full_barrier(cb);
    vkCmdCopyImage(cb,scene->image,VK_IMAGE_LAYOUT_GENERAL,target->image,VK_IMAGE_LAYOUT_GENERAL,1,&copy);
    vk_full_barrier(cb);
}
#include "rt_frame.inc"
static bool forest_dispatch(VkCommandBuffer cb,TexBackend *scene,GroveReadback *rb,float *pc,unsigned tick){
    if(!forest_prepare())return false;
    uint32_t w=(forest.width+7)/8,h=(forest.height+7)/8;
    if(!rt_sun(cb,pc,rb!=NULL)){
        if(!rt.failed)LOG("[forest-rt] unavailable, using V2 visibility fallback\n");
        rt.failed=true;pc[74]=0.f;forest.ubo=vk_transient_copy(pc,sizeof(forest.last),256);
    }
    VkSpan mainFrame=forest.ubo;
    if(pc[74]>.5f)FL_RUN(13,72,72,24,FL_S(TRACE),FL_U(BEAMS));
    VkClearColorValue zero={{0,0,0,0}};
    VkImageSubresourceRange level={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    vk_full_barrier(cb);
    vkCmdClearColorImage(cb,forest.img[CASTER].image,VK_IMAGE_LAYOUT_GENERAL,&zero,1,&level);
    FL_RUN(0,(rw+7)/8,(rh+7)/8,1,SAMPLED(&img_depth),LINEAR(scene),FL_U(CASTER),FL_U(HOT));
    FL_RUN(1,1,1,1,FL_S(HOT),FL_U(FLARE));

    if((rb||!forest.legacy)&&forest.wake)scene_duplicate(cb,scene,&forest.img[ALT_SCENE]);
    for(int ref=(int)forest.wake;ref>=0;--ref){
    int air=ref?ALT_AIR:AIR;
    int a=(ref?ALT_VOL0:VOL0)+(forest.frames&1),b=(ref?ALT_VOL0:VOL0)+1-(forest.frames&1);
    if(ref){
        float noWake[88];memcpy(noWake,pc,sizeof noWake);if(forest.airtest)noWake[72]=0.f;
        if(forest.bladetest)noWake[75]=0.f;
        if(forest.rttest)noWake[71]=0.f;
        if(forest.onetest)noWake[71]=1.f;
        forest.ubo=vk_transient_copy(noWake,sizeof noWake,256);
    }else forest.ubo=mainFrame;
    vk_full_barrier(cb);
    vkCmdClearColorImage(cb,forest.img[PRESS0].image,VK_IMAGE_LAYOUT_GENERAL,&zero,1,&level);
    if(ref&&forest.legacy)FL_RUN(10,28,40,28,FL_L(air),FL_L(BED),FL_L(NOISE),FL_S(FLARE),FL_U(TMPFLOW),FL_U(IMPACT),FL_U(BLADE));
    else {
        FL_RUN(15,28,40,28,FL_L(air),FL_U(PREDICT),FL_U(OMEGA));
        FL_RUN(2,28,40,28,FL_L(air),FL_L(BED),FL_L(NOISE),FL_S(FLARE),FL_U(TMPFLOW),FL_U(IMPACT),FL_U(BLADE),FL_L(PREDICT),FL_S(OMEGA));
    }
    FL_RUN(3,28,40,28,FL_S(TMPFLOW),FL_U(DIVG));
    for(int j=0;j<(forest.ultra?12:8);j++)
        FL_RUN(4,28,40,28,FL_S(DIVG),FL_S(PRESS0+(j&1)),FL_U(PRESS0+1-(j&1)));
    FL_RUN(5,28,40,28,FL_S(TMPFLOW),FL_S(PRESS0),FL_U(air));
    if(ref&&forest.legacy)FL_RUN(11,w,h,forest.layers,FL_L(CANOPY),FL_L(BED),FL_L(NOISE),FL_L(air),FL_U(CASTER),FL_S(FLARE),FL_L(b),FL_U(a),FL_S(OLDTRACE));
    else FL_RUN((ref&&forest.exposure)?16:6,w,h,forest.layers,FL_L(CANOPY),FL_L(BED),FL_L(NOISE),FL_L(air),FL_U(CASTER),FL_S(FLARE),FL_L(b),FL_U(a),FL_L(BEAMS),FL_L(GI));
    FL_RUN((ref&&(forest.exposure||forest.legacy))?17:7,w,h,1,FL_S(a),FL_U(SUMMED));
    if(ref&&forest.legacy&&!rb)continue;
    if(!ref)forest_save(cb,(forest.legacy||forest.wake)?&forest.img[ALT_SCENE]:scene,rb,0);
    TexBackend *out=ref?&forest.img[ALT_SCENE]:scene;
    if(ref&&forest.legacy)FL_RUN(12,(ow+7)/8,(oh+7)/8,1,SAMPLED(&img_depth),FL_L(SUMMED),FL_S(FLARE),STORAGE(out),FL_S(OLDTRACE));
    else {
        FL_RUN((ref&&forest.exposure)?18:8,(ow+7)/8,(oh+7)/8,1,SAMPLED(&img_depth),FL_L(SUMMED),FL_S(FLARE),STORAGE(out),FL_L(BEAMS),FL_L(GI),FL_U(CANDIDATE));
        int history=(ref?REF0:HISTORY0);
        FL_RUN(14,(ow+7)/8,(oh+7)/8,1,FL_S(CANDIDATE),FL_L(history+1-(forest.frames&1)),FL_U(history+(forest.frames&1)),STORAGE(out));
    }
    }
    vk_full_barrier(cb);
    forest_save(cb,scene,rb,1);
    if(rb){
        if(rt.initialized&&!rt.failed){
            VkBufferCopy c={0,rb->bytes+RT_OFFSET,RT_STATS*4};
            rt_barrier(cb);vkCmdCopyBuffer(cb,rt.stats.buf,rb->buf,1,&c);
        }
        VkBufferImageCopy diag={.bufferOffset=rb->bytes,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={1,1,1}};
        vkCmdCopyImageToBuffer(cb,forest.img[FLARE].image,VK_IMAGE_LAYOUT_GENERAL,rb->buf,1,&diag);
        // A real horizontal slice through the humid layer at world height 1.875 m.
        diag.imageOffset=(VkOffset3D){(13%8)*224,(13/8)*224,0};
        diag.imageExtent=(VkExtent3D){224,224,1};diag.bufferOffset+=8;
        vkCmdCopyImageToBuffer(cb,forest.img[AIR].image,VK_IMAGE_LAYOUT_GENERAL,rb->buf,1,&diag);
        if(forest.wake){
            diag.bufferOffset+=224*224*8;
            vkCmdCopyImageToBuffer(cb,forest.img[ALT_AIR].image,VK_IMAGE_LAYOUT_GENERAL,rb->buf,1,&diag);
        }
        vk_full_barrier(cb);
    }
    return true;
}
#undef FL_S
#undef FL_L
#undef FL_U
#undef FL_RUN

static void forest_render(VkCommandBuffer cb,TexBackend *scene,const CamRecord *cam,bool reset,float frameMS){
    if(!forest.init){
        forest.init=true;forest.strength=ice14_cfg("MHGU_GROVE",2.f);
        forest.stills=getenv("MHGU_GROVE_PAIRS");const char *s=getenv("MHGU_GROVE_CLIP");
        if(s)sscanf(s,"%u,%u,%u",&forest.first,&forest.endShot,&forest.step);
        forest.legacy=forest.stills&&getenv("MHGU_FOREST_LEGACY");
        forest.airtest=forest.stills&&getenv("MHGU_FOREST_WAKE_TEST");
        forest.rttest=forest.stills&&getenv("MHGU_FOREST_RT_TEST");
        forest.bladetest=forest.stills&&getenv("MHGU_FOREST_BLADE_TEST");
        forest.onetest=forest.stills&&getenv("MHGU_FOREST_ONE_TEST");
        forest.softSun=getenv("MHGU_SOFT_SUN")!=NULL;
        LOG("[forest4] sun shoulder=%s\n",forest.softSun?"soft":"balanced");
        forest.exposure=forest.stills&&getenv("MHGU_FOREST_EXPOSURE_TEST");
        forest.wake=forest.exposure||forest.onetest||forest.legacy||forest.airtest||forest.rttest||forest.bladetest;
        forest.ultra=getenv("MHGU_FOREST_ULTRA")!=NULL;
        forest.interactive=getenv("MHGU_FOREST_STILL")==NULL;
        forest.glow=getenv("MHGU_FOREST_NOLIGHT")==NULL;
        forest.width=forest.ultra?288:192;forest.height=forest.ultra?162:108;forest.layers=forest.ultra?128:96;
    }
    if(forest.strength<=0||forest.failed||scene->format!=VK_FORMAT_R8G8B8A8_UNORM||scene->width!=ow||scene->height!=oh||
       !img_depth.image||img_depth.width!=rw||img_depth.height!=rh||
       !(cam->proj[0]>.01f&&cam->proj[5]>.01f&&cam->proj[10]<-.999f&&cam->proj[14]<0))return;
    uint64_t fr=vk_frame_counter()+1;if(forest.lastFrame==fr)return;
    IcePose p={0};frontier_read(&p);
    if(!p.n&&forest.lastFrame+1==fr&&forest.missing<3){forest.missing++;p=forest.previousPose;}
    else if(p.n)forest.missing=0;
    if(!p.n||p.area!=2){forest.lastFrame=0;forest.tick=0;return;}
    const bool *keys=SDL_GetKeyboardState(NULL);
    if(keys){
        bool k5=keys[SDL_SCANCODE_F5],k6=keys[SDL_SCANCODE_F6];
        if(k5&&!forest.was5){forest.disabled=!forest.disabled;forest.split=false;}
        if(k6&&!forest.was6){forest.split=!forest.split;forest.disabled=false;}
        forest.was5=k5;forest.was6=k6;
    }
    if(forest.disabled)return;
    double eye[3];eye_of(cam,eye);
    float pc[88]={cam->proj[0],cam->proj[5],cam->proj[10],cam->proj[14]};
    for(int i=0;i<3;i++){
        pc[4+i]=(float)eye[i]*.01f;pc[8+i]=cam->view[i*4];pc[12+i]=cam->view[i*4+1];pc[16+i]=-cam->view[i*4+2];
        if(!isfinite(pc[4+i])||!isfinite(pc[8+i])||!isfinite(pc[12+i])||!isfinite(pc[16+i]))return;
    }
    bool continuous=forest.lastFrame+1==fr&&forest.lastFrame&&p.tick>=forest.tick&&p.tick-forest.tick<=8;
    float dt=continuous?(p.tick==forest.tick?0.f:fminf(.05f,fmaxf(.008f,frameMS*.001f))):1.f/60.f;
    forest.clock+=dt;
    pc[7]=forest.clock;pc[11]=dt;pc[15]=forest.strength;
    float dot=0,shift=0;
    for(int i=0;i<3;i++){dot+=pc[16+i]*forest.last[16+i];float q=pc[4+i]-forest.last[4+i];shift+=q*q;}
    pc[19]=continuous&&!reset&&dot>.87f&&shift<6.25f?1:0;
    memcpy(pc+20,forest.last,20*sizeof(float));
    for(int i=0;i<2&&i<p.n;i++){
        const IceBody *body=&p.body[i];float *actor=pc+40+4*i;
        actor[0]=body->x*.01f;actor[1]=body->y*.01f;actor[2]=body->z*.01f;actor[3]=i?body->scale:1.f;
        pc[56+2*i]=body->ax;pc[57+2*i]=body->az;
        if(continuous&&forest.previousPose.n>i&&forest.previousPose.body[i].id==body->id){
            float ds=0.f;
            for(int j=0;j<3;j++){float v=actor[j]-forest.last[40+4*i+j];ds+=v*v;}
            if(ds<2.25f)for(int j=0;j<3;j++){
                float old=forest.last[48+4*i+j];
                float dv=dt>0.f?(actor[j]-forest.last[40+4*i+j])/dt:old;
                pc[48+4*i+j]=old*.60f+fminf(22.f,fmaxf(-22.f,dv))*.40f;
            }
        }
    }
    if(forest_swing(pc+60)){
        float ds=0.;for(int j=0;j<3;j++){float v=pc[60+j]-pc[40+j];ds+=v*v;}
        if(ds>49.f||pc[63]>3.f)pc[63]=0.f;
    }
    memcpy(pc+76,forest.last+60,16);memcpy(pc+80,forest.last+64,8);
    pc[84]=rw;pc[85]=rh;pc[87]=forest.softSun?0.f:1.f;
    pc[64]=cam->jitter[0];pc[65]=cam->jitter[1];pc[66]=continuous?1:0;pc[67]=forest.split?.5f:0;
    pc[68]=forest.width;pc[69]=forest.height;pc[70]=forest.layers;pc[72]=forest.interactive;pc[73]=forest.glow;pc[75]=1.f;
    forest.ubo=vk_transient_copy(pc,sizeof pc,256);
    GroveReadback *rb=forest_pair(fr);
    if(!forest_dispatch(cb,scene,rb,pc,p.tick)){
        if(rb)rb->seq=0;
        forest.failed=true;LOG("[forest4] ERROR initializing air or scattering pass, bypass\n");return;
    }
    forest.lastFrame=fr;forest.previousPose=p;forest.tick=p.tick;
    memcpy(forest.last,pc,sizeof pc);
    if(forest.frames++%60==0||(rb&&rb->w==ow)||pc[63]>0.f||!pc[19]||rb)
        LOG("[forest4] frame=%llu clock=%.3f tick=%u hist=%d hero=%.2f,%.2f,%.2f v=%.2f,%.2f beast=%.2f,%.2f v=%.2f,%.2f swing=%.2f view=%.3f,%.3f,%.3f eye=%.2f,%.2f,%.2f\n",
           (unsigned long long)fr,pc[7],p.tick,(int)pc[19],pc[40],pc[41],pc[42],pc[48],pc[50],pc[44],pc[46],pc[52],pc[54],pc[63],pc[16],pc[17],pc[18],pc[4],pc[5],pc[6]);
}
