// @name-keys
const gazetteer=new Map(D.gazetteer.map(t=>[t.id,t]));
// Only reviewed regional labels are drawn. Their anchors locate the surrounding
// area, never a newly inferred fort or shoreline.
const areaLabels=D.gazetteer.filter(t=>t.mapLabel);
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
const termChip=(t,n)=>t?chip(n>0?readingName(t.id,n,t.name):t.name,figureLink(t,encounterFor(t,'',n)?.key||t.prefer)):'';
function termRow(t,n,q=''){
 const match=n<0?matchedForm(q,t.name,t.aliases,D.reading.aliases[t.id]):'';
 const event=encounterFor(t,q,n);

 const hint=t.mapGuide&&!t.chapters?'见图，章次待核':t.views?event?.title||'宫城与水系':t.encounters?event?.title||'三次交接':t.unlocated?'仅有文字':t.tabs?'切换标注':q?'':'查方位';
 return row(figureLink(t,event?.key||t.prefer),'book',n>0?readingName(t.id,n,t.name):t.name,[match,t.type,t.region,hint].filter(Boolean).join(' · '),'gold','termRow');
}
function termGuide(id){
 const t=gazetteer.get(id);if(!t)return;
 const f={id,title:t.name,term:t,points:t.anchors.filter(visibleSite)};
 // The text may name a guard without visiting its station. In that case
 // share the regional locator and uncertainty ring with the Ming index.
 if(t.mingArea){
  f.mingArea=t.mingArea;
  f.frame=[mingLocator(t.mingArea).co];
 }
 if(t.encounters)f.compareViews=t.encounters.map(e=>[e.key,e.title]);
 if(t.legs){
  f.regional=true;
  f.compareViews=[['base','全程'],...t.legs.map(a=>[a.key,a.title,a.text,a.points.filter(visibleSite)])];
 }
 if(t.views){f.regional=true;f.compareViews=t.views}
 if(t.labels)f.compareViews=[['base',t.tabs[0]],['names',t.tabs[1]]];
 return f;
}
const spotChips=ids=>ids.map(i=>chip(storyTitle(P[i]),'data-spot="'+i+'"')).join('');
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
function termPlaces(t){
 if(t.unlocated)return '';
 if(t.mingArea)return '<div class="wrap figPlaces">'+mingKey(t.mingArea,'查设卫年代与地望')+'</div>';
 if(t.labels)return '<div class="termPairs">'+t.anchors.map(i=>{
  const a=P[i].t,b=t.labels[i];
  return '<button data-spot="'+i+'"><span>'+esc(a)+'</span>'+(b!==a?'<b>'+esc(b)+'</b>':'')+'</button>';
 }).join('')+'</div>';
 return '<div class="wrap figPlaces">'+spotChips(t.anchors)+
  D.landmarks.filter(l=>l.story===t.name).map(l=>chip((l.waterway==='lake'?'看湖面 · ':'看河道 · ')+l.name,'data-landmark="'+l.id+'"')).join('')+'</div>';
}
function encounterText(f){
 const e=f.term.encounters.find(e=>e.key===f.compare);
 return '<p>'+esc(e.text)+'</p><div class="chapters">'+icon('book')+' <span>第 '+chapterLinks(e.refs).replaceAll('、',' ')+' 章</span></div>'+
  '<div class="wrap figPlaces">'+spotChips([...f.points,e.other])+'</div>';
}
function encounterLink(i){
 const t=D.gazetteer.find(t=>t.encounters&&t.anchors.includes(i));
 return t?'<div class="horseLink">'+chip('金符换工匠 · 三次交接',figureLink(t))+'</div>':'';
}
function pacificArticle(f){
 const t=f.term,leg=t.legs.find(a=>a.key===f.compare);
 const sections=leg?[leg]:t.legs;
 const heading=leg?'<h3>'+esc(leg.keys.split(' ')[0])+'</h3>':'';
 const refs=leg?leg.refs:t.chapters;
 const ports=i=>i===12?'鳟鱼镇出海口':i===209?'神雪母港（补给点）':P[i].t;
 const block=a=>{
  const [r,s]=a.visit;
  const enter=chip('接上'+(r?'西渡':'北上')+'路线 · 第 '+(s+1)+' 站','data-visit="'+r+','+s+'"','');
  if(!leg)return '<button data-viewtheme="'+a.key+'"><span>'+(t.legs.indexOf(a)+1)+'</span><b>'+esc(a.keys.split(' ')[0])+'</b><small>'+esc(ports(a.points[0]))+' → '+esc(ports(a.points.at(-1)))+'</small></button>';
  return '<div class="portChain">'+a.points.map((i,j)=>'<button data-spot="'+i+'"><span>'+(j+1)+'</span><b>'+esc(ports(i))+'</b></button>').join('')+'</div><div class="wrap fieldActions">'+enter+'</div>';
 };
 return heading+'<p>'+esc(leg?.text||t.note)+'</p>'+
  '<div class="'+(leg?'oneLeg':'readingSteps ports')+'">'+sections.map(block).join('')+'</div>'+
  (leg?'':'<details class="mentionList"><summary>查看起点、交接港和终点</summary><div class="wrap figPlaces">'+spotChips(t.anchors)+'</div></details>')+
  '<div class="chapters">'+icon('book')+'<span>剧情对照 · 第 '+chapterLinks(refs)+' 章</span></div>'+
  '<aside class="basisNote">按作者附录的港序整理。岛屿与经纬度有出入时，沿用地图中标明的地理参照。完整行程还包括附录略去的停靠处。</aside>'+
  '<div class="wrap figPlaces">'+t.related.map(id=>termChip(gazetteer.get(id))).join('')+'</div>'+restoreTrip()+'</article>';
}
function termArticle(f){
 const t=f.term;
 const region=!t.mingArea&&ming.linked[t.id]?.find(k=>k[0]==='n'&&ming.pins[k]&&ming.lines[k][0]===t.name);
 const bookmark=(t.legs||t.views)&&f.compare!=='base'?t.id+':'+f.compare:t.id;
 const header='<div class="guideHeader">'+head(t.name,t.legs?t.region:t.region+' · '+t.type,bookmarkButton(bookmark))+
   '<div class="figDetail"><div class="figNav"><button data-open="terms">'+icon('book')+'地名索引</button>'+
   (f.points.length||f.mingArea?'<button data-fitfig="1">'+icon('target')+'看参照地</button>':'')+
   '<button data-do="copyLink">'+icon('copy')+'分享</button></div>'+figureTabs(f)+'</div></div>'+
   '<article class="fieldDetail figDetail lexicon"><input id="manualLink" aria-label="复制地名链接" readonly hidden>';
 if(t.views)return header+cityArticle(f);
 if(t.canal)return header+canalArticle(f);
 if(t.legs)return header+pacificArticle(f);
 if(t.encounters){
  const route=routes[t.route-1];
  return header+'<div class="encounterText" aria-live="polite">'+encounterText(f)+'</div>'+
   '<div class="wrap fieldActions">'+chip(route.title.split(' · ')[0]+' · 第 '+t.stop+' 站','data-visit="'+(t.route-1)+','+(t.stop-1)+'"')+'</div>'+
   historyNotes(t.id)+restoreTrip()+'<aside class="basisNote">'+esc(P[t.anchors[0]].geo)+'</aside></article>';
 }
 return header+
   '<p>'+esc(t.note)+'</p>'+
   (t.chapters?'<div class="chapters">'+icon('book')+' <span>第 '+chapterLinks(t.chapters)+' 章</span></div>':'')+
   (t.mapGuide?'<div class="wrap figPlaces">'+chip((t.chapters?'对照图集':'见图，章次待核')+' · '+figures.get(t.mapGuide).title,figureLink(figures.get(t.mapGuide),t.mapPart))+'</div>':'')+
   (region?'<div class="wrap figPlaces">'+mingKey(region,'对照史料方位 · '+t.name)+'</div>':'')+
   (t.routeJump?'<div class="wrap figPlaces">'+chip('看返程第 '+t.routeJump[1]+' 站','data-visit="'+(t.routeJump[0]-1)+','+(t.routeJump[1]-1)+'"')+'</div>':'')+
   (t.compareChapter?'<div class="wrap figPlaces">'+chip('第 '+t.compareChapter+' 章 · 分场看','data-figure="chapter-'+t.compareChapter+'"')+'</div>':'')+
   (t.related?'<section class="guideRelated"><h3>对照阅读</h3><div class="wrap figPlaces">'+t.related.map(id=>termChip(gazetteer.get(id))).join('')+'</div></section>':'')+
   (t.id===tonghuiID?'<div class="waterAccess">'+chip('看京杭全程',figureLink(gazetteer.get(canalID)))+'</div>':'')+
   '<aside class="basisNote">'+(t.basisNote?esc(t.basisNote):t.site!=null?'金圈标出“'+esc(t.name)+'”所在位置，点下方地名可查看地点资料。':t.id===tonghuiID?'灰蓝虚线表示弘治年间通惠河旧道，紫色虚线表示进京陆路。':t.mapLabel?'虚线框只标大致方位，金圈指向参照地“'+esc(P[t.mapLabel.anchor].t)+'”。':f.points.length?(t.labels?'金圈标出用来辨认方位的地点。切换名称不移动标记，也不划定边界。':'金圈只标附近或相关的地点。“'+esc(t.name)+'”的具体位置或范围未单独落点。'):t.unlocated?'没有足够依据确定位置。保留当前地图视角，图上不另画标记。':'当前图层未显示可用的参照地。')+'</aside>'+
   termPlaces(t)+historyNotes(t.id)+
   (t.aliases?'<p class="small">也可搜　'+esc(t.aliases)+'</p>':'')+
   horseLink(t.name)+mentionChapters(t.id)+restoreTrip()+'</article>';
}
const restoreTrip=()=>rid>=0?'<div class="wrap fieldActions">'+action('resume','route','继续行程','soft')+'</div>':'';
let termScope='全部';
const termScopes=[['全部',/.*/],['聚落与港口',/城|镇|村|寨|村落|聚落|港|营|聚居|据点|卫所|军堡|驻地|关隘|口岸/],['山川岛屿',/河|江|山|水|湖|海|洋|岛|湾|川|矿|平原|谷|地貌|地峡|地形|盆地|高原|沿岸/],['政区与部族',/部|族|国|县|盟|军政|政权|政区|王朝|文明|人群|邦|民族|氏/],['仅有文字',/地望待考/]];
function termCatalog(){
 const pattern=termScopes.find(([n])=>n===termScope)[1];
 const terms=D.gazetteer.filter(t=>pattern.test(t.type));
 const groups=new Map();
 for(const t of terms){
  if(!groups.has(t.region))groups.set(t.region,[]);
  groups.get(t.region).push(t);
 }
 return head('书中地名',terms.length+(termScope==='仅有文字'?' 条 · 尚无可靠位置':' 条 · 按地点和章节查找'))+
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
 if(n===1801)return '已核对正版公开开篇。作者题头为第 1801 章，起点国际目录序号为 1803。关址和后续行程待考。';
 if(n>1760)return '本章超出所核正文范围，按公开章目整理，行踪待核。';
 return '';
}
function relatedNames(i){
 const list=D.gazetteer.filter(t=>t.anchors.includes(i));
 if(!list.length)return '';
 return '<details class="mentionList"><summary>附近与关联地名 · '+list.length+' 条</summary><div class="wrap">'+list.map(t=>termChip(t)).join('')+'</div></details>';
}

