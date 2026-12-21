# MHGU Reborn · 怪物猎人 XX 高清重制计划

**Forest Light V4.1** · Vulkan · GLSL · Python · [MIT](LICENSE)

我想保留 MHGU 的狩猎节奏和原作配色，同时让古代林的光线穿过树冠，让猎人和斩龙在雾中仍有清晰的轮廓。这个仓库从古代林的光影开始，公开项目中可独立使用和研究的代码。

**当前为开发者源码版。** 可在没有游戏文件的情况下组装和编译着色器。仓库没有可直接游玩的客户端、完整 Mod 包或游戏资源。

## 快速开始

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

宿主片段依赖项目专用的 MHGURecomp 增强客户端、SDL3、Vulkan、VMA 和内部帧数据。此版本未打包宿主、`frontier_probe.h`、`actor_tags.inc`、场景加速结构数据或游戏资产。单独编译这些片段无法生成客户端。完整的怪物适配、装备和地图制作流水线仍在整理中。

欢迎通过 Issues 提交编译环境和最小复现步骤。贡献时请使用可公开分发的原创代码和合成测试数据，移除个人路径、密钥及存档。

## English

MHGU Reborn is an unofficial fan project exploring lighting and visual detail in Monster Hunter Generations Ultimate while preserving the original gameplay. This first source release covers Forest Light V4.1, including volumetric transport, Vulkan ray queries, host integration excerpts and an asset manifest utility.

Run `python build_shaders.py` with Python 3.10+ to assemble the shaders, or add `--compile` with glslc on PATH. No game data is required for either step. The host excerpts depend on external runtime code and generated scene data. This repository cannot build or launch the game by itself.

## License & credits

Original code in this repository is licensed under the [MIT License](LICENSE). Thanks to the MHGURecomp community. This project is unaffiliated with CAPCOM. Game content, trademarks and third-party components belong to their respective owners and are outside this license.
