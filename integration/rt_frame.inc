// Reuse the same index and skinned gl_Position streams that feed the motion-vector pass.
static int rt_kind(const Track *t){
    static const struct {uint32_t n,range,hash,kind;} mesh[]={
#include "actor_tags.inc"
    };
    if(t->itype!=1||t->topo!=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_STRIP||t->n<15)return 0;
    const uint16_t *ix=(const uint16_t*)(idx_map+t->idx_off);
    for(unsigned j=0;j<sizeof(mesh)/sizeof(mesh[0]);j++){
        if(mesh[j].n!=t->n||mesh[j].range!=(uint32_t)(t->vmax-t->vmin+1))continue;
        uint32_t h=2166136261u;
        for(int k=0;k<16;k++)h=(h^ix[(t->n-1)*k/15])*16777619u;
        if(h==mesh[j].hash)return (int)mesh[j].kind;
    }
    return 0;
}
static uint32_t rt_expand(VkSpan *span){
    if(!g_fsr_objvel||!cap_buf||!idx_map)return 0;
    const uint32_t cs=cap_frame&1,ps=cs^1;
    uint32_t n=0,limit=0;
    for(uint32_t k=0;k<ntrk[cs];k++){
        Track *t=&trk[cs][k];if((t->skin||rt_kind(t))&&!t->front)limit+=t->n;
    }
    if(!limit)return 0;
    limit=limit>RT_MAX?RT_MAX:limit;
    *span=vk_transient(16ull*limit,256);if(!span->ptr)return 0;
    uint32_t *dst=span->ptr;
    for(uint32_t j=0;j<ntrk[ps];j++)trk[ps][j].used=0;
    rt.draws=0;
    for(uint32_t k=0;k<ntrk[cs]&&n<limit;k++){
        const Track *t=&trk[cs][k];int kind=rt_kind(t);
        if(rt.frame==200&&kind)LOG("[forest-mesh] idx=%u v=%d skin=%d front=%d topo=%d role=%d\n",t->n,t->vmax-t->vmin+1,t->skin,t->front,t->topo,kind);
        if((!t->skin&&!kind)||t->front)continue;
        Track *p=pair_of(t,cs,ps);
        uint32_t prev=0x7fffffffu;
        if(p&&trk_frame[ps]+1==trk_frame[cs]&&p->vmin==t->vmin&&p->vmax==t->vmax){
            p->used=1;prev=(uint32_t)(p->base-t->base);
        }
        const uint8_t *source=idx_map+t->idx_off;
        uint32_t a=0,b=0,count=0;
        bool list=t->topo==VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
        bool fan=t->topo==VK_PRIMITIVE_TOPOLOGY_TRIANGLE_FAN;
        for(uint32_t j=0;j<t->n&&n<limit;j++){
            uint32_t v=t->itype==1?((const uint16_t*)source)[j]:t->itype==2?((const uint32_t*)source)[j]:t->first+j;
            if(t->restart&&t->itype&&v==(t->itype==1?65535u:0xffffffffu)){count=0;continue;}
            uint32_t q=v+(t->itype?t->vofs:0)+t->base;
            if(q>=CAP_SLOT*2){count=0;continue;}
            if(!count){a=q;count=1;continue;}
            if(count==1){b=q;count=2;continue;}
            if(a!=b&&b!=q&&a!=q){
                *dst++=a|((unsigned)kind<<28);*dst++=b;*dst++=q;*dst++=prev;n++;
            }
            if(list)count=0;
            else {if(!fan)a=b;b=q;}
        }
        rt.draws++;
    }
    return n;
}
static bool rt_sun(VkCommandBuffer cb,float *pc,bool stats){
    VkClearColorValue zero={{0,0,0,0}};
    VkImageSubresourceRange sub={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    rt_barrier(cb);
    vkCmdClearColorImage(cb,forest.img[IMPACT].image,VK_IMAGE_LAYOUT_GENERAL,&zero,1,&sub);
    vkCmdClearColorImage(cb,forest.img[BLADE].image,VK_IMAGE_LAYOUT_GENERAL,&zero,1,&sub);
    if(rt.failed||!rt_load(cb)||!rt_set(&forest.img[TRACE],&forest.img[GI],&rt.set))return false;
    vkCmdFillBuffer(cb,rt.stats.buf,0,rt.stats.size,0);
    VkSpan ids={0};uint32_t n=rt_expand(&ids);pc[86]=(float)n;
    pc[74]=1.f;pc[71]=3.f;
    forest.ubo=vk_transient_copy(pc,sizeof(forest.last),256);
    rt_barrier(cb);
    if(n){
        Bind b[]={{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,NULL,cap_buf,0,VK_WHOLE_SIZE},
            {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,NULL,ids.buf,ids.off,n*16ull},
            {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,NULL,rt.vertices.buf,0,rt.vertices.size},
            FL_U(IMPACT),{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,NULL,rt.stats.buf,0,rt.stats.size},FL_U(BLADE)};
        if(!grove_stage(cb,9,(n+127)/128,1,1,b,6))return false;
        rt_as(cb,&rt.actors,&rt.a,1,n,0);
    }
    rt_as(cb,&rt.world,&rt.t,1,n?2:1,0);
    vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,rt.pipeline);
    vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,rt.pipeLayout,0,1,&rt.set,0,NULL);
    struct {float clock;uint32_t debug,dim,mask;} state={pc[7],stats,RT_DIM,255};
    vkCmdPushConstants(cb,rt.pipeLayout,VK_SHADER_STAGE_COMPUTE_BIT,0,16,&state);
    vkCmdDispatch(cb,RT_DIM/8,RT_DIM/8,1);rt_barrier(cb);
    if(forest.legacy){
        if(!rt_set(&forest.img[OLDTRACE],&forest.img[GI],&rt.prevSet))return false;
        state.debug=0;
        vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,rt.v3ray);
        vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,rt.extraPL[1],0,1,&rt.prevSet,0,NULL);
        vkCmdPushConstants(cb,rt.extraPL[1],VK_SHADER_STAGE_COMPUTE_BIT,0,16,&state);
        vkCmdDispatch(cb,RT_DIM/8,RT_DIM/8,1);rt_barrier(cb);
    }
    struct {uint32_t phase,diagnostic,reset,flags;} pt={(uint32_t)rt.frame,stats,pc[66]<.5f,0};
    vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,rt.paths);
    vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,rt.extraPL[0],0,1,&rt.set,0,NULL);
    vkCmdPushConstants(cb,rt.extraPL[0],VK_SHADER_STAGE_COMPUTE_BIT,0,16,&pt);
    vkCmdDispatch(cb,64,64,16);rt_barrier(cb);
    if(rt.frame++%120==0)LOG("[forest-rt] trace=%ux%u skin_draws=%u skin_tri=%u cap=%u\n",RT_DIM,RT_DIM,rt.draws,n,ntrk[cap_frame&1]);
    return true;
}