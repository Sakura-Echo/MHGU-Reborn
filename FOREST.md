# 斩龙 601 与轰龙 608 · 本地素材安装教程

**先看自己有哪些文件。** 这次公开的是安装器、地图光追烘焙程序和参数。视频工程中的高清模型、专用客户端和场景输入没有开放下载。仅购买 GU、冰原或崛起并不能取得下表中的项目专用文件。请不要为这份安装器购买额外游戏或订阅。

| 你已有的内容 | 入口 | 能看到什么 |
| --- | --- | --- |
| 自备 Switch 版 MHGU 1.4.0 数据 | [Play.cmd 使用说明](PLAY.md) | 原模型、10 张局部增强贴图 |
| 另有完整授权的 ForestLightV41 本地目录 | Forest.cmd，之后 Forest601.cmd | Ice18 斩龙、Ice23 古代林、Ice74 装备、体积雾和硬件光追 |
| 另有轰龙 amber6 与雪山 spindrift3 两份补丁 | Tiger608.cmd | 轰龙 608 和雪山 8 区，不加载古代林光追 |

## 准备工作

1. 使用 Windows x64 和 64 位 Python 3.12。安装时选 Add Python to PATH。建议在游戏数据和素材以外另留至少 10 GiB 空间，首次进入会生成较大的合并缓存。使用短路径，例如 D 盘的 Reborn 文件夹。
2. 从[发布页](https://github.com/wyz1668-oss/MHGU-Reborn/releases/tag/v0.4.0-alpha.1)下载 **Player** 压缩包，右键全部提取到新文件夹。保留旧版和旧存档。Shaders 压缩包仅供开发，不用解压到游戏目录。
3. 确认自己的游戏目录同时包含 exefs/main、exefs/sdk 和 romfs/nativeNX/arc。保留该目录。首次安装要联网下载 Python 依赖、[Enhanced 0.5.0](https://github.com/dzxrly/MHGURecomp-Enhanced/releases/tag/0.5.0) 游戏库与 [DE 工具](https://github.com/Scrimas/MHGU-Definitive-Edition/tree/5c5f062e2af1179fe035c75f4620011c1f82cdb8/tools)。客户端压缩包和 mod.py、arcpack.py、tex.py 会校验 SHA-256。第三方工具遵循各自许可。
4. 601 需要具备 Vulkan 硬件光线查询、加速结构及缓冲区设备地址支持的显卡。视频配置为 3840×2160 输出、DLSS Quality、16 倍各向异性过滤。其他硬件组合尚未验证。

## 601 需要准备哪些素材

文件夹名称可以自定，内部结构如下。只选你信任且有权使用的目录，安装器会运行其中的客户端和插件。不要下载来源不明的 EXE 或 DLL。

    ForestLightV41/
      host/      配套 V4.1 客户端完整目录，含 mhgurecomp.exe、pipelines.list、依赖库和 graphics
      layers/
        MHGU Definitive Edition/
        Glavenus02b3ed378222/       斩龙 em080_00.arc
        Frontier231f0238d8a270/    古代林昼夜 24 个 ARC
        Hunter74170b6171fc47743f/  大剑 181 和男性 741 防具五件
        Ward22e3a7e6daee1459/      通用装备
        PixelPad65/                手柄图标
      build/     grove.bin、river.bin、canopy_alpha.bin、curl.bin
      home/      frontier.wind、river.flow
      RenoDX/    可选，复现视频外置后处理需要自备对应授权版本

每层保留完整 romfs 路径。精确文件名和校验值见 [forest.profile](player/forest.profile)。客户端是项目定制版，普通 Enhanced 的 EXE 无法替代。只需 home 下列出的两个环境文件，不需要他人的存档。无需提供 rt_scene.bin 或 albedo.bin，这两份由安装器生成。外置部分实测使用 RenoDX Lecram 15.6.76、ReShade.ini 及配套运行库。缺少时无法复现该层效果，未验证无插件组合。

## 第一次玩斩龙

1. 双击 **Forest.cmd**。将上面整个 ForestLightV41 文件夹拖入黑色窗口，回车，再拖入自己的游戏数据目录，回车。拖入失败可用“复制文件地址”后粘贴。第一次直接打开 Forest601.cmd 也会先进入普通流程。
2. 等待校验、创建六层目录、按条目重建 31 个补丁、生成光追场景和材质。程序会把重建结果与原始目标合并效果比较，另对两份烘焙文件校验哈希。首次载入时不要关闭命令行。
3. 在第一栏创建自己的角色，进入**村庄**存档并正常退出。已有普通版角色不会自动迁移。想看到同款装备，需在游戏里自行装备对应的男性 741 防具和 181 号大剑。安装器不会修改装备或解锁进度。
4. 双击 **Forest601.cmd**，确认第一栏角色在村庄存档后输入 Y。自动接任务进入古代林 2 区后，用手柄自由操作。不要从集会所存档速进。退出后可重新打开，不限次数。Forest.cmd 可随时返回常规游戏流程。
5. 保留外部素材目录和游戏目录。先退出游戏再备份 PlayerData/Forest601/home/save。安装结果位于 PlayerData/Forest601。需要重装时先备份，移走这个子目录，重新双击 Forest.cmd。

## 轰龙与雪山

先用 Play.cmd 创建普通玩家版的第一栏村庄存档并正常退出。双击 **Tiger608.cmd**，按提示依次拖入本地高清轰龙 em032_00.arc（amber6 r6）和 m03n_a08_spindrift3.arc。请勿使用原版同名 ARC。首次生成后可直接重复启动。它使用 Play.cmd 的独立存档与 Enhanced 客户端，另建自己的 mods 目录。没有换装、自动打怪、自动退出或额外的光追效果。请先备份 PlayerData/home/save。

## 检查和排错

- 缺少文件或哈希不符时，按提示核对具体版本。只有原版数据请使用 Play.cmd。安装器不会把低清贴图冒充移植模型。
- 601 日志在 PlayerData/Forest601/session.log。进入任务后搜索 forest4、ray query enabled、static BLAS 和 trace=。只看到加载菜单不能证明光追已工作。608 日志在 PlayerData/Tiger608/session.log。
- 合并失败时先核对可用空间、游戏版本和路径长度。不要让两个游戏实例同时写入同一存档。不要把存档或包含个人路径的完整日志提交到公开仓库。
- 本地实测使用已在村庄存档的测试角色。601 读取了斩龙、古代林 2 区、181 大剑和五件防具，光追场景 190,574 个三角形、41 张采样纹理，体积雾网格 288×162×128，光追贴图 3584×3584，保存三帧 4K 截图。608 读取了轰龙和雪山 8 区并保存三帧 1080p 截图。两场均正常退出。这是工程机验证，其他电脑和从零创建角色的完整流程还需玩家反馈。
