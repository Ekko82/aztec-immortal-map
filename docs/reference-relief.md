# 六处地理参照的地形

怀庆府、彰德府、岷州卫、诺福克郡、合川钓鱼城和大名府采用同一套分级地形。六处各自的最细南北采样间距与邻近地形有关。平地的三角网会合并，缩小时只显示较粗的层级。

| 地点 | 本次补绘前 | 补绘后 |
|---|---:|---:|
| 怀庆府、彰德府、大名府 | 约 434 米 | 约 109 米 |
| 岷州卫 | 约 34.75 公里 | 约 109 米 |
| 诺福克郡（诺里奇） | 约 34.75 公里 | 约 217 米 |
| 合川钓鱼城 | 约 2.17 公里 | 约 109 米 |

岷州卫与洮州卫分列东经 104° 两侧。补齐东侧高程后，西侧两块 0.5° 地形也按同一边界重算。钓鱼城邻近北纬 30°，南北两幅高程图都参与计算。诺里奇所在纬度的 GLO-90 每度有 800 列、1,200 行，近景每度采用 512 格。其余五处原图均为每度 1,200 行、1,200 列，近景每度采用 1,024 格。

## 来源与复建

在项目根目录执行 [复建脚本](../tools/reference_relief.py)。需要 Python 3.10 或以上、NumPy、SciPy 和 Rasterio。启用 `--compact` 时还需 Numba。脚本只读取本地文件。

- 使用 [NOAA ETOPO 2022](https://doi.org/10.25921/fd45-gt74) 的 60 角秒地表高程图和 [GLCNMO 2013 v3](https://github.com/globalmaps/gm_lc_v3) 的西北、东北象限。跨本初子午线的边缘从两个象限衔接。
- 使用 [Copernicus DEM GLO-90](https://registry.opendata.aws/copernicus-dem/) 的未重投影 GeoTIFF，保留原始像元中心。每幅以西南角图号加 `-90.tif` 命名，例如 [N34E104](https://copernicus-dem-90m.s3.eu-central-1.amazonaws.com/Copernicus_DSM_COG_30_N34_00_E104_00_DEM/Copernicus_DSM_COG_30_N34_00_E104_00_DEM.tif) 命名为 `N34E104-90.tif`。
- 现代地表高程可能包括树冠和建筑。山形和格距可供阅读对照，不能据此断定古城轮廓或当时的地面高程。详见[原始资料与署名](../SOURCES.md#地形冰雪与植被)。

完整复建需要下列 17 幅 GLO-90。其中 N34E114、N36E113、N51W001 仅用于边缘采样。

```text
N29E106 N30E106 N34E103 N34E104 N34E112 N34E113 N34E114
N35E112 N35E113 N35E114 N35E115 N36E113 N36E114 N36E115
N51W001 N52E000 N52E001
```

只复建岷州卫及诺福克郡周围的 20 块概览和过渡地形时，省略 `--dem`。

```sh
python tools/reference_relief.py --etopo work/etopo60.tif --west work/nw.tif --east work/ne.tif --output work/overview
```

加上高程目录后，还会依据[近景清单](../data/terrain-detail.json)复建 96 块地形。多个目录可依次写在 `--dem` 后。

```sh
python tools/reference_relief.py --etopo work/etopo60.tif --west work/nw.tif --east work/ne.tif --dem work/dem --output work/references --compact
```

完整输出有 116 个独立分块和一份局部 `index.json`。每块以西南角经纬度、跨度命名，不要用局部索引覆盖全图。与补绘前同位置的两块是 `103.5_34_0.5` 和 `103.5_34.5_0.5`。压缩会核对解码后的顶点流，检查接边可在工作副本合入后运行 `python tests/terrain.py`。
