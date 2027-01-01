const copCredit=d=>'produced using Copernicus WorldDEM-'+d+' © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.';
const forestCredit='© ESA WorldCover project 2020, 2021 / Contains modified Copernicus Sentinel data (2020, 2021) processed by ESA WorldCover consortium.';
const glcnmoCredit='Global Land Cover by National Mapping Organizations: GLCNMO Version 3 © Geospatial Information Authority of Japan, Chiba University and Collaborating Organizations';
const bcCredit='Contains information licensed under the Open Government Licence – British Columbia.';
const canadaCredit='Contains information licensed under the Open Government Licence – Canada.';
const usgsCredit='Map services and data available from U.S. Geological Survey, National Geospatial Program.';
const atlasRepo='github.com/Ekko82/aztec-immortal-map';
function aboutHTML(){
 const cc=ext('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0');
 const repo='https://'+atlasRepo;
 const areaLinks=items=>'<div class="line">'+items.map(([a,t])=>'<button class="smallAction" data-area="'+a+'">'+t+'</button>').join('')+'</div>';
 return head('图例与资料来源','阿兹特克的永生者 · 阅读地图 '+D.version)+
 '<div class="inset reading">'+
 '<p>这是书友为挥剑斩云梦的小说'+ext('https://www.webnovel.com/book/17872379708599604','《阿兹特克的永生者》')+'整理的非官方地图，含剧情线索。</p>'+
 '<p>在「查找地点」里输入地名、人物或章号，点开标记就能查看地点与故事的联系。也可以从「剧情路线」选一段行程，按蓝色数字逐站看。可定位 '+P.length+' 处，另有 '+D.gazetteer.length+' 条地名与方位资料。'+routes.length+' 条路线可逐站阅读。</p>'+
 '<p>在地点、站次或章节标题旁点书签图标，可从菜单「我的书签」返回。去程和返航的书签分别保存。书签留在当前浏览器，清除网站数据会同时清除书签。</p>'+
 '<p>「山川与岛屿」另列 '+D.landmarks.length+' 处现代地貌，可按中文译名或当地名称查找。点地图上的名称可查看来源。排字位置用于辨认地物，无法据此断定古代地名或船队停靠点。</p>'+
 '<h2>怎样读图</h2><div class="legend">'+Object.values(kindInfo).map(([name,g,,color])=>
  '<span style="color:'+color+'">'+icon(g)+name+'</span>').join('')+'</div>'+
 '<p>红色图钉标出都城和朝廷驻地，南京留都用赭色宫殿图钉。方形标出县和卫所。湖名旁的 ¹ 表示书中的水域，同一时期的实际水面可能难以考证。</p>'+
 '<p>「历史地标」有史料或考古依据。「小说对应」按书中描述比对今地。「位置推定」和「区域推定」只标大致方位。势力色块表示活动范围，陆路与航线按地形推绘，虚线表示拟议路线、转运、接驳或尚有疑问的路段。</p>'+
 '<p>搜「年表」看故事年份，直接输数字查章。金圈标出本章的地点或方位参照，人物可能只是提到那里。第 1707–1760 章和第 '+D.version+' 章核过可见开篇，第 1761–1800 章主要依据题头。'+ext(repo+'/blob/main/docs/chapters.md','章号与取景说明')+'。今地名、行政界线与卫星影像可在「图层」中对照。地图仅供阅读，不能用于实地导航。</p>'+
 '<h2>史料与纪年</h2><p>点地点卡的「看史料」查地望和建置。年号旁列公元年份，点数字可找到出处。搜「永乐十年」或「史料 1412」查纪年，单输 1412 查小说章节。有些地点只能核实周边地区，不为小说中的村寨推定建城年份。</p>'+
 '<p>搜「明史」查府州县与卫所。棕色地名层按弘治六年（1493）择录府州。实圈标出区域，虚圈借相关地点辨向，地望待考的只列条文。'+ext(repo+'/blob/main/docs/ming.md','索引与史料说明')+'。</p>'+
 '<p>搜「京师九门」看弘治年间的北京，搜「京杭漕运」沿六段水陆路线北上。城垣、湖岸和水路依据文献推绘，不能作为历史测绘图。'+ext(repo+'/blob/main/docs/history.md','查阅绘图说明')+'。</p>'+
 '<h2>剧情图集</h2><p>参考挥剑斩云梦的'+ext(referenceURL,'早期地图整理帖')+'、开原返程图、1497 年 5 月的索克与玛雅地图，以及书友整理的图表和小说章节。菜单有 '+D.figures.length+' 篇导览，各页标注依据。未收录原图。金圈标出参照地。点虚线框里的名字可查相对方位。'+ext(repo+'/blob/main/docs/author.md','图集的定位依据')+'。</p>'+
 '<h2>大明黄淮</h2><p>搜索「黄河」打开水系对照。1492–94 年北决、1495 年分流会淮、现代山东入海可以在同一视野切换。蓝线表示河流，金棕色表示北上漕运，紫色虚线表示进京陆运，浅青色提示海陆变迁，未复原某一年的潮线。'+ext(repo+'/blob/main/docs/huanghuai.md','史料与画法')+'。</p>'+
 '<h2>北航山名与地表</h2><p>山形图标旁标的是小说名。点开山峰可查现代山名、章节和命名线索。船队在海上望见的山峰不计入停靠港。天神渔峰与天神猎峰参考'+ext('https://natural-resources.canada.ca/maps-tools-publications/tools-applications/canadian-geographical-names-database','加拿大地名库')+'，天神祖峰参考'+ext('https://www.usgs.gov/us-board-on-geographic-names/what-geographic-names-information-system-gnis','美国地名信息系统')+'。火山位置参考'+ext('https://avo.alaska.edu/explore/locations','阿拉斯加火山观测站')+'，神高山只定位到阿特卡岛北部山群。</p>'+
 '<div class="northLegend">'+[['#f2f8fd','冰雪与冰川'],['#cbc7bf','裸岩与砾石'],['#d2cfad','苔原与草本'],['#9cbe9c','林地']].map(([c,t])=>'<span><i style="background:'+c+'"></i>'+t+'</span>').join('')+'</div>'+
 '<p>白色表示持续冰雪覆盖，阴坡偏蓝。苔原以暖灰、草黄及灰绿表现，色调随低矮灌木、地衣和湿地而变。这里显示现代地表类型，不含季节性积雪、海冰或 15 世纪的冰川复原。</p>'+
 areaLinks([['threePeaks','天神三峰'],['glaciers','铜河冰川'],['tundra','北极苔原'],['greenland','格陵兰']])+
 '<h2>政区与族群</h2><p>在「政区与族群」中可同时打开三组图层。点名称或色块查看说明、关联地点和来源。小说势力按第 1439–1440 章回顾尤卡坦战局，另有湖中王国四县。颜色区分阵营和战况。</p>'+
 themeLegend('clans')+
 '<p>约 1500 年的历史政区用虚线圈出聚落核心。尤卡坦参照'+ext('https://www.revista.unam.mx/vol.13/num12/art119/art119.pdf#page=6','墨西哥国立自治大学所列的 17 个传统分区')+'。各地隶属关系可能交错，辖地未必连成一片。族群与语言用渐淡色带，参考'+ext('https://hmpi.historicas.unam.mx/fuentes/mapas/distribucion-prehispanica-las-lenguas-indigenas-de-mexico','墨西哥历史语言图')+'等资料。色带可以重叠，深浅不表示人口多少。</p>'+
 areaLinks([['yucatan','尤卡坦诸邦'],['heartlands','中美洲族群']])+
 '<h2>怎样查海拔与水深</h2><p>在菜单选「查海拔与水深」或按 D，再点选地图。按 D 或 Esc 退出。海洋和北美五大湖共用一套按米设色的图例。读数仅供比较，不能用来判断通航条件、涉水安全或历史水位。</p>'+
 '<p><b>陆地</b>　有近景地形的地方，按本图最细三角网估算现代地表海拔。低地取整到十米或数十米，精度随地势和网格疏密变化。林冠、积雪、建筑和历史水陆变化都会影响读数，不能当作山峰测量值或古代湖面高度。</p>'+
 '<p><b>海洋</b>　取 '+ext('https://doi.org/10.25921/fd45-gt74','NOAA ETOPO 2022')+' 现代海底负高程的绝对值。原始网格南北间距约 1.85 公里，制图后更稀疏。读数取当地最细一层并取整，近岸和陡坡误差较大。</p>'+
 '<p><b>北美五大湖</b>　'+ext('https://www.ncei.noaa.gov/products/great-lakes-bathymetry','NOAA NCEI · Great Lakes Bathymetry')+'，读取于 2026-12-27。低水位基准因湖而异。按约 800 米网格汇总，个别近岸水域缺测，苏必利尔湖为草案。网格均值会削弱局部深槽，湖泊卡中的全湖统计另据'+ext('https://19january2021snapshot.epa.gov/greatlakes/physical-features-great-lakes_.html','美国环保署')+'。</p>'+
 '<p>National Geophysical Data Center, NOAA · '+D.lakes.filter(l=>l.doi).map(l=>ext('https://doi.org/'+l.doi,l.name+(l.doi.endsWith('V5B85627')?' 1996':' 1999'))).join(' · ')+'。伊利湖原资料含圣克莱尔湖。</p>'+
 '<p><b>世界全图</b>　Equal Earth 由 Šavrič、Patterson 与 Jenny 设计。用 WGS 84 椭球的等积纬度比较面积，墨卡托对照与局部图使用同一种投影。两图均止于南北纬约 85.05°，不补绘缺失的极点。等距圈沿椭球面按相同半径取点。'+ext('https://epsg.io/1078-method','投影公式')+' · '+ext('https://equal-earth.com/equal-earth-projection.html','设计说明')+'。</p>'+
 '<p><b>瓜基利余部以东</b>　蓝绿色虚线概括季节性沟谷和按地势推算的路径，积水区参照 EC JRC/Google 1984–2024 年的现代记录。'+ext('https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/702825197568.pdf#page=27','INEGI 湿地调查')+' · '+ext('https://'+atlasRepo+'/blob/main/docs/drainage.md','高原湖群资料')+'。</p>'+
 '<p><b>鄱阳湖与洞庭湖</b>　两湖水面随季节涨落。以 1984–2024 年卫星观测中出现水面的频率分色，蓝色越深越常见水。只取主要连通湖区，不能据此读出深度或明代边界。'+ext('https://global-surface-water.appspot.com/download','Global Surface Water v1.5')+' · Source: EC JRC/Google · '+ext('https://doi.org/10.1038/nature20584','Pekel et al. (2016)')+'。</p>'+
 '<p><b>其他湖泊</b>　'+ext('https://doi.org/10.6084/m9.figshare.13404635.v1','GLOBathy v1 · CC0')+' 的湖盆模型结合岸距表示同一水面内的相对深浅。帕茨夸罗湖参考'+ext('https://doi.org/10.1080/07438149309354457','北深南浅的研究')+'。该湖与奎采奥湖的高水位情景还参考岸边地形。墨西哥谷地古湖群和没有湖盆模型的水域只按岸距示意，没有古代测深。</p>'+
 '<p><b>河流</b>　浅蓝色标出河道，线宽帮助分辨主支流。缺少可比较的河床测深，图上不推算米数。密西西比河下游存在局部深槽，墨西哥湾则从浅水陆架逐渐过渡到数千米深的海盆。</p>'+
 '<p>密歇根湖和休伦湖在麦基诺海峡连通，'+ext('https://tidesandcurrents.noaa.gov/gldatums.html','两湖的低水位基准相同')+'。这里的空格仅补入密歇根湖测深图实际覆盖的部分。</p>'+
 '<p>麦基诺海峡、圣玛丽斯河、底特律河的局部岸线与岛屿参照 USGS NHD。两条连接河的水位基准随河段变化，图中保留河名和浅蓝河面，不借用邻湖测深。圣劳伦斯河一段采用 '+ext('https://www.usgs.gov/national-hydrography/nhdplus-high-resolution','NHDPlus HR')+' 现代流路，'+ext('https://www.ijc.org/en/loslrb/lake-st-lawrence','水利工程')+'已改变当地水面。'+usgsCredit+'</p>'+
 areaLinks([['mississippi','密西西比河口'],['greatlakes','北美五大湖'],['mackinac','麦基诺海峡']])+
 '<h2>历史湖岸与堤道</h2><p>'+ext('https://datos.cdmx.gob.mx/dataset/lago-de-texcoco-1519','IPDP CDMX · 墨西哥谷地 1519 年湖群')+'，'+cc+'。湖岸经重投影、简化和重组，水面中留出 24 个岛屿。1519 年的复原轮廓只能帮助想象小说时代的湖区，不能据此确定当年的岸线。天火两岛位置推定。'+ext('https://deas.inah.gob.mx/pdf/biblioteca/repositorio/repositorio%2821040%29-4563.pdf#page=277','三条堤道')+'和'+ext('https://publish.illinois.edu/valleyofpeace/files/2019/07/6and7-LuceroUncorrected.pdf#page=173','防洪堤')+'按历史方向示意。</p>'+
 '<p>特诺奇蒂特兰在特斯科科湖西部的岛上，堤西水域也称'+ext('https://biblioteca.semarnat.gob.mx/janium/Documentos/Ciga/libros2018/CD003152.pdf#page=82','墨西哥湖')+'。'+ext('https://unamglobal.unam.mx/global_revista/por-que-cdmx-trae-agua-otras-cuencas/','古谷地四周的来水')+'和'+ext('https://www.noticonquista.unam.mx/amoxtli/1809/1798','南部泉水')+'汇入内流湖群。湖间可通水，盆地没有天然地表出水口。'+ext('https://elmirador.sct.gob.mx/manos-a-la-obra/el-desague-del-valle-de-mexico','1607 年开始的人工排水工程')+'改变了这一格局。</p>'+
 '<p>塔巴斯科的一段湿地河线与现代常年水面不一致。放大后，历史层用虚线标明存疑段，现代对照按 ESA WorldCover 2021 的连续水面绘制。古河道位置仍不确定。</p>'+
 '<p>在「墨西哥谷地」中，蓝色箭头示意部分来水方向。图中的 '+D.valley.length+' 条河线参考 HydroSHEDS v2.0 的现代河网和谷地地形，绘至复原湖岸。古河口位置、常年有水的河段和湖间季节性流向仍难确定。</p>'+
 '<p>蓝边实线为内萨瓦尔科约特尔长堤，北接阿察科阿尔科，南至伊斯塔帕拉帕。'+ext('https://historicas.unam.mx/publicaciones/publicadigital/libros/indiosciudades/indiosciudad006.pdf#page=5','史料记载两岸地名')+'，'+ext('https://www.agua.unam.mx/sacmex/assets/docs/granreto_sacmex.pdf#page=15','水利史料记载设有水闸')+'。图中以湖心小岛和艾斯岱拉圣山为方向参照，两端按 1519 年复原湖岸接合。确切堤址、闸位不详，未画出具体闸口。搜索「长堤」可看全段。</p>'+
 areaLinks([['valley','墨西哥谷地'],['dike','看长堤']])+
 '<p>帕茨夸罗湖与奎采奥湖用连通低地生成'+ext('https://doi.org/10.1073/pnas.0630493100','约 2040 米')+'与'+ext('https://doi.org/10.1002/hyp.70548','约 1835 米')+'的高水位情景，不能据此断定某年的湖岸。查帕拉湖使用现代水体轮廓近似。尤里里亚及部分近现代水库只在对照图层显示今水面。</p>'+
 '<p>'+ext('https://www.historylink.org/File/686','华盛顿湖 1916 年水系改造')+'影响西雅图附近的湖面和出水口。提莫部采用'+ext('https://www.oregonencyclopedia.org/articles/tillamook_bay/','提拉莫克湾东岸')+'附近的地理参照。建州一带的赫图阿拉只用于定位，'+ext('https://www.dpm.org.cn/lemmas/244892.html','努尔哈赤所筑的城')+'晚于小说时代。</p>'+
 '<p>'+ext('https://www.amsclae.gob.gt/2015/05/21/segundo-informe/','危地马拉湖区管理局 AMSCLAE')+'记录阿蒂特兰湖没有可见的自然地表出口。湖以南流向太平洋的河段参考 HydroSHEDS v2.0，结合地形与湖面分开绘制。</p>'+
 '<h2>离线地形与地表资料</h2>'+
 '<div class="paneNote"><b>地图中心</b>　<span id="centerTerrain">'+coords([cam.x,latOf(cam.y)])+' · '+esc(sourceAt(cam.x,latOf(cam.y)))+'</span></div>'+
 '<p>近景由 '+ext('https://doi.org/10.5270/ESA-c5d3d65','Copernicus DEM GLO-30 与 GLO-90')+' 生成，远景参考 '+ext('https://doi.org/10.25921/fd45-gt74','NOAA ETOPO 2022')+' 60 角秒数据。高程点组成三角网，用来绘制山影与等高线。标示的间距指当地南北方向最密的顶点间距，平缓地带会更稀疏，图上峰顶高程可能低于实测值。</p>'+
 '<p>'+(D.coreOnly?'轻量离线地图保留全部地名、路线和水系。墨西哥中部（西经 103° 到 97°、北纬 18° 到 22°）保留近景，开原返程 9 站及索克海岸、玛雅高地的主要地点约 217 米，其他地区以概览地形为主。':'全部 '+new Set(routes.flatMap(r=>r.pts)).size+' 处行程地点都有约 109 米或更细的近景网格。满径卫（书中作满泾卫）和铁岭卫约 54 米，水獭城和神雪母港约 109 米。')+'钦聪灿、湖中都城、河口县和烟峰神山附近局部达到约 35 米，等高线使用相邻连续网格（最细约 54 米）。海底水深另计。'+ext(repo+'/blob/main/docs/accuracy.md','各地最细间距')+'。</p>'+
 '<p>'+esc(copCredit(30))+'</p><p>'+esc(copCredit(90))+'</p>'+
 '<p>水獭城附近的湖岸参考 2021 年卫星水面分类，包含季节变化和现代水利工程的影响。马兰湖残存水面只在现代对照中显示。帕努科河口的船迹表示进入河道的大致方向。</p>'+
 '<p>部分林地、冰雪、裸地和水面从 '+ext('https://esa-worldcover.org/en/data-access','ESA WorldCover 2021 v200')+' 提取、简化和重新设色，'+ext('https://doi.org/10.5281/zenodo.7254221','Zanaga et al. (2022)')+'，'+cc+'。'+forestCredit+'</p>'+
 '<p>区域植被也参考 '+ext('https://github.com/globalmaps/gm_lc_v3','GLCNMO 2013')+'。'+glcnmoCredit+'</p>'+
 '<p>环北极植被和冰川参考 Martha Raynolds 与 Donald Walker（2019）的 '+ext('https://doi.org/10.17632/c4xj5rv6kv.1','Raster Circumpolar Arctic Vegetation Map, v1')+'。原网格 1 公里，经类别合并、重投影和重新设色。该资料按 '+ext('https://creativecommons.org/licenses/by-nc/3.0/','CC BY-NC 3.0')+' 授权，<b>限非商业使用</b>。</p>'+
 '<h2>海岸、水系与今地名</h2>'+
 '<p>地貌名称和位置参考 '+ext('https://www.usgs.gov/us-board-on-geographic-names/domestic-names','美国 GNIS')+'、'+ext('https://open.canada.ca/data/en/dataset/d92224ee-03ef-4904-be53-b677d8e01ac4','不列颠哥伦比亚省地名录')+'、'+ext('https://open.canada.ca/data/en/dataset/e27c6eba-3c5d-4051-9db2-082dc6411c2c','加拿大地名库')+'及各卡片列出的当地水文资料。中文译名和排字位置由本图整理。'+ext('https://open.canada.ca/en/open-government-licence-canada/',canadaCredit)+'</p>'+
 '<p><b>北美河网</b>　选自 '+ext('https://a.geoservice.dlr.de/web/datasets/hydrosheds_v2','HydroSHEDS v2.0 北美 RIV')+'。'+ext('https://www.hydrosheds.org/','HydroSHEDS')+' 由 WWF、麦吉尔大学、德国航空航天中心（DLR）和 Confluvio 合作开发。河线由 1 角秒网格推导，赤道处间距约 30 米。图中按比例尺筛选、简化和分级，实际河岸与河口位置可能有偏差。依 '+cc+' 使用，见'+ext('https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v2_0_0.pdf#page=7','技术手册与免责声明')+'及 '+ext('https://doi.org/10.1029/2022EO220167','Lehner 等（2022）')+'。</p>'+
 '<p><b>尤卡坦洼地</b>　部分短河只在地形推算中汇入洼地。参照 '+ext('https://www.inegi.org.mx/contenidos/app/mexicocifras/datos_geograficos/04/04006.pdf#page=3','墨西哥地理统计局')+' 与现代水面资料，默认收起这些支系。到半岛中部打开「图层」可用虚线查看。'+ext(repo+'/blob/main/docs/downstream.md','筛选依据')+'。</p>'+
 '<p><b>乌苏马辛塔河</b>　圣佩德罗汇入口以南的一段峡谷，按 2021 年明水范围补绘约 14 公里，两处短缺口另核 '+ext('https://doi.org/10.5281/zenodo.5571936','ESA WorldCover 2020 v100')+'，'+cc+'。'+ext(repo+'/blob/main/docs/downstream.md','19 条河段的核对说明')+'。</p>'+
 '<p><b>牛满河与恨古河</b>　分别借布列亚河和阿姆贡河认识方位。沿河追踪的箭头朝下游，人物可能逆流而上。'+ext('https://www.hljszw.org.cn/pdf/20240110/%E6%80%BB%E8%BF%B0.pdf#page=41','大小兴凯湖')+'画的是现代湖面，青海子附近的居住地没有定址。</p>'+
 '<p><b>吴淞江与黄浦江</b>　从东太湖到吴淞口，依 ESA WorldCover 明水和 SWORD 下游河段衔接。以 EC JRC/Google 的历年水面记录作对照。明代曾多次分水、改道，'+ext('https://dfzb.suzhou.gov.cn/dfzb/szdq/202610/a47561cd6e0e42c8b8cdfbc91d83cc5f.shtml','苏州地方志')+'有当时的疏浚记录。两层都借现代河道标示方向。</p>'+
 '<p><b>国清寺</b>　天台山祖庭见'+ext('https://tzsz.zjtz.gov.cn/art/2018/12/13/art_1229209654_54440085.html','台州市志')+'。用'+ext('https://www.wikidata.org/wiki/Q2509232','维基数据 Q2509232')+'的现代位置辨认相应山麓。</p>'+
 '<p><b>亚欧河段与河口</b>　亚洲与欧洲部分河流、塔霍河下游和奥里诺科河三角洲部分河段取自 Gearon 等（2026）的 '+ext('https://doi.org/10.5281/zenodo.23870877','SWOT River Database（SWORD）v17c')+'，依 '+cc+' 筛选、裁切和简化。穿过 180° 经线的河段按上下游关系衔接。河网方法见 '+ext('https://doi.org/10.1029/2021WR030054','Altenau 等（2021）')+'。</p>'+
 '<p>'+ext('https://www.soest.hawaii.edu/pwessel/gshhg/','GSHHG 2.3.6 / WDBII')+'（Wessel 与 Smith）提供海岸与部分湖岸，其中部分湖泊轮廓源自 WDBII。数据来自 '+ext('https://pypi.org/project/basemap-data-hires/2.0.0/','Basemap 高精度数据包 2.0.0')+'。2026 年 12 月 27 日裁剪、简化、分块和量化，沿用 LGPL 3.0 或更高版本。'+ext(repo+'/blob/main/docs/gshhg.md','查看可编辑资料与提取方法')+'。</p>'+
 '<details><summary>GSHHG 许可原文</summary><pre>'+esc(D.license)+'</pre></details>'+
 '<p>'+ext('https://www.naturalearthdata.com/about/terms-of-use/','Natural Earth 1:10m')+' 提供南极陆岸与冰架、全球概览河网及部分湖泊、现代地名和界线，属于公有领域。'+ext('https://www.geonames.org/','GeoNames')+'（'+cc+'）用于地名比对，部分名称经筛选和中文转写。</p>'+
 '<p>放生津城址取自'+ext('https://geoshape.ex.nii.ac.jp/nrct-poi/resource/16/160000257400.html','『日本歴史地名大系』施設・地点項目データセット（CODH作成）')+'，DOI 10.20676/00000456，'+cc+'。四条室町南街参照'+ext('https://geoshape.ex.nii.ac.jp/ka/resource/26/26106016005.html','『国勢調査町丁・字等別境界データセット』（CODH作成）')+' 「令和2年国勢調査町丁・字等別境界データ」（e-Stat）を加工 doi:10.20676/00000450，坐标取四位小数，'+cc+'。南京仪凤门等地的位置参照 '+ext('https://www.openstreetmap.org/copyright','© OpenStreetMap contributors · ODbL 1.0')+'。</p>'+
 '<p>河口、海湾与岛群局部参考 ESA WorldCover 2021 水面，多数按约 37–56 米南北间距提取岸线，三处狭口局部保留约 9 米的原始采样。'+ext('https://apps.gov.bc.ca/pub/bcgnws/names/1284.html','印第安湾')+'与布勒内湾在现代水体分类的窄口处接合。现代河道会受泥沙、围垦和工程影响，不能当作古代实测岸线。</p>'+
 '<p>温哥华岛以北的河湖采用 BC Freshwater Atlas 的'+ext('https://open.canada.ca/data/en/dataset/92344413-8035-4c08-b996-65a9b3f62fca','河网')+'与'+ext('https://open.canada.ca/data/en/dataset/cb1e3aba-d3fe-4de1-a2d4-b8b6650fb1f6','湖泊')+'资料。'+ext('https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc',bcCredit)+'</p>'+
 '<p>'+ext('https://apps.gov.bc.ca/pub/bcgnws/names/26901.html','万诺克河')+'连接奥威基诺湖与峡湾。另据'+ext('https://www.pac.dfo-mpo.gc.ca/fm-gp/northcoast-cotenord/docee-eng.html','加拿大渔业与海洋部')+'区分长湖、潟湖及入海河道。铜河三角洲局部水系参考 '+ext('https://www.usgs.gov/national-hydrography/national-hydrography-dataset','USGS National Hydrography Dataset')+'，'+ext('https://www.usgs.gov/publications/geomorphology-and-river-dynamics-lower-copper-river-alaska','下游分汊会变动')+'。</p>'+
 '<h2>联网与分享</h2><p>搜索内容、书签和阅读进度留在浏览器里。'+(webEdition?'官网按视野从 GitHub Pages 读取地图包。GitHub 会为安全目的记录访问 IP。</p><p>官网通过 Cloudflare 汇总打开、加载、查地点、查章节、使用路线和停留互动六类信号。统计服务用连接 IP 生成每天变化的代号，在后续访问时清理超过 30 天的记录。统计库不存原始 IP、搜索词、章号或地图位置。浏览器开启 DNT 或 GPC 时不发送这些信号。':'单文件地图不发送访问统计。')+'</p><p>手动开启「卫星」或「在线高程地形」后，浏览器会向 Mapterhorn 请求当前区域的图块，服务端可据此获知浏览区域和网络地址。'+ext('https://mapterhorn.com/attribution/','查看影像和高程来源及署名')+'。离线 HTML 不含在线图块。打开外部资料链接也需要联网。</p>'+
 '<p>地图使用 WGS84 经纬度和 Web Mercator 投影。比例尺按中心纬度计算，测距累计相邻点间的球面大圆距离。</p>'+
 '<p>非官方互动地图 · '+ext(repo,atlasRepo)+'。项目自有代码按 '+ext(repo+'/blob/main/LICENSE','MITNC-1.0')+' 提供源码（source-available）。原著、第三方数据与组件各有权利归属。内嵌的 '+ext('https://github.com/foliojs/tiny-inflate','tiny-inflate 1.0.3')+' 采用 MIT 许可。分享地图或图片时请保留署名并遵守'+ext(repo+'/blob/main/SOURCES.md','各项资料的使用条款')+'。</p></div>';
}
