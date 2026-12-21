# 地图高清化工具

这里是 Forest Light 地图流程中可以公开复用的基础算法。它们处理 OBJ 地形并生成地形起伏场和水面波纹场，不读取或打包游戏文件、ARC、地图模型、贴图、存档或运行时。

## 小白使用

在仓库根目录运行：

```powershell
python -m unittest discover -s tools/maps
python tools/maps/demo.py
```

`demo.py` 会在 `tools/maps/demo-output/` 生成一份 JSON，包含古代林 2 区和 6 区的示例统计。需要接入游戏时，先用 `terrain_relief` 生成小幅起伏，再由你自己的 ARC 适配器写回地形网格。碰撞边界必须沿用原地图，水体只改材质颜色和波纹，不能改变任务空间。

## OBJ 地形示例

公开版还提供一个不依赖游戏格式的 OBJ 适配器。它保持 `f` 面、`vt` UV 和顶点编号不变，只对边界内的 `v` 顶点加入小幅起伏。固定包围盒边缘。非矩形接缝需要额外核查。

```powershell
python tools/maps/terrain_obj.py tools/maps/fixtures/terrain.obj build/ground.obj --zone 6 --amplitude 0.12
```

可以重复使用 `--group ground` 限制到 OBJ 的某个组。输出文件仍是普通 OBJ，可在 Blender 或 MeshLab 中检查三角面与 UV。导入游戏前仍需要项目私有的 ARC 适配器，并且要重新验证原始碰撞。

## 地图制作流程

1. 备份原始地图 ARC 和碰撞文件。
2. 读取原地形顶点、UV、材质名称和碰撞包络。
3. 只对地面材质采样 `terrain_relief`，并用 `bounded_displacement` 限制幅度。
4. 对水材质采样 `water_ripple`，保留原有水面网格、透明度和 UV 滚动。
5. 重新打包到独立的 Partial ARC。
6. 进入游戏检查地形、植被、水体、阴影和任务碰撞。

本目录没有游戏专用 ARC 解析器，因此无法单独生成可加载的地图 Mod。项目中的 `ice23_groundmesh.py`、`ice20_water.py` 和 `ice24_maps.py` 是历史适配参考，依赖本地 MHGU 工具链和资源，未复制到公开仓库。
