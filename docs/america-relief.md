# 分区复建美洲近景地形

适用于已登记下表 17 个区域的 [地形清单](../data/terrain-detail.json)。脚本读取原始栅格和清单中的共边记录，按区域生成独立的三角网。可以单独查看所需输入，不会联网。

在项目根目录执行。默认选取下表 17 个区域。墨西哥路线补图请单独使用 `--routes`。

```sh
python tools/america_relief.py --areas valley patz river --list-inputs
python tools/america_relief.py --list-inputs
```

| 参数 | 区域 | 块数 | 参数 | 区域 | 块数 |
|---|---|---:|---|---|---:|
| valley | 墨西哥谷地、特奥蒂瓦坎 | 18 | patz | 帕茨夸罗湖南岸、锡拉温湖 | 14 |
| river | 河口县、尤里里亚湖 | 22 | otopan | 奥托潘山城和南面通道 | 19 |
| fort | 锡塔夸罗山堡群 | 8 | toluca | 勒曼河源头、希洛特佩克山路 | 15 |
| volcano | 烟峰神山 | 12 | purple | 紫草城、造船司、阿托亚克湖 | 21 |
| iron | 黑岩山铁矿、鳟鱼镇 | 8 | olive | 橄榄村、两湖之间 | 8 |
| cuba | 古巴东部马亚里与科巴矿区 | 25 | central | 古巴中部山地与海岸 | 16 |
| maya | 玛雅潘、乌斯马尔 | 12 | highland | 基切高地、玉米城 | 6 |
| copan | 科潘谷地 | 4 | gateway | 五山城西侧山路 | 8 |
| coast | 图图特佩克城海岸山坡 | 7 | | | |

## 所需资料

- **高程**　使用 [Copernicus DEM GLO-30 和 GLO-90](https://registry.opendata.aws/copernicus-dem/) 的原始地理坐标 GeoTIFF。按清单重命名，例如 `N19W100-30.tif`。完整选择使用 48 幅，其中 32 幅覆盖网格内部，另 16 幅只提供边缘采样。保留源网格和点坐标设置。
- **植被**　准备 [GLCNMO 2013 v3](https://github.com/globalmaps/gm_lc_v3) 西北象限原始栅格，并按需准备 [ESA WorldCover 2021 v200](https://esa-worldcover.org/en/data-access) 的 Map 层。完整选择用到 `N12W093.tif`、`N18W099.tif`、`N18W102.tif`、`N18W105.tif`。若 `--list-inputs` 中的 `cover` 为空，可省略 `--cover`。
- [许可、署名和制图说明](../SOURCES.md#地形冰雪与植被)适用于复建结果。地表模型包含建筑和林冠，不能据此推定历史地面高程。

## 生成地形

依赖 Python 3.10 及以上版本、NumPy、SciPy 和 Rasterio。使用 `--compact` 时另需 Numba。命令复用 [地形生成器](../tools/terrain_detail.py)，可选用[无损压缩](../tools/repack_surfaces.py)。如需增补第二个高程目录，可加 `--extra work/extra-dem`。

```sh
python tools/america_relief.py --areas valley patz river --dem work/dem --cover work/cover --west work/nw.tif --output work/lakes
python tools/america_relief.py --dem work/dem --cover work/cover --west work/nw.tif --output work/america --compact
```

每次使用独立的输出目录。目录中的 `index.json` 只列本次选择的网格，不能覆盖全图索引。各文件按西南角经纬度和跨度命名，例如 `-80_21.5_0.5.bin`。这些分块不含其他地区的旧包。接入工作副本时按三元组替换已有记录或追加缺失记录，保留其他地形。

上表 17 个区域合计 223 块，其中 222 块为新增。相对 v1.5.4，`replace.json` 只在选取 `central` 时列出 `mesh_-80_21.5_0.5`，该块由每边 128 格升级到 256 格。旧网格较稀疏时，接边沿原图绘出的线段取值，保留原有共点。内部全部使用测得的地表高程。

| 跨度 | 块数 | 最细南北格距 |
|---|---:|---:|
| 0.125° | 112 | 约 54 米 |
| 0.25° | 101 | 约 109 米 |
| 0.5° | 10 | 约 217 米 |

54 米级网格只使用 GLO-30 内部样本。平坦地带会合并三角形。表中格距表示可用的最细采样间隔，实际可辨认的地形还取决于缩放、地形起伏和显示区域。

## 墨西哥路线沿线

使用 `--routes` 单独选取南征山口、瓦哈卡、塔尔萨斯河军镇、海滨十城、水獭城等地的路线补图。这一选项与 `--areas` 分开使用，原有 17 个分区的默认选择保持不变。

```sh
python tools/america_relief.py --routes --list-inputs
python tools/america_relief.py --routes --dem work/dem --cover work/cover --west work/nw.tif --output work/mexico-routes --compact
```

这些图使用 41 幅 Copernicus DEM，其中 19 幅 GLO-30、22 幅 GLO-90，含只为相邻地形提供边缘采样的图幅。WorldCover 2021 v200 使用 `N18W099.tif`、`N18W102.tif` 和 `N18W105.tif`。其余植被取 GLCNMO 2013 西北象限。

38 个路线站位的最细南北采样间距由约 217 米降至约 109 米。各块跨度为 0.25°，每边 256 格，实际显示还取决于缩放和边缘过渡。站位覆盖检查逐一核对路线的 `pts` 坐标及周围相邻网格。沿线覆盖检查把 `guides.json` 的折线按经纬网边界分段，统计各段是否有对应的 0.25° 地形。图上可查看较细地形并不意味着路线的历史定位精确到这个距离。

新登记的沿海图幅同时影响 `mesh_-103_19_0.25` 西南角的林地分类。该块也由 `--routes` 重建，原有高程全部保留。
