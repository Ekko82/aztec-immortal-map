# 构建和测试互动地图

## 从源码得到网页和离线文件

使用 Python 3.10 或更新版本。在仓库根目录运行以下命令，常规构建只需标准库。

```sh
python tools/paths.py
python tools/build.py
```

发布网页时再压缩 JavaScript。先运行 `npm ci --prefix tools --ignore-scripts --no-audit --no-fund`，再运行上述构建命令。构建器检测本机的 esbuild 0.25.12，也可用环境变量 `ATLAS_ESBUILD` 指向同版可执行文件。缺少编译器时保留可读的 JavaScript。浏览和离线使用不需要 Node。

构建得到两份可直接打开的 HTML。完整版为 `dist/aztec-immortal-map.html`。轻量版 `dist/aztec-immortal-map-lite.html` 保留与西经 103° 至 97°、北纬 18° 至 22° 相交的地形块及各地跨度大于一度的概览。若标记处只有粗于约 2.17 公里的概览或没有高程，另保留能覆盖它的较粗一层局部网格及其相邻块。轻量版也保留地峡、玛雅高地和开原返程各站周围的部分半度块及上一级地形。其他图层与章节不变。两版按需解出分组内的单块数据。网页入口为 `index.html`，请连同 `data/packs/` 和 `data/overlays/` 一起部署。开发时可选用以下命令在本机预览网页，使用结束后按 Ctrl+C 关闭。

```sh
python -m http.server 8000 --bind 127.0.0.1
```

浏览器访问上一步显示的本机地址。网页与离线版都可以用地址中的片段直达某个视野。带进度的离线文件优先打开链接指向的视野，去掉片段可回到文件内保存的进度。网址片段支持 `#area=valley`、`#route=28&stop=3`、`#place=172` 和 `#view=-91.134,14.39,10.1`。网址中的序号从 1 开始，源码索引从 0 开始。公开分享链接由 `src/share.js` 生成。若在别处部署，还需修改该文件和 `tools/build.py` 的站点地址。

### 网页缓存和往返缩放

打开网页，用「保存与导出 → 地图缓存」预存世界概览、暂停或继续。只把本版本的粗地形、海岸、主要河流和基础海色存到浏览器。大范围移动时能先用上这些数据。打开网页、缺少的区域和精细图层仍需网络。清除图块缓存保留书签及阅读进度，浏览器也可能自行回收缓存。需要全离线时下载独立 HTML。

- [底图调度](../src/geo.js)通常在停稳 650 毫秒后准备附近两档缩放，向外约 1.4 级，向内约 1.2 级。近景或连续缩小时先准备广域图。若手势期间多帧绘制耗时过高，会延至 1,350 毫秒，暂时只准备一档。用后续手势中的轻负载帧恢复正常策略，静置时无需轮询。
- 已有图块的保留空间与预测新图块的预算分开计算。准备相邻视野时，手机和桌面分别按 720 万、1,400 万像素安排任务，包含当前画面及可复用的上一视野。图像有余量时，手机每空出 64 像素可多留一个矢量顶点，上限从 29 万增至 31.2 万。清理时可额外保留 5.5 万或 9.6 万个顶点。海岸、河流、湖盆和海色也计入预测。
- [分段请求](../src/ranges.js)和[数据包读取](../src/packs.js)合并同一文件的并发请求。扩大读取范围时保留原片段，按需补左端、右端或两端。服务器整包返回时采用完整文件。区间、长度不符或连接中断时，前台可重新获取完整文件。页面隐藏或视角改变时取消无关预读。浏览器报告省流量、2G、3G 或离线时不发起额外预读。浏览器没有提供这些信号时，采用正常预算。
- 网页每次停留给两个方向合计预留约 3.5 MB（手机）或 3.8 MB（桌面）的预测流量，单独考虑当前视野所需数据。近景并发最多三个数据包，广域预读手机一个、桌面两个。选用「预存世界概览」后另有一路低优先级任务，一次一个压缩包，逐包保存，不绘制远方地形。暂停后保留进度，重开页面可继续。
- [浏览器存储](../src/pack-store.js)按带内容摘要的文件名保存压缩字节和区间。内存中另外保留手机 8 MiB、其他设备 16 MiB 的源包，以及最多 8 或 17 MiB 的无损压缩地形着色。数据库内的着色按相同上限计入下表的本地存储额度。再次读取时记住最近用过的包，随下一次普通写入批量更新顺序。超出额度时先清理较久未用的局部细节，优先保留概览。存储不可用、超时或写满时仍可按需加载。
- 站点的地名、章节和行程先压缩，再与主图共享 [Ascii85 解码](../src/ascii85.js)。构建的两个独立 HTML 从内嵌资料读取，均不打开地图缓存数据库。网站保存的带进度副本也能完全离线。

