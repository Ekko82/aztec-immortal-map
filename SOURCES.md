# 地图资料与使用说明

[打开地图](https://ekko82.github.io/aztec-immortal-map/) · [项目主页](https://github.com/Ekko82/aztec-immortal-map)

这是书友为挥剑斩云梦的小说[《阿兹特克的永生者》](https://www.webnovel.com/book/17872379708599604)整理的非官方导读地图，含剧情线索。章号按正文标题整理。书中的到访顺序、现代地名和按地形推绘的路线分别标注，方便读者判断一处地点有多少依据。推定位置、势力范围、历史水面与河道都只供阅读，不能用于导航、划界或判断通航安全。

## 分享前请留意

- 可用「非官方读者地图 · [github.com/Ekko82/aztec-immortal-map](https://github.com/Ekko82/aztec-immortal-map)」标明出处。分享图片请保留页脚，分发地图时请一并保留相关署名、许可及可编辑资料的获取方式。
- 原著权利归作者及相应权利人所有。地点、路线与章节索引以书友提供的个人地图整理资料为基础，说明文字经整理改写。图中不附小说原文或插图。原著和既有整理资料的权利均由相应权利人保留。
- 仅项目自主开发且有权许可的代码按 [MITNC-1.0](LICENSE) 提供源码（source-available）。原著、既有整理资料、第三方程序及地理数据各自适用原有条款。MITNC-1.0 的附加限制不适用于下列独立授权的资料和组件。
- **环北极植被资料限非商业使用。** 使用含有该资料的地图或图片时须遵守 [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/)。商业使用须另获相应授权，或移除并替换受限资料后再审查其余来源的使用条件。

## 读懂古湖、河道与水深

### 墨西哥谷地

[墨西哥城规划与前瞻研究机构 IPDP CDMX 的 Lago de Texcoco 1519](https://datos.cdmx.gob.mx/dataset/lago-de-texcoco-1519) 按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。地图将湖岸重投影、简化并重组，在水面中留出 24 个岛屿。1519 年的复原资料用来帮助理解小说时代的湖区，天火两岛为推定位置。湖间季节性流向、河口与精确岸线仍有疑问。

- 特诺奇蒂特兰位于特斯科科湖西部，堤西水域也称[墨西哥湖](https://biblioteca.semarnat.gob.mx/janium/Documentos/Ciga/libros2018/CD003152.pdf#page=82)。蓝色箭头参考[谷地四周的来水](https://unamglobal.unam.mx/global_revista/por-que-cdmx-trae-agua-otras-cuencas/)和[南部泉水](https://www.noticonquista.unam.mx/amoxtli/1809/1798)，参考 HydroSHEDS v2.0 的河网和现代地形推绘至复原湖岸。[1607 年开始的人工排水工程](https://elmirador.sct.gob.mx/manos-a-la-obra/el-desague-del-valle-de-mexico)改变了盆地的排水格局。
- [三条堤道](https://deas.inah.gob.mx/pdf/biblioteca/repositorio/repositorio%2821040%29-4563.pdf#page=277)和[防洪堤](https://publish.illinois.edu/valleyofpeace/files/2019/07/6and7-LuceroUncorrected.pdf#page=173)按历史方向绘制。内萨瓦尔科约特尔长堤按[两岸地名](https://historicas.unam.mx/publicaciones/publicadigital/libros/indiosciudades/indiosciudad006.pdf#page=5)和复原湖岸定位。[水利史料提及水闸](https://www.agua.unam.mx/sacmex/assets/docs/granreto_sacmex.pdf#page=15)，具体闸位未标出。

### 其他湖泊与海洋

- 帕茨夸罗湖与奎采奥湖按连通低地模拟[约 2040 米](https://doi.org/10.1073/pnas.0630493100)与[约 1835 米](https://doi.org/10.1002/hyp.70548)的高水位情景。查帕拉湖用现代水体轮廓近似。华盛顿湖的水面和出水口受到 [1916 年水系改造](https://www.historylink.org/File/686)影响。
- 湖内深浅参考 Khazaei 等的 [GLOBathy v1](https://doi.org/10.6084/m9.figshare.13404635.v1)（[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)），取 13 份湖盆模型，结合岸距表达同一湖内的相对深浅。帕茨夸罗湖另参考[北深南浅的研究](https://doi.org/10.1080/07438149309354457)。古湖及缺少模型的水域仅按岸距示意，颜色不代表实测水深。
- 海洋取 [NOAA NCEI，ETOPO 2022](https://doi.org/10.25921/fd45-gt74) 的 60 角秒网格，海底负高程换算为深度，陆地部分用于远景地形。网格经简化和分层，近岸及陡坡误差较大。

### 北美与亚洲的河网

**北美**　[HydroSHEDS v2.0 北美 RIV](https://a.geoservice.dlr.de/web/datasets/hydrosheds_v2) 由 WWF、麦吉尔大学、德国航空航天中心（DLR）和 Confluvio 合作开发，DLR 于 2026 年 7 月 24 日发布美洲数据。图中的北美河段选自 `north-america_RIV_1s_v2r0.gdb` 中的 `RIV_STREAMS` 线图层。原始河网从基于 TanDEM-X 的 1 角秒网格推导，赤道附近的网格间距约 30 米。起始河段以约 1 平方公里的上游汇水面积为阈值。地图根据河段连接关系和显示比例筛选、简化、分级并量化坐标。网格间距不能当作岸线定位精度，汇水面积也不能直接换算成流量或水深。

[HydroSHEDS 项目](https://www.hydrosheds.org/)按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 发布这一版资料。地图只收录改绘后的部分河线。作者希望使用者在其他网站完整转载原始格式的数据前，先取得书面许可。原始数据按现状提供，可能存在误差，详见[技术手册第 6 页的河线定义](https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v2_0_0.pdf#page=6)和[第 7 至 8 页的许可、免责声明及引用要求](https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v2_0_0.pdf#page=7)。

Lehner, B., Roth, A., Huber, M., Anand, M., Thieme, M. (2022). [A sharper look at the world’s rivers and catchments](https://doi.org/10.1029/2022EO220167). *Eos*, 103.

**亚洲**　地图选取 2026 年 11 月 1 日发布的 [SWOT River Database（SWORD）v17c](https://doi.org/10.5281/zenodo.23870877) 的亚洲河段，按水路连接关系与显示层级筛选、裁切、简化并量化坐标。180° 经线两侧的河段按 SWORD 的上下游关系衔接。对应图层为 `as_sword_reaches_hb{34,35,41,42}_v17c`，数据按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。依据[项目建议](https://github.com/SWORD-Global/SWORD#citation)，数据和方法分别引自以下资料。

- James H. Gearon、Elizabeth H. Altenau、Tamlin M. Pavelsky、Michael T. Durand、Niek Collot d’Escury、Xiao Yang、Pierre-Olivier Malaterre、Renato P. d. M. Frasson 与 Liam Bendezu（2026），[SWOT River Database (SWORD), v17c](https://doi.org/10.5281/zenodo.23870877)，Zenodo。
- Altenau 等（2021），[The Surface Water and Ocean Topography (SWOT) Mission River Database (SWORD)](https://doi.org/10.1029/2021WR030054)，*Water Resources Research*, 57(7), e2021WR030054。

### 海岸、补充水系与现代地名

- P. Wessel 与 W. H. F. Smith 的 [GSHHG 2.3.6](https://www.soest.hawaii.edu/pwessel/gshhg/) 包含 [GSHHS 岸线与 WDBII 水系](https://www.soest.hawaii.edu/pwessel/gshhg/README.TXT)。本图使用 [basemap-data-hires 2.0.0](https://pypi.org/project/basemap-data-hires/2.0.0/) 分发的海岸和部分湖岸，于 2026 年 12 月 27 日进行裁剪、简化、分块和量化。部分湖泊轮廓源自 WDBII，包内独立河线仅供比对。相关数据沿用 **LGPL-3.0-or-later**。见 [GPL v3 与 LGPL v3 全文](licenses/GSHHG-license.txt)及[可编辑资料与提取步骤](docs/gshhg.md)。
- [Natural Earth 1:10m](https://www.naturalearthdata.com/about/terms-of-use/) 提供全球概览河网及部分湖泊、现代地名和行政界线，属于公有领域。河线按主支流大致分级，线宽和颜色不能换算为流量或河深。谷地来水和阿蒂特兰湖南侧水系按 HydroSHEDS v2.0 河段与当地地形示意。[危地马拉湖区管理局 AMSCLAE](https://www.amsclae.gob.gt/2015/05/21/segundo-informe/) 记载阿蒂特兰湖没有可见的自然地表出口。
- 加拿大不列颠哥伦比亚省 BC Freshwater Atlas 的[河网](https://open.canada.ca/data/en/dataset/92344413-8035-4c08-b996-65a9b3f62fca)及[湖泊](https://open.canada.ca/data/en/dataset/cb1e3aba-d3fe-4de1-a2d4-b8b6650fb1f6)用于温哥华岛北部和奥威基诺湖附近的河湖。另参考[万诺克河](https://apps.gov.bc.ca/pub/bcgnws/names/26901.html)及[加拿大渔业与海洋部资料](https://www.pac.dfo-mpo.gc.ca/fm-gp/northcoast-cotenord/docee-eng.html)。[Contains information licensed under the Open Government Licence – British Columbia.](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc)
- 美国地质调查局（USGS）的 [National Hydrography Dataset](https://www.usgs.gov/national-hydrography/national-hydrography-dataset) 用于铜河三角洲局部河道。[铜河下游的分汊会变动](https://www.usgs.gov/publications/geomorphology-and-river-dynamics-lower-copper-river-alaska)。
- [GeoNames](https://www.geonames.org/) 地名经筛选和中文转写，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。北航山峰对照[加拿大地名库](https://natural-resources.canada.ca/maps-tools-publications/tools-applications/canadian-geographical-names-database)、[美国地名信息系统](https://www.usgs.gov/us-board-on-geographic-names/what-geographic-names-information-system-gnis)和[阿拉斯加火山观测站](https://avo.alaska.edu/explore/locations)。图标旁标小说名，详情中可查今名及命名线索。山群推定位置不代表已确定某座峰顶。
- 地名对照还参考[印第安湾](https://apps.gov.bc.ca/pub/bcgnws/names/1284.html)和[提拉莫克湾](https://www.oregonencyclopedia.org/articles/tillamook_bay/)。赫图阿拉仅用于指示建州一带的方位，[努尔哈赤所筑的城](https://www.dpm.org.cn/lemmas/244892.html)晚于小说时代。

## 地形、冰雪与植被

近景高程采用 [Copernicus DEM GLO-30 和 GLO-90](https://doi.org/10.5270/ESA-c5d3d65)，用于三角网、山影、等高线和局部河谷的地形核对。网格按地形简化，标出的顶点间距不能当作定位精度。以下保留[数据提供方要求的署名](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)。

> produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
>
> produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.

[ESA WorldCover 2021 v200](https://esa-worldcover.org/en/data-access)，[Zanaga 等（2022）](https://doi.org/10.5281/zenodo.7254221)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。对部分林地、裸地、常年冰雪及现代水面进行了分类提取、简化和重新设色。地表反映现代状况，不含季节积雪、海冰或小说时代的冰川复原。

> © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.

区域植被另参考 [GLCNMO 2013，Version 3](https://github.com/globalmaps/gm_lc_v3)，按地图比例合并和简化类别。

> Global Land Cover by National Mapping Organizations: GLCNMO Version 3 © Geospatial Information Authority of Japan, Chiba University and Collaborating Organizations

环北极地表采用 Martha Raynolds 与 Donald Walker（2019）的 [Raster Circumpolar Arctic Vegetation Map, v1](https://doi.org/10.17632/c4xj5rv6kv.1)。对原始 1 公里网格进行了类别合并、重投影和重新设色，用于表现苔原、裸岩和冰雪。该资料依 [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/) 许可，限非商业使用。

## 离线阅读和联网服务

下载单文件 HTML 后，无需联网即可查看地点、剧情路线和内置地形。手动开启「卫星」或「在线高程地形」时，浏览器会向 `tiles.mapterhorn.com` 请求所查看区域的图块。服务端可通过请求获知浏览区域与网络地址。离线 HTML 不打包在线影像或高程图块。各图源的提供者、许可和署名见 [Mapterhorn 数据来源](https://mapterhorn.com/attribution/)及[服务说明](https://mapterhorn.com/faq/)。访问地图以外的链接也需要联网。

离线解压组件 [tiny-inflate 1.0.3](https://github.com/foliojs/tiny-inflate) 由 Devon Govett 提供，采用 [MIT 许可](src/vendor/tiny-inflate.LICENSE)。
