// Search-only character variants. Leave the labels, ids and Latin spellings intact.
const readingForms=new Map(('衛卫 衞卫 滿满 涇泾 餘余 馬马 買买 販贩 賣卖 騎骑 爾尔 蠻蛮 龍龙 烏乌 兒儿 寧宁 會会 見见 廣广 東东 貢贡 樂乐 華华 蘇苏 門门 陽阳 慶庆 藍蓝 陝陕 連连 實实 蔭荫 嶺岭 粵粤 寶宝 豐丰 順顺 關关 鐵铁 開开 灣湾 閩闽 臺台 齊齐 蘭兰 濱滨 遼辽 瀋沈 黒黑 溫温 鄉乡 漢汉 內内 將将 進进 縣县 巿市 國国 亞亚 邊边 裡里 裏里 隊队 榮荣 莊庄 濟济 僑侨 彎弯 陸陆 庫库 廟庙 廠厂 據据 澤泽 溝沟 興兴 傳传 織织 軍军 驛驿 號号 運运 長长 風风 觀观 產产 備备 嶼屿 島岛 舊旧 廬庐 紹绍 輿舆 歷历 曆历 於于 鎮镇 場场 對对 鹽盐 鄰邻 碼码 頭头 尋寻 聯联 線线 區区 漁渔 魚鱼 獵猎 鯨鲸 鱒鳟 蝦虾 鳥鸟 獸兽 獺獭 鴨鸭 鷹鹰 鶴鹤 鱷鳄 龜龟 鷗鸥 鴉鸦 貓猫 獅狮 貝贝 黃黄 綠绿 紅红 聖圣 禮礼 間间 雲云 銀银 礦矿 銅铜 錫锡 鉛铅 叢丛 資资 業业 製制 術术 學学 祕秘 屬属 專专 稱称 設设 駐驻 傑杰 雙双 廢废 碩硕 鬥斗 戰战 壘垒 遠远 歸归 獲获 斷断 兌兑 動动 陣阵 導导 統统 報报 來来 態态 蓋盖 晉晋 強强 寫写 擬拟 視视 傢家 蒼苍 蘆芦 喬乔 蘿萝 樹树 羅罗 薩萨 達达 魯鲁 費费 賽赛 濕湿 護护 煙烟 納纳 聰聪 爭争 塊块 諸诸 細细 氣气 磯矶 壽寿 鮮鲜 暫暂 託托 聞闻 瀉泻 營营 淺浅 灘滩 遷迁 峽峡 廳厅 賓宾 盡尽 處处 單单 鎖锁 擴扩 銳锐 煉炼 療疗 醫医 歡欢 離离 濤涛 歲岁 賈贾 質质 麗丽 墳坟 復复 禪禅 圖图 閱阅 確确 蕭萧 貴贵 與与 虛虚 壓压 壯壮 隱隐 體体 銷销 許许 語语 漸渐 鬆松 陰阴 楓枫 萬万 鷲鹫 兩两 繩绳 鳳凤 髙高 諾诺 濁浊 鑽钻 穀谷 應应 際际 銜衔 斬斩 樺桦 濛蒙 維维 莖茎 讀读 館馆 鄧邓 鎧铠 點点 數数 積积 擊击 闊阔 釋释 築筑 瑪玛 習习 選选 漲涨 鑑鉴 權权 鄭郑 厲厉 獨独 麥麦 價价 釣钓 聲声 夢梦 淵渊 汎泛 別别 靈灵 錦锦 罰罚 週周 類类 橋桥 義义 貿贸 雜杂 兇凶 遺遗 濾滤 鏡镜 霧雾 鈴铃 絲丝 爐炉 書书 結结 燒烧 緣缘 轉转 標标 換换 擔担 凍冻 昇升 賴赖 險险 經经 繞绕 環环 鞏巩 鴻鸿 蘋苹 領领 懷怀 陳陈 藥药 劍剑 機机 榖谷 變变 絕绝 臨临 藝艺 鐘钟 親亲 朮术 摯挚 殼壳 劉刘 說说 遲迟 鯊鲨 駝驼 後后 議议 認认 燈灯 騰腾 鋼钢 隻只').split(' ').map(s=>[s[0],s[1]]));
const normalize=t=>String(t||'').normalize('NFKD').toLowerCase().replace(/[\u3400-\u9fff]/g,c=>readingForms.get(c)||c).replace(/[\u0300-\u036f\s·()（）\-_、，.,/']/g,'');
const spans=txt=>(txt?.match(/\d+(?:[-–]\d+)?/g)||[]).map(s=>s.split(/[-–]/).map(Number));
const gazetteer=new Map(D.gazetteer.map(t=>[t.id,t]));
const byName=new Map(D.gazetteer.map(t=>[t.name,t]));
const termWords=D.gazetteer.map(t=>({t,name:normalize(t.name),aliases:t.aliases.split(/\s+/).filter(Boolean).map(normalize),region:normalize(t.region),type:normalize(t.type)}));
const mentioned=new Map(),termChapters=new Map();
function linkChapter(map,n,id){
 if(!map.has(n))map.set(n,new Set());
 map.get(n).add(id);
}
function linkRanges(map,ranges,id){
 for(const [a,b=a]of spans(ranges))for(let n=a;n<=Math.min(D.version,b);n++)linkChapter(map,n,id);
}
for(const [key,ns] of Object.entries(D.mentions)){
 const term=gazetteer.has(key);
 linkRanges(term?termChapters:mentioned,ns,term?key:Number(key));
}
for(const t of D.gazetteer)linkRanges(termChapters,t.chapters,t.id);
const visibleSite=i=>{
 const p=P[i];
 return p&&(!p.modern||modern())&&(!(p.ancient||i>=171&&i<=175)||ancient());
};
function nameHits(q,n){
 if(n>=0)return [...(termChapters.get(n)||[])].map(id=>gazetteer.get(id));
 const r=[];
 for(const {t,name,aliases,region,type}of termWords){
  const rank=name===q?0:aliases.includes(q)?1:name.startsWith(q)?2:name.includes(q)?3:aliases.some(a=>a.includes(q))?4:q.length>1&&(region.includes(q)||type===q)?5:6;
  if(rank<6)r.push([t,rank]);
 }
 return r.sort((a,b)=>a[1]-b[1]).map(x=>x[0]);
}
function exactName(t,q){
 return !!t&&(normalize(t.name)===q||t.aliases.split(/\s+/).some(s=>normalize(s)===q));
}
const termChip=(t,n)=>t?chip(n>0?readingName(t.id,n,t.name):t.name,'data-figure="'+t.id+'"'):'';
function termRow(t,n){
 return row('data-figure="'+t.id+'"','book',n>0?readingName(t.id,n,t.name):t.name,[t.type,t.region,'查方位'].filter(Boolean).join(' · '),'gold','termRow');
}
function termGuide(id){
 const t=gazetteer.get(id);if(!t)return;
 return {id,title:t.name,term:t,points:t.anchors.filter(visibleSite)};
}
const spotChips=ids=>ids.map(i=>chip(P[i].t,'data-spot="'+i+'"')).join('');
function mentionChapters(key){
 const hit=D.mentions[key];if(!hit)return '';
 const chapters=spans(hit).flatMap(([a,b=a])=>Array.from({length:b-a+1},(_,i)=>i+a));
 const chips=ns=>ns.map(n=>'<button class="chapterRef" data-chapter="'+n+'" aria-label="查第 '+n+' 章">'+n+'</button>').join('');
 let list='';
 if(chapters.length<=36)list=chips(chapters);
 else{
  const cent=new Map();
  for(const n of chapters)linkChapter(cent,Math.floor((n-1)/100)*100,n);
  for(const [a,nums]of cent)list+='<details><summary>第 '+(a+1)+'–'+Math.min(a+100,D.version)+' 章 · '+nums.size+' 处</summary>'+chips([...nums])+'</details>';
 }
 return '<details class="mentionList"><summary>查提及章节 · '+chapters.length+' 个章号</summary><p>按名称与别名查得，含谈话、计划与回忆。重号合看，同名仍可能有歧义。</p><div>'+list+'</div></details>';
}
function termArticle(f){
 const t=f.term;
 return '<div class="guideHeader">'+head(t.name,t.region+' · '+t.type,bookmarkButton(t.id))+
   '<div class="figDetail"><div class="figNav"><button data-open="terms">'+icon('book')+'地名索引</button>'+
   (f.points.length?'<button data-fitfig="1">'+icon('target')+'看参照地</button>':'')+
   '<button data-do="copyLink">'+icon('copy')+'分享</button></div></div></div>'+
   '<article class="fieldDetail figDetail lexicon"><input id="manualLink" aria-label="复制地名链接" readonly hidden>'+
   '<p>'+esc(t.note)+'</p>'+
   (t.chapters?'<div class="chapters">'+icon('book')+' <span>第 '+chapterLinks(t.chapters)+' 章</span></div>':'')+
   '<aside class="basisNote">'+(f.points.length?'金圈只标附近或相关的地点。':'当前图层未显示可用的参照地。')+'“'+esc(t.name)+'”的具体位置或范围未单独落点。</aside>'+
   '<div class="wrap figPlaces">'+spotChips(t.anchors)+
    D.landmarks.filter(l=>l.story===t.name).map(l=>chip('看河道 · '+l.name,'data-landmark="'+l.id+'"')).join('')+'</div>'+
   (t.aliases?'<p class="small">也可搜　'+esc(t.aliases)+'</p>':'')+
   horseLink(t.name)+mentionChapters(t.id)+restoreTrip()+'</article>';
}
const restoreTrip=()=>rid>=0?'<div class="wrap fieldActions">'+action('resume','route','继续行程','soft')+'</div>':'';
let termScope='全部';
const termScopes=[['全部',/.*/],['聚落与港口',/城|镇|村|寨|村落|聚落|港|营|聚居|据点|卫所|军堡|驻地|关隘|口岸/],['山川岛屿',/河|江|山|水|湖|海|洋|岛|湾|川|矿|平原|谷|地貌|地峡|地形|盆地|高原|沿岸/],['政区与部族',/部|族|国|县|盟|军政|政权|政区|王朝|文明|人群|邦|民族|氏/]];
function termCatalog(){
 const pattern=termScopes.find(([n])=>n===termScope)[1];
 const terms=D.gazetteer.filter(t=>pattern.test(t.type));
 const groups=new Map();
 for(const t of terms){
  if(!groups.has(t.region))groups.set(t.region,[]);
  groups.get(t.region).push(t);
 }
 return head('书中地名',terms.length+' 条 · 依附近地点辨认方位')+
  '<div class="filters">'+termScopes.map(([t])=>chip(t,'data-lex="'+t+'"',termScope===t)).join('')+'</div>'+
  '<div class="list">'+row('data-open="catalog"','pin','有地图标记的地点',P.length+' 处 · 查城镇、山川与航路','teal')+'</div>'+
  '<div class="inset termCatalog">'+[...groups].sort((a,b)=>a[0].localeCompare(b[0],'zh-CN')).map(([r,ts])=>'<details><summary>'+esc(r)+' <span>'+ts.length+'</span></summary><div class="wrap">'+ts.map(t=>termChip(t)).join('')+'</div></details>').join('')+'</div>';
}
const termIndexRow=()=>row('data-open="terms"','book','书中地名 · 查方位',gazetteer.size+' 条 · 未单独标点的部族、河谷与聚落','gold');
const skippedNumbers=new Map([[552,551],[790,787],[791,788],[1133,1132]]);
function chapterCaution(n){
 if([551,787,788,1132,1423].includes(n))return '这个章号有两篇，可分开查看。下方总表合列两篇线索。';
 if(skippedNumbers.has(n))return '所核版本跳过了这个章号。下方是阅读顺序相近的两篇重号章节，保留原题号。';
 if(n===1093)return '第 1093 章有独立章题，但所核正文与第 1092 章重复，未沿用上篇的地名。';
 if(n===91||n===313)return '所核章节不完整，只列可核实的线索。';
 if(n>=1707&&n<=1760){
  const note=n===1711?'WebNovel 把本篇列在两篇第 1132 章之间，这里依题号检索。':
   n===1730?'WebNovel 有两篇第 1730 章。后篇在本版按第 1731 章查找。':
   n===1731?'本篇在 WebNovel 题作第二篇第 1730 章。':'';
  return note+'所核版本后半混入其他内容，仅取可确认的开篇与另有依据的线索。';
 }
 if(n>1760)return '本章超出所核正文范围，按公开章目整理，行踪待核。';
 return '';
}
function relatedNames(i){
 const list=D.gazetteer.filter(t=>t.anchors.includes(i));
 if(!list.length)return '';
 return '<details class="mentionList"><summary>附近与关联地名 · '+list.length+' 条</summary><div class="wrap">'+list.map(t=>termChip(t)).join('')+'</div></details>';
}

// The westward party never went through Harbin. These chapter views use
// landmarks for orientation, with no invented legs between mountain camps.
const horseScenes=[
 ['先后听到的两个卫所','1461–1463、1468','马哈阿骨打先讲起从山寨得来的满泾卫铜印。继续溯江，船队才遇到向他们求援的哈儿蛮卫阿力。',[219,478,239],['莽阿禅部']],
 ['商议去福余卫','1475–1476','阿力提出沿黑龙江南行，再转松花江，在哈尔滨浅滩寻找福余卫的牧群。这里标出议过的方向。',[219,264,479],['哈尔滨浅滩','兀良哈三卫']],
 ['改走西线','1476、1548','祖瓦罗选择沿恨古河西行，往哈喇泊方向找林中百姓。后来队伍已到牛满河，阿力判断已经过朵儿必河卫一带。',[219,478,480],['恨古河','朵儿必河卫','牛满河','谢列姆贾河']],
 ['朵儿部山堡','1549–1556','乌都温带众人到两水夹山的旧堡。两枚卫印在同一处找到，不能据此把两卫画在一起。这里只标东西两端。',[478,238],['牛满河','土鲁亭山卫','朵儿必河卫']],
 ['黑河边谈买马','1557–1563','接待队伍的是忽里平寨的敖拉哈拉，也叫河边部。敖哈拉是酋长。先前说到的福余卫和这里是两处。',[238,480],['忽里平寨','精奇里江']],
 ['分兵与东返','1564–1569','祖瓦罗留在寨中，马哈阿骨打与敖哈拉北上。东返时带走的三百匹马里也有战利品。开原朝贡属于后一次行程。',[238,219],['森林部营地','忽里平寨','土鲁亭山卫']]
];
const horseQuery=new Set(['买马','买马队','祖瓦罗买马','买马路线','去哪里买马','买马地点','买马西行','买马之旅','买战马','买匹马','黑河买马','买马西线','买马的地方','换马','马匹交易']);
function horseRow(){
 return row('data-figure="horses"','book','祖瓦罗买马 · 从商议到东返','6 段对读 · 福余卫、忽里平寨与三百匹马','gold','horseRow');
}
function horseLink(name){
 const i=horseScenes.findIndex((s,j)=>s[4].includes(name)||s[3].some(id=>P[id].t===name&&(id!==238||j===4)&&(id!==480||j===4)));
 return i<0?'':'<div class="horseLink">'+chip('对读 · 祖瓦罗买马','data-figure="horses-'+(i+1)+'"')+'</div>';
}
function horseGuide(id){
 if(id!=='horses'&&!/^horses-[1-6]$/.test(id))return;
 const step=id==='horses'?-1:Number(id.slice(-1))-1;
 const points=step<0?[219,478,239,479,238]:horseScenes[step][3];
 return {id,step,points,horse:true,title:step<0?'祖瓦罗买马':horseScenes[step][0]};
}
function horseArticle(f){
 const k=f.step,part=horseScenes[k];
 const hop=(n,side,label)=>ico(side,label,n<0||n>=horseScenes.length?'disabled':'data-figure="horses-'+(n+1)+'"');
 const header='<div class="guideHeader chapterHead">'+head(f.title,k<0?'第 1461–1569 章 · 六段对读':'祖瓦罗买马 · '+(k+1)+' / '+horseScenes.length)+
   '<div class="figDetail"><div class="figNav"><button data-figure="horses">'+icon('book')+'六段全览</button><button data-fitfig="1">'+icon('target')+'定位</button>'+
   hop(k-1,'left','上一段')+hop(k+1,'right','下一段')+'</div></div></div>';
 const intro=k<0?'<p>议过的牧地在哈尔滨方向，实际接洽在黑河一带。金圈标出参照地，山间路线不明的地方不连线。</p>':
   '<p>'+esc(part[2])+'</p><div class="chapters">'+icon('book')+'<span>第 '+chapterLinks(part[1])+' 章</span></div>'+
   '<div class="wrap figPlaces">'+spotChips(f.points)+part[4].map(name=>termChip(byName.get(name))).join('')+'</div>';
 const steps=horseScenes.map(([t,n],j)=>'<button data-figure="horses-'+(j+1)+'" aria-pressed="'+(k===j)+'"><span>'+(j+1)+'</span><b>'+esc(t)+'</b><small>'+n+'</small></button>').join('');
 return header+'<article class="fieldDetail figDetail lexicon">'+intro+'<div class="readingSteps">'+steps+'</div>'+
    (rid===-1?'<div class="wrap">'+chip('接着读 · 朝贡开原','data-route="2"')+'</div>':restoreTrip())+'</article>';
}

// Give the reader the actual catalogued form behind a chapter hit.
// Only aliases from the gazetteer and chapter numbers are stored here.
const readings=new Map();
for(const [key,items] of Object.entries(D.reading.aliases)){
 const forms=new Map();
 for(const [label,ns] of items)for(const [a,b=a] of spans(ns))for(let n=a;n<=b;n++)forms.set(n,label);
 readings.set(key,forms);
}
function readingName(key,n,name){
 const alt=readings.get(String(key))?.get(n);
 return alt&&alt!==name?alt+'（'+name+'）':name;
}
const readingSpot=(i,n)=>chip(readingName(i,n,P[i].t),'data-spot="'+i+'"');
function readingRow(p,n){
 const name=readingName(p.index,n,p.t);
 return name===p.t?spotRow(p):spotRow(p,readings.get(String(p.index)).get(n)+' · '+subtitle(p)+' · '+p.basis);
}
function chapterParts(n,selectedPart=-1){
 const entries=D.reading.parts[n];
 if(!entries)return '';
 const choices=entries.map(([title],k)=>'<button data-figure="chapter-'+n+'-'+(k+1)+'" aria-pressed="'+(selectedPart===k)+'">'+
   '<span>'+(k?'后篇':'前篇')+'</span><b>'+esc(title)+'</b>'+icon('right')+'</button>').join('');
 return '<div class="chapterParts" role="group" aria-label="分篇查看本章">'+choices+'</div>';
}
