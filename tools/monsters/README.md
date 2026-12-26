# 怪物模型与贴图

先按[入门教程](../../docs/START-HERE.md)安装依赖并在命令提示符中激活环境。下面的命令使用演示目录里的文件，先用实际生成的目录名替换 demo-ABC。

```sh
python tools/monsters/prepare.py build/demo-ABC/sample.dae build/sample-mapped --map build/demo-ABC/map.json --chart body
python tools/monsters/atlas.py build/demo-ABC/armor.png build/demo-ABC/metal.png build/demo-ABC/input.png build/sample-atlas.png --width 512 --height 512
```

[开发流程](../../docs/WORKFLOW.md)说明了 DAE 导出要求、目标骨架映射、材质和游戏格式的交接。示例是人工生成的测试三角形。

## 怪物资源包检查工具

monster_package.py 用来检查一个你已经拥有并有权使用的怪物资源包。它只读取
monster.json 和包内文件，输出 SHA-256 清单。它不会提取原版游戏、生成模型、
修改 ARC，也不会把离线检查当成实机验收。

运行：

    python tools/monsters/monster_package.py path\to\package -o report.json

ready_for_review 只表示元数据包含模型、贴图、材质和骨架字段，不表示授权已核实，
也不表示游戏加载、动画、部位破坏或画质验收已经通过。

本工具不包含游戏文件、模型、贴图、ARC、存档或第三方依赖。

## 麒麟银白版（em011_00）

`kirin_silver.py` 是可选的本地构建工具。它把麒麟模型映射到 GU 的 25 根骨骼，保留原有材质和显隐组，将断角表面放入破坏后显示的组。输出仅含一个模型和三张贴图，不改动作、任务或存档。

需要自行准备有权使用的 GU 原始 ARC、World 模型和高清贴图。工具按完整 SHA-256 校验每个输入。贴图目录中需要以 `em011_00` 开头的九个 TEX 文件，后缀见 `TEXTURES`。首次运行会通过项目的 `play.codec()` 下载并校验 TEX 编解码器，需要联网。

### GU 版本与 ARC 取法

本地配套的 Switch MHGU 为西方版 1.4.0，Title ID 为 `0100770008DD8000`，`ExeFS/main` 的 Build ID 前 8 字节为 `FB08F1D20FD1204F`。仅凭这组标识无法进一步区分美区和欧区。

1. 从自己已有的、已应用更新的 RomFS 中取出 `nativeNX/arc/enemy/em011_00.arc`。这里使用已有的 RomFS 目录，未记录最初的主机导出工具。请避开 `partial` 下的模组文件。
2. 用 `Get-FileHash -Algorithm SHA256 .\em011_00.arc` 对照 `kirin_silver.py` 的 `GU_HASHES`。以下任一完整摘要匹配即可直接传给 `--gu`，无需重打包。

| SHA-256 前缀 | 字节数 | 封装 |
| --- | ---: | --- |
| `bddd36e2` | 23,020,688 | zlib 头 `78 01`，条目间有填充 |
| `24e32de3` | 10,440,917 | zlib 头 `78 9c`，条目连续存放 |

两份 ARC v17 解压后，543 个条目的顺序、名称、类型和内容均相同。用 zlib 级别 6 逐条重压第一份，保留首个数据偏移、更新长度与偏移并连续写入，可逐字节复现第二份。两者本地构建的补丁也逐字节相同。`audit.json` 的 `base` 记录实际输入摘要。

### 运行麒麟构建工具

在仓库根目录运行，替换示例路径，并指定尚不存在的输出目录。请使用正常模式运行 Python，保留几何校验。

```sh
python tools/monsters/kirin_silver.py --gu local/gu/em011_00.arc --model local/world/em011_00.mod3 --textures local/chunkHiPC/em/em011/00/mod --out build/kirin-v2
```

检查输出目录下的 `audit.json` 和 `KirinSilver-*/romfs`。工具回读 partial ARC，核对骨架、索引、顶点、UV 和蒙皮权重。已验证的构建包含 39,126 个顶点、37,772 个三角形，断角面包含 28 个顶点和 26 个三角形。它不会启动游戏或自动安装。实机验收时请单独加载该目录，避免与其他麒麟补丁叠加，检查登场、放电、破角前后和倒地时的表现。

仅运行合成测试可使用 `python -m unittest discover -s tools/monsters -p test_kirin_silver.py`。请勿提交本地输入和构建产物。