// @horse-scenes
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
 // Nurgan and the Manjing reference reach are less than two pixels apart
 // at overview scale. The first scene identifies both at a closer zoom.
 const points=step<0?[478,239,479,669,668,238]:horseScenes[step][3];
 return {id,step,points,horse:true,title:step<0?'祖瓦罗买马':horseScenes[step][0]};
}
function horseArticle(f){
 const k=f.step,part=horseScenes[k];
 const hop=(n,side,label)=>ico(side,label,n<0||n>=horseScenes.length?'disabled':'data-figure="horses-'+(n+1)+'"');
 const header='<div class="guideHeader chapterHead">'+head(f.title,k<0?'第 1461–1569 章 · 六段对读':'祖瓦罗买马 · '+(k+1)+' / '+horseScenes.length)+
   '<div class="figDetail"><div class="figNav"><button data-figure="horses">'+icon('book')+'六段全览</button><button data-fitfig="1">'+icon('target')+'定位</button>'+
   hop(k-1,'left','上一段')+hop(k+1,'right','下一段')+'</div></div></div>';
 const intro=k<0?'<p>最初议过哈尔滨方向的牧地，后来沿恨古河西行，在黑河一带接洽。河段只用来辨方位。山路未详，途中没有连线。</p>':
   '<p>'+esc(part[2])+'</p><div class="chapters">'+icon('book')+'<span>第 '+chapterLinks(part[1])+' 章</span></div>'+
   '<div class="wrap figPlaces">'+spotChips(f.points)+'</div>'+
   '<section class="guideRelated"><h3>书中地名与方位</h3><div class="wrap figPlaces">'+part[4].map(name=>termChip(byName.get(name))).join('')+'</div></section>';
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

// The quick reader and the complete map share the same phrase matching.
// Keep the ordinary search index on its fast path until this is needed.
let pasteRows;
function suggestPlaces(text,allowed){
 if(!pasteRows)pasteRows=[...P,...D.gazetteer,...D.landmarks].map(o=>({
  primary:normalize(o.t||o.name),aliases:(o.aliases||'').split(/\s+/).filter(Boolean).map(normalize),o
 }));
 const scope=allowed&&new Set(pasteRows.filter(({o})=>allowed.has(o)));
 const {hits,sound}=nameSuggestions(text,pasteRows,D.syllables,scope);
 return {hits:hits.map(r=>r.o),sound};
}
function phraseRows(rows,n=-1){
 return rows.map(o=>o.t?(n>0?readingRow(o,n):spotRow(o)):o.anchors?termRow(o,n):landmarkRow(o)).join('');
}
