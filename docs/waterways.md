# 从长江口到两湖，沿水路读地图

[弘治年间的黄淮](huanghuai.md) · [底图的精度](accuracy.md) · [山川与岛屿](landmarks.md) · [资料与许可](../SOURCES.md)

[![长江从荆州向东流经洞庭湖口和鄱阳湖口，淡蓝色表示季节涨落的水面](lakes.jpg)](https://ekko82.github.io/aztec-immortal-map/#view=114.814,29.48,7.59&era=1495)

## 河线到了哪里？

在[江淮全景](https://ekko82.github.io/aztec-immortal-map/#view=119.72,32.96,6.6&era=1495)里，可以从徐州沿着黄河往下找清口，到这里再顺着黄、淮共用的下游出海。蓝色箭头表示流向，赭色箭头表示运粮方向。详细画法见[云梯关与古海岸](huanghuai.md)。

往南移到[长江口](https://ekko82.github.io/aztec-immortal-map/#landmark=yangtze-mouth)。过去长江细线的终点与图上的海水之间隔了约 49 公里。如今线接入宽阔江面，水面分两支绕过崇明岛。缩小时，原先把岛的南岸两端直线封口的画法只保留了近景岛体的 5.6%。重新沿近景岸线取舍后覆盖约 99.0%。这是两级图形的相互比较，岛形借用现代资料，不能据此推算明代沙洲的面积。

再往西，沿[裕溪河](https://ekko82.github.io/aztec-immortal-map/#landmark=yuxi-river)从巢湖东口经运漕读到裕溪口。旧图八个点只画出中间一段。按[安徽地方史资料](https://ls.anhuinews.com/lsqywh/202501/t20250107_8155818.html)辨认南股，参照 2021 年的常水面重画。细线取样约 99.7% 在该水面内。这条线包含与图上长江干流相接的一段，无法用来量航道里程。

## 从太湖到吴淞口

[从吴淞江顺流看](https://ekko82.github.io/aztec-immortal-map/#landmark=wusong&downstream=1)，在今外白渡桥附近汇入黄浦江。点「看黄浦江」继续到[吴淞口](https://ekko82.github.io/aztec-immortal-map/#landmark=huangpu-lower&downstream=1)，这里才接上长江。[苏州市水务局](https://water.suzhou.gov.cn/slj/hhjj/201711/49f2c9df1e8142e8b1dec452347ca712.shtml)与[《上海概览》](https://www.shanghai.gov.cn/shanghai/newshanghai/%E4%B8%8A%E6%B5%B7%E6%A6%82%E8%A7%88.pdf#page=42)可用来辨认今天的河名和汇流关系。吴淞口与吴淞江今天的终点相隔一段黄浦江。

[苏州地方志](https://dfzb.suzhou.gov.cn/dfzb/szdq/202610/a47561cd6e0e42c8b8cdfbc91d83cc5f.shtml)记载永乐初年已有分流，隆庆年间又整治过下游。两期底图都沿用现代水道来辨认方向。追踪从图中河名标记起算，下游距离不能当作全长。

旧线在东太湖一端伸入图中湖面约 376 米，吴淞口一端穿过岸线后又回到陆地。1.5.1 从东太湖沿 ESA WorldCover 的水面选线，到黄浦江改用 SWORD 河段，第一次接触图岸即止。量化后的两端伸入水面约 1.7 米和 3.5 米。这两个数字只衡量线与本图岸线的贴合程度。

按近景绘制所用的投影和圆角在线上取 80,624 个样本，约 98.4% 落在 2021 年 ESA 明水像元中。再查 EC JRC/Google 的 1984–2024 年记录，至少一份资料有水迹的占约 99.7%。两份合看，最长连续缺口约 50 米。狭窄河段、桥面与河网分汊仍需留意，水面吻合也不能证明每条支汊在明代的位置。[数据与许可](../SOURCES.md) · [复现方法](development.md#重制水域和下游追踪线)

## 两湖的颜色怎么看？

- [鄱阳湖](https://ekko82.github.io/aztec-immortal-map/#landmark=lake-poyang)的北端经湖口接入长江。可以从赣江入湖处向北看，分辨湖区的开阔水面和狭窄出口。
- [洞庭湖](https://ekko82.github.io/aztec-immortal-map/#landmark=lake-dongting)在城陵矶一带接长江。向西南看湘江和沅江来水，两条线都避开了图中保留的陆地。
- 选择「图层 → 查海拔与水深」。这里蓝色深浅表示 **1984–2024 年的水面出现频率**，由低到高分为季节淹水区、水面涨落区与经常有水，分界约为 50% 与 80%。仅凭这些颜色无法得出湖深。海洋及北美五大湖另有测深资料。

取 [JRC Global Surface Water v1.5](https://global-surface-water.appspot.com/download) 的 Occurrence，选取水面出现频率至少 25% 的连通主体，在狭窄处与河道分开，滤去小于 3 像元的细丝。源网格 0.00025°，约 30 米。保留至少 22 像元的封闭陆地，按 1.65 像元容差简化湖岸。鄱阳湖和洞庭湖分别保留 169、165 处，含洲滩和围垸。颜色取自每湖 256 × 256 格的水面频率均值。小水道、隔离水面、细小岛屿和偶发淹水可能未画出。

两期均借用这些水面帮助辨认方位。现代围垦、堤防和调水已改变湖区，图中的轮廓不能当作明代湖岸、某年的洪水范围或官方水域面积。水面数据署名 **Source: EC JRC/Google**。方法见 [Pekel 等，2016](https://doi.org/10.1038/nature20584)。

## 另外几处容易误读的水系

| 位置 | 对照方法 |
|---|---|
| [辽河下游](https://ekko82.github.io/aztec-immortal-map/#landmark=liao-estuary&era=1495) | 弘治层向南经三岔河方向出海。现代层显示后来的干流去向。对照[《读史方舆纪要》卷三十七](https://zh.wikisource.org/zh-hans/讀史方輿紀要/卷三十七)和[盘山县的河口沿革](https://www.panshan.gov.cn/2022_04/06_15/content-371887.html)。 |
| [松花江](https://ekko82.github.io/aztec-immortal-map/#landmark=song-hua) | 同江附近的江汊和主河道分开表示。现代层才显示[筑坝形成的松花湖](https://dfz.jl.gov.cn/ybjl/201711/t20171120_5217150.html)。 |
| [长白山天池](https://ekko82.github.io/aztec-immortal-map/#landmark=changbai-tianchi) | 鸭绿江、图们江上源按各自河谷绘出。不要从山顶湖面直接连向两条河。参看[长白山世界地质公园](https://www.unesco.org/en/iggp/mount-changbaishan-unesco-global-geopark)。 |
| [杭州西湖](https://ekko82.github.io/aztec-immortal-map/#landmark=west-lake-hangzhou) | [1508 年疏浚](https://www.hzzx.gov.cn/xh/zxzy/content/2010-10/26/content_5048811.htm)晚于故事，苏堤以西的水面在两期有别。 |
| [富士山北麓](https://ekko82.github.io/aztec-immortal-map/#landmark=lake-shoji) | 精进湖与西湖之间有熔岩地带，湖面分开。参看[日本国土交通省的形成史](https://www.mlit.go.jp/tagengo-db/R1-00131.html)。 |
| [奥里诺科河](https://ekko82.github.io/aztec-immortal-map/#landmark=orinoco) | 旧图在选取北美河网时把跨界的南美干流一并排除了。现沿主河接四条支流，选画一条通海水道。未将三角洲的每条汊道都并入这条主线。 |

## 越过大西洋后再看三处

- [冈比亚河](https://ekko82.github.io/aztec-immortal-map/#view=-13.6232,13.246,12.2)原有两段在同一条经线上相差约 689 米，直接相连会穿过北岸。上段从与实际水面重合处开始，依照 JRC 长时段的连通水面绕过河弯，约 10.2 公里后接到下段。年际摆动和取舍仍会影响河线，细线不能当作某年岸线。
- [奥果韦河三角洲](https://ekko82.github.io/aztec-immortal-map/#view=8.945,-0.967,11.2)有一支在离海约 3.6 公里处停住。根据 ESA WorldCover 2021 的常水面接到图岸。这条汊道在洛佩斯角东南，河口不能挪到岬角的图钉上。
- [波尔图的杜罗河](https://ekko82.github.io/aztec-immortal-map/#view=-8.646,41.15,12.6)的旧线已进入河口水面，却又折回北岸约半公里。新图只裁掉入水后的尾线。湾内岸线仍有概括。

## 怎样检查河口断线

先比对[概览岸线和近景岸线](gshhg.md)，再看河线是否实际相交。缩放到 5.27 级先切换细岸，5.98 级再切换细河，期间会同时显示不同精度的两层。江淮等地另查明代、现代的分流与汇流关系。东部沿海抽检的十个细图端点至图岸距离小于 4.5 米，五个概览端点小于 18 米。这只量出了图层之间的距离，无法说明真实河口位置精确到几米。

[河口处理](../tools/ming_rivers.py) · [崇明岛两支水面核查](../tools/check_chongming.py) · [裕溪河](../tools/yuxi.py) · [两湖水面](../tools/seasonal_lakes.py) · [大西洋沿岸河口](../tools/river_mouths.py) · [验证记录](development.md)
