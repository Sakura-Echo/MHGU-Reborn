// Private KHR ray-query scene, recorded in the same graphics queue as the camera capture.
// AS buffers are allocated explicitly with the device-address flag. No global VMA settings change.
extern int forest_rt_enabled(void);
#define RT_DIM 3584u
#define RT_MAX 300000u
#define RT_STATS 24
#define RT_OFFSET 917504
typedef struct {VkBuffer buf;VkDeviceMemory mem;VkDeviceAddress addr;VkDeviceSize size;} RtBuffer;
typedef struct {RtBuffer buf;VkAccelerationStructureKHR handle;VkDeviceAddress addr;VkDeviceSize scratch;} RtAccel;
static struct {
    PFN_vkCreateAccelerationStructureKHR create;
    PFN_vkGetAccelerationStructureBuildSizesKHR sizes;
    PFN_vkGetAccelerationStructureDeviceAddressKHR address;
    PFN_vkCmdBuildAccelerationStructuresKHR build;
    PFN_vkGetBufferDeviceAddress getAddress;
    RtBuffer scene,vertices,instances,scratch,stats;
    RtAccel stage,actors,world;
    VkAccelerationStructureGeometryKHR s[2],a,t;
    VkDescriptorSetLayout layout;
    VkPipelineLayout pipeLayout;
    VkPipeline pipeline,paths,v3ray;
    VkDescriptorSetLayout extra[2];VkPipelineLayout extraPL[2];
    VkDescriptorPool pool;
    VkDescriptorSet set,prevSet;
    VkImage image;
    uint32_t opaque,leaves;
    bool built,failed,initialized;
    uint64_t frame;
    uint32_t draws;
} rt;
static void rt_barrier(VkCommandBuffer cb){
    VkMemoryBarrier b={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT,
                       .dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT};
    vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&b,0,NULL,0,NULL);
}
static bool rt_buf(RtBuffer *b,VkDeviceSize n,VkBufferUsageFlags usage){
    b->size=n;
    VkBufferCreateInfo ci={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=n,
        .usage=usage|VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    if(vkCreateBuffer(g_vk.dev,&ci,NULL,&b->buf)!=VK_SUCCESS)return false;
    VkMemoryRequirements mr;vkGetBufferMemoryRequirements(g_vk.dev,b->buf,&mr);
    VkPhysicalDeviceMemoryProperties mp;vkGetPhysicalDeviceMemoryProperties(g_vk.phys,&mp);
    uint32_t i=0;
    for(;i<mp.memoryTypeCount;i++)if((mr.memoryTypeBits&(1u<<i))&&(mp.memoryTypes[i].propertyFlags&VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT))break;
    if(i==mp.memoryTypeCount)return false;
    VkMemoryAllocateFlagsInfo flags={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO,.flags=VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
    VkMemoryAllocateInfo ma={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.pNext=&flags,.allocationSize=mr.size,.memoryTypeIndex=i};
    if(vkAllocateMemory(g_vk.dev,&ma,NULL,&b->mem)!=VK_SUCCESS||vkBindBufferMemory(g_vk.dev,b->buf,b->mem,0)!=VK_SUCCESS)return false;
    VkBufferDeviceAddressInfo addr={.sType=VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO,.buffer=b->buf};
    b->addr=rt.getAddress(g_vk.dev,&addr);
    return b->addr!=0;
}
static VkAccelerationStructureGeometryKHR rt_tri(VkDeviceAddress address,uint32_t count,bool solid){
    VkAccelerationStructureGeometryKHR g={.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR,
        .geometryType=VK_GEOMETRY_TYPE_TRIANGLES_KHR,.flags=solid?VK_GEOMETRY_OPAQUE_BIT_KHR:VK_GEOMETRY_NO_DUPLICATE_ANY_HIT_INVOCATION_BIT_KHR};
    g.geometry.triangles=(VkAccelerationStructureGeometryTrianglesDataKHR){
        .sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_TRIANGLES_DATA_KHR,
        .vertexFormat=VK_FORMAT_R32G32B32_SFLOAT,.vertexData.deviceAddress=address,.vertexStride=12,
        .maxVertex=count*3-1,.indexType=VK_INDEX_TYPE_NONE_KHR};
    return g;
}
static bool rt_as(VkCommandBuffer cb,RtAccel *out,VkAccelerationStructureGeometryKHR *geo,uint32_t n,uint32_t x,uint32_t y){
    bool tlas=out==&rt.world;
    VkAccelerationStructureBuildGeometryInfoKHR bi={.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR,
        .type=tlas?VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR:VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR,
        .flags=out==&rt.stage?VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR:VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_BUILD_BIT_KHR,
        .mode=VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR,.geometryCount=n,.pGeometries=geo};
    if(!cb){
        uint32_t counts[]={x,y};
        VkAccelerationStructureBuildSizesInfoKHR size={.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_SIZES_INFO_KHR};
        rt.sizes(g_vk.dev,VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR,&bi,counts,&size);
        if(!size.accelerationStructureSize||!rt_buf(&out->buf,size.accelerationStructureSize,VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR))return false;
        out->scratch=size.buildScratchSize;
        VkAccelerationStructureCreateInfoKHR ci={.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR,
             .type=bi.type,.buffer=out->buf.buf,.size=out->buf.size};
        if(rt.create(g_vk.dev,&ci,NULL,&out->handle)!=VK_SUCCESS)return false;
        VkAccelerationStructureDeviceAddressInfoKHR ai={.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_DEVICE_ADDRESS_INFO_KHR,
             .accelerationStructure=out->handle};
        out->addr=rt.address(g_vk.dev,&ai);return out->addr!=0;
    }
    bi.dstAccelerationStructure=out->handle;
    bi.scratchData.deviceAddress=rt.scratch.addr;
    VkAccelerationStructureBuildRangeInfoKHR range[2]={{.primitiveCount=x},{.primitiveCount=y}};
    const VkAccelerationStructureBuildRangeInfoKHR *ptr=range;
    rt_barrier(cb);rt.build(cb,1,&bi,&ptr);rt_barrier(cb);
    return true;
}
static bool rt_load(VkCommandBuffer cb){
    if(rt.initialized)return true;
    if(!forest_rt_enabled()||getenv("MHGU_FOREST_NO_RT"))return false;
#define GET(member,name) do{ rt.member=(PFN_##name)vkGetDeviceProcAddr(g_vk.dev,#name);if(!rt.member){LOG("[forest-rt] missing " #name "\n");return false;} }while(0)
    GET(create,vkCreateAccelerationStructureKHR);
    GET(sizes,vkGetAccelerationStructureBuildSizesKHR);
    GET(address,vkGetAccelerationStructureDeviceAddressKHR);
    GET(build,vkCmdBuildAccelerationStructuresKHR);
    GET(getAddress,vkGetBufferDeviceAddress);
#undef GET
    VkPhysicalDeviceAccelerationStructurePropertiesKHR as={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_PROPERTIES_KHR};
    VkPhysicalDeviceProperties2 prop={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&as};
    vkGetPhysicalDeviceProperties2(g_vk.phys,&prop);
    const char *path=getenv("MHGU_RT_SCENE");
    FILE *fp=path?fopen(path,"rb"):NULL;if(!fp)return false;
    uint32_t h[8];if(fread(h,4,8,fp)!=8||h[0]!=0x33474c46||h[1]!=1||!h[2]||!h[3]||h[2]>1000000||h[3]>500000||
       h[4]!=1024||h[5]!=1024||h[6]!=6){fclose(fp);return false;}
    uint64_t bytes=32ull+36ull*(h[2]+h[3])+32ull*h[3]+(uint64_t)h[4]*h[5]*h[6];
    uint64_t albedoBytes=4ull*(h[2]+h[3]);
    VkSpan data=vk_transient(bytes+albedoBytes,256);rewind(fp);
    bool ok=data.ptr&&fread(data.ptr,1,bytes,fp)==bytes&&fgetc(fp)==EOF;fclose(fp);if(!ok)return false;
    const char *mat=getenv("MHGU_PT_ALBEDO");
    fp=mat?fopen(mat,"rb"):NULL;if(!fp)return false;
    uint32_t head[8];
    ok=fread(head,4,8,fp)==8&&head[0]==0x31424c41&&head[1]==1&&head[2]==h[2]&&head[3]==h[3]&&head[4]==4&&head[5]==1&&
       fread((unsigned char*)data.ptr+bytes,1,albedoBytes,fp)==albedoBytes&&fgetc(fp)==EOF;
    fclose(fp);if(!ok)return false;
    bytes+=albedoBytes;
    rt.opaque=h[2];rt.leaves=h[3];
    VkBufferUsageFlags input=VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR|VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    if(!rt_buf(&rt.scene,bytes,input)||!rt_buf(&rt.vertices,36ull*RT_MAX,input)||
        !rt_buf(&rt.instances,2*sizeof(VkAccelerationStructureInstanceKHR),input)||
        !rt_buf(&rt.stats,RT_STATS*4,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT))return false;
    VkBufferCopy copy={data.off,0,bytes};vkCmdCopyBuffer(cb,data.buf,rt.scene.buf,1,&copy);
    rt.s[0]=rt_tri(rt.scene.addr+32,h[2],true);
    rt.s[1]=rt_tri(rt.scene.addr+32+36ull*h[2],h[3],false);
    rt.a=rt_tri(rt.vertices.addr,RT_MAX,true);
    rt.t=(VkAccelerationStructureGeometryKHR){.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR,
        .geometryType=VK_GEOMETRY_TYPE_INSTANCES_KHR,.geometry.instances={.sType=VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_INSTANCES_DATA_KHR,.data.deviceAddress=rt.instances.addr}};
    if(!rt_as(NULL,&rt.stage,rt.s,2,h[2],h[3])||!rt_as(NULL,&rt.actors,&rt.a,1,RT_MAX,0)||!rt_as(NULL,&rt.world,&rt.t,1,2,0))return false;
    VkDeviceSize bytesScratch=rt.stage.scratch;
    if(rt.actors.scratch>bytesScratch)bytesScratch=rt.actors.scratch;
    if(rt.world.scratch>bytesScratch)bytesScratch=rt.world.scratch;
    uint64_t align=as.minAccelerationStructureScratchOffsetAlignment;
    if(!align||!rt_buf(&rt.scratch,bytesScratch+align,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT))return false;
    rt.scratch.addr=(rt.scratch.addr+align-1)&~(align-1);
    VkAccelerationStructureInstanceKHR inst[2]={0};
    for(int i=0;i<2;i++){
        for(int j=0;j<3;j++)inst[i].transform.matrix[j][j]=1.f;
        inst[i].mask=0xff;inst[i].instanceCustomIndex=i;
        inst[i].flags=VK_GEOMETRY_INSTANCE_TRIANGLE_FACING_CULL_DISABLE_BIT_KHR;
        inst[i].accelerationStructureReference=i?rt.actors.addr:rt.stage.addr;
    }
    vkCmdUpdateBuffer(cb,rt.instances.buf,0,sizeof inst,inst);
    const VkDescriptorType types[]={VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
        VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER};
    if(!make_compute(grove_ray,"forest_ray_sunlight",types,6,16,&rt.layout,&rt.pipeLayout,&rt.pipeline))return false;
    if(!make_compute(grove_path,"forest4_transport",types,6,16,&rt.extra[0],&rt.extraPL[0],&rt.paths))return false;
    if(getenv("MHGU_FOREST_LEGACY")&&!make_compute(grove_prev_ray,"forest3_sun",types,6,16,&rt.extra[1],&rt.extraPL[1],&rt.v3ray))return false;
    VkDescriptorPoolSize ps[]={{types[0],32},{types[1],96},{types[2],64}};
    VkDescriptorPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=32,.poolSizeCount=3,.pPoolSizes=ps};
    if(vkCreateDescriptorPool(g_vk.dev,&pi,NULL,&rt.pool)!=VK_SUCCESS)return false;
    rt_as(cb,&rt.stage,rt.s,2,rt.opaque,rt.leaves);
    rt.initialized=true;
    LOG("[forest-rt] static BLAS triangles=%u leaves=%u alpha=1024x1024x6 scratch=%llu map=%u\n",h[2],h[3],(unsigned long long)bytesScratch,RT_DIM);
    return true;
}
static bool rt_set(TexBackend *tex,TexBackend *light,VkDescriptorSet *result){
    if(*result && rt.image==light->image)return true;
    VkDescriptorSetAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=rt.pool,.descriptorSetCount=1,.pSetLayouts=&rt.layout};
    if(vkAllocateDescriptorSets(g_vk.dev,&ai,result)!=VK_SUCCESS)return false;
    VkWriteDescriptorSetAccelerationStructureKHR accel={.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET_ACCELERATION_STRUCTURE_KHR,
        .accelerationStructureCount=1,.pAccelerationStructures=&rt.world.handle};
    VkDescriptorImageInfo im={.imageView=vk_image_view(tex,VK_IMAGE_VIEW_TYPE_2D,tex->format,0,1,0,1,(VkComponentMapping){0},tex->aspect),.imageLayout=VK_IMAGE_LAYOUT_GENERAL};
    VkDescriptorBufferInfo scene={rt.scene.buf,0,rt.scene.size},stats={rt.stats.buf,0,rt.stats.size};
    VkDescriptorImageInfo gi={.imageView=vk_image_view(light,VK_IMAGE_VIEW_TYPE_2D,light->format,0,1,0,1,(VkComponentMapping){0},light->aspect),.imageLayout=VK_IMAGE_LAYOUT_GENERAL};
    VkDescriptorBufferInfo dyn={rt.vertices.buf,0,rt.vertices.size};
    VkWriteDescriptorSet wr[6];
    for(int k=0;k<6;k++)wr[k]=(VkWriteDescriptorSet){.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=*result,.dstBinding=k,
        .descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER};
    wr[0].descriptorType=VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR;wr[0].pNext=&accel;wr[1].pBufferInfo=&scene;
    wr[2].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;wr[2].pImageInfo=&im;wr[3].pBufferInfo=&stats;
    wr[4].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;wr[4].pImageInfo=&gi;wr[5].pBufferInfo=&dyn;
    vkUpdateDescriptorSets(g_vk.dev,6,wr,0,NULL);rt.image=light->image;
    return true;
}