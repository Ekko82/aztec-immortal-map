// The selection, reader progress and active route are intentionally separate.
// Aliases also contain people, events and broad regions. Use location
// names as station keys and leave the other terms in full-text search.
function stationKeys(p){
 const captions=D.figures.map(f=>f.names?.[p.index]);
 const refs=[p.v,p.ref,p.label,p.id,p.summit?.modern,...(p.stationNames||[]),...captions].filter(Boolean);
 const keys=new Set(refs.flatMap(s=>[s,...s.split(/[·、/（）()]/)]).map(normalize).filter(Boolean));
 for(const part of (p.aliases||'').split(/\s+/)){
  const k=normalize(part);
  if(k.length>1&&(refs.some(s=>normalize(s).includes(k))||/(?:[岛湾湖海港山村寨城镇州府堡江峡河郡县卫岬]|村庄|部落|[^东西南北中]部)$|^[A-Z][a-zÀ-ž-]+$/.test(part)))keys.add(k);
 }
 return keys;
}
const pSearch=P.map(p=>({
 keys:stationKeys(p),
 forms:new Set((D.reading.aliases[p.index]||[]).map(([name])=>normalize(name))),
 direct:[p.ref,p.v,p.label,p.periodLabel,p.modernName,p.summit?.modern,p.modern?p.t.replace(/（今）$/,''):'',...(p.stationNames||[])].filter(Boolean).map(normalize),
 name:normalize(p.t),aliases:normalize([p.aliases,p.label,p.ref,p.v,p.summit?.section,p.summit?.origin,p.summit?'山峰 北美山峰 北方神山':''].join(' ')),
 more:normalize(p.group+' '+p.info+' '+p.geo),
 chapters:spans(p.n)
}));
// @chapter-number
const subtitle=p=>modern()||p.modern?presentTitle(p):outlineTitle(p)||p.v;
function spotRow(p,extra=''){
 const [name,glyph,tone]=placeKind(p);
 return row('data-spot="'+p.index+'"',glyph,storyTitle(p),extra||subtitle(p)+' · '+p.basis,tone,p.index===selected?'activeRow':'');
}
const eastVoyage=routes.findIndex(r=>r.series==='东海探索');
const wolfVoyage=routes.findIndex(r=>r.series==='黑狼东征玛雅');
const visitName=(r,i)=>r.stopNames?.[r.pts[i]]||P[r.pts[i]].t;
const visitSource=(r,i)=>r.mapStops?.includes(r.pts[i])?'作者图示':'行程参照';
const visitTitle=(r,i)=>r.turn==null?r.episodes?.[i]?.[2]||'':i<r.turn?'去程':i===r.turn?'折返':'返航';
function visitCaption(r,i){
 const name=visitName(r,i),t=visitTitle(r,i);
 return !t||name.includes(t)?name:t.includes(name)?t:t+' · '+name;
}
function visitIndex(r,id,prefer=leg,calls){
 if(!r)return -1;
 const visits=calls??r.pts.flatMap((x,j)=>x===id?[j]:[]);
 if(prefer<0)return visits[0]??-1;
 return visits.sort((a,b)=>Number((b>=r.turn)===(prefer>=r.turn))-Number((a>=r.turn)===(prefer>=r.turn))||Math.abs(a-prefer)-Math.abs(b-prefer))[0]??-1;
}
function visitLink(r,id,j){
 const ch=r.episodes[j][0],v=visitTitle(r,j);
 return row('data-route="'+id+'" data-start="'+j+'"','route',r.title,
  v+' · 第 '+(j+1)+' 站 '+visitName(r,j)+(ch?' · 第 '+ch+' 章':' · '+visitSource(r,j)),'ocean');
}
// Presentation order is independent of saved route indexes and station IDs.
const routeGroups=[
 ['墨西哥谷地与北境',[11,12,13,16],'中部'],
 ['湖中王国与西部',[14,15,17,18,25],'湖中王国'],
 ['东征与南征 · 普埃布拉至瓦哈卡',[19,20,21,22,23,24,5],'东南部'],
 ['东海探索与玛雅战事',[eastVoyage,wolfVoyage,6],'东海探索'],
 ['北美西岸与北太平洋',[0,1,4],'太平洋'],
 ['黑龙江、松花江与辽东',[2,3],'东北亚'],
 ['非洲、美洲与大西洋',[26,7,8,9,10],'大西洋']
];
const routeWords=routes.map((r,id)=>normalize([r.title,r.desc,r.keywords,
 ...r.pts.map(i=>P[i].t+' '+(P[i].aliases||'')),routeGroups.find(g=>g[1].includes(id))?.[2],
 r.series,id===eastVoyage?'往东探索 东探 东边探索 东方探索 向东探索 东海远航 第二次王国探索 王国第二次探索 奇瓦科':
 id===wolfVoyage?'黑狼军团 尤卡坦西海岸 北海岸 东海岸 尾雨 维雨 西乌':'',
 ...((r.episodes||[]).map(e=>e.slice(1).join(' ')))].join(' ')));
