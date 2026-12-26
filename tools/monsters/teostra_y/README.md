# 炎王龙 Y 版 · em027_00

这个可选工具把本机的《怪物猎人：世界》炎王龙模型适配到 GU 骨架，输出一个只含五个替换条目的 partial ARC。工具不会安装补丁、启动游戏或改写存档。请只使用自己有权处理的本地素材，勿提交原文件或构建产物。

## 输入版本与提取步骤

### 《世界》Windows Steam 版

实测 App ID `582010`，Build ID [`15539686`](https://steamdb.info/patchnotes/15539686/)，已安装高清材质包 DLC `960781`。可在 Steam 库的 `steamapps/appmanifest_582010.acf` 中核对 `buildid` 和 `InstalledDepots`。

| 内容 | Depot | Manifest |
| --- | --- | --- |
| 本体 | `582011` | `2525674006025364114` |
| 高清材质 | `582012` | `5526886592091189537` |

1. 按 [WorldChunkTool 1.2.2](https://github.com/mhvuze/WorldChunkTool/releases/tag/1.2.2) 的[依赖说明](https://github.com/mhvuze/WorldChunkTool#readme)准备工具和兼容的解压组件。本地使用 [OodleUE 2026-06-04-1357](https://github.com/WorkingRobot/OodleUE/releases/tag/2026-06-04-1357) 的 `msvc-x64-release` 兼容组件，在工具目录中以 `oo2core_8_win64.dll` 为文件名加载。使用默认模式，省略旧版专用的 `-BaseGame`。
2. 从 Steam 的“浏览本地文件”打开安装目录。按下表分别读取两个同名的包，保留内部路径，输出到两个独立目录。不要把普通贴图和高清贴图混在一起。
3. 本次用工具的 `ChunkOTF.AnalyzeChunk` 列出文件，选中目标条目后调用 `ExtractSelected`。最初在 `chunk` 和 `chunkHiPC` 下分别按补丁编号从高到低查找。复核时直接从下表两个 `chunkG0.bin` 重取，九个文件的 SHA-256 全部匹配 `build.py` 的 `EXPECTED`。无需转换模型或重新编码贴图。

| 安装目录下的包 | 包内路径 | 构建参数 |
| --- | --- | --- |
| `chunk/chunkG0.bin` | `em/em027/00/mod/em027_00.mod3` | `--model` |
| `chunk/chunkG0.bin` | `em/em027/00/mot/em027_00/em027_00.lmt` | `--motion` |
| `chunkHiPC/chunkG0.bin` | `em/em027/00/mod/` 下的七张 TEX，文件名见下方 | `--hd` 指向该目录 |

如使用命令行，在两个独立的空工作目录中分别运行 PowerShell 命令 `& "<工具目录>\WorldChunkTool.exe" "<对应的 chunkG0.bin 完整路径>"`，避免同名输出相互覆盖。单包完整解压会占用大量磁盘空间。将两个输出中直接包含 `em` 目录的路径分别赋给下方的 `$world` 和 `$hd`。

### GU 底包

使用 Switch MHGU 西方版 1.4.0 的 `RomFS/nativeNX/arc/enemy/em027_00.arc`。已验证 SHA-256 以 `4a0b66da` 和 `ffe5ca27` 开头的两份 ARC v17，完整摘要见 `GU_HASHES`。两份封装解压后的 591 个条目逐项一致，构建结果相同，可直接使用其中任一份。

## 构建

在仓库根目录运行。建议单独创建 Python 3.12 环境，安装仓库依赖和此工具使用的 OpenCV。

```powershell
python -m pip install -r requirements.txt opencv-python-headless
python tools/monsters/teostra_y/build.py --help
```

以下路径以已准备好的本地文件为例。把前三个变量改为实际根目录。高分辨率纹理目录需要七个以 `em027_00` 开头的 TEX 文件，后缀分别是 `_BML`、`_eye_BML`、`_hair_BM`、`_NM`、`_eye_NM`、`_hair_NM` 和 `_EM`。

```powershell
$gu = 'D:\local\romfs'
$world = 'D:\local\chunk'
$hd = 'D:\local\chunkHiPC'
python tools/monsters/teostra_y/build.py `
  --gu "$gu/nativeNX/arc/enemy/em027_00.arc" `
  --model "$world/em/em027/00/mod/em027_00.mod3" `
  --motion "$world/em/em027/00/mot/em027_00/em027_00.lmt" `
  --hd "$hd/em/em027/00/mod" `
  --output build/teostra-y/em027_00.arc
```

只支持 `build.py` 中列出的输入 SHA-256。输出路径必须是新文件，已有文件会被拒绝。请使用默认 Python 模式运行以保留几何检查。工具复用仓库的 `play.codec()`，如果本地没有缓存，首次运行会联网下载并校验固定版本的 TEX 编解码器。

## 实现与范围

- `model.py` 读取 GU D4 和 World MOD3，调整下颌、颊毛和角根，将网格映射到原骨架及绘制分组。断尾沿用 GU 的独立模型，只调整图集坐标。
- `wings.py` 在绑定姿势下调整双翼轮廓，参考 GU 翼膜权重分配末端影响，并修正翼腕和翼尖的法线。
- `projection.py` 只读 World 动作文件中第 1 号片段的基础姿势，把侧视图上圈选的翼爪和翼缘映射到可见纹素。动作数据不会写入补丁。
- `material.py` 生成 4096 × 4096 的底色、法线和遮罩图集。翼膜、翼爪局部调色只改 BC3 颜色块，保留透明通道。

## 验证

无需游戏文件即可运行输入保护、格式检查及双翼对称性测试。

```powershell
python -m unittest discover -s tools/monsters/teostra_y -v
```

参考环境为 Windows、Python 3.12.10、NumPy 2.5.5、Pillow 13.0.0 和 opencv-python-headless 5.1.0.95。该环境输出的 SHA-256 为 `c9be1e8657c0ab0ce8ecf6e16b538801c5dc7bdd0259c16b51a1d47fa04d72dc`。不同平台的数值运算和压缩实现可能影响摘要。

实机复核时建议在相近体型和镜头下对照 GU 原版，观察收翼行走、转向和展翼时的翼缘，以及正面吼叫时的下颌和鬃毛。GU 骨架与《世界》不同，翼尖弧度和翼爪朝向仍有差异。部位破坏和断尾衔接需另行实机验证。
