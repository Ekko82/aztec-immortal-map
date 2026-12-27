# 构建和测试读者地图

## 从源码得到网页和离线文件

使用 Python 3.10 或更新版本。在仓库根目录运行以下命令，常规构建只需标准库。

```sh
python tools/paths.py
python tools/build.py
```

用浏览器打开生成的 `dist/aztec-immortal-map.html` 即可离线阅读。网页入口为 `index.html`，请连同 `data/packs/` 一起部署。开发时可选用以下命令在本机预览网页，使用结束后按 Ctrl+C 关闭。

```sh
python -m http.server 8000 --bind 127.0.0.1
```

浏览器访问上一步显示的本机地址。网址片段支持 `#area=valley`、`#route=28&stop=3`、`#place=172` 和 `#view=-91.134,14.39,10.1`。网址中的序号从 1 开始，源码索引从 0 开始。公开分享链接由 `src/share.js` 生成。若在别处部署，还需修改该文件和 `tools/build.py` 的站点地址。

## 修改数据

- `src/` 保存界面、绘制、按需加载、交互与导出逻辑。网页和独立文件共用同一套代码。网页只加载当前地区需要的包，下载带进度的 HTML 时会取回整套资源。
- `data/story.json` 保存地点、章号和站序。地点及路线数组下标也用于旧版本的阅读进度，请保留已有下标，在末尾添加新记录。
- `data/territories.json` 保存三组示意范围、标签锚点、地点索引和来源。网址中的 `#district=feather` 用稳定的区域 ID。用 `#area=yucatan&layers=clans,polities` 显示两组图层，或用 `#route=29&stop=5&layers=clans` 恢复到尾村。图层值为 `clans`、`polities`、`peoples`。路线中的 `readingLinks` 指同时发生的战场间无方向的读图连线。
- `data/navigation.json` 与 `data/guides.json` 保存堤道、陆路、航段及路线控制点。`tools/paths.py` 校验站序及引用。海面、山路和转运点为剧情示意线，不能直接当作船舶或行军轨迹。
- `data/mobile/` 是图层索引，`data/pack-index.json` 记录资源名和长度，`data/packs/` 存放压缩图层。每包的文件名带内容摘要，便于浏览器复用未变动部分。用 `python tools/build.py --unpack-to work/tiles` 可取出独立分块。湖岸和海岸的编辑方法见 [GSHHG 说明](gshhg.md)。
- 地形、海深和湖盆已经过制图处理。发行库提供三角网、解码器、渲染器和图层打包器。常规构建无需下载全球 DEM。完整的上游栅格档案及最初制备它们的环境未随仓库分发。

## 重制五大湖水深

普通构建直接读取随库发布的图包。需要改动水深数据时，在干净副本中安装 NumPy、Shapely 2、Rasterio 和 Requests，运行以下命令。NOAA 的源文件缓存在 `work/great-lakes/`，已下载的档案会复用。标准网格采用各湖的当地低水位基准。

```sh
python tools/build.py --unpack-to work/tiles
python tools/great_lakes.py work/great-lakes
python tools/build.py --pack-from work/tiles
python tests/water.py
```

`data/great-lakes.json` 保存网格与统计。打包器从中写出五个独立的 `survey` 图包。网页只在浏览相应区域或下载完整地图时加载它们。单文件版包含全部图包。更改网格后需重新打包。

## 从上游河网重制

此步骤适合修改河道的维护者。先查阅[各项原始许可](../SOURCES.md)，另备足够空间存放原始数据库和工作文件。需要 Python 包 `numpy shapely scipy pyshp rasterio scikit-image requests pyogrio pyarrow`。读取北美 GDB 已用 pyogrio 0.13、Shapely 2 和 NumPy 2 验证。