const chapterHit=(span,n)=>chapterRank(span,n)<3;
const visitRank=(r,i,n)=>chapterRank(r.episodes[i][0],n,r.turn,i);
const routeSpans=routes.map(r=>[...spans(r.chapters),...(r.episodes||[]).flatMap(e=>spans(e[0]))]);
// Include visits and region cards in the chapter index. Chapter lists may
// be non-contiguous, and two calls at one port can have different accounts.
const indexedChapters=(()=>{
 const hits=new Set([...mentioned.keys(),...termChapters.keys()]);
 for(const [a,b=a] of [...D.clues,...pSearch.flatMap(p=>p.chapters),...routeSpans.flat(),
                         ...D.territories.features.flatMap(f=>spans(f.chapters))]){
  for(let n=Math.max(1,a);n<=Math.min(b,D.version);n++)hits.add(n);
 }
 return Array.from(hits).sort((a,b)=>a-b);
})();
let recentChapter=0;
function chapterNav(n){
 const prev=indexedChapters.findLast(i=>i<n),next=indexedChapters.find(i=>i>n);
 const jump=(i,forward)=>{
  const title=(forward?'下一':'上一')+'个有记录的章节';
  const label=i?i+' 章':forward?'已到末章':'已到开头';
  return '<button class="soft smallAction" '+(i?'data-chapter="'+i+'"':'disabled')+
   ' aria-label="'+title+' '+label+'" title="'+title+'">'+(forward?label+icon('right'):icon('left')+label)+'</button>';
 };
 return '<nav class="chapterNav" aria-label="按有记录的章节翻阅">'+jump(prev,false)+
  action('copyChapter','copy','分享本章','')+jump(next,true)+'</nav>'+
  '<input id="manualLink" aria-label="复制章节链接" readonly hidden>';
}
function openChapter(n){
 if(!Number.isSafeInteger(n)||n<1||n>D.version)return;
 finishMeasure(false);recentChapter=n;input.blur();search('第 '+n+' 章');
}
function chapterLinks(text){
 return esc(text).replace(/\d+(?:[-–]\d+)?/g,s=>{
  const first=parseInt(s,10);
  return '<button class="chapterRef" data-chapter="'+first+'" title="查第 '+first+' 章">'+s+'</button>';
 });
}
function routeRow(id){
 const r=routes[id];
 const a=visitName(r,0), b=visitName(r,r.pts.length-1);
 return row('data-route="'+id+'"','route',r.title,(r.mapGuide?'作者图 · ':r.plan?'拟议 · ':'')+r.pts.length+' 站 · '+a+' → '+b,'ocean',rid===id?'activeRow':'');
}
const areaRow=k=>row('data-area="'+k+'"',k==='earth'?'globe':'map',areas[k][0],areas[k][4],'teal');
const rowGroup=(text,body)=>body?'<div class="group">'+esc(text)+'</div><div class="list">'+body+'</div>':'';
const cluePage=10;
let family=-1, searchLimit=40, clueLimit=cluePage;
function clueBox(q,chosen){
 const [a,b,title,info,ids,basis,guide,terms=[]]=q;
 const map=guide&&figures.get(guide[0]);
 const link=map?chip(guide[2],figureLink(map,guide[1])+roadFocus(guide[3])):'';
 let chips=link+ids.filter(id=>!chosen?.has(P[id])).map(id=>chip(map?figureNames(map,id):P[id].t,'data-spot="'+id+'"')).join('');
 chips+=terms.filter(k=>!chosen?.has(gazetteer.get(k))).map(k=>termChip(gazetteer.get(k))).join('');
 return '<div class="inset divider"><div class="suptitle">第 '+a+(a!==b?'–'+b:'')+' 章 · '+esc(basis)+(pane==='search'&&chapterNumber(input.value)>0?'':'<button class="chapterRef" data-chapter="'+a+'">查本章</button>')+'</div><h2>'+esc(title)+'</h2><p class="intro">'+esc(info)+'</p>'+(chips?'<div class="wrap" style="margin-top:9px">'+chips+'</div>':'')+'</div>';
}
function matchedRoute(id,n,q){
 const r=routes[id];
 let exact=[];
 if(n<0&&(normalize(r.title)===q||normalize(r.series)===q))return routeRow(id);
 if(n<0&&r.episodes){
  exact=r.pts.flatMap((p,j)=>pSearch[p].name===q||r.stopNames&&normalize(visitName(r,j))===q?[j]:[]);
  if(!exact.length)exact=r.pts.flatMap((p,j)=>pSearch[p].keys.has(q)?[j]:[]);
 }
 const at=exact.length?exact:r.episodes?.flatMap(([ch,txt],j)=>
  (n>=0?chapterHit(ch,n):normalize(txt).includes(q))?[j]:[])||[];
 if(!at.length)return routeRow(id);
 if(at.length===1)return visitLink(r,id,at[0]);
 // Keep one suggested entry per route, then expose every matching visit in order.
 const start=n<0?at[0]:at.reduce((best,i)=>visitRank(r,i,n)<visitRank(r,best,n)?i:best);
 if((n>=0||exact.length)&&at.includes(start))return '<div class="chapterTrip">'+(n>=0?visitLink(r,id,start):routeRow(id))+
  '<div class="chapterStops" role="group" aria-label="相关的 '+at.length+' 个站次">'+at.map(j=>{
   const label=visitTitle(r,j),name=visitName(r,j),ch=r.episodes[j][0];
   const range=n>=0&&!spans(ch).some(([a,b=a])=>a===n&&b===n);
   const detail=(ch?'第 '+ch+' 章 · ':'')+label;
   return '<button data-visit="'+id+','+j+'" title="'+esc(detail)+'" aria-label="第 '+(j+1)+' 站 '+esc(name+' '+detail)+'">'+
    '<b>'+(j+1)+'</b>'+esc(n<0?label:name)+(range?'<small>跨章</small>':'')+'</button>';
  }).join('')+'</div></div>';
 return routeRow(id);
}
function summitList(){
 const list=section=>P.filter(p=>p.summit?.section===section)
  .sort((a,b)=>b.co[0]-a.co[0]).map(p=>spotRow(p,p.summit.modern+' · 第 '+p.n.split(/[–、]/)[0]+' 章')).join('');
 return head('北航神山','地图标小说名，点开看现代山名和命名经过')+
  '<div class="inset wrap">'+chip('天神三峰','data-area="threePeaks"')+chip('湾岸双峰','data-area="gulfPeaks"')+chip('半岛三白山','data-area="whitePeaks"')+'</div>'+
  rowGroup('西渡见闻 · 由东向西',list('北航神山'))+
  rowGroup('早期北上 · 加州至俄勒冈',list('北上沿岸'))+rowGroup('内陆探访 · 加州北部',list('内陆探访'));
}
const clueWords=D.clues.map(c=>normalize(c[2]+c[3]));
// Move within long result lists. Keep all homonyms, story and map links visible.
const resultSections=[
 ['地点','.item[data-spot]'],['方位','.termRow'],['路线','.item[data-route]'],
 ['政区与族群','.fieldRow'],['地貌','.item[data-landmark]'],['地区','.item[data-area]'],
 ['线索','.chapterRef'],['图集','.item[data-figure]:not(.termRow):not(.horseRow),.item[data-open="figures"]']
];
function resultLinks(lengths){
 const entries=lengths.flatMap((n,i)=>n?['<button data-result-jump="'+i+'">'+resultSections[i][0]+(i<7?' <small>'+n+'</small>':'')+'</button>']:[]);
 return entries.length>1?'<nav class="findBar" aria-label="跳到搜索结果分组">'+entries.join('')+'</nav>':'';
}
function jumpResults(button){
 const first=drawer.querySelector(resultSections[+button.dataset.resultJump][1]);
 if(!first)return;
 const label=first.closest('.list')?.previousElementSibling||first.closest('.inset')||first;
 const head=drawer.querySelector('.panelTop');
 input.blur();
 drawer.scrollTop+=label.getBoundingClientRect().top-head.getBoundingClientRect().bottom;
 first.focus({preventScroll:true});
 for(const b of all('[data-result-jump]',head))b.classList.toggle('current',b===button);
}
function placeMatches(q){
 const score=p=>{
  const f=pSearch[p.index];
  if(q===f.name)return 0;
  if(f.direct.includes(q)||f.forms.has(q))return 1;
  if(f.keys.has(q))return 2;
  if(f.name.startsWith(q))return 3;
  if(f.name.includes(q))return 4;
  if(f.aliases.includes(q))return 5;
  if(f.more.includes(q))return 6;
  return 10;
 };
 return P.map(p=>[p,score(p)]).filter(u=>u[1]<10).sort((a,b)=>a[1]-b[1]||a[0].z-b[0].z).map(u=>u[0]);
}
const localBook=/*@local-book*/null;
function results(){
 if(measure)return measureList();
 const str=input.value.trim(),q=normalize(str),n=chapterNumber(str);
 if(mingPrefixes.test(str))return mingResults(str.replace(mingPrefixes,''));
 if(historyQuery(str))return historySearch(str);
 if(['年表','剧情年表','时间线','小说年表','按年份'].includes(q))return chronology(routeYear);
 const year=/^(\d{4})年$/.exec(q);
 if(year){
  const y=Number(year[1]);
  if(timelineYears.includes(y)){routeYear=y;return chronology(y)}
  if(!ensureHistory())return pendingShelf();
  if(historyEntries.some(([,c])=>c.events.some(e=>e[1].includes(y+'年'))))return historySearch(str);
  return head('剧情年表','目前选录 '+timelineYears[0]+'–'+timelineYears.at(-1)+' 年')+
   '<div class="list">'+row('data-annual="'+routeYear+'"','book','浏览年表','按小说中的年份查看同期行程')+
   (y>0&&y<=D.version?row('data-chapter="'+y+'"','book','查看第 '+y+' 章','查章节时可以直接输入数字'):'')+'</div>';
 }
 if(['北航神山','北美山峰','北方神山','北航群峰','北美神山'].includes(q))return summitList();
 if(!q)return head('查找地点',P.length+' 处地图标记 · '+gazetteer.size+' 条方位索引',
  bookmarks.length?'':chip('我的书签','data-open="bookmarks"'))+
  (recentChapter?row('data-chapter="'+recentChapter+'"','book','回到第 '+recentChapter+' 章','本次浏览的章节线索','violet'):'')+
  (bookmarks.length?bookmarksLink():'')+
  (recent.length?'<div class="recent"><h3>最近浏览</h3><div class="wrap">'+recent.map(id=>chip(P[id].t,'data-spot="'+id+'"')).join('')+'</div></div>':'')+
  '<div class="inset stack"><h3>快速查找</h3><div class="wrap">'+['特斯科科湖','钦聪灿','河口要塞','佩滕低地','东海探索','北太平洋航路','北航神山','京杭大运河','北京','京都','史料','金符换工匠','祖瓦罗买马','兴安岭诸卫','明史','弗提卫','满泾卫','福余卫','开原卫','十一邦','特拉斯卡拉四邦','海滨十城','剧情年表','第 '+D.version+' 章','西征'].map(s=>chip(s,'data-query="'+s+'"')).join('')+'</div><p class="muted">例如 Pátzcuaro、特诺奇提特兰、第 245 章。章节索引只收录能关联的地点与情节。</p></div>'+
  (localBook?.controls()||'')+
  rowGroup('最新线索',D.clues.slice(-3).reverse().map(c=>row('data-query="'+c[0]+'"','book','第 '+c[0]+' 章 · '+c[2],c[5],'ocean')).join(''))+
  rowGroup('地图索引',row('data-open="catalog"','grid','全部地点',P.length+' 处，按类型浏览')+termIndexRow()+row('data-open="regions"','globe','快速跳转'));
 let items=[],rs=[],as=[],cs=[],chosen;
 if(n>=0){
  rs=routeSpans.flatMap((ranges,i)=>ranges.some(([a,b=a])=>n>=a&&n<=b)?[i]:[]);
  if(rs.length>1){
   const ranks=routes.map(r=>Math.min(3,...r.pts.map((_,j)=>visitRank(r,j,n))));
   rs.sort((a,b)=>ranks[a]-ranks[b]);
  }
  cs=D.clues.filter(c=>c[0]<=n&&n<=c[1]);
  items=P.filter(p=>pSearch[p.index].chapters.some(([a,b=a])=>n>=a&&n<=b));
 }else{
  items=placeMatches(q);
  const rank=i=>normalize(routes[i].title)===q||normalize(routes[i].series)===q?0:
   normalize(routes[i].title).includes(q)?1:routes[i].series?2:3;
  rs=routeWords.flatMap((word,i)=>word.includes(q)||routes[i].pts.some(p=>pSearch[p].keys.has(q))?[i]:[]).sort((a,b)=>rank(a)-rank(b));
  as=Object.keys(areas).filter(k=>k!=='huanghuai'&&normalize(areas[k][0]+(k==='valley'?' 谷地水系 古湖水系 入湖河流 湖群来水 内流盆地 墨西哥谷地水系':k==='dike'?' 防洪堤 湖堤 Albarradón de Nezahualcóyotl':
   k==='earth'?' 全球 全图 等积投影 等积全图 平等地球 Equal Earth 墨卡托 Mercator 格陵兰 格陵兰岛 北极 面积 等距圈 比例尺':
   k==='salinas'?' 内流区 萨卡特卡斯 季节性水面 间歇河 断流 盐湖 湖群':
   k==='liao'?' 辽东 辽东地区 辽东半岛':
   k==='tundra'?' 极地苔原 冻原 北极圈 北方冻土 北部苔原 tundra':
   k==='threePeaks'?' 阿拉斯加三峰 北美三峰 三座神峰 三神峰':
   k==='glaciers'?' 冰雪 冰原 Alaska 极地冰川':
   k==='hardy'?' 奥威基诺湖 Owikeno 万诺克河 温哥华岛北端':
   k==='bering'?' 楚科奇半岛 白令海峡':
   k==='greenland'?' 北极冰盖 格陵兰岛 Greenland':
   k==='yucatan'?' 尤卡坦半岛 Yucatan Yucatán 玛雅政区 黑狼战场':
   k==='greatlakes'?' Great Lakes 大湖区 北美洲五大湖群':
   k==='mackinac'?' Mackinac Strait Straits 麦基纳克海峡 麦基诺水道 马基诺':
   k==='stMarys'?' St Marys River 圣玛丽河 圣马里河 圣玛丽兹河':
   k==='detroit'?' Detroit River Lake St Clair 圣克莱尔湖 底特律水道':
   k==='lawrence'?' St Lawrence River Saint Laurent 圣劳伦斯水道':
   k==='mississippi'?' Mississippi 密西西比河口 密西比河 密西西比河三角洲 新奥尔良':'')).includes(q));
  cs=D.clues.filter((c,i)=>clueWords[i].includes(q)).reverse();
 }
 let terms=nameHits(q,n);
 const horse=n<0&&horseQuery.has(q);
 const seen=new Set(items.map(p=>p.index));
 let mentions=n>0?[...(mentioned.get(n)||[])].filter(i=>!seen.has(i)).map(i=>P[i]):[];
 const fields=fieldMatches(q,n);
 const names=n>=0?[]:D.landmarks.filter(f=>[f.name,f.en,f.aliases].some(s=>normalize(s).includes(q)));
 const exactLandmark=f=>normalize(f.name)===q||normalize(f.en)===q;
 if(names.length>1)names.sort((a,b)=>Number(exactLandmark(b))-Number(exactLandmark(a)));
 const refs=rowGroup('山川与岛屿 · 现代参照',names.map(landmarkRow).join(''));
 const exact=names.some(exactLandmark);
 const basin=n<0?huangResults(q):'',maps=n<0?figureMatches(q):'',paving=n<0?roadResults(q):'';
 const counts=[[items,'个地点'],[terms,'条方位索引'],[mentions,'处另提地名'],[names,'处地貌'],[rs,'条路线'],[as,'个地区'],[fields,'个区域'],[cs,'条线索']]
  .filter(([list])=>list.length).map(([list,unit])=>list.length+' '+unit);
 if(horse)counts.push('六段对读');
 if(paving)counts.push('王国道路');
 if(basin)counts.push('黄淮水系');
 if(maps)counts.push('图集对照');
 const noStory=!counts.length,ms=n<0?mingHits(str):[];
 if(ms.length)counts.push(ms.length+' 条明史地名');
 const shortcuts=n<0&&items.length+terms.length+rs.length+fields.length+names.length+cs.length>=12?
  resultLinks([items.length,terms.length,rs.length,fields.length,names.length,as.length,cs.length,maps?1:0]):'';
 let out=head(n>=0?'第 '+n+' 章':'搜索结果',shortcuts?'':counts.join(' · '),n>0&&n<=D.version?bookmarkButton('c-'+n):'',shortcuts);
 if(n<0&&localBook&&!noStory)out+=localBook.results(str,false);
 if(n>0&&n<=D.version){
  out+=chapterNav(n);
  const caution=chapterCaution(n);
  if(caution)out+='<div class="chapterNotice'+(indexedChapters.includes(n)?'':' empty')+'">'+esc(caution)+'</div>';
  if(skippedNumbers.has(n)){
   const near=skippedNumbers.get(n);
   out+='<div class="group">第 '+near+' 章 · 同号两篇</div>'+chapterParts(near);
   if(!indexedChapters.includes(n))return out;
  }
  if(!indexedChapters.includes(n))return out+'<div class="empty">本章暂无可靠记录。<br>点上方章号可跳到前后有记录的章节。</div>';
  out+=chapterParts(n);
  const hint=chapterHint(str);
  if(hint){
   const {hits:focus,sound}=suggestPlaces(hint,new Set([...items,...terms,...mentions]));
   if(focus.length){
    out+='<div class="chapterMatches">'+rowGroup(sound?'本章中读音相近的地名':'本章对应的输入地名',phraseRows(focus,n))+'</div>';
    chosen=new Set(focus);
    const rest=o=>!chosen.has(o);
    items=items.filter(rest);terms=terms.filter(rest);mentions=mentions.filter(rest);
   }
  }
  out+=chapterFigures(n);
  const points=mappedSites(n);
  if(points.length)out+='<button class="chapterMap smallAction soft" data-chapter-map="'+n+'">'+icon('map')+(D.reading.scenes[n]?'分场看本章 · '+D.reading.scenes[n].length+' 个场景':(chapterFrames.get(n)?.context?'在地图上辨方位 · ':'在地图上看本章 · ')+points.length+' 处')+'</button>';
 }else if(n>=0){
  return out+'<div class="empty">本版章节索引为第 1 至 '+D.version+' 章。<br>'+chip('查看第 '+D.version+' 章','data-chapter="'+D.version+'"')+'</div>';
 }
 if(horse)out+=horseRow();
 const options=n<0&&homonyms.get(q);
 if(options){
  const choices=[];
  for(const [name,context] of options){
   const p=items.find(p=>p.t===name),t=terms.find(t=>t.name===name);
   if(p)choices.push(spotRow(p,context));
   else if(t)choices.push(row(figureLink(t,t.prefer),'book',name,context,'gold','termRow'));
  }
  if(choices.length>1){
   out+='<div class="suggestedNames homonyms">'+rowGroup('同名地点 · 请选择地区',choices.join(''))+'</div>';
   const listed=new Set(terms.filter(t=>options.has(t.name)).map(t=>t.site));
   items=items.filter(p=>!options.has(p.t)&&!listed.has(p.index));
   terms=terms.filter(t=>!options.has(t.name));
  }
 }
 const firstTerms=n<0&&exactName(terms[0],q);
 const renderTerms=ts=>ts.length?rowGroup('书中地名 · 查方位',ts.slice(0,searchLimit).map(t=>termRow(t,n,q)).join(''))+
    (ts.length>searchLimit?'<div class="inside">'+action('moreResults','chevron','显示更多地名','soft wide')+'</div>':''):'';
 const topTerms=firstTerms?terms.filter(t=>exactName(t,q)):[];
 const firstPlace=pSearch[items[0]?.index];
 const leadWithTerm=firstTerms&&(items.length||rs.length||fields.length)&&firstPlace?.name!==q&&
   (normalize(terms[0].name)===q||!firstPlace?.direct.includes(q));
 if(paving)out+=paving;
 const basinBelow=firstTerms||firstPlace?.name===q||firstPlace?.direct.includes(q)||firstPlace?.forms.has(q);
 if(basin&&!basinBelow)out+=basin;
 const guideFirst=maps&&(atlasQueries.has(q)||islandQueries.has(q)||D.figures.some(f=>normalize(f.title)===q||f.findAs?.includes(q)));
 if(guideFirst)out+=maps;
 if(noStory){
  if(n>=0)return out+'<div class="empty">尚无本章的明确地点记录。<br>可尝试相邻章节或地名。</div>';
  const {hits,sound}=suggestPlaces(str);
  // A sentence can contain a known place and also match the local book.
  const found=localBook?.results(str,!hits.length);
  if(hits.length)return out+(found||'')+'<div class="suggestedNames">'+rowGroup(sound?'读音相近，是否想找':'输入中找到的地名',phraseRows(hits))+'</div>'+(q.includes('买马')?horseRow():'')+mingSuggestions(ms,str);
  if(found?.startsWith('<details'))return out+found+mingSuggestions(ms,str);
  if(ms.length)return out+mingSuggestions(ms,str);
  return out+'<div class="empty">地图索引没有匹配项。<br>可以试试完整拼音、别名或章号。</div>'+(found||'');
 }
 if(exact)out+=refs;
 const fieldResults=rowGroup('政区与族群',fields.map(fieldRow).join(''));
 // A region or journey named in the query should beat an incidental
 // mention in a place card. Keep exact place names ahead of both.
 const best=items.length?pSearch[items[0].index]:null;
 const exactPlace=n<0&&(best?.name===q||best?.direct.includes(q)||best?.forms.has(q));
 const area=as.find(k=>normalize(areas[k][0])===q)||
   ({辽东:'liao',辽东地区:'liao',玛雅:'maya',尤卡坦:'yucatan',五大湖:'greatlakes',加勒比:'caribbean',阿留申:'aleut'})[q];
 const areaFirst=area&&(!exactPlace||q==='尤卡坦')&&as.includes(area);
 if(areaFirst)out+=rowGroup('地区',areaRow(area));
 // Keep the exact article beside a matching map, below its map action.
 if(leadWithTerm)out+=renderTerms(topTerms);
 const fieldsFirst=n<0&&fields.length&&!exactPlace&&
   (!rs.length||fields.some(f=>normalize(f.title).includes(q)||f.aliases.split(' ').some(s=>normalize(s)===q)));
 if(fieldsFirst)out+=fieldResults;
 const namedTrip=n<0&&q.length>=2&&rs.some(i=>normalize(routes[i].title).includes(q)||normalize(routes[i].series)===q);
 const priority=n>=0||!items.length||!exactPlace&&(namedTrip||items.length>4&&!best?.keys.has(q));
 const routeMatches=rowGroup('剧情路线',rs.map(i=>matchedRoute(i,n,q)).join(''));
 const firstMing=ms.length&&!exactPlace&&!firstTerms&&!exact&&!areaFirst&&!namedTrip&&normalize(ming.lines[ms[0]][0])===q;
 if(firstMing)out+=mingSuggestions(ms,str);
 if(priority)out+=routeMatches;
 if(n>=0)out+=cs.map(c=>clueBox(c,chosen)).join('');
 if(items.length>0)out+=rowGroup(n>=0?'有章节记录的地点':'地点',items.slice(0,searchLimit).map(p=>{
   if(n>0)return readingRow(p,n);
   const match=matchedForm(q,p.t,p.aliases,D.reading.aliases[p.index]);
   const form=p.periodLabel&&!p.storySpelling&&pSearch[p.index].name===q&&!modern()?p.t:match;
   return spotRow(p,form&&normalize(form)!==normalize(p.v)&&!(p.storySpelling&&normalize(storyTitle(p)).includes(normalize(form)))?form+' · '+subtitle(p)+' · '+p.basis:'');
  }).join(''));
 if(items.length>searchLimit)out+='<div class="inside">'+action('moreResults','chevron','显示更多地点','soft wide')+'</div>';
 out+=renderTerms(leadWithTerm?terms.slice(topTerms.length):terms);
 if(!firstMing)out+=mingSuggestions(ms,str);
 if(mentions.length)out+=rowGroup('正文另有提及 · 含回忆与计划',mentions.map(p=>readingRow(p,n)).join(''));
 out+=(priority?'':routeMatches)+rowGroup('地区',as.filter(k=>!areaFirst||k!==area).map(areaRow).join(''));
 if(basin&&basinBelow)out+=basin;
 if(!fieldsFirst)out+=fieldResults;
 if(!exact)out+=refs;
 if(n<0){
  out+=(guideFirst?'':maps)+cs.slice(0,clueLimit).map(c=>clueBox(c)).join('');
  if(cs.length>clueLimit)out+='<div class="inside">'+action('moreClues','chevron','显示更多线索 · 还有 '+(cs.length-clueLimit)+' 条','soft wide')+'</div>';
 }
 return out;
}
function menuHTML(){
 return head('阿兹特克的永生者','15 世纪末至 16 世纪初')+
 '<div class="list">'+row('data-open="catalog"','grid','地点索引',P.length+' 处小说与地理标记','teal')+termIndexRow()+sourceEntry()+mingEntry()+canalEntry()+
 row('data-open="routes"','route','剧情路线',routes.length+' 条路线 · '+routes.reduce((m,r)=>m+r.pts.length,0)+' 个行程站次','ocean')+
 bookmarksLink()+atlasShelf()+roadEntry()+
 row('data-open="regions"','globe','地区总览','从米却肯湖区到辽东')+
 row('data-open="landmarks"','waves','山川与岛屿',D.landmarks.length+' 处地貌 · 对照当地名称与位置','teal')+
 row('data-open="territories"','map','政区与族群','叠加小说势力、历史政区与语言分布','teal')+
 row('data-open="summits"','mountain','北航神山','对照小说山名与现代山峰','gold')+
 row('data-open="chapters"','book','章节线索','更新至公开章名第 '+D.version+' 章','violet')+
 row('data-open="layers"','layers','地图图层','地形、古湖、文化区与现代对照')+
 (L.base==='satellite'?'':row('data-do="soundings"','waves','查海拔与水深','在地图上点选陆地或水面 · D'))+
 row('data-do="measure"','ruler','测量距离','按地名选点，或在地图上连续点选')+
 row('data-open="share"','download','保存与导出','带阅读进度的 HTML 或高清 PNG')+
 row('data-open="about"','info','图例与资料来源','数据分辨率、定位说明、使用许可')+'</div>'+
 '<div class="inside"><p class="muted">按 / 搜索，M 切换专注看图，Esc 返回。方向键移动，+ 和 − 缩放。手机可双指缩放，轻点卡片顶部的短横条可收起或展开。</p></div>';
}
const mountainLink='<button class="soft smallAction" data-open="summits">'+icon('mountain')+'北航神山</button>';
function guideNote(r){
 const note=D.guides?.routes[routes.indexOf(r)]?.note;
 return (note?'<p class="guideNote">'+esc(note)+'</p>':'')+(r===routes[0]||r===routes[1]?mountainLink:'');
}
// Year is the narrative date. Plain numbers still take the reader to chapters.
const timelineYears=Object.keys(D.chronology).map(Number);
let routeYear=timelineYears[0];
function chronology(year){
 const yearBtn=(target,dir,title)=>ico(dir,title,timelineYears.includes(target)?'data-annual="'+target+'"':'disabled');
 const entries=D.chronology[year];
 const options=timelineYears.map(y=>'<option value="'+y+'"'+(y===year?' selected':'')+'>'+y+' 年</option>').join('');
 const source=year<=1493?'据作者附记年表和正文选录':'据正文时间线索选录';
 return head('剧情年表','小说时间 · '+entries.length+' 件事',chip('按地区','data-family="-1"'))+
  '<div class="yearNav">'+yearBtn(year-1,'left','上一年')+
  '<label class="selectWrap"><select id="routeYear" aria-label="选择故事年份">'+options+'</select>'+icon('chevron')+'</label>'+
  yearBtn(year+1,'right','下一年')+'</div><div class="list annals">'+
  entries.map(([month,title,k,id])=>{
   const chapter=k==='c',place=k==='p',r=routes[k];
   const attr=chapter?'data-figure="chapter-'+id+'"':place?'data-spot="'+id+'"':'data-visit="'+k+','+id+'"';
   const sub=chapter?'第 '+id+' 章 · 查看方位':place?P[id].t+' · 查看地点':
      visitName(r,id)+' · '+(r.episodes[id][0]?'第 '+r.episodes[id][0]+' 章':'第 '+(id+1)+' 站');
   return '<button class="item" '+attr+'><span class="month">'+esc(month)+'月</span><span><b>'+esc(title)+'</b><small>'+esc(sub)+'</small></span>'+icon('right')+'</button>';
  }).join('')+'</div><p class="yearNote">'+source+'。同月各地的事件按阅读线索并列。点站点会打开对应行程。</p>';
}
function changeAnnual(year,refocus=false){
 if(!timelineYears.includes(year))return;
 routeYear=year;
 if(pane==='search')search(year+'年');
 else {family=-2;panel('routes')}
 if(refocus)$('routeYear').focus({preventScroll:true});
}
function routeList(){
 if(family===-2)return chronology(routeYear);
 return head('剧情路线',routes.length+' 条路线 · 走向推绘',chip('按年份','data-annual="'+routeYear+'"'))+
 (rid>=0?'<div class="inset line">'+action('resume','route','继续当前行程')+action('endRoute','close','关闭高亮','')+'</div>':'')+
 '<div class="filters">'+['全部',...routeGroups.map(g=>g[2])].map((n,i)=>chip(n,'data-family="'+(i-1)+'"',family===i-1)).join('')+'</div>'+
 routeGroups.map(([n,ids],i)=>family===-1||family===i?rowGroup(n,(ids.includes(2)?horseRow():'')+ids.map(routeRow).join('')):'').join('');
}
let kindFilter='all';
function catalog(){
 const list=P.filter(p=>kindFilter==='all'||kindFilter==='new'&&p.index>=731||kindFilter===p.kind).sort((a,b)=>a.z-b.z);
 return head('地点索引',list.length+' 处 · 点击定位并查看相关章节')+
  '<div class="filters">'+Object.entries({all:['全部'],new:['本版新增'],...kindInfo}).map(([k,v])=>chip(v[0],'data-kind="'+k+'"',k===kindFilter)).join('')+'</div>'+
  '<div class="list">'+termIndexRow()+list.map(p=>spotRow(p)).join('')+'</div>';
}
function regions(){
 return head('地区','选择地区后自动调整视野')+
  '<div class="list">'+areaRow('earth')+atlasShelf()+'</div>'+rowGroup('政区与族群',['yucatan','heartlands'].map(areaRow).join(''))+
  rowGroup('黄河与漕运',canalEntry()+areaRow('huanghuai'))+
  rowGroup('北美水系',['mississippi','greatlakes','stMarys','mackinac','detroit','lawrence'].map(areaRow).join(''))+
  rowGroup('中美洲',Object.keys(areas).slice(0,12).concat('salinas').map(areaRow).join(''))+
  rowGroup('太平洋两岸',Object.keys(areas).slice(12,19).map(areaRow).join(''))+
  rowGroup('加勒比、大西洋与世界',Object.keys(areas).slice(19,23).map(areaRow).join(''))+
  rowGroup('北方沿岸与极地',Object.keys(areas).slice(23,31).map(areaRow).join(''));
}
function sw(k,n,iconName,color=null,off=false,checked=L[k]){
 return '<button role="switch" class="switch" data-switch="'+k+'" aria-checked="'+!!checked+'" '+(off?'disabled':'')+'>'+
  (color?'<span class="swatches" style="background:'+color+'"></span>':icon(iconName))+'<span class="grow">'+n+'</span><i></i></button>';
}
function waterKey(){
 if(!depthEnabled())return '';
 return '<div class="depthKey"><b>海洋与北美五大湖 · 水深（米）</b><div class="seaRamp"></div>'+
  '<div class="depthScale"><span>0</span><span>100</span><span>400</span><span>1,000</span><span>4,000</span><span>9,000+</span></div>'+
  '<small>海洋和北美五大湖共用米制色阶。洞庭湖、鄱阳湖颜色越深，观测到水面的次数占比越高。其余湖泊只比较湖内深浅。浅蓝河线的粗细区分主支流。</small>'+
  '<div>'+action('soundings','target','查海拔与水深','soft')+
  '<button class="smallAction" data-area="greatlakes">五大湖</button><button class="smallAction" data-area="mississippi">密西西比河</button></div></div>';
}
function runoffOption(v){
 if(!L.runoff&&(v.z<5||v.s>merc(20.55)||v.n<merc(19.1)||!copies(v,-90.1,-88.4,0).length))return '';
 return sw('runoff','尤卡坦洼地 · 推测汇流线','waves')+
  '<p class="muted runoffNote">蓝绿虚线标出水可能流向洼地的路径，未证实常年有水。放大至 8 级后逐步显示。</p>';
}
function layersHTML(){
 const sat=L.base==='satellite';
 const toggles=rowGroup('地形与水系',
  sw('bathymetry',sat?'水深设色 · 卫星模式不可用':'水深设色','waves',null,sat,depthEnabled())+waterKey()+sw('contours','等高线 · 放大至山区查看','mountain')+
  sw('streams','河流与支流','waves')+runoffOption(screenCamera())+(L.streams&&nearSalt(screenCamera())?panKey():'')+sw('waters','湖泊水面','island'))+
  rowGroup('地名与标记',sw('names','小说地名与标记','pin')+sw('more','增加地名密度','text',null,!L.names)+sw('region','区域与山海名称','globe')+
  sw('landmarks','山川与岛屿 · 可点击查资料','waves')+sw('ming','明代府州与卫所地望','book'))+
  rowGroup('历史与现代', (nearHuang(screenCamera())?row('data-open="huang"','waves','黄淮水系与漕运',eraTitles[waterEra()]+' · 阅读图例','ocean'):'')+sw('modern','现代地理对照','city',null,sat,modern())+sw('ancient','墨西哥谷地古湖 · 1519','history',null,modern()||!L.waters,ancient())+
  sw('dikes','岛城堤道与防洪堤','route',null,!ancient(),ancient()&&L.dikes)+sw('county','早期规划县道','route')+sw('grades','后期分级道路','route')+roadEntry()+sw('roads','其他小说陆路示意','map'));
 return head('图层','地图中心 · '+sourceAt(cam.x,latOf(cam.y)))+
 '<div class="bases">'+[['terrain','地形'],['plain','简洁'],['satellite','卫星 · 在线']].map(([k,t])=>'<button class="base" data-base="'+k+'" aria-pressed="'+(k===L.base)+'"><canvas data-preview="'+k+'" width="194" height="112"></canvas>'+t+'</button>').join('')+'</div>'+
 '<div class="inside"><button class="switch" role="switch" data-base="'+(L.base==='online'?'terrain':'online')+'" aria-checked="'+(L.base==='online')+'">'+icon('mountain')+'<span class="grow">在线高程地形 · Mapterhorn</span><i></i></button>'+
 '<p class="muted">'+(webEdition?'基础地图按视野从本站加载。':'基础地图已内嵌。')+'仅在线图层会向 Mapterhorn 请求当前区域的图块。卫星影像采用现代地理，缺图处回退到基础地形。</p></div>'+
 '<div class="list">'+areaRow('earth')+sw('steady','平移时保持中心比例尺','ruler')+'</div>'+layerThemes()+toggles+'<div class="group divider">其他区域概览</div><div class="list">'+
 Object.entries(zones).map(([k,[n,col]])=>sw(k,n,'',col)).join('')+'</div>'+
 '<div class="inside"><p class="muted">色块概括主要活动区，边界仅供阅读定位。现代对照显示今地名、部分行政界线及现代水面。</p></div>';
}
function shareHTML(){
 const saved=readLocal(),chapter=readingNumber();
 return head('保存与导出',webEdition?'按需加载地图 · 阅读进度只保存在本机':D.coreOnly?'轻量离线 · 墨西哥中部保留近景地形':'离线地图 · 阅读进度只保存在本机')+
 '<div class="inset stack"><h2>当前视角</h2><p class="fileInfo">'+coords([cam.x,latOf(cam.y)])+' · 缩放 '+fix(cam.z)+
 (measure&&taps.length?'<br>测距 · '+taps.length+' 点'+(measureKeys()?' · 链接含测点':' · 自选点仅随进度保存'):'')+
 (chapter?'<br>本章线索 · 第 '+chapter+' 章':'')+
 (rid<0?'':'<br>'+esc(routes[rid].title)+' · '+(leg<0?'全览':'第 '+(leg+1)+' 站'))+(figure?'<br>导览 · '+esc(figure.title)+(figure.regional?' · '+esc(figure.compareViews.find(t=>t[0]===figure.compare)[1]):''):landmark?'<br>查看中 · '+esc(landmark.name):inspected?'<br>查看中 · '+esc(inspected.title):selected>=0?'<br>查看中 · '+esc(P[selected].t):'')+'</p>'+
 action('copyLink','copy','复制当前地图链接','action wide')+
 '<input id="manualLink" aria-label="复制地图链接" readonly hidden><p class="muted">链接保留视野、章号、地点、站次及导览等信息。搜索原文和书签不写进链接。</p>'+
 action('save','save','保存到此浏览器','soft wide')+(saved?action('restore','history',saved.fromEdition?'恢复第 '+saved.fromEdition+' 章版的进度':Number.isInteger(saved.chapter)?'恢复第 '+saved.chapter+' 章的进度':'恢复上次保存的视角','soft wide'):'')+
 '<p class="muted">清除浏览器数据可能丢失进度。也可下载带进度的地图，在另一台设备上继续。</p></div>'+
 '<div class="inset stack divider"><h2>下载独立地图</h2><p class="intro">包含当前版本离线地形、图层设置、所选路线和站次。再次打开时自动暂停播放并关闭联网图层。</p>'+
 (webEdition?'<p class="muted">下载时需要联网获取全部图块。手机阅读可直接使用 <a class="mapOpen" href="'+readerURL+'">网页版</a>。也可从 <a class="mapOpen" href="https://github.com/Ekko82/aztec-immortal-map/releases/latest/download/aztec-immortal-map.html">下载完整离线地图</a>，或选 <a class="mapOpen" href="https://github.com/Ekko82/aztec-immortal-map/releases/latest/download/aztec-immortal-map-lite.html">轻量离线地图</a>（墨西哥中部保留精细地形，其他地区为概览）。这两个文件都从初始视角打开。</p>':'')+
 action('html','download','下载带进度的 HTML','soft wide')+
 '<h2 style="margin-top:9px">导出当前地图</h2><p class="intro">重新绘制地形和文字，保留路线、测距线和距离，隐藏浮动面板。</p>'+
 '<div class="line">'+action('png','photo',D.mesh&&compact()?'长边 2048 px':'长边 4096 px','soft grow')+action('bigpng','photo',D.mesh&&compact()?'长边 4096 px':'长边 6144 px','soft grow')+'</div><p id="busy" class="muted" aria-live="polite"></p></div>'/*@site*/+(webEdition?overviewHTML():'')/*@end*/;
}
function htmlFor(which){
 switch(which){
  case 'menu':return menuHTML();
  case 'measurement':return measureDetails();
  case 'bookmarks':return bookmarkList();
  case 'landmark':return landmarkHTML();
  case 'landmarks':return landmarkIndex();
  case 'routes':return routeList();
  case 'records':return historyShelf();
  case 'ming':return mingArticle();
  case 'huang':return basinArticle();
  case 'pans':return highlandGuide();
  case 'figures':return figureDirectory();
  case 'figure':return figureArticle();
  case 'regions':return regions();
  case 'territories':return themeHTML();
  case 'district':return districtHTML();
  case 'summits':return summitList();
  case 'itinerary':{
   const r=routes[rid];
   return head(r.title,r.pts.length+' 站 · 点击查看本站剧情')+
    '<div class="inset"><p class="intro">'+esc(r.desc)+'</p>'+guideNote(r)+'</div><div class="list divider journeyList">'+
    r.pts.map((id,i)=>{
     const p=P[id],e=r.episodes?.[i];
     return '<button class="item '+(i>r.turn?'returnVisit ':'')+(leg===i?'activeRow':'')+'" data-leg="'+i+'"><span class="badgeNo">'+(i+1)+'</span><span><b>'+esc(visitName(r,i))+(e?'<em class="visitLabel">'+visitTitle(r,i)+'</em>':'')+
       '</b><small>'+esc(e?(e[0]?'第 '+e[0]+' 章':visitSource(r,i))+' · '+e[1]:p.n?'第 '+p.n+' 章':p.v)+'</small></span>'+icon('right')+'</button>';
    }).join('')+'</div>';
  }
  case 'layers':return layersHTML();
  case 'catalog':return catalog();
  case 'terms':return termCatalog();
  case 'chapters':return head('章节线索',indexedChapters.length+' 章有记录 · 新近章名只作背景')+
   '<div class="inset stack"><h3>按章查找</h3><div class="wrap">'+
   [...new Set([recentChapter,245,835,1439,1461,1475,1559,D.version])].filter(Boolean).map(n=>chip('第 '+n+' 章','data-chapter="'+n+'"')).join('')+
   '</div><small>也可以直接在搜索框输入章号。点前后章号，依次翻到有记录的章节。</small></div>'+
   D.clues.slice().reverse().map(c=>clueBox(c)).join('');
  case 'about':return aboutHTML();
  case 'search':return results();
  case 'share':return shareHTML();
  case 'related':{
   const ids=routes.map((r,i)=>r.pts.includes(selected)?i:-1).filter(n=>n>=0);
   return head('经过'+P[selected].t+'的路线',ids.length+' 条 · 选中后从此处继续')+'<div class="list">'+ids.map(i=>{
    const r=routes[i];
    return r.episodes?r.pts.map((id,j)=>id===selected?visitLink(r,i,j):'').join(''):routeRow(i);
   }).join('')+'</div>';
  }
 }
 return '';
}
// The share sheet temporarily covers a search. Never persist its raw text.
let sharedSearch=null;
function readingNumber(){
 if(measure)return 0;
 if(pane==='share')return sharedSearch?.chapter||0;
 if(pane!=='search')return 0;
 const n=chapterNumber(input.value);
 return n>0&&n<=D.version?n:0;
}
function panel(which,keep=false){
 cancelTap();
 if(dismissOnNavigation)toast('');
 if(which!=='share')sharedSearch=null;
 else if(pane==='search')sharedSearch={chapter:readingNumber(),scroll:drawer.scrollTop};
 const old=keep?drawer.scrollTop:0;
 if(mingActive&&which!=='ming'&&which!=='share'){mingActive='';invalidate(2)}
 if(figure&&which!=='figure'&&which!=='share'){figure=null;invalidate()}
 if(which!=='district'&&which!=='share'&&inspected){inspected=null;inspectedAt=null;invalidate()}
 if(which!=='landmark'&&which!=='share'&&landmark){
  if(landmark.modern&&$('toast').textContent===temporaryModern)toast('');
  landmark=reach=landmarkOrigin=null;invalidate();
 }
 if(which){pause();endDepth(false)}
 pane=which;drawer.hidden=!which;drawer.dataset.pane=which;
 $('meter').hidden=!measure||!!pane;
 drawer.innerHTML=htmlFor(which);drawer.scrollTop=old;
 for(const button of all('[data-open]',atlas))button.setAttribute('aria-pressed',button.dataset.open===which);
 if(which==='layers')drawPreviews();
 if(which==='figure'&&figure.road!=null)roadNote(figure.road);
 if(which==='itinerary')drawer.querySelector('.activeRow')?.scrollIntoView({block:'center'});
 renderCard();
 showWaterYears(screenCamera());
 if(rid>=0)invalidate(2);
}
const closePanel=()=>panel('');
function dismissPanel(){
 if(pane==='share'&&sharedSearch){
  const {scroll}=sharedSearch;
  panel('search');drawer.scrollTop=scroll;return;
 }
 panel(pane==='share'?(mingActive?'ming':figure?'figure':inspected?'district':landmark?'landmark':''):'');
}
function search(str){
 input.value=str;$('erase').hidden=!str;searchLimit=40;clueLimit=cluePage;
 panel('search');
}

