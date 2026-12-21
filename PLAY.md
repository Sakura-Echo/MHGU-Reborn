# MHGU Reborn 玩家版 · Windows 入门

**[Forest Light 601 和轰龙 608 本地安装教程](FOREST.md)** · [下载 v0.4 玩家包](https://github.com/wyz1668-oss/MHGU-Reborn/releases/download/v0.4.0-alpha.1/MHGU-Reborn-Player-v0.4.0-alpha.1.zip)

高级入口需要另备专用素材。只有 MHGU 1.4.0 数据时，请用 Play.cmd 体验下方贴图预览。

**v0.4.0-alpha.1 是斩龙局部贴图预览。** 用自己的 Switch 版 MHGU 1.4.0 数据在本机生成补丁。保留原版网格和骨骼，放大并轻度锐化 10 张底图，保留材质遮罩和原有远景贴图。近距离看斩龙身体、发热状态、181 号大剑、男性 741 套装五个部位、白天古代林 2 区岩壁和 6 区树木。游戏内需要自己穿上对应装备。

视频中的高清移植模型、装备雕纹、古代林新增几何、体积雾和光追、DE 整包、Pixel Pack 及付费插件均未随包提供。不要为体验这份预览购买插件。另一个 Shaders 压缩包供开发者使用，玩家不用下载。

## 只需准备一次

1. 使用 64 位 Windows 电脑和支持 Vulkan 的显卡。先装好显卡驱动，预留数 GB 空间。首次安装需要联网。
2. 从 [Python 官网](https://www.python.org/downloads/windows/) 安装 64 位 Python，推荐 3.12。安装器如有 **Add Python to PATH** 请勾选。已有可用的 Python 3.12 可以跳过。
3. 准备自己有权使用的 MHGU 1.4.0 游戏数据。打开数据文件夹，应直接看见下面两层目录。游戏卡带、单个压缩包、XCI、NSP 或 3DS 版不能直接拖入。安装器不提供游戏、密钥或存档。

       data/
         exefs/main
         exefs/sdk
         romfs/nativeNX/arc/...

4. 打开 [发布页](https://github.com/wyz1668-oss/MHGU-Reborn/releases/tag/v0.4.0-alpha.1)，展开 **Assets**，点文件名带 **Player** 的 ZIP。右键点“全部提取”，建议放在 D 盘 Games 下单独的 Reborn 文件夹。解压后能看到 Play.cmd。不要在压缩包内启动。

## 第一次启动

1. 连接手柄，双击 **Play.cmd**。不用管理员权限。首次会在当前文件夹创建独立 Python 环境并安装 NumPy、Pillow。
2. 出现提示后，把上面那个 **data 文件夹**拖进黑色窗口，按回车。拖不了就右键文件夹复制路径，粘贴后按回车。文件夹可以叫别的名字。
3. 等待下载约 709 MB 的 [Enhanced 0.5.0 客户端](https://github.com/dzxrly/MHGURecomp-Enhanced/releases/tag/0.5.0)，程序会核对哈希、解压并检查游戏版本。还会向 [Definitive Edition 上游](https://github.com/Scrimas/MHGU-Definitive-Edition/blob/5c5f062e2af1179fe035c75f4620011c1f82cdb8/tools/tex.py) 下载固定版本的 TEX 工具并核对哈希。第三方内容各自遵循上游许可，[TEX 工具许可](https://github.com/Scrimas/MHGU-Definitive-Edition/blob/v5.0.0/LICENSE)独立于项目 MIT 许可。
4. 看到 **10 textures** 后会启动游戏。第一次编译着色器可能较慢。按游戏提示创建第一栏角色，在村庄正常存档。正常退出时关闭游戏窗口，在游戏内选择退出并确认，等黑色窗口自己关闭。
5. 以后直接双击 **Play.cmd**。不会重复生成补丁。请保留数据文件夹位置。没有自动战斗、自动运镜或倒计时。

| 双击哪个文件 | 作用 |
| --- | --- |
| Play.cmd | 加载贴图补丁，正常进入游戏 |
| Original.cmd | 同一个独立存档，关闭本包贴图补丁，方便比较 |
| Hunt601.cmd | 仅限第一栏角色已在村庄存档。输入 Y 后由 QuickHunt 接取斩龙任务并从 2 区开始，入场后用手柄操作 |
| Setup.cmd | 只安装或重新选择游戏目录，完成后再点 Play.cmd |

**不要从集会所存档直接用 Hunt601**，可能崩溃。不确定时先用 Play 回村存档。快速任务建议先备份。三个入口共用这份存档，请逐个运行。

## 出错了怎么办

- 找不到 Python 或 pip 安装失败。检查 Python 版本与网络，关闭后重新双击。若换了 Python，先把本目录的 .venv 改名，再启动。
- 客户端下载超时。手动从上方 Enhanced 链接下载 MHGURecomp-Enhancement-win_x86-64.zip，保持原名放进 PlayerData 文件夹，无需解压，再试一次。
- TEX 下载失败。打开上方 TEX 工具链接，点击 Download raw file，保存为 PlayerData/vendor/tex.py。不要保存网页，不要跳过校验。
- 版本错误或缺少条目。检查是否选择了同时包含 exefs 和 romfs 的目录、版本是否 1.4.0、原文件是否曾被覆盖。换回完整干净的数据后双击 Setup.cmd。
- 没看到变化。用 Play 进入对应地图和任务，靠近观察。打开 PlayerData/play.log 搜索 Reborn-，核对是否出现 9 files 和 archives merged。原版入口不加载这些补丁。此版不会改变怪物轮廓。
- 黑屏或闪退。先退出其他实例，核对驱动，再用 Original 对照。反馈时只摘录错误行，隐去个人路径。不要公开上传存档、完整日志或游戏文件。

## 备份与移除

退出游戏后，将 **PlayerData/home/save** 整个复制到别处保存。配置在 PlayerData/home/mhgurecomp.ini，生成的补丁在 PlayerData/mods。程序只读所选游戏数据。想临时停用补丁请用 Original。若要卸载，先确认备份能读，再移走整个解压目录。请勿把个人游戏目录放在解压目录内。

[93 只大型怪物编号表](docs/monster-status.csv)仅用于查找编号，下载包不含模型。