从 [DLR 北美目录](https://download.geoservice.dlr.de/HYDROSHEDS_v2/files/North_America/) 下载 `north-america_RIV_1s_v2r0.gdb.zip`，解压到 `work/` 下。获取源数据需要网络。第一次运行前请使用一份干净的仓库副本，以免覆盖编辑中的地理资料。

```sh
python tools/build.py --unpack-to data/mobile
python tools/na_extract.py work/north-america_RIV_1s_v2r0.gdb work/dlr
python tools/rivers_fetch.py work/hydro
python tools/rivers.py work/dlr work/hydro
python tools/river_levels.py data/mobile/river data/mobile/river data/river-extents.json
python tools/rivers_check.py --dlr work/dlr --work work/hydro
python tools/paths.py --na work/dlr --sword work/hydro/as_sword_reaches_hb42_v17c.shp
python tools/build.py --pack-from data/mobile
```

`rivers.py` 先生成 5° 分组。随后 `river_levels.py` 根据每条线的可见等级建立三个层次，更新索引，并应用塔巴斯科湿地的古今差异。上游服务快照、压缩库及简化算法版本可能影响重制后的字节数。提交前请检查构建器列出的过期图包。

空间核查可选用以下命令。水面核查需在 `work/cover` 里准备 [ESA WorldCover 2021 v200](https://esa-worldcover.org/en/data-access) 的 `N15W105.tif`、`N18W093.tif` 和 `N48W123.tif`。文件名保留左下角网格编号。

```sh
python tests/drainage.py work/dlr work/hydro/selected-na.npz work/drainage.json
python tools/tabasco.py work/cover/N18W093.tif
python tests/hydro_accuracy.py work/dlr work/hydro/selected-na.npz work/cover work/accuracy.json
```

## 浏览器验收

需要 Python 的 Playwright、Pillow、psutil 以及 Playwright 支持的 Chromium 和 WebKit。测试使用临时浏览器上下文。默认运行 Chromium，可把环境变量 `CHANNEL` 设为 `msedge` 切换到本机 Edge。测试记录写入 `qa/`，不进入网站。

```sh
python tests/web.py
python tests/entry.py
python tests/slow_web.py
python tests/routes.py
python tests/places.py
python tests/interaction.py
python tests/territories.py
python tests/water.py
python tests/voyage.py
python tests/viewports.py
python tests/scenes.py
python tests/motion.py
```

更改默认视野、缩放分级或地图画幅后，运行 `python tests/startup.py` 可统计 13 种手机竖屏尺寸首屏需要的图块。核对输出后，将 `qa/initial-keys.json` 复制到 `data/initial-keys.json`，重新构建并运行 `python tests/web.py`。

### 读者版 1.1 的验收记录

- 桌面和手机尺寸的 Edge 各走完 29 条路线、290 个站次。同视野开关路线时普通地名一致，站号未被控件遮挡。419 个地点通过搜索、选中与落点筛查。15 种视口的 105 项布局检查通过。
- 1280 × 786 Edge 与 390 × 844 WebKit 分别离线打开 67 张区域卡，核对卡片标题、资料链接与图层状态。检查了小说与历史对照、叠层后北岸水色、搜索异写、站次恢复、尾村两次不同到访及「继续行程」。资料链接核对目标网址，未在离线测试中访问外站。
- Edge 桌面及手机尺寸抽查五湖网格、密西西比河干流和墨西哥湾深水区的实际画布颜色，核对点选读数、缺测说明与苏必利尔湖的草案标记。实测导出并解码了 4096 与 6144 像素长边 PNG。
- 本机预览时，WebKit 手机默认首屏请求 1 份约 3.34 MB 的网页。1440 × 876 Edge 首屏响应体合计约 8.08 MB。分享其他地区的链接会加载相应图包。单文件版 57,488,543 字节，另验证了从网页下载的进度副本可以断网打开。所列数值来自测试浏览器，未使用 iPhone 真机。
- 网页等待页由 `src/entry.html` 生成。只统计解析器已读到的内嵌地图数据长度，后续图块与网络压缩不在分母内。分段测试在约 24% 暂停网页传输，在两种浏览器中提前阅读黑狼东征，切换到第 7 站，再恢复发送。验证地图延续到访次数和预选图层。等待页不进入下载的 HTML。

### 读者版 1.0 的验收记录

- 用 Edge 在 1376 × 828 和 390 × 844 两种视口，分别逐站走完 28 条路线、278 站。28 条路线开关高亮前后的同视野普通地名一致。413 个地点均经搜索、选中和落点筛查，没有发现标记被意外隐藏。筛查无法独自证明所有历史地点都精确。
- 15 种视口共 105 项布局检查通过。WebKit 在手机尺寸验证了搜索、链接跳转、东海往返站次和进度恢复。未进行 iPhone 真机测试。
- 断网从本地 HTML 打开，确认无外部请求。网页下载的进度副本经断网重开和下一站检查。完成测距、全屏、触摸、连续切换路线与自动播放，实际导出并解码了长边 4096 和 6144 像素的 PNG。
- 网页内嵌常用手机竖屏的首屏底图。本机预览时，390 × 844 WebKit 打开默认视野只请求一份约 3.26 MB 的网页，1440 × 876 Edge 首屏响应体合计约 8.01 MB。切换地区会按需加载更多图块。实际流量和耗时受压缩、缓存及网络条件影响。[v1.0.0 下载版](https://github.com/Ekko82/aztec-immortal-map/releases/tag/v1.0.0) 为 56,990,418 字节。后续网页加载逻辑的修改会使从主分支自行构建的文件大小略有变化。
- 在手机尺寸的 WebKit 中模拟慢速连接和停滞。持续传输 35 秒的图块只请求一次，另一组在 30 秒无数据后自动重试一次，最终没有缺块。此测试使用本机临时服务，不能预测特定运营商访问网站的耗时。
- 逐地点测试的 JavaScript 堆采样约 9.7–22.2 MiB，另外还有浏览器、画布和图形内存。初始视野拖动的帧间隔 P95 为 8.4 毫秒，滚轮缩放为 12.5 毫秒，有一次拖动帧间隔达到 75 毫秒。这些是本机无界面浏览器数据。测试过程中未捕获意外的控制台错误。
- 实际复看了谷地、玛雅地区和阿蒂特兰湖等浏览器画面，补充了 26 个地形网格。补充后复测了区域场景、古今湿地差异、读者链接和离线文件。详见[河网与地形精度](accuracy.md)。
