# 第一次使用 MHGU Reborn

## 我能直接玩视频里的版本吗？

游玩请看[玩家安装教程](../PLAY.md)，当前提供局部贴图预览。下文介绍制作工具。双击演示可以看到一张金属贴图如何加工、一块地面如何起伏、一个模型怎样带着骨骼权重转换，以及怎样只打包变动的内容。它不会安装游戏，也不会更改存档。想制作实际游戏补丁，请先跑完示例，再读[开发流程](WORKFLOW.md)。

## Windows 从零开始

1. 从 [GitHub 下载 ZIP](https://github.com/wyz1668-oss/MHGU-Reborn/archive/refs/heads/main.zip)。也可以在仓库首页点绿色 **Code → Download ZIP**。不需要注册账号或安装 Git。
2. 右键 ZIP，选“全部解压”。打开里面有 `README.md` 和 `Start-Demo.cmd` 的文件夹。不要在压缩包里直接运行。建议放在普通可写目录，例如 `D:\MHGU-Reborn-main`。
3. 从 [Python 官网](https://www.python.org/downloads/windows/) 安装 64 位 Python，建议 3.12。若安装程序提供 **Add Python to PATH**，请勾选。已经有 Python 3.10 或更高版本可以先试。
4. 双击 **Start-Demo.cmd**。首次需要联网下载 NumPy 和 Pillow。脚本在当前文件夹创建独立的 `.venv` 环境，无需管理员权限，也无需显卡驱动或游戏文件。
5. 窗口显示 `OK` 和 `DEMO OK` 后，打开 `build` 中最新的 `demo-随机字符` 文件夹。每次演示都会新建一份。只想先看效果，直接双击下面三张 PNG。

| 文件 | 可以看到什么 |
|---|---|
| input.png → armor.png、metal.png | 合成纹样原图、金属甲片细节和拉丝效果 |
| atlas.png | 主体、兼容区和眼睛共用一张纹理的布局 |
| mesh/parts.json、part-000.npz | 用记事本看前者。后者是程序读取的几何和权重数组 |
| flat.obj → terrain.obj | 用 Blender 导入 Wavefront OBJ，对照中心点高度和四个固定角点 |
| stud.obj | 在第一个三角面上新建的立体铆钉，放大或切换线框查看 |
| arc/ | 虚构的两个条目。补丁只改其中一个，不能拿进游戏 |
| manifest.json | 输出网格的文件大小和校验值 |

`build` 下还有组装好的着色器源码。首次演示没有编译 GPU 二进制文件。需要编译时参见[首页](../README.md)。

## 用自己的图片试一次

把一张有权使用的方形贴图复制到刚解压的文件夹，命名为 `input.png`。在资源管理器地址栏输入 `cmd`，按回车。复制下面一行，按回车。

```bat
.venv\Scripts\python.exe tools\equipment\gilt.py input.png build\my-helm.png --slot helm --size 1024
```

打开 `build\my-helm.png` 与原图对比。再次运行请换一个输出名字。金属表面的细节只适合装备颜色贴图，不要拿法线图或透明遮罩试这个命令。

## 不想双击脚本，或使用 macOS / Linux

Windows 在项目目录的命令提示符中逐行运行以下命令。若只有 `py` 命令，第一行改成 `py -3 -m venv .venv`。

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python test_workflow.py
python demo.py
```

macOS / Linux 用 `python3 -m venv .venv` 和 `source .venv/bin/activate` 替换前两行。命令行路径使用正斜杠。当前验证平台为 Windows，其他平台尚未实测。

## 常见问题

- **窗口闪退或没有 Python**　从地址栏打开 cmd，运行 `python --version` 或 `py -3 --version`。重新安装后要开新窗口。再手动运行 `Start-Demo.cmd` 查看错误。
- **No module named numpy / PIL**　使用上面创建的虚拟环境，确认窗口左边显示 `(.venv)`，再运行安装依赖的命令。
- **File exists**　换一个未使用的文件名或文件夹名。无需删除先前成果。
- **没有 glslc**　普通演示不需要。仅当你主动运行 `--compile` 时才需要 Vulkan SDK。
- **没有游戏启动按钮**　这个仓库没有附带运行客户端。请不要把演示 ARC、PNG、NPZ 或 OBJ 直接复制到游戏目录。
- **反馈问题**　在 [Issues](https://github.com/wyz1668-oss/MHGU-Reborn/issues) 写明系统、Python 版本、命令和报错末尾几行。删掉个人路径，不要附带游戏文件、存档或密钥。
