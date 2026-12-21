# 从素材到实机的开发流程

以下命令在仓库根目录执行。Windows 先在 cmd 运行 `.venv\Scripts\activate.bat`。第一次使用请先做[离线演示](START-HERE.md)。以下 `work/` 路径是本地工作示例，需要准备自己的素材。不要把游戏数据提交到 GitHub。

## 1　建立基线

分开保存原件、候选和已验收版本。记录模型来源与使用范围、目标任务、游戏版本、昼夜、区域、模型编号、旧包摘要和材质槽。只修改工作副本。用下列命令生成内容清单，输出放在扫描目录外。

```sh
python tools/asset_manifest.py work/input -o work/before.json
```

同一文件名、大小或修改日期不代表内容相同。每次发布换用按内容命名的目录，避免旧缓存。多个补丁改变同一内部路径和类型时，先查清加载顺序。

## 2　怪物模型、蒙皮与材质

以普通斩龙为例，先对照侧面轮廓、头部、前爪、后腿和尾刃长度。Ice 23 保留目标骨架、逆绑定、动画、可见组、破坏与热刃状态。不同怪物需要单独建立对应表，不能照抄斩龙编号。

1. 在建模软件里对齐单位、朝向、关节休息姿态和体型。导出包含蒙皮控制器、逆绑定、顶点法线和 UV0 的三角形 Collada 文件。公开读取器源于 Ice 24 的特定 DAE 导出流程，读取 Root 矩阵、翻转 V，按位置、法线和 UV 拆分接缝。复杂层级、多个材质绑定、非三角凹多边形等先手工整理。仅处理可信本地输入。
2. 先不指定映射，查看 `parts.json` 中各分块的源关节名称，再按目标骨架填写映射。例如 `{"root": 1, "tip": 4}` 仅适用于演示。数字代表目标索引。源权重保留最强四个，合并指向同一目标的影响并重新归一化。
3. 对同一图集区域的分块分别运行。跨区域的眼睛、皮肤和兼容部件先拆开。平铺 UV 请先重新展开。

```sh
python tools/monsters/prepare.py work/body.dae work/inspect
python tools/monsters/prepare.py work/body.dae work/mapped --map work/joints.json --chart body
python tools/monsters/atlas.py work/body.png work/original.png work/eye.png work/color.png
python tools/monsters/atlas.py work/body-n.png work/original-n.png work/eye-n.png work/normal.png --normal --height 2048
```

图集遵循斩龙 4096 参考布局。主体 3456、兼容区 576、眼睛 256，边缘扩展 16 像素，其他尺寸等比例缩放。法线模式限制 XY 长度，需另行核实绿色通道方向。颜色、透明遮罩、法线、发光和状态层分别绑定。

**交接给模型编码器**　NPZ 里有位置、面、UV、法线、切线、权重、骨骼索引和源逆绑定。映射只换索引，不会自动修正关节姿态。目标逆绑定仍要取自目标骨架。检查两侧肩、下颌、牙齿、眼睑、关节和口腔接缝。目标格式的顶点量化、局部关节调色板、包围盒、LOD 与可见组要由本地适配器处理。不能把 NPZ 改扩展名当成游戏模型。

## 3　古代林、其他地图与村庄

只导出地面渲染网格，Y 轴向上。以下例子使用仓库自带的五点平面，运行后应有 1 个顶点变化，4 个角点保持不动。

```sh
python tools/maps/terrain_obj.py tools/maps/fixtures/terrain.obj build/ground.obj --zone 6 --amplitude 0.12 --group ground
python tools/maps/demo.py
```

`--zone` 控制起伏相位，`--amplitude` 是相对模型单位的系数。工具固定 X/Z 包围盒边缘和选中组与其他组共享的点。非矩形接缝、道路与岸线要另行标记并核对。拓扑和 UV 不变，旧法线仍保留，导出前按需重算法线和切线。不要写回碰撞、任务边界或导航。

古代林按昼夜和区域分别检查。先对照地貌再选参数。林地要看树根、草簇是否漂浮，沙漠要看岩石远近切换，村庄要看室内外曝光。地图示例输出波纹与起伏统计，实际水体还要结合流向、岸边深度、原始透明度与 UV 动画调整。Forest Light 的着色器需要宿主渲染接入，单独运行示例不会启用体积雾和光追。