实现参考 [OpenLayers 的低分辨率预载](https://openlayers.org/en/latest/examples/preload.html)、[Leaflet 的周边保留](https://leafletjs.com/reference.html#gridlayer-keepbuffer)、[MapLibre 的缩放请求调度](https://maplibre.org/maplibre-gl-js/docs/API/type-aliases/MapOptions/#cancelpendingtilerequestswhilezooming) 和 [IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API)。地图继续使用项目自己的绘制器，不需要外部地图框架。

[浏览器缓存测试](../tests/cache_schedule.py)在关闭普通 HTTP 缓存后，用本地文件模拟 206 响应。它检查初次往返是否重取数据、补齐范围有没有重叠、关页重开能否复用、数据库被禁用或已满、禁止存储、切换地区取消旧请求，以及预存暂停、继续、清除与阅读进度保护。双指输入与离线往返另见[缩放测试](../tests/zoom_cache.py)。

### v1.13.0 跨区往返与内存

同一标签页中，默认地形会分别保留世界全图、最近几张可直接显示的局部底图和较早视野的无损压缩数据。跳到遥远地区时，旧地形按最近使用顺序逐步让出空间。同一比例尺也能记住相隔很远的两个地点。较早的底图只在短时间内再次访问时才转回直接显示的画布。地名、路线和选中状态独立更新。换图层、转屏、浏览器收回资源或移到未覆盖的边缘时，地图可能需要重新绘制。

| 设备档位 | 地形等图块 | 直接显示的旧图 | 压缩旧图 | 局部视野总数上限 | 网页本地存储 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 低内存 | 34 MiB | 2 张，16 MiB | 12 MiB | 10 | 48 MiB |
| 手机 | 48 MiB | 3 张，28 MiB | 24 MiB | 16 | 96 MiB |
| 平板或内存较小的电脑 | 72 MiB | 4 张，48 MiB | 36 MiB | 20 | 96 MiB |
| 桌面 | 112 MiB | 5 张，80 MiB | 64 MiB | 32 | 128 MiB |

[分档规则](../src/core.js)优先采用浏览器提供的低内存提示（不超过 2 GiB）。触摸为主时，短边小于 600 CSS 像素用手机档，至 1,024 用平板档。鼠标为主的窄窗口也采用手机档。浏览器报告不超过 4 GiB 的其他设备采用平板档。没有内存提示时按输入方式与窗口判断。

这些是各项缓存的调度目标。当前视野所需图块优先，按全部展开后的像素估算。旧图的张数和字节数同时生效，包含拖动留边，压缩队列允许短暂多留两张。可用时复用[地形线程](../src/mesh.js)逐张压缩，保留原画布到任务返回。单张过大的视野跳过整图缓存。网页本地存储按已访问的内容逐步使用，无需一次下载全图。表中额度无法直接推算浏览器的总内存，还需考虑主画布、文字与路径、压缩源包、临时解码和显存。

#### 怎么复查

在同一台电脑上，用 Edge 的手机模拟窗口（390 × 844，像素比 2）和桌面窗口（1,440 × 890，像素比 1），从墨西哥谷地跳到吉林，再去玛雅、西雅图、辽东等地，共 12 处。看完一圈，再按原顺序返回。两版都从本地 HTTP 服务读取发布数据，允许浏览器缓存和区间请求。

| 第二圈累计 | v1.12.2 手机模拟 | v1.13.0 手机模拟 | v1.12.2 桌面 | v1.13.0 桌面 |
| --- | ---: | ---: | ---: | ---: |
| 新增图包请求 | 0 | 0 | 0 | 0 |
| 重新计算地形着色的次数 | 320 | 0 | 95 | 0 |
| 重新合成整张底图的次数 | 24 | 0 | 2 | 0 |
| 渲染进程合计 CPU 时间，单轮抽样 | 2,333 毫秒 | 258 毫秒 | 822 毫秒 | 204 毫秒 |

CPU 时间按本轮开始与结束时浏览器报告的渲染进程累计时间之差计算。它会受测试机负载影响，与用户等待的实际时间、某一帧的绘制时长或手机耗电量均不同。这组操作原来就能复用下载的数据。新版主要省下了再算一次山体阴影和拼接底图的工作。实际查看此前未到过的区域、调整图层或离开当前覆盖范围，仍会按需加载和绘制。重复访问压缩的旧图时也有解压成本。

新版长测在第一圈之后再走 20 圈，每个环境返回 240 次。Edge 手机模拟、Edge 桌面和 WebKit 手机模拟各自都没有新增图包请求、地形着色或整张底图合成。WebKit 极速连续修改网址片段时有一次未收到跳转事件，长测改为每次至少间隔 320 毫秒并核对经度。另用“地区”按钮快速往返五地，手机模拟的两个浏览器各完成 240 次返回。网页和两个离线版也分别通过了[缩放七次到世界全图再返回的检查](../tests/global_cache.py)。

| 20 圈长测取样 | Edge 手机模拟 | Edge 桌面 |
| --- | ---: | ---: |
| 图块和旧图的像素与压缩载荷，样本最大值 | 93.4 MiB | 164.8 MiB |
| 同一组载荷，静置后 | 70.6 MiB | 124.7 MiB |
| 浏览器渲染进程工作集，样本最大值 | 498.8 MiB | 597.1 MiB |
| 浏览器渲染进程工作集，静置后 | 358.9 MiB | 429.0 MiB |

每个停靠点采样一次，另在静置阶段采样。第一项为图块、直接绘制的旧图、已压缩的旧图及全图缓存，按展开像素每个 4 字节和压缩数据的实际长度估算，包含短暂的压缩等待。渲染进程还承载其他网页资源，两项不能相加。相邻图层的预读和压缩完成后，再静置 30 秒，两个窗口均无新请求、地形着色或底图合成，地形工作线程均已退出。这里没有测量真机内存峰值、温度或耗电。

[跨区回归测试](../tests/cache_balance.py)可用 `python tests/cache_balance.py` 运行。它用构建后的 HTML 和本地图包模拟网络，并关闭额外预读。测试检查同一视野的像素、地名和地形来源，检查在较早的两处来回切换是否还会重复解压，也检查手机旋转、低内存档淘汰和高像素比平板。平板在四处之间循环，直接绘制的预算只够三处，稳定后每圈仅解压一张，不用重新压缩。快速换区时如果旧图压缩刚好完成，已完成的结果可以复用。切换图层或旋转使它失效时则丢弃。

### v1.12.2 首次查看世界全图

网页在默认图层下优先复用当前标签页已经绘好的世界图。如果从局部跳到全球还缺原始图块，网页改为取一张预先合成的世界底图。标注、地点和行程继续单独绘制。三档图像都来自本项目的完整离线地图，采用有损 WebP 压缩，优先选择能覆盖当前画布的最小规格。原图宽 1024、2048 或 2560 像素。它们只用于全球概览和缩放过渡。放大停稳后仍用对应比例尺的原始数据。自定义图层、高清导出和超出最大规格的视野使用原来的绘图流程。若概览文件缺失或无法解码，网页会改读原始图块。

#### 从墨西哥直接切换到全球

下表按本机 HTTP 服务实际返回的地图数据字节统计。两版均新开浏览器环境，关闭额外预读，等墨西哥默认视野就绪，再直接打开 `#area=world`。这里只计算这次切换新增的图包，排除入口网页、协议开销和中间比例尺。地形着色次数来自渲染器计数器，浏览器解码一张图和显示文字仍需计算。

| 窗口 | 图包数，1.12.1 → 1.12.2 | 新增数据，字节 | 地形着色次数 |
| --- | ---: | ---: | ---: |
| WebKit 390 × 844，像素比 2 | 31 → 1 | 3,181,035 → 210,748 | 381 → 0 |
| Edge 1440 × 890 | 34 → 1 | 3,464,752 → 349,814 | 381 → 0 |
| Edge 2552 × 1274 | 91 → 1 | 5,576,676 → 341,956 | 2,093 → 0 |

逐级缩小时还会经过其他比例尺，沿途仍需载入尚未看过的地图。另测 1440 × 890 桌面从默认视野连续点七次缩小，前六步已经备齐数据，最后一步就地合成并保留世界图，未再下载预绘文件。

三组都在同一标签页回到墨西哥，再切到全球，复看新增图包和地形着色均为 0，底图像素与第一次一致。较大的两档使用不同的压缩质量，文件大小未必随边长增加。临时解码图像在合成后释放，保留按窗口尺寸绘好的世界图。切到等积全图时如果需要更合适的底图尺寸，浏览器会另取一档。手机结果来自 Windows 上的 WebKit 模拟窗口。

[全球首开测试](../tests/world_overview.py)检查跨越 180° 经线、测深后返回、墨西哥近景和损坏文件的回退。查询海陆和水深时会读取岸线与采样数据，不用屏幕颜色估深。网页首屏图块也采用已有的 Ascii85 编码。上述手机窗口的入口与初始图包共 2,994,158 字节，按文件大小计。手动预存仅选当前画布对应的一档。

[连续缩放测试](../tests/frame_stability.py)在滚轮往返时额外模拟一次约 156 毫秒的慢帧。若一次小幅缩放的动画时间被长帧耗尽，最多等一帧接收后续输入，减少对中间视角的临时渲染。按钮、大幅缩放及已缓存的终点不需要额外等待。轻量版与完整版也包含这项改动，单文件直接读取内嵌地理数据。

普通构建直接使用仓库中的概览文件。若修改了全球地形、岸线、水色或地形配色，请先构建完整版，再用安装了 Playwright 和 Chromium 的环境执行 `python tools/world_overview.py`，最后运行 `python tools/build.py` 更新网页。脚本只从离线地图的地形画布生成底图。使用 Edge 时可设置环境变量 `CHANNEL=msedge`。

### v1.12.1 全球往返

同一片地图看起来又加载了一遍，可能是在重新给地形着色、拼接底图，也可能是浏览器发起了下载。三者分开计数。下面的“重绘”仅指把山体、水系和海岸重新合成为整张底图。复制缓存、解开压缩画面、动画变换、更新地名和绘制路线仍有成本。

- 缩到最小时，[底图](../src/geo.js)单独保留当前投影的世界图。左右移动按经度环绕，手机竖屏的上下留白另画。390 × 844、两倍像素比下，这张图只需 780 × 780 像素，按 RGBA 估算约 2.32 MiB。若完整方图超过 36 MiB，宽屏优先保留可见的纬度带。切换到[等积全图](../src/world.js)时另存一张基础纹理，旋转、缩放、标注和投影按当前状态更新。
- 局部视野按中心点、缩放、窗口尺寸、像素比和图层状态匹配。指针停下后，复用[地形着色的差分编码](../src/mesh.js)无损压缩较早的像素，保留已有的拖动边缘。再次拖动时，上一屏仍在视野内的地形随手势移动，更宽的旧视野可补足边缘。新区域加载完成后使用当前精度的地形。
- 窗口宽度小于 760 像素时最多保留 10 个局部视野，压缩数据预算 12 MiB。其他窗口最多 14 个，压缩数据预算随画布像素数在 20 至 36 MiB 之间变化。预算仅计算压缩载荷。直接可绘的画布、正在等待压缩的画面、地理查询数据、解码临时空间和浏览器自身的开销另计。窄屏单幅超过 300 万像素、其他窗口超过 450 万像素时跳过局部整屏留存，仍可复用全球底图和图块。
- 上述画面只在当前页面生效。换图层、旋转屏幕、超出已有覆盖、浏览器丢失画布或回收标签页时，可以重新计算。设备上的「清除」操作针对网页的持久图块缓存。离线文件使用相同的画面复用逻辑，原始地图数据依旧内嵌。

[全球往返测试](../tests/global_cache.py)对构建出的网页、轻量和完整离线文件连续缩小到全球，模拟切走再返回，检查原视野像素、地名和地形来源。随后跨越 180° 经线、两次打开等积全图，拖动检查地形连续性，再切换简洁底图和横竖屏。网页用本地文件响应请求，离线文件禁网打开。

#### 同一组操作的实测

通过本机 HTTP 服务分别打开 v1.12.0 和 v1.12.1 的构建文件。在 4G 标识、允许预读的独立浏览器环境中，默认视野就绪后停留 3.1 秒，连续点 7 次缩小。每一步都等地图就绪，再点下一次。回到默认视野后重复两轮。计时含按钮动画，不计回到默认视野的时间。每组新开三个浏览器环境，首轮一列取三个首轮的中位数，复看一列取六轮复看的中位数。

| 测试窗口 | 首轮 v1.12.0 → v1.12.1 | 复看 v1.12.0 → v1.12.1 |
| --- | ---: | ---: |
| WebKit 390 × 844，像素比 2 | 5.22 → 5.06 秒 | 4.39 → 1.72 秒 |
| Edge 390 × 844，像素比 2 | 2.55 → 2.73 秒 | 2.10 → 1.45 秒 |
| Edge 1440 × 890，像素比 1 | 3.74 → 4.02 秒 | 3.55 → 1.44 秒 |

两版复看都没有再次向服务端请求地图数据。旧版 Edge 桌面中位数仍有 949 块地形重新着色、22 次底图合成。新版三个窗口的六轮复看中，这两项均为零，终点底图与首轮逐像素相同。Edge 桌面复看时，渲染进程累计 CPU 时间中位数由 3,300 毫秒降到 444 毫秒，手机窗口由约 1,039 毫秒降到约 424 毫秒。首次留存需要额外绘制和压缩，Edge 首轮耗时有所上升。

WebKit 手机窗口中，一屏可见底图展开约 5.02 MiB。本次五个较早视野压缩后合计约 7.4 至 7.8 MiB，另有两幅可直接画出的局部底图。长滚轮手势经过未停留的区域仍会绘制过渡帧。测试在电脑上模拟手机的屏幕、像素比和输入，未测量真机温度、耗电或内存峰值。

### v1.12.0 拖动与重复打开

短距离拖动优先移动带边缘的画布。边缘缺少一块数据时，保留已经可用的山体和海色。普通地形在加载中合并绘制，等候超过约一秒时可先更新一次，所需数据到齐后立即安排完整绘制。长距离飞行、等高线、导出和在线影像各自沿用对应的绘制流程。

网页把地形着色和相应的原始压缩数据一起存入同源 IndexedDB。缓存键使用包名、包内偏移、邻接关系和着色版本。变更地形配色、光照、投影采样或着色编码后应更新 [shadeRevision](../src/pack-store.js)，保留仍可用的原始高程。再次打开时先查本机数据，缓存被回收或拒绝时正常重算。只有地图资源进入图块数据库。

[画面连续性测试](../tests/frame_stability.py)在实际生成的网页上，分别拖动墨西哥中部和玛雅。逐次采样地形画布，检查拖动中途的纹理变化、再走同一段缩放时的底图重绘与请求数，以及返回后地名和画面是否一致。[缓存测试](../tests/cache_schedule.py)还会模拟旧版着色，检查能否在保留原始地形的情况下单独重算阴影。计时要另外进行，避免测试读取画布影响速度。

#### 与 v1.11.2 的对比

两版通过同一台电脑的本地 HTTP 服务加载，使用独立浏览器环境。每组计时取三轮中位数。Edge 的 CPU 时间来自浏览器报告的渲染进程累计用时，含工作线程，不代表耗电量。峰值是地图首次就绪后每 50 毫秒采样的渲染进程工作集，不含独立 GPU 进程。手机使用 390 × 844、像素比 2 的模拟视口，未测实体 iPhone。

| 测量项目 | v1.11.2 | v1.12.0 |
| --- | ---: | ---: |
| Edge 桌面，默认视野连续三次缩小再放大的 CPU 时间 | 1,976 毫秒 | 350 毫秒 |
| Edge 手机视口，同一组往返缩放的 CPU 时间 | 730 毫秒 | 258 毫秒 |
| Edge 手机视口，默认视野整段操作的 CPU 时间 | 3,080 毫秒 | 2,573 毫秒 |
| Edge 手机视口，整段操作的工作集峰值 | 451 MiB | 360 MiB |
| WebKit 手机视口，玛雅地区再次打开到地图就绪 | 1,249 毫秒 | 603 毫秒 |

整段操作包括首次打开、停留 5.4 秒、三轮往返缩放、两次不同距离的来回拖动、停留 3.2 秒和一次往返缩放。每次缩放向同一个位置连续发送 10 次滚轮输入，每帧一次。重复打开另测，在首次就绪后停留约 5 秒，再在同一浏览器中打开相同视野。玛雅地区中心为西经 89.65°、北纬 17.44°，缩放级别 8.5。

预读会占用一部分首次访问的流量和计算时间。Edge 手机视口的默认地图首次就绪从 675 毫秒变为 741 毫秒，打开一秒就操作的短测中 CPU 时间从 2,121 变为 2,230 毫秒。WebKit 首轮反向缩放仍可能出现约 90 毫秒的长帧。首访、反复使用和缓存被回收后的表现应分开看。

### 离线文件和在线统计

单文件以带签名的 UTF-16LE 写入。[`tools/portable_tiles.py`](../tools/portable_tiles.py) 把压缩流装入避开标记、控制符和代理项的 15 或 16 位码字。[`src/portable.js`](../src/portable.js) 在浏览器里恢复原始字节。网页导出带进度文件时使用相同编码。

[`src/visits.js`](../src/visits.js) 只在官方网页地址运行。每页至多发送六个固定信号，分别为打开、加载完成、看地点、查章节、使用路线和阅读互动。最后一项要求页面成功加载、前台累计至少 30 秒且有主动操作。脚本不发送搜索内容或位置。DNT、GPC、自动化测试和其他部署地址不计。统计连接失败时停止上报，地图继续运行。构建和导出的离线 HTML 均不含该脚本和统计请求地址。

## 修改数据

- `src/` 保存界面、绘制、按需加载、交互与导出逻辑。网页和独立文件共用同一套代码。网页优先加载当前区域，停下后在流量与内存预算内准备相邻层级。下载带进度的 HTML 时会取回整套资源。
- [`data/ming.json`](../data/ming.json) 保存按卷校订的[明代索引](ming.md)。在 `entries` 下用稳定键区分同名异地与不同时期。用 `p`、`term` 关联已有资料，`parent` 仅供参照。没有独立定位证据时不填 `co`。每条 `events` 按年号、公元年、纪事、出处键排列，出处也列入 `refs`。地点史料和明史索引各有独立的数据包。
- `data/story.json` 保存地点、章号和站序。地点及路线数组下标也用于旧版本的阅读进度，请保留已有下标，在末尾添加新记录。
- `data/gazetteer.json` 记录方位词条，`anchors` 引用小说地点。保留词条的稳定 ID。地点证据不足时，写清楚可确定的附近参照。不要给它复用参照点的坐标。按章提及、重号篇与选景由 `data/mentions.json`、`data/reading.json` 和 `data/chronology.json` 提供。若有自己的 EPUB，可以先[在本地检查篇序](book-audit.md)。
- `data/reading.json` 的 `frames` 给出章节地图的默认取景，`scenes` 按章号列出可切换场景。首项沿用默认取景，其余项各带地点数组。读者可以分享 `#figure=chapter-835&compare=scene2`。重号篇的提及各自记在 `parts`，`partFocus` 的 `1423-2` 等键给出本篇的取景与依据。核对新记录时区分正文提及、取景参照和路线站次。
- `#route=9&stop=10&edition=3` 使用第三版站序。第 8、9、18、19 条路线有插入的中途站，旧链接和书签按 `src/chapter-number.js` 迁移。仅在末尾追加站点时原编号不变。若以后在行程中间插站，请保留旧版映射和测试。
- `episodes` 与各路线的 `pts` 逐项对应。同一地点的去程和回程可以有不同章号与摘要。构建时 `journeys` 先到达浏览器，地图与预读共用这一份文字。网站链接支持 `#chapter=835`。阅读进度从同一来源的旧版本迁入，书签另存于当前浏览器。书签不写入分享链接与导出的地图。
- `data/landmarks.json` 用稳定的地貌 ID，独立于剧情序号。试用 `#landmark=eyak-lake` 和 `#route=29&stop=7&landmark=rio-madre-vieja&downstream=1`。进入现代专属卡片只临时开启对照。关卡片时保留读者原先的图层偏好。
- `data/territories.json` 保存三组示意范围、标签锚点、地点索引和来源。网址中的 `#district=feather` 用稳定的区域 ID。用 `#area=yucatan&layers=clans,polities` 显示两组图层，或用 `#route=29&stop=5&layers=clans` 恢复到尾村。图层值为 `clans`、`polities`、`peoples`。路线中的 `readingLinks` 指同时发生的战场间无方向的读图连线。
- `data/navigation.json` 与 `data/guides.json` 保存堤道、陆路、航段及路线控制点。`tools/paths.py` 校验站序及引用。海面、山路和转运点为剧情示意线，不能直接当作船舶或行军轨迹。
  - 编辑海路时，在 `data/guides.json` 的对应路线中同步校对 `path` 折线、`marine` 的海段索引和 `access` 的接岸短线。短线由水面端点连到地点图钉。海路与溯河段共享的端点需要一起检查。用与打包相同的五位小数坐标对照原岸线和平滑后的显示岸线，避免取整后重新切入陆地。
  - `retraces` 只处理同一条航线上两次方向相反的重合段。下标从零起，`first` 和 `back` 是两段路径，`turn` 指从哪一站起使用后一次的箭头。`points` 限定上一段末尾与下一段开头共有多少个点，省略表示整段重走。保存和缩放仍使用完整行程。
  - `tools/paths.py` 的常规检查不重绘这些海段，也不逐点判定水陆。修改后应放大看进出港弯道、往返共用站和接岸线。
- `data/mobile/` 是图层索引，`data/pack-index.json` 记录资源名和长度，`data/packs/` 存放压缩图层。每包的文件名带内容摘要，便于浏览器复用未变动部分。用 `python tools/build.py --unpack-to work/tiles` 可取出独立分块。湖岸和海岸的编辑方法见 [GSHHG 说明](gshhg.md)。
- 同一版本的 `python tools/build.py` 会生成网站需要的八个附加包，分别包含三组水面、现代城市、剧情路段、史料、明代地名和支流。网站更新时同时部署新版入口与这些包。离线构建已经内嵌它们。
- 地形、海深和湖盆已经过制图处理。发行库提供三角网、解码器、渲染器和图层打包器。常规构建无需下载全球 DEM。完整的上游栅格档案及最初制备它们的环境未随仓库分发。
- `data/author-views.json` 和 `src/author.js` 定义 52 篇导览。公开网址可以用 `#figure=landfall`、`#figure=clans&compare=clans`。四段规划县道在 `data/county-roads.json` 中独立维护，`#figure=roads&road=4` 聚焦南线。族群对读页中的 `affiliations` 按地点下标索引，三列按 `compareViews` 顺序对应。
- 新导览用 `source` 标明核对依据，`zone` 控制地区筛选。可选的 `chapters` 数组把导览接到各章的搜索页和章节地图。`compareViews` 的第四项指定分区内的参照地点。方位词条的 `mapGuide` 与 `mapPart` 分别指向导览 ID 和分区。只有图上名称时不填章号，不登记为正文提及。
- 复现索克海岸和玛雅高地的 28 幅补图时，运行 `python tools/america_relief.py --areas soconusco maya-slopes --list-inputs` 查看九幅高程资料和一幅 WorldCover 数据。用 `--dem work/dem --west work/nw.tif --cover work/cover --compact --output work/south` 替换 `--list-inputs`，生成 7 幅半度和 21 幅四分之一度地形块。分块的共边由 `python tests/terrain.py` 检查。
- 三幅对照入口为 `#figure=kaiyuan-return`、`#figure=maya-highlands` 和 `#figure=zoque-coast`。`pair` 中的分区共享视角，`viewNames` 仅改变该页用名。`areaNames` 将方位索引的 ID 与图注相连，`guideBox` 为排字和取景范围，不能转为点坐标或部界。地图上的金圈、名签和返程图的水系入口可分别点开。
- 第 4 条路线保留一个行程编号。`mapStops` 记录作者六处标注，`transfer` 指示陆转水和图示终点，另有两个水系参照站和一站图外推演。新链接用 `#route=4&stop=4&edition=4`。旧版六个站号顺序对应新站号 1、3、5、6、7、9。其他路线沿用原有链接规则。切勿给只据作者图的站次补造章号。用 `python tests/legacy_stops.py` 检查迁移。
- 追加的 36 块地形用 `python tools/america_relief.py --areas tehuantepec motagua --list-inputs` 列出源文件，制备步骤同上。重建后用 `python tests/terrain.py` 校验共边。浏览器检查用 `python tests/atlas_sources.py`，覆盖 119 幅分区视图、城名切换、区域图注、三江口祭江和沿江辨向。
- `data/huanghuai.json` 保存弘治时期的节点和方向。构建时由 `tools/huanghuai.py` 按两端的源坐标识别两级黄河下游和四条淮河水段。更新河网时，需要复查这些接点。历史层保留原河网中可复用的上游段。用 `#area=huanghuai&era=1492`、`#area=huanghuai&era=1495` 与 `#area=huanghuai&era=modern` 对照。

## 重建王国分级道路

旧版的四个规划序号 1–4 保持不变。后期路段从 5 开始，顺序取自 `data/kingdom-roads.json`，链接示例为 `#figure=roads&compare=network&road=10`。打开 `#figure=roads&compare=apa` 近看阿帕城。单独的图层参数为 `grades=1`，与 `county=1` 互斥。

普通构建直接读项目里的线形。只有修改道路控制点、相关湖岸或地形后才需要运行选线工具。使用 Python 3.10 或更高版本，另需 NumPy、SciPy、scikit-image 和 Shapely 2。

```sh
python tools/kingdom_roads.py data/kingdom-paths.json
python tools/build.py
python tests/roads.py
```

`tools/kingdom_roads.py` 从现有地形、湖岸、县道和剧情线提取所需数据，按坡度和控制点找通路，不请求外部服务。湖面用各自年代的外环和内环合成，通常同时避开两期湖面。仅紫草港用历史湖面约束，现代对照隐藏这条短道。输出前检查自交、湖面相交、非节点交叉和重复线段。

`surface` 每项的第一位是路面级别，0 代表尚在续修、未定级。可选第二位是沿折线起点累计的示意公里数。只知道先后顺序时，分界仅供绘图。`src/roads.js` 在累计距离上分段，保留折点，不用直线代替整段道路。构建时按原坐标的五位小数无损差分编码。地理数据包和旧版进度无需迁移。

## 重制局部高程

运行 `python tests/terrain.py` 可直接检查图包。它核对新增/重制分块的采样密度与源产品，并从压缩块解出共边，逐点比较高度、林木覆盖与地表类别。

复现此次高程加工需要 NumPy、SciPy 与 Rasterio。原始 DEM 按 [清单](../data/terrain-detail.json) 中的 `inputs`、`midInputs`、`quarterInputs`、`coarseHalos` 与 `quarterHalos` 准备。`midInputs` 为一度层选源，`quarterInputs` 为四分之一度层选源。同一图幅可能需要同时保留两个产品，例如阿瓦恰火山东侧的 N53E159。`transitionDiv` 指定外围网格分格数，`legacyRims` 保留与已发布网格共用的边界采样。使用 [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/) 的未重投影 GeoTIFF，以西南角和产品编号命名，例如 `N19W102-30.tif`。126°W 附近的 217 米层沿用 GLO-90 边缘数据，更近的层级采用 GLO-30。

将 [WorldCover 2021 v200](https://esa-worldcover.org/en/data-access) Map 层以 3° 网格西南角命名后放入 `work/cover`，如 `N60W147.tif`。使用范围由 `Sources.cover` 指定。若部分 DEM 放在第二个目录，可用 `--extra work/extra-dem` 补充。另准备 [GLCNMO 2013](https://github.com/globalmaps/gm_lc_v3) 西北、东北两个半球的原网格，分别作为 `--west` 和 `--east`。更换 WorldCover 版本时请选用空缓存目录。

```sh
python tools/build.py --unpack-to work/tiles
python tools/terrain_detail.py --dem work/dem --cover work/cover --west work/nw.tif --east work/ne.tif --cache work/cover-cache --output work/tiles/mesh
```

工具只生成清单中的 4,080 块。它在输出目录写入局部 `index.json`，不要用它覆盖全图索引。更换地形输入后，在工作副本中按西南角经度、纬度和跨度三个字段替换相应记录。下列命令在项目根目录执行。

```python
import json
from pathlib import Path

index = Path("data/mobile/mesh/index.json")
part = json.loads(Path("work/tiles/mesh/index.json").read_bytes())
rows = json.loads(index.read_bytes())
edits = {tuple(r[:3]): r for r in part}
assert edits.keys() <= {tuple(r[:3]) for r in rows}
rows = [edits.get(tuple(r[:3]), r) for r in rows]
index.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
```

随后运行 `python tools/build.py --pack-from work/tiles` 和 `python tests/terrain.py`。重新生成的网格默认使用原始 DEFLATE 编码。核对重建结果时，先用 [`mesh_stream.unpack`](../tools/mesh_stream.py) 解开两边的分块，再比较顶点字节。

### 压缩近景地形

常规构建直接使用仓库中的图包。只有更新高程后、希望将更小的地形包写回项目时，才需要 NumPy 和 Numba。先在项目根目录运行以下命令。

```sh
python tools/repack_surfaces.py work/compact --overview
```

它在 `work/compact/data/` 写出两份完整索引和有变化的图包。不变的文件仍在原目录。将这个目录的内容合并到工作副本的 `data/`，保留其他图包。核对新旧索引和测试结果后再清理无引用的旧包。已压缩的图包可以直接重复使用。

- **编码**　第四字节 128 表示按旧顺序编码，129 表示按三角网结构预测，二者都能还原原始网格。新格式用三个字节保存顶点数，分开记录分裂标志、植被、地类和相对预测高程之差。只有节约至少 100 字节且超过 6% 时才采用新格式。`--overview` 包含大于一度的图块，默认保留首屏的编码。只改变存储方式，不移动顶点。
- **渲染**　[`src/mesh.js`](../src/mesh.js) 小屏最多启动一个内嵌 Worker，桌面最多启动两个。它们生成山体阴影所需的像素，空闲后退出。浏览器不允许创建 Worker 时沿用页面内解码。小屏首屏的小块概览直接在页面处理。只有更细图层在含缓冲区的整个视野里都不透明时才跳过未请求的中间层，保留概览，遇到加载失败恢复请求。
- **概览**　`python tools/amur_relief.py work/etopo60.tif work/ne.tif work/regional --regional` 复现华北、本州与黑龙江下游的 136 块概览。输出 `patch.json` 及 `data/packs/`。用清单中的西南角和跨度识别对应记录。

## 补充区域地形和南极概览

以下操作只在需要重做对应图层时使用，普通打包使用已有数据。两个区域地形工具都读取 NOAA ETOPO 2022 ice surface 的全球 60 角秒网格（21,600 × 10,800）。北方工具复用已有图包的植被分类，北美工具另读西北半球 GLCNMO 2013。两者各自在指定输出目录生成 `patch.json` 与分组文件，不会改动现有图包。

```sh
python tools/terrain_transition.py work/etopo60.tif work/north
python tools/continental_relief.py work/etopo60.tif work/nw.tif work/america
```

已执行前文的解包命令后，可按下面步骤将产物复制到工作副本。对分块逐项核对坐标和长度。若扩大覆盖范围，需要同时更新覆盖说明和地名精度验证。

```python
import json
from pathlib import Path

index = Path("data/mobile/mesh/index.json")
rows = json.loads(index.read_bytes())
merged = {tuple(t[:3]): t for t in rows}
for folder in (Path("work/north"), Path("work/america")):
    patch = json.loads((folder / "patch.json").read_bytes())
    for name, group in patch["packs"].items():
        raw = (folder / "data/packs" / (name + ".bin")).read_bytes()
        offset = 0
        for key, size in group:
            kind, code = key.split("_", 1)
            assert kind == "mesh" and offset + size <= len(raw)
            (Path("work/tiles/mesh") / (code + ".bin")).write_bytes(raw[offset:offset+size])
            offset += size
        assert offset == len(raw)
    merged.update({tuple(t[:3]): t for t in patch["mesh"]})
index.write_text(json.dumps(list(merged.values()), separators=(",", ":")) + "\n", encoding="utf8")
```

南极陆岸与浮冰架分开处理。另需安装 pyshp、Shapely 2、NumPy 和 pyproj。以 Natural Earth 1∶1000 万的 [Land 5.1.1](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_land.zip) 和 [Antarctic Ice Shelves Polys 4.1.0](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_antarctic_ice_shelves_polys.zip) 为输入。冰架工具复用经过简化的陆岸，在陆地和冰架的相接处优先采信陆地。渲染时不对 ±180° 的裁切边及南纬约 85.05° 的投影边界描边。

```sh
python tools/antarctica.py work/ne_10m_land.zip work/tiles/ice/0_-90.bin
python tools/shelves.py work/ne_10m_antarctic_ice_shelves_polys.zip work/tiles/ice/0_-90.bin work/tiles/ice/1_-90.bin
```

两份输出依次为 181 个陆岸环和 205 个冰架环（含 59 个内环）。原先按 80 平方公里门槛省略的 60 个小岛保留源图轮廓，避免冰架内露出错误水面。输入若有变化，按输出文件字节数和顶点数更新 `data/mobile/ice/index.json` 后再打包。修改完成后运行 `python tools/build.py --pack-from work/tiles`，核对新增及退役的文件，再运行 `python tests/terrain.py` 与 `python tests/guides.py`。重打包可以改变同一区域的分组和文件名。

新增长江流域、沿海与远洋中景的工具 [world_relief.py](../tools/world_relief.py) 也读取上述 60 角秒网格，分别用普通选项和 `--rivers` 将两批结果写入工作目录。脚本保留当时选取的区域。不要用地点处当前的最密间距倒推选区。

### 复建 1.11.0 的美洲补图

这批美洲参照地的近景共 71 块。按第一条命令列出的文件名放置公开的 Copernicus DEM 源文件和西北象限 GLCNMO 地表分类。北纬 48° 以北的分块另取地类，南半球保留原有中性底色。重制概览时，把 v1.10.3 的 `data/mobile/mesh/index.json` 保存到 `work/mesh1103.json`。下面两组概览互不重叠，美国东南部的 2.5° 层沿用相邻北美大陆图块的滤波和高程间隔。

```sh
python tools/america_relief.py --references --list-inputs
python tools/america_relief.py --references --dem work/dem --west work/landcover.tif --compact --output work/near
python tools/reference_overviews.py --previous work/mesh1103.json --etopo work/etopo60.tif --west work/landcover.tif --east work/landcover-east.tif --first 878 --stop 881 --continental --output work/north
python tools/reference_overviews.py --previous work/mesh1103.json --etopo work/etopo60.tif --west work/landcover.tif --east work/landcover-east.tif --first 884 --stop 889 --extra -73.991 5.021 --output work/south
python tools/merge_reference_overviews.py work/north
python tools/merge_reference_overviews.py work/south
```

第二条命令产生的原始图块按西南角与跨度命名，和解包后的 `mesh/` 目录对应。末两条命令只比较内容，发布包已包含这些地形。共增加 136 个区域概览块。重建位置以零起始的地点编号限定，额外坐标对应穆伊斯卡制盐区。

## 重制五大湖水深

普通构建直接读取随库发布的图包。需要改动水深数据时，在干净副本中安装 NumPy、Shapely 2、Rasterio 和 Requests，运行以下命令。NOAA 的源文件缓存在 `work/great-lakes/`，已下载的档案会复用。标准网格采用各湖的当地低水位基准。

```sh
python tools/build.py --unpack-to work/tiles
python tools/great_lakes.py work/great-lakes
python tools/build.py --pack-from work/tiles
python tests/water.py
```

`data/great-lakes.json` 保存网格与统计。打包器从中写出五个独立的 `survey` 图包。网页只在浏览相应区域或下载完整地图时加载它们。单文件版包含全部图包。更改网格后需重新打包。

## 重制水域和下游追踪线

普通维护可直接从当前图包重新生成追踪线。脚本校验河段编号和整数接点，保留原折线的分段信息。改过河线排序、海岸或地名点时需重新核对 [20 条路径](downstream.md)。

```sh
python tools/build.py --unpack-to work/tiles
python tools/downstream.py work/tiles data/downstream.json
python tools/rivers_check.py --base work/tiles
python tools/build.py
python tests/downstream.py
```

重制吴淞江与黄浦江时需 NumPy、SciPy、scikit-image、Shapely 2、pyshp、Rasterio、tifffile、requests。普通构建直接使用已核对的图包，不需要下载这些原始资料。需从源数据重做时，在项目根目录运行下列命令。已有东太湖和 SWORD 资料时，两个命令都可加 `--tai-dir`、`--sword-dir` 指向缓存目录。

```sh
python tools/wusong.py fetch work/wusong
python tools/wusong.py build work/wusong work/wusong-check
```

先对照 `work/wusong-check/report.json` 和项目中的图包。使用 1.5.1 原数据应复现 `river-62e43e6da49e7aff.bin`。若更换上游资料，复核新旧结果后再合并输出的 `data` 目录，按报告中的 `retire` 处理已失效的包。河线顶点或汇流点变更时同查 `tools/downstream.py` 和 `tests/ming.py`，再按照本节开头步骤重建追踪线。

下列操作专供复现 1.1 到 1.2 的水面改绘。需要 NumPy、Shapely 2.1 以上、Rasterio、SciPy 和 Requests。先在 [v1.1.0](https://github.com/Ekko82/aztec-immortal-map/tree/v1.1.0) 的工作副本用当时的构建器解包，把所得的图层目录放到当前项目的 `work/v11-tiles`。以下三步使用同一输出位置，按顺序准备概览、圣劳伦斯河和湖际水道。

```sh
python tools/great_lakes_channels.py work/v11-tiles work/channels
python tools/saint_lawrence.py work/v11-tiles work/channels work/lawrence-plus.json.gz
python tools/great_lakes_shores.py work/v11-tiles work/channels work/nhd
python tools/great_lakes.py work/great-lakes --data work/channels
```

`work/channels` 的目录结构与 `data` 相同。将其 `mobile` 下的二进制增量叠加到一份解包副本 `work/tiles`，保留未改变的图层。再以 NHD、GNIS 和 WorldCover 校核科尔多瓦湖面。

```sh
python tools/alaska_lakes.py work/cover/N60W147.tif work/alaska work/alaska-cache --tiles work/tiles
python tools/lake_shapes.py work/alaska
```

将 `work/alaska/data/mobile` 的水面与湖盆分块叠加到 `work/tiles`，相应的层索引和 `great-lakes*.json` 按上述生成顺序更新到项目的 `data` 下。`tools/lake_shapes.py` 使用到湖岸的距离构造相对色阶，不输出测深米数。用 `python tools/build.py --pack-from work/tiles` 重新打包，核对 `tests/water.py`、`tests/landmarks.py` 和 `tests/scenes.py`。

## 重建乌苏马辛塔河、黑龙江支流与兴凯湖

发布包里已有绘制结果。只有要从源数据复查新增水线时才需要这一步。用 v1.5.1 的图包与索引作底，在独立的工作副本使用新版 `tools/`。安装 NumPy、SciPy、scikit-image、Shapely 2、Rasterio、requests 与 tifffile。两个 `fetch` 分别缓存局地 WorldCover 数据，`build` 可以断网使用。

```sh
python tools/usumacinta.py fetch work/usu
python tools/usumacinta.py build work/usu work/river-check --amur
python tools/khanka_lakes.py fetch work/khanka
python tools/khanka_lakes.py build work/khanka work/lake-check
```

两次构建从同一底版分别输出到工作目录。前者包括峡谷选线和 `amur_tributaries.py` 的三条北岸支流概览，后者包括大小兴凯湖和流域块。对照各自报告，只合并各自新增、替换和停用的索引项，避免后一份完整的 `pack-index.json` 盖掉前一份改动。复核 8 个新增图包后，按上节解包、重建下游线。黑龙江支流路径由 `amur_traces.py` 提供选段。尤卡坦虚线在当前版本的图包上单独校验。

```sh
python tools/karst_reaches.py --check data/karst-runoff.json
python tests/tributaries.py
python tests/karst.py
```

`tools/karst_reaches.py` 可从已复核的终点重找整支连通线。改过河线时，重新检查对应[水面资料与保留原则](downstream.md#尤卡坦内陆的短线去了哪里)，再更新序号。岛屿和海岸另用 `python tools/check_shores.py` 复查。

北岸的概览地形可用 `python tools/amur_relief.py work/etopo60.tif work/ne.tif work/amur` 生成单独的地形包和 `patch.json`。两个输入分别为 ETOPO 2022 的 60 角秒地表和 GLCNMO 2013 东北片。非洲岸线的检查用 `python tools/overview_africa.py work/africa`，取自已发布的细岸线，遇到已修复的版本会跳过写入。

## 重建帕努科河下游湖面

使用 NumPy、SciPy、Rasterio 和 Shapely 2。使用本地 [N21W099 分类栅格](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N21W099_Map.tif) 时，将文件放入 work 目录，运行以下命令。

~~~sh
python tools/build.py --unpack-to work/tiles
python tools/panuco_lakes.py work/ESA_WorldCover_10m_2021_v200_N21W099_Map.tif work/panuco
~~~

也可以用 requests、tifffile 和 imagecodecs 按范围读取所需的原始像元。下面两步与上面的第二条命令任选一组。

~~~sh
python tools/fetch_cover.py work/N21W099.npz
python tools/panuco_lakes.py work/N21W099.npz work/panuco
~~~

检查 work/panuco/panuco-check.json。输出的 data/mobile/water 与 data/mobile/basin 中，分块放入 work/tiles 下面各自的同名目录，两个 index.json 放入项目 data/mobile 的同名目录。重新运行 tools/build.py 的 --pack-from work/tiles 模式。重建依靠原有水环编号，工具会核对版本和附加环。每个新盆地都保留所属图层，马兰湖仅在现代对照显示。修改盆地后要重新检查手机首屏分块。

古巴与初登古巴两页各自的 compareViews 中，第四项若存在，列出这一分区的地点下标。切换时按这些点自动取景。族群和政区的比较不设第四项，保持固定视野。names 保存本幅特有的题名，related 仅列出用于对读的周边参照。图钉位置只在 story.json 中维护，文字避让的像素偏移另在 src/author.js 中调整。

## 水系局部修订与复核

已发布版本的修改在 `data/packs` 中，普通打包无需重复处理。下列脚本各自使用特定阶段的输入，修改某个水系时应先在工作副本中对照现图。保留原索引与关联分块，输出后共同更新包清单、对应图层索引和河流范围。不要把早期阶段的整份清单覆盖在后期成果上。

| 区域 | 处理顺序与核查 |
|---|---|
| 黄、淮、长江与沿海 | [近海河段](../tools/ming_rivers.py)、[分期河道](../tools/huanghuai.py)、[崇明岛](../tools/chongming.py)。核查分别见 `tests/ming.py`、`tests/guazhou.py`、`tools/check_chongming.py`。 |
| 辽东与黑龙江 | [黑龙江](../tools/amur.py)、[同江](../tools/tongjiang.py)、[辽河](../tools/liao.py)、[长白山两江上游](../tools/tumen.py)、[松花湖](../tools/songhua.py)。地理分期与河线在 `tests/amur.py`、`tests/tongjiang.py`、`tests/liao.py` 中复核。 |
| 江南、两湖与火山湖 | [火山湖](../tools/volcanic_lakes.py)、[太湖等水面](../tools/ming_lakes.py)、[裕溪河](../tools/yuxi.py)、[鄱阳湖与洞庭湖](../tools/seasonal_lakes.py)。[湖面颜色与边界](waterways.md)交代各期如何取舍。 |
| 远洋岸线 | [GSHHG 改绘与替换](gshhg.md)、[大西洋河口](../tools/river_mouths.py)、[冈比亚等三处河段](../tools/river_tails.py)。用 `python tools/check_shores.py` 核对全图标记。 |

## 从上游河网重制

下面的命令重做基础选线。随后仍需按区域恢复上述局部修订。只想复查本版成图时，可先 `python tools/build.py --unpack-to work/tiles`，再运行 `python tools/rivers_check.py --base work/tiles`。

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
python tests/portable.py
python tests/portable.py dist/aztec-immortal-map-lite.html
python tests/web.py
python tests/polities.py
python tests/entry.py
python tests/early_names.py
python tests/range_web.py
python tests/slow_web.py
python tests/zoom_cache.py
python tests/cache_schedule.py
python tests/frame_stability.py
python tests/global_cache.py
python tests/terrain_memory.py
python tests/routes.py
python tests/places.py
python tests/interaction.py
python tests/territories.py
python tests/water.py
python tests/elevation.py
python tests/terrain.py
python tests/surfaces.py
python tests/landmarks.py
python tests/downstream.py
python tests/bookmarks.py
python tests/chapter_check.py
python tests/chapter_scenes.py
python tests/xingan.py
python tests/garrisons.py
python tests/index_reading.py
python tests/reading_flow.py
python tests/epub_lookup.py
python tests/visits.py
python tests/range_stations.py
python tests/ruler.py
python tests/reader_check.py
python tests/continuity.py
python tests/guides.py
python tests/atlas_sources.py
python tests/roads.py
python tests/details.py
python tests/rotation.py
python tests/voyage.py
python tests/retraces.py
python tests/viewports.py
python tests/scenes.py
python tests/motion.py
python tests/names.py --browser
python tests/legacy_stops.py
python tests/chronology.py
python tests/late.py
python tests/east_water.py
python tests/retry_tracks.py
python tests/ming.py --browser
python tests/guazhou.py --browser
python tests/amur.py --browser
python tests/liao.py --browser
python tests/seasonal.py
```

更改默认视野、缩放分级或地图画幅后，运行 `python tests/startup.py` 可统计 13 种手机竖屏尺寸首屏需要的图块。核对输出后，将 `qa/initial-keys.json` 复制到 `data/initial-keys.json`，按上文先解包、再用 `--pack-from` 重新分组，最后运行 `python tests/web.py`。

### v1.11.2 手机操作与运算量

- 手机窗口最多用一个后台线程计算地形，桌面最多两个。首屏的小块概览留在页面计算。浏览器禁用后台线程时沿用页面内解码。缩放、滑动和飞往目标地点共用原来的地形数据。
- 飞往目的地时提前请求落点。过渡画面只使用缓存中完整覆盖的层级。中途缺少整片地形时先显示矢量底图。手指停稳约 135 毫秒就按当前比例尺补图，继续拖动仍沿用原来的落点。地名每帧跟随地图，经纬度和比例尺在移动时最多每 80 毫秒刷新一次，停稳立即更新。图层按钮缩略图等地图稳定后再取样。
- 手机先准备中心范围和 20 像素的地形余量。较远的边缘优先保留压缩数据。附近河网先准备可见河段，避免屏幕边缘的支流占满缓存，导致首次放大又要绘制第二次。海岸按完整的闭合环分组，统一按奇偶规则保留湖岛与孔洞。
- 对适用的地形块，解码后直接利用三角网的高度和植被计算阴影。对照旧算法核对 10,020 块的三角形、边缘样本和颜色，其中 5,061 块省去第二次遍历。高程资料、分辨率、地名、路线、存档和访问统计没有变化。

#### 连续切换地区

按顺序从墨西哥中部去湖中都城、玛雅、辽东、西雅图，再回墨西哥中部。在同一台 Windows 电脑上用独立浏览器交替运行 v1.11.1 和 v1.11.2，各取三次的中位数。网页请求由本地发布文件应答，启用动画。手机窗口为 390 × 844、像素比 2，桌面为 1,440 × 890、像素比 1。图块和请求只计五次切换。CPU 时间取 Edge 渲染进程的累计增量，多个线程可同时工作。

| 五次切换合计 | 手机尺寸 Edge | 桌面 Edge | 手机尺寸 WebKit |
| --- | ---: | ---: | ---: |
| 新生成地形块 | 572 → 322 | 778 → 417 | 537 → 322 |
| 资源请求 | 128 → 77 | 190 → 81 | 115 → 77 |
| 渲染进程 CPU 时间 | 8.00 → 3.34 秒 | 9.24 → 5.23 秒 | 未采集 |
| 实际经过时间 | 4.74 → 3.46 秒 | 5.12 → 3.60 秒 | 8.36 → 6.91 秒 |

[目的地与中途改道测试](../tests/flight.py) 对比瞬时切换和播放动画。新版两种走法生成的地形块数量一致，落点、标注和中心地形来源相同。另测了中途改选目的地、按住地图停留与继续拖动。

#### 缩放、拖动与停留

用同样的手机窗口，先在默认视野等待预读，做两轮双指放大和缩小、一轮滚轮往返，再短拖和长拖。双指间距从 88 变到 228 像素，中心略偏左上，松手后等地图报就绪。以下仍取三轮中位数。

| 项目 | v1.11.1 | v1.11.2 |
| --- | ---: | ---: |
| WebKit 第一次放大后等待 | 252 ms | 63 ms |
| WebKit 第二次放大后等待 | 122 ms | 43 ms |
| Edge 往返缩放的渲染进程 CPU 时间 | 389 ms | 294 ms |
| Edge 缩放、停留和拖动的渲染进程 CPU 时间 | 1,562 ms | 1,058 ms |
| Edge 打开首页至首屏就绪的渲染进程 CPU 时间 | 1,133 ms | 1,249 ms |
| Edge 首页连同随后约 4 秒预读的渲染进程 CPU 时间 | 2,198 ms | 1,961 ms |

短拖单项的渲染进程 CPU 时间从 261 ms 增至 321 ms，主线程任务时间从 181 ms 降至 140 ms。后台计算也消耗处理器资源。预读结束后再静置约 1.3 秒，两版渲染进程都只用了约 2 ms。WebKit 远途跳转仍有长帧，单轮最慢一帧的中位数约 249 ms。

#### 图块与浏览器内存

沿用下方 v1.11.1 的测量步骤。每个窗口和版本各跑一次，单位为 MiB，箭头从 v1.11.1 指向 v1.11.2。图块颜色在首页停留 3.9 秒后取样。渲染进程峰值覆盖随后三轮往返缩放和七个地区的切换。

| 项目 | 手机尺寸 Edge | 桌面 Edge |
| --- | ---: | ---: |
| 网页图块颜色 | 15.63 → 14.77 | 36.23 → 36.23 |
| 完整离线图块颜色 | 15.63 → 14.77 | 36.26 → 36.26 |
| 轻量离线图块颜色 | 10.82 → 10.60 | 34.41 → 34.41 |
| 网页渲染进程峰值 | 489 → 427 | 509 → 526 |
| 完整离线渲染进程峰值 | 511 → 466 | 538 → 530 |
| 轻量离线渲染进程峰值 | 436 → 397 | 484 → 460 |

进程内存还受浏览器回收时机影响，桌面网页这轮峰值有所增加。以上是 Windows 上的浏览器测试，未测实体 iPhone 的温度、耗电量、GPU 占用或内存上限。网络速度也会影响首次打开和跨地区加载。

### v1.11.1 地形缓存

读者在地图与小说之间切换时，页面保留当前画面和已经压好的邻近地形。回到同一视野时，只要预读的内容仍在，就不会再次为同一圈图块发起一批请求。

- 预读地形先保存颜色差值、连续同色像素和必要的原始颜色。只在占用更少时使用压缩结果。放大时按实际显示层级逐帧恢复，每帧为提前恢复预留约 2 毫秒。最终绘制仍用完整分辨率。停留约 2.4 秒后分批压回屏幕外较大的地形块。
- 每个计算线程重复使用高度、植被、阴影和投影缓冲。显示像素复制到画布后，原缓冲可以交回计算线程。测深网格与接缝样本保留独立数据。
- 同一视野加载多批地形时，复用已投影的海岸线和裁好的水系路径。核对相机、经度偏移与岸线来源，水面补图到达后重新判断可见范围。跨区后丢弃旧图像，临时平移、世界全图细节与 PNG 画布用完即释放。
- 缓存仍按全部展开后的像素计预算，当前视野优先。图块颜色占用按普通图像宽 × 高 × 4 字节加上压缩块实际字节数计算。不含主画布、备用画布、接缝样本、矢量、地形原始数据、浏览器和显卡开销。

逐块核对地形生成的 RGBA 和压缩还原后的 RGBA，相对上个版本的原始输出全部相同。表中按整套陆地地形逐块累加，不要求浏览器同时持有这些图像。

| 数据范围 | 图块数 | 全部展开 | 逐块压缩，保留较小结果 |
| --- | ---: | ---: | ---: |
| 完整版 | 10,020 | 1,923,925,368 字节 | 790,896,726 字节 |
| 轻量版 | 4,428 | 292,108,360 字节 | 117,999,050 字节 |

[图块缓存测试](../tests/terrain_memory.py)用桌面 Chromium 与 WebKit 手机窗口，模拟一次画布申请失败。先放大再缩回，停留到屏幕外图块压缩完毕，再触发后台与前台事件，立即重复放大和缩小。检查地名、底图、中心位置、比例尺、网络请求和地形计算次数。另用[往返缩放测试](../tests/zoom_cache.py)覆盖网页、两份断网文件、双指缩放、省流量模式和慢网。

本机在 Edge 159 中各跑一次，用同一份地图数据比较修改前后的网页和离线 HTML。桌面为 1,440 × 890、像素比 1，手机尺寸为 390 × 844、像素比 2。网页读取本地文件，网络条件设为允许预读。打开默认视野，等待 3.9 秒后取样。以下数字均为 MiB，箭头左侧为上一版。

| 测量项目 | 桌面 | 手机尺寸 |
| --- | ---: | ---: |
| 网页图块颜色 | 53.08 → 36.23 | 23.77 → 15.63 |
| 完整离线图块颜色 | 53.36 → 36.26 | 23.77 → 15.63 |
| 轻量离线图块颜色 | 46.11 → 34.41 | 17.40 → 10.82 |
| 网页渲染进程峰值 | 544 → 509 | 549 → 489 |
| 完整离线渲染进程峰值 | 560 → 538 | 492 → 511 |
| 轻量离线渲染进程峰值 | 454 → 484 | 468 → 436 |

进程峰值从首页可用时开始，每 50 毫秒采样一次渲染进程的驻留内存。期间往返缩放三轮，依次查看玛雅、吉林、西雅图、阿拉斯加、五大湖、古巴和墨西哥谷地。保留旧画面时长、后台预读进度和浏览器回收时机会影响结果。六组图块缓存都有缩减，完整离线手机窗口和轻量离线桌面窗口的进程峰值仍有上升。这组数据不能用于推算实体 iPhone 的可用内存。

另在桌面 Edge 和手机尺寸 WebKit 各核对 12 个画面。地名和中心地形来源全部相同，23 个底图逐像素一致，阿拉斯加桌面画面的个别颜色通道差 1 级。桌面与手机窗口均跑过 29 条路线的 306 站。

### v1.11.0 往返缩放与地名核对

- 静止 650 毫秒后，默认地形在空闲时依次准备视野中心放大约 1.2 级及缩小 1 级所需的地形，并准备近景河网。首次进入新区域立即放大时，可以在动画中提前启动一次。连续缩放时尽量复用画面，停下按设备像素比绘制，导出另按所选尺寸绘制。
- 以 `surfaceRows` 算出每个陆地地形块的行数，计入四周各一像素的边。若将全部层级同时展开为每像素 4 字节的图像，轻量版 4,428 块约 292 MB，完整版 10,020 块约 1.92 GB。这是用图块尺寸估算的假设情形，实际按需解码。
- 优先保留刚查看的相邻视野。手机和桌面的地形图像缓存分别以 720 万、1,400 万像素为目标。按每像素 4 字节约为 27.5 和 53.4 MiB。当前画面必需的图块优先，这个预算只计算解码后的图块，画布、矢量、压缩包、临时分配等还有额外开销。
- 网页版后续调整了预读。对着视野偏上或偏下放大时，预留一圈边缘，并把将要跨过显示门槛的支流纳入预读。每批最多同时取三个不同的包，仍逐块解码。手机和桌面每次停留按预计请求量分别预留 3.5、3.8 MB。服务器忽略分段请求时，实际传输量可能更高。浏览器报告省流量或 2G、3G 时，空闲预读只用已有字节。离线文件直接读内嵌数据。
- 用 [往返缩放测试](../tests/zoom_cache.py) 的滚轮动作，对照 v1.10.3 和本版。按正反两种版本顺序各测一遍。网页请求由本地文件应答，先等 4.6 秒，每次连续 10 个滚轮事件放大约 1.39 级，再原样缩回，做三轮。表内为第二、三轮每次最后一个滚轮事件处理完到地图就绪的中位数，含动画，四舍五入到毫秒。手机为 WebKit 390 × 844、像素比 2 的模拟窗口，桌面为 Edge 1440 × 890、像素比 1。不能据此推断实体手机或公网首次打开的速度。

| 视野 | 手机模拟，旧版 → 新版 | 桌面，旧版 → 新版 |
| --- | ---: | ---: |
| 墨西哥中部首页 | 543 → 143 ms | 237 → 123 ms |
| 玛雅（西经 89.65°，北纬 17.44°，8.5 级） | 521 → 144 ms | 230 → 122 ms |
| 吉林（东经 126.565°，北纬 43.84°，9.61 级） | 170 → 141 ms | 121 → 121 ms |

这三处的新版测例中，第二、三轮没有重新生成地形或发起图包请求，回到原位时底图像素与可见地名都一致。另做了一轮首屏就绪后立即放大的试验，首页手机模拟用了 538 毫秒，桌面用了 241 毫秒。首次放大、跳到远处、快速跨越多级、打开等高线等情况仍有计算与传输开销。

- 同一优先级的地名先给史名、书名并列的长标签留位，再给短名挑方向。用 [小屏卫所检查](../tests/garrisons.py) 在 320 像素宽的左上角分别点开满径卫（满泾卫）、奴儿干都司、哈儿蛮卫。
- 补入 15 个地图标记、52 个方位词条和 45 张历史卡，原有标记的坐标和顺序保留。搜索 `医学所` 可选王国或联盟，搜索 `朝贡归途` 可继续展开章节。第 1433 章的速平江卫和毛怜卫另有史料对照，确切卫址不详。用 [地名检查](../tests/names.py)、[章节核对](../tests/chapter_check.py) 和 [地图加载时的检索测试](../tests/early_names.py) 分别复查。
- 29 条路线与 306 个站次保持原顺序，归途只把公开开篇可证的部分计入到达。核过 889 个标记的水陆分类和详图 5,880 条共边。详见[精度与局限](accuracy.md)和[读章说明](chapters.md)。

### v1.10.3 从海西乌拉部找到吉林造船厂

- 吉林造船厂与海西乌拉部保持各自的坐标，同级显示。相邻标记靠得太近时可以共用圆点，两段文字分别响应点击。海西乌拉部地点卡上方可直达船厂。原来的 `吉林船厂` 和 `#place=873` 仍可用。
- 用 `python tests/ming_index.py --browser` 从区域视野和海西乌拉部进入，检查两段文字的点击、按钮和原站次返回。另用 `python tests/early_names.py` 检查加载时的船厂全称与简称。

### v1.10.2 吉林船厂与造船史料

- 新增 `#place=873` 吉林船厂和 `#place=874` 阿什哈达摩崖。原词条 `#figure=term-b8d4a09321` 保留为两处对照。14 章的地名提及归入船厂，原朝贡路线和站次不变。
- 从《明史》间接引用一组可切换的地点时，沿用地点卡的比较视野，保留虚线范围。多条记录同名时，地点卡仍能展开全部条目。
- `python tests/ming_index.py --browser` 核对三处原文记录、旧链接、两处地点的往返与河名同屏。用 `python tests/early_names.py` 核对地图加载期间按别名和章号查找。

### v1.10.1 抚顺城、抚顺关和开原卫

- 既有地点和站次编号不变。新增 `#place=872` 抚顺城，调整 `#place=260` 抚顺关及其前后的示意路线。城和关可在地点卡里互相切换。第 1330 章的方位提及改归城，朝贡第 22 站仍在关口。
- 对有明确小说异名的三万卫、满径卫，在历史图面、搜索结果和卡片上并列两种写法。史籍索引保留原题名。带章号时，若找不到完整名称，则仅在本章中尝试唯一的中文名称前缀。
- 用 `python tests/ming_index.py --browser` 检查城关定位、站次保留、史名与书名。用 `python tests/early_names.py` 核对地图尚在加载时的查找结果。

### v1.10.0 弗提卫与明代地名

- [地名索引](ming.md)有 4,018 条、3,339 个不同主名。选录《明史》地理志与兵志，另按地点查本纪、列传、礼志等。各时期分列，1,755 个条目附 3,173 条沿革。正文地图共有 871 个地点、1,296 个方位词条和 192 张地理卡。1,284 张史料卡有 2,013 条带年代的记事。
- [第 1672 章](https://ekko82.github.io/aztec-immortal-map/#figure=chapter-1672&compare=scene2)可对照考郎兀卫、松花江口、弗提卫。仍可用书中原名检索。历史图面依《明史》显示满径卫、三万卫等。查找史料、读别处地点或返回行程时保留站次。
- 追加 72 个 GLO-90 地形块。检测全部 4,152 个补图块及相邻块的 5,808 条共边，共 1,465,264 对高程、树色和地类节点吻合。部分地块只在边缘附地类，渲染时标出有效边缘方向，避免把其余零值当成地面类别。轻量版另保留 118 个局部块，消除亚马逊河口标记处的高程空缺。[精度表](accuracy.md)
- 更换首屏图包组合后逐块对比，1.9.0 图包中的 15,016 个数据块内容未变。原文件保留给已经打开的网页。地形解码继续使用后台线程，默认首屏经海岸线核验为陆地时略过细分海底网，山地小水系、地点史料和明史详文各自按需加载。两份离线 HTML 分别逐块验证了 15,096 和 9,575 个内嵌块。

#### 运行检查

以下检查可在构建后从仓库根目录运行。浏览器环境配置见上文。地形和文件核验无需网络。

```sh
python tests/ming_index.py --browser
python tests/chronology.py
python tests/garrisons.py
python tests/terrain.py
python tests/opening.py
python tests/portable.py
python tests/portable.py dist/aztec-immortal-map-lite.html
python tests/web.py
python tests/motion.py
```

桌面与移动窗口用实际输入框逐个查过 2,167 个小说地名及方位词条的主名、8,023 个名称与目标配对，并打开全部 1,296 张方位卡。同名时目标可在第二项或之后。桌面离线版另逐个输入 3,339 个明史主名，确认同一主名的每条记录都出现在结果里。手机和桌面均验证年号与公元年、章节加地名、两种史料包分别失败后重试、保留行程及分享复位。

重新走查 29 条路线、306 个站次及同视野的地名，检查 871 个地点、105 种界面布局、55 章的 135 个场景。断网时分别打开独立 HTML，下载并解码长边 4,096 和 6,144 像素的 PNG。将在线入口延迟约 32.5 秒，验证阅读、搜索、后续图包请求和地图接管。

#### 首屏和拖动

新版网页 2,023,316 字节，完整版 81,241,322 字节，轻量版 30,876,070 字节。WebKit 手机窗口 390 × 844、像素比 2 的默认首页共读取 7 份响应，正文合计 2,995,407 字节。实际传输量取决于压缩、缓存和区域。

为比较同一动作，两版都从空白浏览上下文打开主页，按浏览器请求的字节范围在本机提供实际发布文件。每种视口交替运行三轮，使用正常动画，屏蔽统计请求。短拖 60 个 CSS 像素，长拖 192 个。每轮取相机变化时相邻两帧结束时间的最长间隔，再取三轮中位数。缩放一栏从最后一次滚轮输入或双指离开算到地图就绪，包含缓动时间。桌面用浏览器鼠标与滚轮，手机用模拟触摸事件。单位为毫秒，箭头从 1.9.0 指向 1.10.0。

| 窗口和像素比 | 首次就绪 | 短拖最长间隔 | 长拖最长间隔 | 放大后就绪 | 缩小后就绪 |
|---|---:|---:|---:|---:|---:|
| WebKit 390 × 844，2 倍 | 1,422 → 1,364 | 196 → 93 | 169 → 82 | 108 → 62 | 未测 |
| Edge 1440 × 890，1 倍 | 989 → 1,033 | 12 → 16 | 29 → 17 | 198 → 123 | 198 → 131 |
| Edge 1536 × 864，2 倍 | 1,978 → 1,982 | 24 → 24 | 34 → 21 | 194 → 124 | 199 → 123 |

桌面缩短了滚轮末段缓动，平移结束时合并部分等待图块的重复绘制。桌面冷启动和短拖未见稳定改善。手机可复用预先绘好的边缘。若需重画，移动过程中底图暂按每个 CSS 像素一个画布像素绘制，图块精度、地名和测量保持不变，松手恢复。这个取舍减少了最重的顿挫，手机长拖时普通帧间隔的中位数从 16 增至 29 毫秒。另取 7 个场景对比拖动前后、捏合、测深、等高线和测距，静止画面、文字和导出样本均与改动前一致。

在无头 Edge 159 的 1376 × 828 离线版中，拖动、滚轮、近景和行程四段操作完成后的脚本堆约 22–33 MiB，渲染进程驻留约 425–542 MiB，包含浏览器开销。手机测试使用 WebKit 模拟，未接入实体 iPhone。

### v1.9.0 河道与等积世界全图

[资料、重建顺序与复核方法](drainage.md)说明为什么有些沟道只在雨季出现。修改几何之后，先核对河湖的整数接点，再生成相应图层的显示等级。保存旧包以便已打开的网页读完旧版本。

```sh
python tools/river_visibility.py --check data/river-visibility.json
python tests/highlands.py --browser
python tests/projection.py
```

- `highlands.py` 核查两套时期的河网、概览切换、支沟接点、湖面查询和 8 处接合。浏览器检查同时读取画布上的河线像素和查询结果，覆盖尤卡坦低地的可选汇流层。
- `projection.py` 独立检查 EPSG 1078 算例、正逆投影、相同地面半径的圆、换日线两侧、平移比例尺、选点与返回、图面导出和分享链接。另在断网时用桌面浏览器打开完整单文件、移动 WebKit 打开轻量单文件。
- 全图的代码在 [projection.js](../src/projection.js) 和 [world.js](../src/world.js)。先将常规低倍底图重投影，放大后只为视野附近另取更细的地图分块。地名和行程用地理坐标单独投影。导出图片和屏幕共用投影函数。

### v1.8.0 历史地点、漕运与城市近景

- [历史资料](../data/history.json)的 `cards` 以十进制地点下标或 `term-…` 引用，`refs` 的顺序决定卡中的编号，`events` 每项依次为年号、公元纪年或时段、记事和书目键。史料不足时允许事件数组为空。书目表 `sources` 存标题和链接。地点原名与检索别名保留，`periodLabel` 提供历史层显示名，`seat` 区分京师、留都、朝廷驻地与王城。历史参照地不自动写入小说章节。
- [史料与城图界面](../src/history.js)共用主搜索框。纯数字仍查章节。用 `#figure=term-87c20cbbfe&compare=huangsi` 可直达黄泗段。漕运线路在 [huanghuai.json](../data/huanghuai.json)，北京、南京和京都分别见 [beijing.json](../data/beijing.json) 与 [city-water.json](../data/city-water.json)。[图例和史料](history.md)。
- 本次加入 184 块 GLO-90 地形，含约 109 米、217 米和 434 米的近景与过渡网格。为保留旧图的边界采样，`haloExclusions` 为 19 个旧分块记录重建时需避开的新增相邻图幅。新旧块共 5,498 条相接边上的 1,387,130 对采样点高程相符。旧网页使用的三份岸线、世界概览包和旧路线包继续保留，不计入当前装载清单。
- 琉球岸线可用 `python tools/ryukyu.py work/basemap_data_hires-2.0.0-py3-none-any.whl work/ryukyu` 在独立目录重制。依赖与 `tools/far_shores.py` 相同。输入来源和署名见 [SOURCES](../SOURCES.md)。核对输出的分块索引、包清单及相邻图幅后再合入工作副本。

#### v1.8.0 验收记录

```sh
python tools/build.py
python tests/history.py --browser
python tests/names.py --browser
python tests/places.py
python tests/routes.py
python tests/guazhou.py --browser
python tests/ming.py --browser
python tests/reader_check.py
python tests/entry.py
python tests/range_web.py
python tests/portable.py
python tests/portable.py dist/aztec-immortal-map-lite.html
python tools/check_shores.py
```

- 853 个地图标记都能打开，1,255 张史料卡的地点、书目和记事引用可解析。桌面与移动窗口逐个查了 2,138 个主名、7,784 对别名或名称与目标，逐个打开 1,285 张方位卡。24 个主名对应的条目排在同名结果后面，其中 23 个有优先显示的地理卡、地图入口或地点，「河内」有三个地区的候选项。
- 29 条路线的 306 个站次全部通过浏览器巡检。漕路检查了水陆衔接、逆流上行、分段切换和现代对照。海岸检查覆盖全部标记，没有发现新的水陆分类冲突。源文件中的书目链接只校验结构和引用关系，网页的持续可访问性和历史解释还需人工判断。
- 完整和轻量单文件分别核对了 14,916 与 9,451 个内嵌数据块。网页、桌面离线文件和 WebKit 移动窗口分别验收，移动窗口不能代替真机的内存和文件预览测试。

### v1.7.0 地名、查书与区域地形

新增或改名后，按需用 [Unicode 17.0 Unihan.zip](https://www.unicode.org/Public/17.0.0/ucd/Unihan.zip) 更新汉字读音表。发布用的读音、地名、方位资料和章号已在仓库内，正常构建不需要电子书、模型或联网。若要在自己的读本中核查地名，见[本机查词说明](book-audit.md)。

```sh
python tools/readings.py work/Unihan.zip
python tools/build.py
```

如需单独复建这次增加的 705 张概览，取 v1.6.0 的 `data/mobile/mesh/index.json` 存为 `work/mesh160.json`。高程、地表分类和依赖见前面的区域地形一节。命令使用第 680 至 730 号内部索引，包含大宁和 50 个区域参照点。合并命令默认检查差异，确认后可加 `--apply`，再执行构建。

```sh
python tools/reference_overviews.py --previous work/mesh160.json --etopo work/etopo60.tif --west work/landcover.tif --east work/landcover-east.tif --first 680 --stop 731 --output work/regions
python tools/merge_reference_overviews.py work/regions --root .
```

#### v1.7.0 验收记录

- **查地名**　在桌面 Edge 和手机尺寸 WebKit 中检索全部 2,014 个地点及方位条目，另检查 6,739 组名称、别名与目标的对应关系。目标都在搜索结果中。同名地理卡有时排在前面。核对 48 组多义选择、68 组章号加地名组合、39 个方位标注，以及两处卫名的口述误写、拼音和繁体。
- **按章读**　对网页版和完整离线版各检查第 1 至 1800 章。1,796 个章号有索引，1,789 个能展示地图，821 组章号与站次能对应。逐项测试 51 章的 125 个场景，检查跳转、返回、分享和恢复。一次并行测试中横屏切换超时，单独重测及最终四种尺寸复查均通过。详见[可用章节范围](chapters.md)。
- **查原书**　公开测试使用临时生成的 EPUB，覆盖题头、正文、重复章号、注记、损坏文件和加密标记，检查没有请求外网或把内容带入导出文件。另用本地读本在 Edge 与 WebKit 断网检查查词。不对所有排版或 iPhone 实机作保证。
- **地图**　731 处逐点查看，29 条路线的 306 个站次在桌面和手机尺寸逐站检查，同视野共比较 58 次开关路线前后的地名。新旧概览的 1,076 条共边合计 69,940 个共边节点，另有 881 个对角交点，高程、树色与地类吻合。分辨率见[精度表](accuracy.md)。
- **文件与加载**　网页版入口 1,836,636 字节。默认视野本地冷启动，桌面 Chromium 读取 5,491,431 字节、28 个请求，390 × 844 WebKit 读取 2,835,162 字节、6 个请求。统计解压后的文件大小，线上缓存与传输压缩会改变实际流量。完整离线版 76,521,108 字节，14,732 个内嵌块。轻量版 29,560,246 字节，9,451 个内嵌块。已逐块核对。

### v1.6.0 的验收记录

网站入口 1,669,870 字节。完整单文件 75,561,380 字节，轻量单文件 28,600,904 字节。与 v1.5.4 的 93,849,237 字节相比，分别减少约 19.5% 和 69.5%。两版均保留 680 个定位标记、1,044 条方位资料、29 条路线、306 个站次以及水系和势力资料。

| 默认视野，浏览器不使用缓存 | v1.5.4 | v1.6.0 |
| --- | ---: | ---: |
| WebKit 移动模拟，390 × 844，像素比 2 | 2,995,384 字节 | 2,562,620 字节 |
| Edge 桌面，1440 × 876，像素比 1 | 6,314,893 字节 | 4,483,028 字节 |

以上为本地服务器支持 HTTP Range 时，首次显示所需的 HTML 与地图包响应体之和。实际站点可能再压缩或返回整包。WebKit 用触控视口模拟，未使用实体 iPhone。

- 地形清单内的 3,791 块补图共 54,721,839 个顶点。5,323 条同级共边的 1,342,795 对共同采样点，高程、树木与地类不一致数均为零。
- 逐块比较离线文件，完整版 14,027 个内嵌块、轻量版 8,746 个，解码结果与保留的源数据一致。两端分别在断网状态下检查两份地图的 19 项检索、带进度导出和重开、继续行程及两档 PNG。
- 检查 680 处地点、两种视口的全部路线和 306 个站次，比较同视野开关路线前后的地名。按 1 至 1800 逐章查询，1,796 个编号有索引，1,789 个编号可定位。章节覆盖有缺口，详见[章节核对说明](chapters.md)。
- 在桌面和移动模拟各截取 39 个视野，检查载入错误与标注重叠。修正切站后旧精度提示残留。阿瓦恰火山东侧补入对应 DEM 后，另在每端复验含火山、神雪母港、辽东及湖区在内的 15 个视野。
- 首次请求、整包回退、异常区间、断网、拖动、缩放、触摸与双击均做过浏览器测试。网页计数在隔离页面拦截请求，验证禁用统计、请求中断、加载、主动查看与前台计时。

```sh
python tests/portable.py
python tests/portable.py dist/aztec-immortal-map-lite.html
python tests/visits.py
```

### v1.5.4 的验收记录

- [黑龙江下游](https://ekko82.github.io/aztec-immortal-map/#view=139.85,52.38,7.35)的满泾卫和哈儿蛮卫从 5.4 级开始显示。满泾卫与奴儿干都司的图上参照点相距约 5.1 公里。相邻方标放不下时共用一个方标，保留两个可分别点开的名称。地名靠近屏幕边缘时会尝试短引线。地点坐标和行程站次保持原样。
- 构建后运行 `python tests/garrisons.py`。测试直接打开普通地图，排除选中地点时额外绘出的标签，检查缩放、窄屏边缘、分别点选名称和方标，以及离开朝贡路线后回到第一站。另在桌面和两种手机尺寸下，按 8 个缩放级别、每级 9 个画面位置检查了 216 个视野，两处名称均可见。手机测试用 WebKit 模拟。
- 入口 HTML 为 1,996,858 字节，离线 HTML 为 93,849,237 字节。13,281 个内嵌数据块通过比对。

### v1.5.3 的验收记录

- **地形**　从 223 份高程图幅复建 288 个新增或重做的 Copernicus 网格，逐块比较编码前的 DEFLATE 数据，结果一致。另用 ETOPO 生成 136 块概览。逐一解码 8,002 个陆地分块中的 4,388 个重编码块，130,626,413 个还原字节完全一致，图包减少 11,795,905 字节。[精度和接边结果](accuracy.md#地形与水深)
- **地名**　674 个地点与区域、1,040 条方位词条、172 张地理卡在加载阶段都能搜到。主图检查 4,751 组名称与别名。1,723 个章号有 15,838 组地名提及，预读界面连同卡片所列章节共 16,590 组关联。两种统计采用不同范围。没有用全局匹配把古巴的释名「富饶的沃土」扩展到第 1232 章。
- **章节与行程**　网页及断网单文件各检查 1,800 个章号。1,796 个有索引，1,789 个能打开章节地图，821 组章号与站次匹配。38 章共 91 幅分场图，在四种视口测试了地点、返回、分享、旋转和接续。桌面与触控各走完 29 条路线、306 个站次，核对同视野地名。另测 41 组旧链接与 10 份旧版进度。
- **金符交易**　`data/gazetteer.json` 的 `encounters` 给出每场的检索词、章号、说明和对照地点。查同一河口的三次交接时保持镜头，分享链接保留当前场景。连同其他航路，按地物实际类型调整了 103 处分类。手机上的比例尺遇到地名会水平让开。
- **地理与操作**　674 个标记通过历史水陆、现代水陆与概览检查。保留有说明的水域、海岛和沿岸参照点。测试黄淮 20 个接点、长江口、尤卡坦洼地、北航线、等高线、古今水面、14 张道路卡、测距、全屏，以及 4,096 和 6,144 像素宽的 PNG 下载与解码。九组[地图对照](https://ekko82.github.io/aztec-immortal-map/docs/compare.html#fjords)分别检查点选、键盘、历史记录和四种视口布局。
- **加载**　离线 HTML 为 93,847,926 字节，入口 HTML 为 1,995,551 字节。390 × 844 的 WebKit 默认视野约 2.99 MB，桌面 1440 × 876 约 7.18 MB，均按响应正文累计。下载带进度的单文件与本地构建逐一比对 13,281 个内嵌数据块。桌面禁用 Worker、模拟 Worker 创建失败、正常并行三种条件下，六组底图画布逐像素一致。测试结束无空闲 Worker。
- **性能**　无头 Edge 159 的 1376 × 828 离线窗口，拖动和滚轮缩放的帧间隔第 95 百分位分别为 4.3 和 8.4 毫秒。四段测试结束时脚本堆约 19–25 MiB，渲染进程驻留内存约 437–519 MiB。进程占用包括浏览器开销。WebKit 的移动视口模拟测过触控，未在实体 iPhone 上测帧率或内存。

### v1.5.2 的验收记录

**按章阅读**　逐个输入 1 至 1800，网页与单文件各有 1,796 个章号有记录，1,789 个可打开地图，794 组章号与站次的关联一致。四个跳号为 552、790、791、1133，另有 1093、1741、1795 至 1797 和 1799 至 1800 暂无可独立落图的地点。目录只用来确定章号或标题明确提及的内容。

- 逐一查找 674 个地图地点、1,035 条方位词条、172 张地理卡。预读的章节结果覆盖 16,532 组地名关联。另查主图的 4,658 组别名与对应词条。搜索结果保留同名异地，允许地理卡和小说地名同时出现。
- 桌面和触屏模拟各走完 29 条路线的 306 个站次，核对同视野下路线开关前后的文字。用已经保存的旧版进度和分享链接检查站序迁移。第 835 章另测中途查看地点、回到当前场景、换屏重开与继续行程。
- 38 章、90 个分场视图逐一核对地图上的标签、可点击地名与场景说明，另查 5 组同号章节的 10 篇。窗口为 1336 × 798、390 × 844、320 × 568 和 667 × 375。浏览器为无头 Chromium 内核的 Edge 和 Playwright WebKit，触屏及视口尺寸均为模拟，未使用实体 iPhone。

**河网与地形**　[地形分辨率及岸线核查](accuracy.md) · [19 段下游线](downstream.md)。检查全部 674 个参照点的历史、现代水陆属性及近岸例外说明。核对五条新增路径和底图的每段连线。圣佩德罗河与乌苏马辛塔河的汇口测了 13 个缩放级别，三条北岸支流从第 4.84 级起测至 13 级。另测黄淮、长江口的切换与像素。另查尤卡坦推测汇流线的开关、点查与链接恢复。地形同级共边抽取 915,706 对顶点，检查高程、树木和地类。

| 本地浏览器实测 | 读取字节数 |
|---|---:|
| 仅网页入口 | 1,976,897 |
| WebKit 390 × 844 默认视野，含网页 | 2,975,423 |
| Chromium 1440 × 876 默认视野，含网页 | 7,911,448 |
| 独立 HTML | 99,915,757 |

以上按资源长度计，网络压缩与缓存会影响实际流量。打开默认视野只取所需图包。网页另存与构建的离线地图逐块核对 12,916 项。断网运行、保存进度和再次打开、4096 × 2465 与 6144 × 3697 两种 PNG 的下载和解码均通过。单次桌面测试中，默认视野拖动、滚轮缩放、近景拖动的帧间隔第 95 百分位依次为 12.0、11.9、6.1 毫秒。三次采样结束时 JavaScript 堆用量约 20 至 25 MiB，渲染进程的驻留内存约 376 至 440 MiB。两者统计范围不同，不能相加。具体速度取决于设备和视野。

### v1.5.1 的验收记录

地形和水面内容按压缩后的数据逐块核对。离线文件改用避开 HTML 起始符的 Ascii85 表示大部分图块，保留早期网页和已有 Base64 数据的读取能力。网页另存的副本与构建文件对照检查了全部 12,569 块。[离线文件校验](../tests/portable.py)把每一块还原成字节，再与打包源、分期湖面和独立图层核对。

| 打开方式 | 视口 | 读取字节数 |
|---|---|---:|
| 仅网页入口 | 各尺寸共用 | 1,948,089 |
| 网页与默认视野所需数据 | WebKit 390 × 844 | 2,946,615 |
| 网页与默认视野所需数据 | Edge 1,440 × 876 | 7,882,640 |
| 完整单文件 | 断网打开 | 94,933,403 |

按本地冷启动、服务器返回完整分包时的文件字节数统计。结果含第一行的入口，四行不相加。公网对部分视野可只读所需的文件片段。手机尺寸使用浏览器模拟，未在 iPhone 实机上测量。

- 打开 668 处地点与区域、993 条方位资料和 167 张地理卡。检查 1,661 个地点与方位主名、4,487 对中文名称或别名与目标。查第 1 至 1798 章，1,794 个章号有条目，1,789 个有章节地图，核对 794 对章号与站次。命中结果里有回忆、转述和提议，详见[地名对照手册](atlas-151.md)。
- 在 1,320 × 798、320 × 568、667 × 375 和 390 × 844 四种视口逐一切换 15 组城邦等地名。检查视角、参照名、标签可点位置、分享链接与恢复状态。另在桌面和触控尺寸逐一走完 29 条路线的 306 个站次，同一视角的路线开关未减少地名。用旧链接和已存行程核对新站序。
- 检查离线打开、查询、拖动、缩放、行程接续、备用文件下载，再断网打开副本。导出宽 4,096 和 6,144 像素的 PNG，解码检查。画布图块缓存与浏览器进程总占用分开理解。
- 逐级检查[江淮及长江口](waterways.md)，核对 20 个衔接点、两湖、辽河等局部。吴淞江和黄浦江使用同一汇流点。按下列方法从原始水面和河段重制，得到相同的水系包和索引。[地形覆盖表](accuracy.md)更新了 7,291 块陆地网格，核对近景 3,077 条同级共边，786,949 对样本一致。

### 1.5.0 网页补充

- 地图载入期间先读站次，随后可查地名、方位词条和山川。约读到 0.31 MB 时能按名称查找，约 0.52 MB 时能看到地点说明与章节线索。网页入口 1,920,961 字节，包含早期检索用的同一份资料。恢复后的地图、站次和图块索引与 1.5.0 发布时一致。离线发行文件逐字节不变。
- 本地按区段延迟返回，在浏览器里输入全部 667 个地点、943 个方位词条、165 个地理名称。另在桌面和触控窗口检验提前输入、重复章号、同名站次、直达链接、继续行程及载入前最后一次点击。可搜到站次的 545 个章号与主地图逐个核对。模拟一个地形请求持续传输 35 秒、另一个中途停住，只有停住的请求重试，最后没有缺块。
- 本地使用只返回完整文件的服务器，按解压后的大小统计。390 × 844 的 WebKit 触控窗口默认视野为 6 次请求、2,919,487 字节，直达辽东为 19 次、3,803,161 字节。桌面默认视野为 36 次、7,855,512 字节。浏览器模拟无法替代实体手机测试。
- [江淮与两湖对照](compare.html)只在切换地区时读取相应的一对截图。四组图均按同一视角对齐，首组连页面约 0.46 MB。已测桌面、手机横竖屏、载入中切换和单图重试。

#### 按视野读取文件片段

- 服务器支持单段 HTTP Range 时，每组只取覆盖视野的连续字节。若能省下的部分不足 16 KiB 或不足 18%，直接取整组。拖出已读区间或导出离线副本时，补取对应的完整文件。若服务器直接返回整组，照常读取。错位的区间、短响应和 HTTP 416 均测试了整组重试。
- 在本机按相同相机位置对比两种加载方式。下表只计算图块正文，不含 1.92 MB 的入口、请求头和浏览器缓存。分别从空缓存启动，不能把总和当作连续漫游的流量。

| 直达位置 | 原整组读取 | 支持局部读取 |
|---|---:|---:|
| 手机默认视野 | 0.999 MB | 0.999 MB |
| 手机满泾卫 | 1.968 MB | 0.519 MB |
| 手机福余卫 | 1.613 MB | 0.533 MB |
| 手机辽东 | 1.882 MB | 0.662 MB |
| 手机长江口 | 2.208 MB | 0.186 MB |
| 手机弘治黄淮 | 1.583 MB | 0.804 MB |
| 手机玛雅 | 2.365 MB | 1.118 MB |
| 手机墨西哥谷地 | 2.253 MB | 1.477 MB |
| 手机 17 个视图合计 | 34.41 MB | 16.30 MB |
| 桌面 17 个视图合计 | 53.20 MB | 27.05 MB |

- 地图在自带图块抵达前仍能查地名和换站。网页末段延迟 32.5 秒后，满泾卫所在视野共发出 14 次图块请求，各取一次。另以全量下载和局部读取各跑 34 个视图，比较标注、地形块数量和底图像素。浏览器个别抗锯齿像素可能有轻微色差。保存的离线副本与发行版 12,536 个数据块逐块相同，在断网环境中可重新打开。

### v1.5.0 的验收记录

[地名与篇目口径](atlas-150.md) · [地形精度](accuracy.md) · [沿江查断线](waterways.md) · [本机核对章号](book-audit.md)

网页入口为 1,916,667 字节，完整独立文件为 99,653,168 字节。按文件字节数除以一百万统计 MB。网站首次打开只取当前视野需要的数据。下表是本地提供相同网页时的冷启动统计，不含网络压缩与缓存。

| 首次打开 | 请求数 | 文件合计 |
|---|---:|---:|
| 390 × 844，WebKit 触控模拟，默认视野 | 6 | 2.92 MB |
| 390 × 844，WebKit 触控模拟，直达辽东 | 19 | 3.80 MB |
| 1440 × 876，桌面 Chromium，默认视野 | 36 | 7.85 MB |

- 地名检索检查了 1,610 个主名称和 4,229 对别名与目标，也逐张打开了 943 条方位资料。姓名、地名和相邻地点可以有同一字形，命中列表中不保证都在第一位。另测 667 个地点与区域和 165 张地理卡。
- 对 1–1798 章分别在网站构建和离线文件中搜索，1,794 个章号有索引，1,789 个有地图，794 个章号与站次组合。查到章节不等于读本中存在同号的完整正文。
- 桌面和手机尺寸逐站检查 29 条路线、306 个站次。比对同一视野开关路线时的普通地名，检查离开路线、返回、切换与关闭。往返古巴的 37 个站号另以桌面、390 与 320 像素宽度复查。两种浏览器分别恢复了 41 个旧站链接、41 个旧站书签和 10 份进度。
- 15 种视口的 105 项布局检查通过。用浏览器实测触控、双击、滚轮和移动。在 1280 × 800 画面逐个查看地点时，JavaScript 堆的最后一次采样为 24.7 MiB，采样最高 39.2 MiB。按末次缓存图像的像素数估算其占用约 28.4 MiB。以上均不能代替进程占用、显存或真机峰值。未使用实体 iPhone。
- 关闭网络后打开独立文件，实测保存、重新打开行程并继续，另下载与解码 4,096 和 6,144 像素宽的 PNG。网站导出的带进度副本与离线构建的 12,536 个数据块逐个比对。人为损坏等长的东半球水面包，验证提示、重试、古今切换与重新到访。
- 以打包的 2,224 组详细河网、75,108 条细线和 6,493 条概览线复查分级，未检出上下游显示等级倒置。东部重点水系检查 20 个接点和切换远近景前后的像素。两湖各 6 个取样点，在桌面、手机和两期底图中读取 48 次，并检查图层开关。667 个图钉另按近景、概览、现代检查水陆关系。海域、河口、湖面等有意设置的水上参照不作陆地要求。
- 北美原始选线阶段沿用此前 422,026 条河段、419,398 个上下游连接的记录。本轮未保留重跑 `tests/drainage.py` 所需的整套上游数据库。上游选线、打包后河线连通与历史河道定位是三项不同的检查。这里的数字无法保证所有细小河段、古代汊道或沿岸聚落都已收全。

### v1.4.2 的验收记录

入口网页 1,985,652 字节，离线文件 68,297,752 字节。地理资料仍为 345 组、10,060 块。去掉未使用的目录字段，县道线形按差值编码。下表按各入口独立启动时实际请求的本地文件字节数统计，1 MB 按一百万字节计。浏览器缓存、传输压缩和后续移动都会改变实际流量。

| 打开的区域 | WebKit 390 × 844 | Edge 1440 × 876 |
|---|---:|---:|
| 默认地图 | 2.98 MB | 7.75 MB |
| 早期规划 | 7.37 MB | 7.04 MB |
| 分级道路 | 3.15 MB | 5.83 MB |
| 阿帕城郊 | 3.68 MB | 3.68 MB |
| 帕茨夸罗湖 | 4.17 MB | 4.17 MB |
| 古巴全岛 | 3.57 MB | 4.68 MB |
| 辽东 | 3.33 MB | 4.40 MB |

- 重新生成后期 10 段、629 个折点，输出与仓库文件逐字节一致。按地图现有水面核对，历史图 10 段均未进入湖面，现代图隐藏被水库覆盖的紫草港短道，其余 9 段未进入湖面。选线未判定过河处是否有桥。
- 桌面和手机分别打开 4 段规划、10 段分级道路，测试 3 块指路牌、章节互跳、关闭图层、截图、跨屏链接和继续东探第 35 站。320 × 568 与 844 × 390 核实三路均可读。
- 逐个检索 478 个地点，逐站检查 29 条剧情路线的 290 个站次和同一视野的地名。网页与独立版均检查 1–1795 的章号检索，空缺章节给出提示，不代表已取得每章正文。
- 完全断网打开独立版，检查桌面 45、手机 58、窄屏 34 个视图，未出现网络请求或脚本错误。另复测古今水面下 11 处穿岛误判、5 个内陆湖的读数、慢网恢复、书签、触摸缩放和 4096、6144 像素图片导出。
- 手机使用 Playwright 的触摸模拟与 WebKit，尚无 iPhone 真机数据。定位、选线与古水位的依据见[分级道路](roads.md)和[水系核验](accuracy.md)。

### v1.4.1 的验收记录

网站入口 1,993,426 字节，独立离线版 68,305,526 字节。地形、河湖等图块沿用 345 组、10,060 块。下表按各视野独立启动时实际请求的分组和入口文件大小合计，单位按十进制 MB 计算。未计压缩，不包含后续拖动和缩放。

| 打开的区域 | WebKit 390 × 844 | Edge 1440 × 876 |
|---|---:|---:|
| 默认地图 | 2.99 MB | 7.76 MB |
| 辽东 | 3.33 MB | 4.41 MB |
| 王国修路图 | 7.38 MB | 7.05 MB |
| 古巴全岛 | 3.58 MB | 4.68 MB |
| 水獭城 | 3.33 MB | 3.74 MB |

- 逐个打开 478 处地点，核查 29 条路线的 290 站。桌面和手机尺寸都检查了图层、关掉路线后的视角和普通地名。东探 36 个站号在桌面、390 × 844 和 320 × 568 都没有落进面板下方。
- 在三种尺寸断网检查 17 幅图和 15 个额外视图。主图合计 306 次标注、193 个不同地点或区域。检查每个目标的地名和点按位置，另测关闭普通地名后读图、分区分享、切回原行程和古今湖面同视角切换。
- 浏览器逐项查找 478 个地点主名、237 个现代参照名、118 组中英文地貌名、29 个行程标题和 17 个导览标题，检查首项。另测河流与同名城镇、两座铜矿山、第 679 章的八处补给地和第 1201 章的 11 处贸易地点。章节和地点的检索覆盖不等于史料逐条考定。
- 使用打包岸线复查航路和靠岸接驳，检查两个海港高倍近景。用北美河网和 SWORD 重建比对路线，合计 28,040 个顶点。另测断网、收藏、屏幕旋转、旧版存档、河湖深浅和导出 4096、6144 像素宽 PNG。手机结果来自触屏浏览器模拟，未在实机上跑测。

维护图集时，`data/author-views.json` 中的 `names` 只改该幅图的地名，`compareViews` 的第四项可列出分区内的索引。`headings` 的短箭头以地点为锚点，方向按屏幕向右、向下为正，第四项为 -1 时箭头指向锚点。放不下时优先保留地名。`data/story.json` 中的 `stationNames` 补充站点检索名，`clues` 第七项可写成 `[图集 ID, 分区 ID, 按钮文字]`，让章节卡直达对应导览。

### v1.4.0 的验收记录

网站入口 1,981,076 字节，离线文件 68,293,176 字节。全图有 10,060 个数据分块，按 345 组封装。13 种竖屏尺寸的默认视野共需 96 块。表中为每个网址在独立浏览器上下文中从本地构建读取的 HTML 和分块总大小，按十进制 MB 计算，未计网络压缩或缓存复用。

| 打开的区域 | WebKit 390 × 844 | Edge 1440 × 876 |
|---|---:|---:|
| 默认地图 | 2.98 MB | 7.75 MB |
| 辽东 | 3.32 MB | 4.39 MB |
| 王国修路图 | 7.37 MB | 7.04 MB |
| 尤卡坦 1494 战局 | 4.13 MB | 4.45 MB |
| 古巴三十部 | 3.56 MB | 4.67 MB |
| 初登古巴 | 3.12 MB | 3.23 MB |
| 水獭城 | 3.32 MB | 3.73 MB |
| 东探第 35 站 | 3.32 MB | 3.73 MB |
| 弘治八年黄淮水系 | 2.96 MB | 4.16 MB |
| 世界全图 | 6.13 MB | 6.24 MB |

- Edge 检查 477 处地点的搜索、卡片、图钉、图块和水陆异常。桌面与手机尺寸各走 29 条路线、290 站次。逐站比较路线高亮前后的普通地名。另检查 118 张地理卡和 67 张政区与族群卡，覆盖重访、关闭图层及行程恢复。
- 离线打开 17 幅导览和 13 个分区或对比视图，在 320 × 568、390 × 844、1320 × 824 逐一检查地点文字、点按位置和面板宽度。首层导览有 305 个金圈关联，重复地点分幅计算。另测古巴分区分享、王国四条道路的里程、1489 年和 1494 年的氏族对读、现代湿地的临时切换、章节搜索和返回当前站。以上均为浏览器测试，未在 iPhone 实机验收。
- 导出宽 4096、6144 像素的 PNG 并解码。保存含进度的 HTML，断网重开后能继续下一站。河网重建与发布路径一致。第 25 条路线对照水面检查，东探在水獭城的折返共用河线。
- 离线 Edge 测试中，默认拖动、滚轮缩放、近景拖动的帧间隔第 95 百分位分别为 8.3、12.5、4.3 毫秒。默认拖动和行程动画各出现一帧超过 50 毫秒。四段测试前后，渲染进程常驻约 311 到 435 MiB，JavaScript 已用堆约 13 到 17 MiB。数据仅反映本机环境。

### v1.3 系列的验收记录

使用 Windows 上的无界面 Edge 及 Playwright WebKit 模拟触屏，分别验证网页和单文件版。下表是 1.3.2 的网页首屏读入量，不能代表 iPhone 实机或公网速度。

| 直接打开的视野 | WebKit 390 × 844 | Edge 1440 × 876 |
|---|---:|---:|
| 默认地图 | 2.90 MB | 7.65 MB |
| 辽东 | 3.24 MB | 4.31 MB |
| 王国修路图 | 4.69 MB | 5.57 MB |
| 尤卡坦 1494 战局 | 4.06 MB | 4.37 MB |
| 初登古巴 | 3.04 MB | 3.15 MB |
| 弘治八年黄淮水系 | 2.88 MB | 4.08 MB |
| 世界全图 | 6.05 MB | 6.16 MB |

数据来自无缓存本机服务器的响应体总大小，按十进制 MB 四舍五入。网页入口约 1.90 MB，单文件约 68.21 MB。单文件内嵌 10,055 个数据分块，对应网站的 345 个文件组，其中有在入口内直接读取的部分。13 种竖屏尺寸的默认打开范围仍对应原先 92 个首屏分块。

- 1.3.3 在 Edge 与 WebKit 里分别检查东探五组重走的路段。`tests/retraces.py` 对每组取两个站次，观察同一近景中央箭头的朝向。第 31 站指向内陆，第 34 站指向海上。另查苍鹭河口和阿留申群岛近景，改用屏幕坐标绘制海岸描边，修正 WebKit 在急弯处产生的深色楔形。
- 1.3.2 的 `tests/continuity.py` 在 Edge 中逐一比对预读页和完整地图的 480 个有行程记录的章号。优先取单章，再取覆盖该章的区间，第 835 章优先返航。两处首选站次不一致的章号从 24 个降为 0。这个数字衡量两种入口的选择是否一致，未逐章考订史实。
- 同一测试在 Edge 和 WebKit 模拟触屏验证别名、同一地点的不同到访、独立收藏、返回原图、拖动后分享、黄淮切换年代与接续行程。还检查关闭临时现代对照后底图重绘，以及两处南极小岛的陆地读数。
- 在 Edge 中逐项搜索 423 处地点，巡查遮挡和落点。旧编号保持不变。桌面和手机尺寸各遍历 29 条路线、290 个站次。同视野开关高亮时，普通地名集合一致。浮动行程卡可以收起，卡片下面仍绘有地名。
- 逐页查看 17 幅作者导览、149 个关联地名（同一处可出现在多幅图上）。验证四段县道、同一视野政区切换、黄河三种时期、翻页、分享与行程恢复。WebKit 另查 320 × 568、360 × 640、375 × 667、390 × 844、710 × 360 五种尺寸的 22 个图页或比较状态。110 个画面均未发现所列地点漏标或中心被界面遮住。
- 40 个地区入口均在桌面和竖屏截图核查。112 张自然地理卡片、67 张政区与族群卡片、12 条下游追踪线分别检查。地图改变时复查主图和近景，仍有部分未收录名称或缺少近景的区域。
- 断网打开单文件，验证搜索、测距、图层、翻页、站次和保存。另从网页下载带行程的 HTML，再断网打开并继续下一站。用本地文件定位到尤卡坦战局和黄淮，清除网址片段后恢复到文件中的第 3 站。离线版在两种窗口各检查了 129 个不同的地图链接，均未产生网络请求。导出宽 4,096 和 6,144 像素的 PNG，实际解码检查。模拟地图包中断后重试，最终无缺块。
- Edge 1376 × 828 的离线测试里，默认拖动和滚轮缩放的帧间隔第 95 百分位均约 12.5 毫秒，近景拖动约 4.2 毫秒。个别帧超过 50 毫秒。四轮前后取样中，页面渲染进程常驻约 309–405 MiB，JavaScript 已用堆约 11–16 MiB。两者口径不同，都不代表整机内存或手机的实际峰值。423 个地点巡查末次的解码图像缓存约 28.4 MiB。
- 测试范围和实际分辨率见[地形与水系核验](accuracy.md)。测试可以发现站号错位、卡片挡住目标、城镇落到明显水面等问题，不足以证明小说村址、古岸线和推绘航迹的历史精确性。

### v1.2 的网页按视野加载优化

发布 1.2 后，主页保留 23 个湖岸、海岸与海洋概览分块。其余 69 个首屏分块分成 5 个按需读取的包，打开异地链接时可跳过墨西哥的详细地形。所有 9,490 个图块逐一比对，数据内容相同，单文件版保持 1.2.0 的原始字节。

在本机分别用全新的浏览器环境直达以下位置，统计达到可用状态时读取的响应体大小，单位为十进制 MB。网络压缩、缓存、视野和屏幕尺寸都会影响实际下载量与等待时间。

| 阅读入口 | 390 × 844 WebKit 1.2 原版 → 优化后 | 1440 × 876 Edge 1.2 原版 → 优化后 |
| --- | --- | --- |
| 默认首页或第 835 章的检索结果 | 3.14 → 2.81 | 7.89 → 7.55 |
| 辽东 | 4.46 → 3.13 | 5.54 → 4.20 |
| 阿拉斯加埃亚克湖 | 5.35 → 4.02 | 6.21 → 4.87 |
| 黑狼东征与氏族图层 | 5.12 → 4.07 | 5.33 → 4.27 |
| 东海探索第 25 站 | 4.40 → 3.03 | 5.13 → 3.76 |

两种尺寸各对照了 6 个入口的视野、地名、站点和当前选择。手机首页从 1 次请求变成 6 次，辽东仍为 13 次。弱网下的实际耗时还取决于每次请求的延迟。重新测试了地图未加载完时提前选站、图包停滞后重试，以及网页另存后断网接续。

预读和主地图共用 `src/chapter-number.js` 解析数字和中文章号。提前查询只看行程站名与章节，点选前不改分享链接。测试时暂停地图数据传输，确认第 835 章返回 8 个相关站次，尾村返回 3 次到访。点选后可继续读下一站，也能取消后恢复原链接。输入「维雨」时若数据传完，原输入会转入完整搜索并匹配到对应的势力卡。

### v1.2 的验收记录

- 离线地图在 Edge 中逐个搜索 419 个地点，检查可见性、布局和控制台。桌面与手机窗口各走完 29 条路线、290 次到站，逐条比较同一视野的地名。没有检测到因路线高亮消失的地名、遮住操作区的站号或解码错误。另测了 105 种布局组合。这些检查不能替代逐地史料考证。
- Windows WebKit 的触屏模拟和桌面浏览器都打开了 71 张地貌卡、67 张政区或族群卡与 12 条下游追踪线。逐个打开 15 张地点卡中的 41 个地理链接并返回，另检查了汇口跳转、关闭临时现代对照、章号搜索、书签、返回尾村第 7 站、保存和分享。未在实体 iPhone 上运行。
- 在本机测试站点打开默认首页，390 × 844、两倍像素比的 WebKit 只读取约 3.14 MB HTML，桌面 Chromium 请求 30 项、合计约 7.89 MB。按解码后的文件字节统计，网络压缩和缓存会改变实际传输量。流式测试在入口文档尚未传完时已能选站、搜索和拖动。另模拟图包停止响应，重试后缺失分块数为零。
- 已将网页版另存完整 HTML，再断网打开，并实际导出、解码 4,096 及 6,144 像素宽的 PNG。419 点巡检末次常驻图像缓存约 28.5 MiB，仅代表图像缓存，不是浏览器进程总内存。
- [地形和水面核查](accuracy.md)记录了分辨率、缺测范围与现代地理的局限。[章节整理](chapters.md)说明了哪些情节只有标题线索。

### v1.1 的验收记录

- 桌面和手机尺寸的 Edge 各走完 29 条路线、290 个站次。同视野开关路线时普通地名一致，站号未被控件遮挡。419 个地点通过搜索、选中与落点筛查。15 种视口的 105 项布局检查通过。
- 1280 × 786 Edge 与 390 × 844 WebKit 分别离线打开 67 张区域卡，核对卡片标题、资料链接与图层状态。检查了小说与历史对照、叠层后北岸水色、搜索异写、站次恢复、尾村两次不同到访及「继续行程」。资料链接核对目标网址，未在离线测试中访问外站。
- Edge 桌面及手机尺寸抽查五湖网格、密西西比河干流和墨西哥湾深水区的实际画布颜色，核对点选读数、缺测说明与苏必利尔湖的草案标记。实测导出并解码了 4096 与 6144 像素长边 PNG。
- 本机预览时，WebKit 手机默认首屏请求 1 份约 3.34 MB 的网页。1440 × 876 Edge 首屏响应体合计约 8.08 MB。分享其他地区的链接会加载相应图包。单文件版 57,488,543 字节，另验证了从网页下载的进度副本可以断网打开。所列数值来自测试浏览器，未使用 iPhone 真机。
- 网页等待页由 `src/entry.html` 生成。只统计解析器已读到的内嵌地图数据长度，后续图块与网络压缩不在分母内。分段测试在约 24% 暂停网页传输，在两种浏览器中提前阅读黑狼东征，切换到第 7 站，再恢复发送。验证地图延续到访次数和预选图层。等待页不进入下载的 HTML。

### v1.0 的验收记录

- 用 Edge 在 1376 × 828 和 390 × 844 两种视口，分别逐站走完 28 条路线、278 站。28 条路线开关高亮前后的同视野普通地名一致。413 个地点均经搜索、选中和落点筛查，没有发现标记被意外隐藏。筛查无法独自证明所有历史地点都精确。
- 15 种视口共 105 项布局检查通过。WebKit 在手机尺寸验证了搜索、链接跳转、东海往返站次和进度恢复。未进行 iPhone 真机测试。
- 断网从本地 HTML 打开，确认无外部请求。网页下载的进度副本经断网重开和下一站检查。完成测距、全屏、触摸、连续切换路线与自动播放，实际导出并解码了长边 4096 和 6144 像素的 PNG。
- 网页内嵌常用手机竖屏的首屏底图。本机预览时，390 × 844 WebKit 打开默认视野只请求一份约 3.26 MB 的网页，1440 × 876 Edge 首屏响应体合计约 8.01 MB。切换地区会按需加载更多图块。实际流量和耗时受压缩、缓存及网络条件影响。[v1.0.0 下载版](https://github.com/Ekko82/aztec-immortal-map/releases/tag/v1.0.0) 为 56,990,418 字节。后续网页加载逻辑的修改会使从主分支自行构建的文件大小略有变化。
- 在手机尺寸的 WebKit 中模拟慢速连接和停滞。持续传输 35 秒的图块只请求一次，另一组在 30 秒无数据后自动重试一次，最终没有缺块。此测试使用本机临时服务，不能预测特定运营商访问网站的耗时。
- 逐地点测试的 JavaScript 堆采样约 9.7–22.2 MiB，另外还有浏览器、画布和图形内存。初始视野拖动的帧间隔 P95 为 8.4 毫秒，滚轮缩放为 12.5 毫秒，有一次拖动帧间隔达到 75 毫秒。这些是本机无界面浏览器数据。测试过程中未捕获意外的控制台错误。
- 实际复看了谷地、玛雅地区和阿蒂特兰湖等浏览器画面，补充了 26 个地形网格。补充后复测了区域场景、古今湿地差异、读者链接和离线文件。详见[河网与地形精度](accuracy.md)。