function summitNote(p){
 const m=p.summit;
 return '<div class="peakNote"><div><b>现代对应</b><span>'+esc(m.modern)+'<small>'+esc(m.en)+'</small></span></div>'+
  '<div><b>山名备注</b><span>'+esc(m.origin)+'</span></div></div>';
}
// Lake outlines are interpretive. Changing the water layer must not move
// the reader, advance a route or silently move a historical pin.
const valleySite=id=>!!P[id]?.ancient||(id>=171&&id<=175)||[36,95,375].includes(id);
const lakeSite=id=>[35,39,73,163,164,166,167,13,79,357,358,359,360,361,362,364,365,366,367,368].includes(id);
function setLakeWater(now){
 if(!now&&L.base==='satellite')L.base='terrain';
 L.waters=true;L.modern=now;
}
function setValleyWater(now){
 setLakeWater(now);
 if(!now)L.ancient=L.dikes=true;
}
function valleyCard(id){
 if(lakeSite(id)){
  const now=modern(),novel=[13,79,166,167,368].includes(id);
  const label=!L.waters?'湖泊水面已关闭':now?(id===167?'英菲耶尼略水库 · 2021':'2021 年 · 常年水面'):novel?'小说方位 · 古岸待考':'高水位 · 湖岸推绘';
  const text=!L.waters?'显示水面':!now?'对照今貌':novel?'回到小说图':'看高水位';
  return '<div class="valleyCard"><span>'+label+'</span>'+action('valleyWater','layers',text,'soft')+'</div>';
 }
 if(!valleySite(id))return '';
 const old=ancient();
 const caption=old?'约 1519 年 · 湖岸推绘':modern()?'现代地表 · 古址示意':'古湖水面已关闭';
 return '<div class="valleyCard"><span>'+caption+'</span>'+
   action('valleyWater','layers',old?'对照今貌':'看古湖与堤道','soft')+'</div>';
}
function compareValley(){
 const scroll=travel.scrollTop;
 if(lakeSite(selected))setLakeWater(L.waters?!modern():modern());
 else if(valleySite(selected))setValleyWater(ancient());
 else return;
 toast('');renderCard();travel.scrollTop=scroll;invalidate();
}
function spotHTML(id,small=false){
 const p=P[id], [kind]=placeKind(p);
 const approx=p.historic||/推|水域|图示/.test(p.basis), record=/历史地标|史料参照|地理参照|当代参照/.test(p.basis);
 const rcount=routes.filter(r=>r.pts.includes(id)).length;
 const clues=D.clues.filter(q=>q[4].includes(id));
 const episode=small&&routes[rid]?.episodes?.[leg];
 const examples=!p.n&&D.mentions[id]?.split(',');
 const chapter=p.historic?'仅供地理对照，未注明人物到访':p.n?'第 '+chapterLinks(p.n)+' 章':examples?
   '书中提及 · 第 '+chapterLinks(examples.slice(0,4).join('、'))+' 章'+(examples.length>4?'等':''):
   p.referenceChapter?'区域对照 · 第 '+chapterLinks(p.referenceChapter)+' 章':
   p.basis?.startsWith('作者图示')?'见图，章次待核':'地理参照 · 暂无可核实章号';
 const additional=p.aliases||p.geoid||p.source||clues.length;
 const caption=episode?routes[rid].stopNames?.[id]:trailViews.at(-1)?.figure?.names?.[id];
 return '<article class="spot'+(!p.n&&!rcount?' contextPoint':'')+'" data-place="'+id+'">'+
  (episode?'<div class="episode"><b>'+icon('book')+' <span>'+esc(visitCaption(routes[rid],leg))+' · '+(episode[0]?'第 '+chapterLinks(episode[0])+' 章':visitSource(routes[rid],leg))+'</span></b>'+esc(episode[1])+'</div>':'')+
  placeHeader(p,small)+
  (p.summit?summitNote(p):!modern()&&!p.modern&&!caption?'':'<div class="subtitle">'+(caption&&caption!==p.t&&!subtitle(p).includes(caption)?'图中称「'+esc(caption)+'」 · ':'')+esc(subtitle(p))+'</div>')+
  '<div class="signal"><span class="tag '+(record?'fact':approx?'estimate':'')+'">'+esc(p.basis)+'</span>'+(p.seat?'<span class="tag capital">'+esc(p.seat)+'</span>':'')+'<span class="tag">'+esc(p.group)+'</span>'+
  (p.counterpart!=null?'<button class="soft smallAction" data-spot="'+p.counterpart+'">'+icon('target')+'看'+esc(storyTitle(P[p.counterpart]))+'</button>':'')+
  '</div>'+
  valleyCard(id)+encounterLink(id)+(p.historic?'':'<p>'+esc(p.info)+'</p>')+'<div class="chapters">'+icon('book')+' <span>'+chapter+'</span></div>'+
  '<div class="actions">'+(hasHistory(id)?'<button class="soft smallAction histJump" data-chron="'+id+'">'+icon('book')+'看史料</button>':'')+(rcount?action('related','route','相关路线 · '+rcount):'')+
  (p.summit||[23,201,202,203,204].includes(id)?mountainLink:'')+
  (id===418?'<button class="soft smallAction" data-area="mississippi">看河口与海湾</button>':'')+
  (L.base==='satellite'?'':L.waters&&id>=188&&id<=192?action('probePlace','waves','查湖深','soft'):
   !modern()&&L.waters&&[820,825,845].includes(id)?action('probePlace','waves',id===845?'看岛屿':'看水系','soft'):
   L.waters&&p.shoreFrame&&(modern()||id<=165)?action('probePlace','waves',p.modernSample?'看水库深浅':'看相对深浅','soft'):
   finestMesh(...p.co)?.size<=1?action('probePlace','target','查地形','soft'):'')+
  action('fromHere','ruler','从这里测距','soft')+'</div>'+plateauGuide(id)+canalPlace(id)+cityPlaces(p)+historyNotes(id)+modernReference(p)+contextPlaces(id)+
  horseLink(p.t)+mentionChapters(id)+relatedNames(id)+placeRoads(id)+localGeography(p)+pointFigures(id)+nearbyPlaces(id)+
  (additional?'<details class="details"><summary>地名、参照与章节线索</summary>'+
  (p.aliases?'<b>别名与检索词</b>　'+esc(p.aliases)+'<br>':'')+'<b>类别</b>　'+kind+'<br>'+
  (p.summit?'<b>位置来源</b>　'+ext(p.summit.source,p.summit.credit)+'<br>':'')+
  (id===163?'<b>湖水资料</b>　'+ext('https://www.usgs.gov/publications/springs-lake-patzcuaro-chemistry-salt-balance-and-implications-water-balance-lake','泉水与地下排水')+' · '+ext('https://www.scielo.org.mx/pdf/bsgm/v69n2/1405-3322-bsgm-69-02-313-sa3-supl.pdf#page=18','湖水分类')+'<br>':'')+
  (id===40?'<b>古城定位</b>　'+ext('https://whc.unesco.org/en/list/414/maps/','联合国教科文组织 · 古城登记点')+'<br>':'')+
  (p.source?'<b>地理依据</b>　'+ext(p.source,p.credit||'地理参照')+'<br>':'')+
  (p.geoid?'<b>今地查考</b>　'+ext('https://www.geonames.org/'+p.geoid, p.ref+' · GeoNames')+'<br>':'')+
  (p.ref&&!p.geoid?'<b>地名参照</b>　'+esc(p.ref)+'<br>':'')+
  '<b>图钉位置</b>　'+coords(p.co,approx?2:4)+(approx?'（仅作定位）':'')+'<br>'+
  '<b>周边地形</b>　'+esc(sourceAt(...p.co,false))+
  clues.slice().reverse().map(q=>'<div style="margin-top:7px"><b>第 '+q[0]+(q[1]!==q[0]?'–'+q[1]:'')+' 章 · '+esc(q[5])+'</b><br>'+esc(q[3])+'</div>').join('')+'</details>':'')+
  '</article>';
}
function routeTools(){
 const route=routes[rid],ids=route.pts, id=ids[leg], total=ids.length;
 const other=!atVisit()&&(selected>=0||leg>=0&&!overview);
 const buttons=ico('route','切换路线','data-open="routes"')+ico('up','收起行程','data-do="min"')+ico('close','关闭路线高亮','data-do="endRoute"');
 if(minimized){
  const short=(leg>=0?(leg+1)+' / '+total+' · '+P[id].t:route.title);
  return '<div class="routeMin">'+action('expand','route',esc(short),'grow blue')+
    ico('target','回到行程','data-do="resume"')+ico('close','关闭路线高亮','data-do="endRoute"')+'</div>';
 }
 const options=ids.map((p,i)=>'<option value="'+i+'" '+(leg===i?'selected':'')+'>'+pad2(i+1)+'　'+esc(visitCaption(route,i))+'</option>').join('');
 const meter=leg===-1?'全程 '+total+' 站':'第 '+(leg+1)+' / '+total+' 站';
 const spur=D.aux.some(r=>r.g===rid);
 const spreadNumbers=numberMode!=='auto';
 const toggle=overview&&total>=18?'<button class="badgeMode" data-do="badges" hidden title="相邻站号可以合并，点范围放大查看" aria-pressed="'+spreadNumbers+'">'+(spreadNumbers?'合并站号':'展开站号')+'</button>':'';
 return '<div class="routeTop"><div class="line between"><div class="grow"><div class="routeMeta"><button class="suptitle stopsLink" data-open="itinerary" title="查看全部站点与章节">'+icon('route')+' '+meter+(route.mapGuide?' · 图文对照':route.plan?' · 拟议':'')+' · 站点表 '+icon('chevron')+'</button>'+toggle+'</div><h1>'+esc(route.title)+'</h1></div><div class="right">'+buttons+'</div></div></div>'+
  '<div class="routeBody"><div class="line"><div class="selectWrap"><select id="steps" aria-label="指定站点"><option value="-1" '+(leg<0?'selected':'')+' disabled>选择起点或站次</option>'+options+'</select>'+icon('chevron')+'</div>'+
  ico('left','上一站','data-do="prev" '+(leg<=0?'disabled':''))+ico('right','下一站','data-do="next" '+(leg>=total-1?'disabled':''))+'</div>'+
  '<div class="progress"><div style="width:'+((leg+1)/total*100)+'%"></div></div>'+
  '<div class="line routeActions">'+(other||overview&&leg>=0?action('resume','target','继续行程','action'):leg<0?action('next','pin','到起点','action'):action('overview','full','全览','soft'))+
  (leg<0||other||overview&&leg>=0?action('overview','full','全览','soft'):'')+
  action('togglePlay',playing?'pause':'play',playing?'暂停':'自动播放','soft')+
  (spur&&leg>=0&&!overview&&!other||spur&&leg===-1&&!other?action('spur','route','支线','', 'aria-pressed="'+L.spur+'"'):'')+'</div>'+
  (!other&&(leg<0||overview)&&route.turn!=null?'<div class="voyageKey"><span>去程</span><span>返航</span><small class="visitHint">同一地点按到访顺序编号</small><small class="rangeHint">点站号范围放大查看</small></div>':'')+
  (rid===wolfVoyage?'<div class="routeFields"><button data-wolf="layers" aria-pressed="'+L.clans+'">'+icon('layers')+(L.clans?'隐藏小说势力':'显示小说势力')+'</button><button data-open="territories">对照政区与族群'+icon('right')+'</button></div>':'')+
  (rid===wolfVoyage&&L.clans&&(leg<0||overview)?themeLegend('clans',true):'')+
  (route.mapGuide&&(leg<0||overview)?'<div class="journeyModes"><span>陆路</span><span>水路</span><span>图外推演</span><button data-figure="'+route.mapGuide+'">对照图集'+icon('right')+'</button></div>':'')+
  (leg<0||overview?'<p class="intro">'+esc(route.desc)+'</p>':'')+'</div>';
}
function renderCard(){
 travel.hidden=!!pane||measure||soundings||rid<0&&selected<0;
 if(!travel.hidden){
  const withStation=atVisit();
  travel.innerHTML=grip()+(rid>=0?routeTools():'')+
    (selected<0?'':!minimized?spotHTML(selected,withStation):rid<0?briefPlace(P[selected]):'');
  travel.scrollTop=0;
 }
 markHeight();showPanLegend(screenCamera());
}
let timer=0;
function pause(){
 clearTimeout(timer);playing=false;
}
function autoplay(){
 if(playing){pause();renderCard();return}
 if(rid<0)return;
 playing=true;
 if(leg===-1||leg===routes[rid].pts.length-1)moveToStation(0,true);
 else if(!atVisit()||overview)moveToStation(leg,true);
 else moveToStation(leg+1,true);
}
function clearSearch(){input.value='';$('erase').hidden=true;input.blur()}
function showSpot(id,browse=false){
 if(!P[id])return;
 const r=routes[rid],ch=pane==='search'?chapterNumber(input.value):-1;
 const calls=ch>0&&r?.episodes?r.pts.flatMap((p,j)=>p===id&&chapterHit(r.episodes[j][0],ch)?[j]:[]):[];
 // A return to a port can be months after the outward visit. Resolve a
 // chapter-specific place against the active trip before using proximity.
 const seq=browse?-1:ch>0&&r?.episodes?visitIndex(r,id,leg,calls):visitIndex(r,id);
 if(seq>=0){moveToStation(seq);return}
 rememberPlace(id);pause();finishMeasure(false);selected=id;
 // A place bookmark or an unrelated chapter can refer to the current
 // port without referring to the same visit.
 placeOnly=rid>=0&&leg>=0&&routes[rid].pts[leg]===id;
 minimized=false;
 clearSearch();closePanel();focus(id);
}
function selectRoute(index,at=-1){
 if(!routes[index])return;
 trailViews.length=0;pause();finishMeasure(false);clearSearch();
 const same=index===rid;
 rid=index;if(!same)leg=-1;
 if(!same||numberMode==='section')numberMode='auto';
 minimized=false;retryTracks();
 if(at>=0){moveToStation(at);return}
 selected=-1;overview=true;closePanel();fitRoute(routes[rid]);invalidate(2);
}
function advance(delta,auto=false){
 if(rid>=0)moveToStation(leg+delta,auto);
}
function moveToStation(n,auto=false){
 if(!routes[rid]||n<0||n>=routes[rid].pts.length)return;
 trailViews.length=0;if(!auto){pause();retryTracks()}
 placeOnly=false;leg=n;selected=routes[rid].pts[n];overview=false;minimized=false;
 if(auto&&n===routes[rid].pts.length-1)pause();
 finishMeasure(false);clearSearch();closePanel();focus(selected);invalidate(2);
 if(auto&&playing)timer=setTimeout(()=>advance(1,true),routes[rid].episodes?8000:4900);
}
function routeOverview(){
 if(rid<0)return;
 if(numberMode==='section')numberMode='auto';
 trailViews.length=0;pause();selected=-1;overview=true;minimized=false;finishMeasure(false);closePanel();
 fitRoute(routes[rid]);invalidate(2);
}
function resume(){
 if(rid<0)return;
 if(leg<0)routeOverview();else moveToStation(leg);
}
function endRoute(){
 trailViews.length=0;pause();stopMotion();
 if(atVisit())selected=-1;
 placeOnly=false;
 rid=leg=-1;minimized=overview=false;numberMode='auto';
 closePanel();invalidate();
}
function jump(key){
 if(key==='earth'){showEarth();return}
 if(key==='huanghuai'){basinJump('all');return}
 if(!Object.prototype.hasOwnProperty.call(areas,key))return;
 if(key==='yucatan'&&!thematicLayers()){L.clans=true;districtTopic='clans'}
 if(key==='heartlands'){L.peoples=true;districtTopic='peoples'}
 if(key==='valley'||key==='capital'){setValleyWater(false);if(key==='valley')L.streams=true;invalidate()}
 if(key==='valley')toast('箭头示意来水方向 · 盆地没有天然地表出水口');
 if(key==='dike'&&(!ancient()||!L.dikes)){
  setValleyWater(false);
  toast('已显示古湖水面与堤道');invalidate();
 }
 trailViews.length=0;pause();finishMeasure(false);selected=-1;minimized=rid>=0;clearSearch();closePanel();region(key);invalidate(2);
}
function unselect(){
 trailViews.length=0;minimized=false;
 if(rid>=0&&leg>=0)resume();
 else{selected=-1;renderCard();invalidate(2)}
}
const areaChips=all('.top [data-area]');
// The last terrain worker can finish without redrawing any labels.
function updateSources(v){
 const source=sourceAt(v.x,latOf(v.y)),title=source+' · 点击查看来源和图例';
 if($('attribution').title!==title)$('attribution').title=title;
 if(pane==='layers'){
  const node=drawer.querySelector('.panelTop small'),value='地图中心 · '+source;
  if(node&&node.textContent!==value)node.textContent=value;
 }
 if(pane==='about'){
  const node=$('centerTerrain'),value=coords([v.x,latOf(v.y)])+' · '+source;
  if(node&&node.textContent!==value)node.textContent=value;
 }
}
function footText(id,value){
 const node=$(id);
 if(node.textContent!==value)node.textContent=value;
}
function updateFoot(v){
 showWaterYears(v);showPanLegend(v);
 const margin=(v.h-v.k*360)/2;
 const links=$('worldGuide');
 $('earthPill').hidden=v.z>5||!!pane||quiet||rid>=0||selected>=0||soundings||measure;
 links.hidden=margin<174||quiet||!!pane||rid>=0||selected>=0||soundings||measure||v.z>1.55;
 if(!links.hidden)links.style.setProperty('--margin',Math.round(margin)+'px');
 const lat=latOf(v.y),q=pointerXY&&inProjection(v,pointerXY[1])?geoAt(v,...pointerXY):[wrap(v.x),lat];
 const keyButton=document.querySelector('.geographyChip');
 keyButton.classList.toggle('themed',thematicLayers());
 for(const button of areaChips){
  const name=button.dataset.area,[,x,y]=areas[name];
  const within=name==='maya'?v.z>=5.94&&v.x>=-92.6&&v.x<=-86.5&&lat>15&&lat<22.2:
    v.z>8.25&&distance([v.x,lat],[x,y])<({capital:51,delta:33,kingdom:70}[name]||18);
  if(button.classList.contains('here')!==within)button.classList.toggle('here',within);
 }
 lastPos=q;footText('coord',coords(q));
 const [w,str]=getScale(v,compact()?77:113);
 $('bar').classList.toggle('steady',L.steady);
 $('bar').style.width=w+'px';footText('scaleText',str);
 footText('attribution',compact()?(D.coreOnly?'轻量离线':'地图数据'):'地图数据 · '+(L.base==='satellite'?'卫星对照':modern()?'现代对照':L.base==='plain'?'简洁地图':'历史地形'));
 $('onlineCredit').hidden=!['online','satellite'].includes(L.base);
 $('plus').disabled=v.z>=15.49;$('minus').disabled=v.z<=minimumZoom()+.01;
}
