# GSHHG 海岸、湖岸与 WDBII 水系

本页供希望核对或修改地图轮廓的读者使用。北美河网、亚洲河段、历史湖群和其他独立图源见[地图资料与使用说明](../SOURCES.md)。

## 原始数据和许可

本图使用 [Basemap 高精度数据包 2.0.0](https://pypi.org/project/basemap-data-hires/2.0.0/#files) 中的 [GSHHG 2.3.6](https://www.soest.hawaii.edu/pwessel/gshhg/)。Basemap 发布者使用 GMT 5.x 提取相关几何数据。若要比对同一版本，请从该页取得 `basemap_data_hires-2.0.0-py3-none-any.whl`。这是 ZIP 格式的 Python 包，可直接读取，核对数据时无须安装 Basemap。

[上游资料说明](https://www.soest.hawaii.edu/pwessel/gshhg/README.TXT)区分两类几何。GSHHS 用闭合多边形表示陆地、湖泊与湖中岛。海岸主要来自 World Vector Shoreline（WVS），湖泊及其内部岛屿主要来自 World Data Bank II（WDBII）。WDBII 另有独立河线。关于岸线编制方法，可参阅 P. Wessel 与 W. H. F. Smith（1996）的[数据库论文](https://doi.org/10.1029/96JB00104)。

本项目沿用[该数据包的 LGPL-3.0-or-later 许可](https://pypi.org/project/basemap-data-hires/2.0.0/)，包含 **GNU LGPL 第 3 版或更高版本**。包内的 `COPYING` 与 `COPYING.LESSER` 已原样收录在 [GSHHG-license.txt](../licenses/GSHHG-license.txt)，离线地图的「图例与资料来源」也能展开查看。相关地理数据及其改绘部分不受项目自有代码的 MITNC-1.0 附加限制。上游资料按现状提供，可能与现代海岸、河道和实际水位有出入。

再分发改绘数据时，请保留作者、版本、许可及免责说明，标明所做修改与日期，并按原许可提供相应的可编辑资料及处理方法。混合图层中的独立数据仍适用各自条款。

### 2026-12-28 远洋岸线和崇明岛

本次仍使用上述 GSHHG 2.3.6 和相同许可。沿好望角等远洋航线，从全分辨率一级陆地环找回相邻已知点之间的弯曲岸线。改动 126 个近景分块，保留 5° 分块的边线和已用 ESA WorldCover 校正的局部岸线。马六甲等校正区不从另一来源重复添加同一岛屿。详见[海岸处理](../tools/far_shores.py)、[校验](../tools/check_far_shores.py)和[局部窗口](../tools/coast_windows.py)。

概览图从详细岸线取段、简化后接回原有岸线，共用 [47 个接合记录](../data/overview-ties.json)，含洛佩斯角、里窝那与旅顺口。旅顺口关沿用详图的陆上参照点，放远时也能辨出小海湾，关址仍待考。另按近景轮廓[补齐崇明岛](../tools/chongming.py)剩余岛岸，给[南北两支水面](waterways.md)留出通道。可用 `python tools/check_chongming.py` 从已打包资料检查。原始 GSHHG 与新增的现代测绘海岸只作方位参照。

按上述版本重建远洋岸段时，需要在已做[概览拼接](../tools/overview_coasts.py)、尚未应用本次远洋改绘的工作副本上运行。以下两步使用原始数据包，需 NumPy、SciPy 和 Shapely 2.1 或更高版本。日常构建可直接用仓库内的分块。

```sh
python tools/far_shores.py basemap_data_hires-2.0.0-py3-none-any.whl work/far-shore
python tools/check_far_shores.py work/far-shore --wheel basemap_data_hires-2.0.0-py3-none-any.whl
```

### 2026-12-27 湖面修订

v1.1 去除了与苏必利尔湖和休伦湖主轮廓重叠的四个湖湾外环，以及五个重复的岛屿内环。白鱼湾、萨吉诺湾、北水道与乔治亚湾仍在主湖中，岛屿沿用主湖内环。旧图中重复的同一片水面经奇偶填充有时会显示为陆地。现代地理对照另保留索利斯水库较细的一份轮廓。

[处理脚本](../tools/lake_rings.py)以 [v1.0.0 的原水体包](https://github.com/Ekko82/aztec-immortal-map/blob/v1.0.0/data/packs/water-4ccfbeb1fb3bf9e4.bin)为输入。复现时先用 1.1 版构建器解包至 `work/tiles`，在工作副本里将原水体包复制为 `work/tiles/water/0_0.bin`，再运行 `python tools/lake_rings.py work/tiles` 与 `python tools/build.py --pack-from work/tiles`。当前发行版已含修订，不需要重复处理。

### 2026-12-27 v1.2 的局部改绘

以 [1.1 版图包](https://github.com/Ekko82/aztec-immortal-map/tree/v1.1.0/data/packs)为起点。麦基诺海峡、圣玛丽斯河、底特律河的岸面结合 USGS NHD 归并，图中取消了六条内部拼接边，保留岛孔。圣劳伦斯河口附近修正了概览轮廓。科尔多瓦一带另追加八个湖面及其内部孔洞。详见[地理来源](../SOURCES.md)与[重建流程](development.md#重制水域和下游追踪线)。

原有海岸和本次对其所做的改绘继续适用上文所列的许可。USGS 与 ESA 提供的独立数据各自保留原条款。坐标量化、圆角显示、布设河名或取河口交点均不会提高原始测绘精度。

## 从原始包辨认几何

文件均位于包内的 `mpl_toolkits/basemap_data/` 目录。下标 `f` 表示全分辨率。

| 记录 | 坐标文件 | 索引文件 | 关键字段 |
| --- | --- | --- | --- |
| GSHHS 多边形 | `gshhs_f.dat` | `gshhsmeta_f.dat` | 第 1 列为层级。1 为陆地，2 为湖泊，3 为湖中岛 |
| WDBII 河线 | `rivers_f.dat` | `riversmeta_f.dat` | 第 1、2 列通常为占位值，不能用来判断水量或河流级别 |

索引是以空白分隔的文本。每行依次给出层级、面积、顶点数、最南纬度、最北纬度、起始字节偏移、字节数和记录标识。用偏移和字节数从配对的坐标文件截取记录，按小端 32 位浮点数读取经度、纬度对。顶点数乘 8 应等于该记录的字节数。保留完整标识，包括跨越 180° 经线时的分段后缀。上游标识只用于核对这个版本，地图内的图块编号和显示级别另有用途。

## 本图的处理与修改

**2026 年 12 月 27 日，互动地图项目整理并改绘。**

- **海岸与岛屿**　一级多边形分别生成全图概览 `world` 和近景陆地 `coast`。近景按经纬度各 5° 裁切，按显示范围与岛屿大小简化。保留相邻图块共用的裁切点，并核对带有地点标记的小岛，避免简化后图钉落水。
- **近岸修整**　铜河三角洲、温哥华岛、哥伦比亚河口、巴尔萨斯河口等地参考 ESA WorldCover 2021 的水面分类补绘与海洋相通的水道。局部修整在边缘与原岸线衔接。西雅图一带将现代人工开挖的运河与湖泊分开表达。
- **湖岸**　`water` 保留独立的外环和岛屿内环。部分湖面使用 GSHHG 轮廓，例如阿蒂特兰湖、镜泊湖、伊察湖和琵琶湖。现代对照中的英菲耶尼略、索利斯、特普斯特佩克三座水库对应全分辨率多边形标识 `180686`、`182198`、`183506`。谷地 1519 年湖群另据墨西哥城 IPDP 复原资料制作。
- **WDBII 河线**　本图使用了源自 WDBII 的湖泊轮廓。包内的独立河线仅用于比对，未并入地图。180° 经线两侧的河段按 SWORD v17c 的上下游关系衔接。北美 HydroSHEDS v2.0、亚洲 SWORD v17c 和全球概览 Natural Earth 河线见[来源页](../SOURCES.md)。

## 在地图文件中定位轮廓

图层索引在 `data/mobile/图层名/index.json` 中。各图层的坐标倍率以 [scales.json](../data/mobile/scales.json) 为准。概览陆地 `world` 为 2,000，近景海岸 `coast` 为 10,000，湖面 `water` 为 100,000。倍率只决定保存坐标时的小数精度，无法提高原始测量精度。

每个图块前 4 字节按小端无符号整数保存解压后的长度，后接原始 DEFLATE 字节流。解压后每条几何记录先写标记值和顶点数，再写成对的经纬度整数。首点从零开始累加，后续点用与前一点的差值表示。非负整数采用每字节 7 个数据位的变长编码，有符号差值另经 ZigZag 映射。恢复整数坐标后除以图层倍率即可得到度数。实现见 [expand](../src/mesh.js) 和 [decodePaths](../src/geo.js)。

修改后请同时检查相邻图块的共有边、日期线两侧、湖中岛和远近两级轮廓。若水陆交界处仍有缺口，先与原始记录和邻接要素比对，避免直接用一条直线跨过峡湾、湖泊或海域。

## 提取和替换图层

在仓库根目录运行下列命令。只需 Python 3.10 或更新版本。

```sh
python tools/build.py --unpack-to work/tiles
```

`work/tiles/world`、`work/tiles/coast` 和 `work/tiles/water` 中是可单独处理的分块。相应索引在 `data/mobile/图层名/index.json`，精度倍率在 `data/mobile/scales.json`。用 [tools/vectors.py](../tools/vectors.py) 可将其中的分块转为 GeoJSON。以下两条命令分别导出和重新编码湖岸。

```sh
python tools/vectors.py export water work/tiles/water/0_0.bin work/lakes.geojson
python tools/vectors.py import water work/lakes.geojson work/tiles/water/0_0.bin
```

保留每条记录的图层标签和闭合环，新增或删除图块时同步更新索引。生成新的分发包和网页时运行以下命令。

```sh
python tools/build.py --pack-from work/tiles
```

如果曾在 `data/mobile` 下生成同名的 `.bin` 文件，构建器会优先采用那一份。使用干净的仓库副本可避开旧中间文件。查看工具列出的旧包，确认未被引用后再自行移除。仅按原样构建时直接运行 `python tools/build.py` 即可。