## 4　武器和防具

```sh
python tools/equipment/detail_texture.py work/blade.png work/blade-metal.png --kind metal --scale 2
python tools/equipment/gilt.py work/helm.png work/helm-detail.png --slot helm --size 1024
python tools/equipment/stud.py tools/maps/fixtures/terrain.obj build/rivet.obj --face 1 --radius 5
```

最后一行用于在合成平面上看铆钉。真实装备要换成自己的三角化 OBJ。选正向面，面序号从 1 开始，半径按模型单位设置。工具在面中心按七层轮廓生成 85 个顶点、156 个三角形。新增组 `gilt_stud` 是独立开底装饰，需要再补 UV、材质和权重。原装备流程按 UV 和关节挑选安装点，这里改为手工选面。避免装在弯折处。

头、身、臂、腰、腿分开核查。保留原有轮廓、配色和遮罩，检查持剑、收刀和翻滚。对材质放大后缩小回读，比较颜色和 Alpha 偏差。特殊格式或带裁切的透明图层单独处理。纹理精修不等同于几何细化。

## 5　编码与 Partial ARC 打包

**工具边界**　进入这一步需要已经编码的同类型游戏条目或完整编辑版 ARC。原项目使用本地 MOD / TEX 编码器、材质绑定和专用客户端。这里没有提供通用的 DAE → 游戏 MOD 或 PNG → 游戏 TEX 转换。准备好数据后，下面的命令可以实际生成补丁。

在原件副本中保持 `nativeNX/arc/...` 层级。以 `work/nativeNX/arc/enemy/em080_00.arc` 为基线。先看索引和内部名称，再选一种方式生成补丁。

```sh
python tools/partial_arc.py list work/nativeNX/arc/enemy/em080_00.arc
python tools/partial_arc.py diff work/nativeNX/arc/enemy/em080_00.arc work/edited.arc work/patch.arc
```

另一种方式只替换一个条目。下方 0 是示例，请按 list 的实际索引和类型选取。payload 需要是已完成游戏格式编码的条目原文。

```sh
python tools/partial_arc.py replace work/nativeNX/arc/enemy/em080_00.arc work/entry.bin work/single.arc --index 0
```

只支持版本 17、ASCII 内部名称、解压总量不超过 512 MiB 的 GU ARC。diff 对比解压内容，要求原版与完整编辑版键集一致。verify 只检查名称和类型匹配、内容变化与容器可读性，不验证模型、材质语义或实际客户端加载。

```sh
python tools/partial_arc.py verify work/nativeNX/arc/enemy/em080_00.arc work/patch.arc
python tools/stage_mod.py work/nativeNX work/nativeNX/arc/enemy/em080_00.arc work/patch.arc build/candidates
```

第二条命令生成 `build/candidates/Reborn-摘要/romfs/nativeNX/partial/Reborn-摘要/arc/enemy/em080_00.arc`，保持原相对路径。使用单条目方案时，两行都换成 `work/single.arc`。不自动挂载、不接触存档。仅在支持该 Partial ARC 目录约定的客户端使用。

## 6　实机验证和回退

1. 退出游戏，备份独立测试配置与存档。在兼容客户端的测试 Mods 目录加入刚生成的整个 Reborn 文件夹。暂时停用冲突候选，保留上一个稳定包。
2. 先看实际加载日志，确认任务、包名、模型和纹理条目。只测试一个候选。若无法加载，检查版本、目录层级、补丁顺序和旧缓存。
3. 记录进入任务、战斗、帧率、显存和正常退出。用相同区域、昼夜、距离、视角和相近动作对照原版。取景有遮挡就补拍。
4. 检查怒态、带电或热刃、断尾、破坏、掉落、收翼与远近切换。分开记录资源加载、运行稳定、取景覆盖和视觉验收。斩龙 601 的草地侧光、尾刃近景、林间逆光是三组参考镜头。
5. 异常时正常退出，移出本轮候选，恢复上一个稳定配置并复测。保留报错、版本号和复现步骤。只有对照环境也异常时再排查公共运行模块。
