# 装备高清化工具（小白教程）

`detail_texture.py` 是一个不依赖游戏文件的贴图细节候选工具。它把你自己拥有的 PNG 放大，并根据材质加入很轻的金属拉丝、皮革颗粒、布料织纹、木纹或法线微变化。

## 使用方法

按[入门教程](../../docs/START-HERE.md)安装依赖并激活虚拟环境。把自己的贴图放在一个工作文件夹，然后在仓库根目录运行：

```powershell
python tools/equipment/detail_texture.py "我的贴图.png" "输出/大剑_BM.png" --kind metal --scale 2
python tools/equipment/detail_texture.py "我的防具.png" "输出/防具_BM.png" --kind leather --scale 2
```

可选材质有 `metal`、`leather`、`cloth`、`wood`、`normal` 和 `plain`。`normal` 只适合已有切线法线图，工具不会猜测贴图的 UV、材质槽或 ARC 条目。

## 放回游戏前的流程

1. 用 `tools/asset_manifest.py` 为原始贴图和候选贴图生成清单。
2. 在你自己的 ARC 工作区内绑定候选，保持原始文件备份。
3. 先做离线 ARC round-trip 检查，再启动游戏。
4. 在近景、战斗、受击、发光和部位破坏状态分别检查。
5. 通过实机画质验收后，再把候选记录到自己的版本清单。

这个工具只生成 PNG。它不包含游戏、模型、提取的贴图、ARC 打包器、存档或第三方插件，也不会自动安装 Mod。

## Ice 74 金属装备细节

`gilt.py` 是项目 Ice 74 鎏金装备流程中可公开复用的贴图算法。它以原图的金属分离和颜色为基础，加入 UV 空间的金属拉丝、暗色材质颗粒、细微织纹和局部边缘明暗。不同装备部位使用不同的固定随机种子，输出可重复。

```powershell
python tools/equipment/gilt.py "我的胸甲.png" "输出/胸甲-gilt.png" --slot body --size 1024
python tools/equipment/gilt.py "我的头盔.png" "输出/头盔-gilt.png" --slot helm --size 2048
```

可选部位是 `helm`、`arm`、`body`、`wst` 和 `leg`。这里的 `wst` 表示腰部。算法只处理 PNG 像素，不能代替 UV、材质槽、骨骼或 ARC 适配。原始 Ice 74 脚本还需要项目专用 ARC、`forge`、GU 纹理编解码器和游戏资源，这些没有放入公开仓库。

## 立体铆钉

```sh
python tools/equipment/stud.py tools/maps/fixtures/terrain.obj build/rivet.obj --face 1 --radius 5
```

用 Blender 检查新增的 gilt_stud 组。仅接受正索引三角面。需要手动补充 UV、材质与骨骼权重。详见[开发流程](../../docs/WORKFLOW.md)。
