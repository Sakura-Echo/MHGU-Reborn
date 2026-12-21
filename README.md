# MHGU Reborn · 怪物猎人 XX 高清重制计划

**[Forest Light 601 和轰龙 608 本地安装教程](FOREST.md)** · [下载 v0.4 玩家包](https://github.com/wyz1668-oss/MHGU-Reborn/releases/download/v0.4.0-alpha.1/MHGU-Reborn-Player-v0.4.0-alpha.1.zip)

高级入口需要另备专用素材。只有 MHGU 1.4.0 数据时，请用 Play.cmd 体验下方贴图预览。

**[玩家版下载](https://github.com/wyz1668-oss/MHGU-Reborn/releases/tag/v0.4.0-alpha.1) · [安装与游玩教程](PLAY.md)**

Play.cmd 在本机生成 10 张增强贴图，保留 GU 原模型。视频中的移植模型和 Forest Light 光追环境暂未打包。[93 只怪物编号表](docs/monster-status.csv)仅供查找。

**[开发工具入门](docs/START-HERE.md)** · [完整开发流程](docs/WORKFLOW.md) · [下载 ZIP](https://github.com/wyz1668-oss/MHGU-Reborn/archive/refs/heads/main.zip) · [MIT](LICENSE)

这个非官方项目希望保留 MHGU 的战斗节奏和美术风格。以斩龙和古代林为例，公开从怪物蒙皮、地图起伏、装备细节到体积光照和增量打包的制作工具。

**开发者工具箱** 无需游戏即可运行合成示例。游戏本体、素材、专用模型与纹理编码器及完整运行客户端不在仓库内，下载后无法直接游玩视频中的版本。

## 先跑一次

Windows 安装 64 位 Python 3.12，解压项目，双击 **Start-Demo.cmd**。首次运行联网安装两项依赖。看到 DEMO OK 后，在 build 下最新的 demo- 文件夹查看贴图、网格和示例补丁。脚本在项目目录内建立独立 Python 环境。

| 想做什么 | 入口 | 输出 |
|---|---|---|
| 读取带蒙皮的怪物模型、映射关节、生成图集 | [怪物制作](tools/monsters/) | NPZ、JSON、PNG |
| 调整地形、生成水面波纹场 | [地图制作](tools/maps/) | OBJ、数值场 |
| 精修甲片、武器材质和铆钉 | [装备制作](tools/equipment/) | PNG、OBJ |
| 增量打包、检查变化、整理测试目录 | [Partial ARC](docs/WORKFLOW.md) | 替换补丁、候选文件夹 |
| 研究体积雾和光线查询 | [Forest Light V4.1](shaders/) | GLSL、可选 SPIR-V |

## Forest Light 独立构建


安装 Python 3.10 或更高版本。在仓库根目录运行以下命令，无需安装 Python 第三方库。

```sh
python build_shaders.py
python -m unittest discover -s tools
```

第一条命令会在 `build/` 中生成 22 个计算着色器和供 C 代码引用的 `grove_glsl.inc`。第二条命令测试本地资源清单工具。

若已安装 [Vulkan SDK](https://vulkan.lunarg.com/) 并能在终端调用 `glslc`，可继续编译 Vulkan 1.2 SPIR-V。

```sh
python build_shaders.py --compile
```

也可用 `--glslc` 指定编译器路径。运行光线查询需要支持对应 Vulkan 扩展的设备和宿主。离线编译不需要 GPU。

## 从哪里读源码

| 模块 | 内容 |
| --- | --- |
| [共享数据](shaders/common.glsl) | 相机、历史帧、猎人和怪物的输入布局 |
| [光线查询](shaders/ray.comp) | 太阳光遮挡与透射层 |
| [雾场](shaders/advect.comp) | 平流、散度、压力和速度投影 |
| [光照注入](shaders/inject.comp) | 与 [体积积分](shaders/integrate.comp) 和 [合成](shaders/compose.comp) 一起阅读 |
| [宿主接入片段](integration/forest.inc) | Vulkan 资源、调度与历史帧管理 |
| [资源清单工具](tools/) | 逐文件计算 SHA-256，检查本地资源变化 |

主目录包含 15 个当前计算阶段。构建脚本还从 v3 和 v4 组装 7 个历史对照阶段。首次发布时，用开发环境中的 shaderc 对组装结果编译，22 份二进制均与本地 V4.1 构建一致。编译器版本变化可能影响二进制输出。

### 接入边界

宿主片段依赖项目专用的 MHGURecomp 增强客户端、SDL3、Vulkan、VMA 和内部帧数据。此版本未打包宿主、`frontier_probe.h`、`actor_tags.inc`、场景加速结构数据或游戏资产。单独编译这些片段无法生成客户端。制作工具与游戏格式编码之间的接口见[开发流程](docs/WORKFLOW.md)。

欢迎通过 Issues 提交编译环境和最小复现步骤。贡献时请使用可公开分发的原创代码和合成测试数据，移除个人路径、密钥及存档。

## English

MHGU Reborn is an unofficial fan project exploring lighting and visual detail in Monster Hunter Generations Ultimate while preserving the original gameplay. The toolkit includes skinned Collada preparation, UV atlas assembly, OBJ terrain relief, equipment detailing and GU partial archive staging. On Windows, install Python 3.12 and run Start-Demo.cmd to test with synthetic data. On other platforms, install requirements.txt in a virtual environment and run python demo.py. The graphics sources cover Forest Light V4.1, including volumetric transport, Vulkan ray queries, host integration excerpts and an asset manifest utility.

Run `python build_shaders.py` with Python 3.10+ to assemble the shaders, or add `--compile` with glslc on PATH. No game data is required for either step. The host excerpts depend on external runtime code and generated scene data. This repository cannot build or launch the game by itself.

## License & credits

Original code in this repository is licensed under the [MIT License](LICENSE). Thanks to the MHGURecomp community. This project is unaffiliated with CAPCOM. Game content, trademarks and third-party components belong to their respective owners and are outside this license.
