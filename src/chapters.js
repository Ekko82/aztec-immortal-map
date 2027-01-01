// The chapter index has three kinds of evidence. Only a stop's own chapter
// field can associate it with a particular visit. A route's range cannot.
const chapterSites=(()=>{
 const refs=new Map();
 function add(a,b,ids){
  for(let n=a;n<=Math.min(b,D.version);n++){
   if(!ids.length)continue;
   if(!refs.has(n))refs.set(n,new Set());
   for(const i of ids)refs.get(n).add(i);
  }
 }
 for(const [a,b,,,ids] of D.clues)add(a,b,ids);
 pSearch.forEach((p,i)=>{for(const [a,b=a] of p.chapters)add(a,b,[i])});
 for(const r of routes)r.episodes?.forEach(([ch],j)=>{
  for(const [a,b=a] of spans(ch))add(a,b,[r.pts[j]]);
 });
 // Hand-checked scenes and station records set the initial frame.
 // Incidental mentions can fill a blank chapter without forcing every
 // passing comparison on other continents into the same camera.
 for(const [n,ids]of mentioned)if(!refs.has(n))refs.set(n,ids);
 return refs;
})();
// A comparison or a message from overseas can otherwise pull the
// chapter map to another continent. Keep every mention in the article.
const chapterFrames=new Map();
for(const [a,b,ids,context] of D.reading.frames){
 for(let n=a;n<=b;n++)chapterFrames.set(n,{ids,context});
}
function mappedSites(n){
 const list=chapterFrames.get(n)?.ids||chapterSites.get(n)||[];
 return [...list].filter(visibleSite);
}
function chapterGuide(id){
 const match=/^chapter-([1-9]\d{0,4})(?:-([12]))?$/.exec(id);
 if(!match)return;
 const n=+match[1],part=match[2]?+match[2]-1:-1;
 if(part>=0){
  const entry=D.reading.parts[n]?.[part];if(!entry)return;
  // Do not mix references from two stories that share one chapter number.
  const partSites=entry[1].filter(i=>Number.isInteger(i)&&visibleSite(i));
  const [primary,partNote]=D.reading.partFocus[n+'-'+(part+1)]||[partSites];
  const points=primary.filter(visibleSite);
  const terms=entry[1].filter(i=>gazetteer.has(i));
  return {id,readingChapter:n,title:'第 '+n+' 章 · '+entry[0],points,clues:[],part,terms,partSites,partNote};
 }
 if(!chapterSites.has(n)&&!chapterFrames.has(n))return;
 const points=mappedSites(n);
 if(!points.length)return;
 const clues=D.clues.filter(([a,b])=>a<=n&&n<=b);
 const frame=chapterFrames.get(n),context=frame?.context;
 // Reuse the regional tabs so comparisons never become station visits.
 const compareViews=D.reading.scenes[n]?.map(([label,note,ids],i)=>
  [i?'scene'+(i+1):'base',label,note,ids?.filter(visibleSite)]).filter(v=>!v[3]||v[3].length);
 const title='第 '+n+' 章 · '+(compareViews?'分场对读':context?'方位参照':frame?'场景对照':'地点对照');
 return {id,readingChapter:n,title,points,clues,part:-1,context,compareViews,regional:!!compareViews};
}
function chapterArticle(f){
 const n=f.readingChapter,nearby=i=>mappedSites(i).length>0;
 const prev=indexedChapters.findLast(i=>i<n&&nearby(i)),next=indexedChapters.find(i=>i>n&&nearby(i));
 const go=(i,dir,title)=>ico(dir,title+(i?' · 第 '+i+' 章':''),i?'data-chapter-map="'+i+'"':'disabled');
 const vocabulary=f.terms||[...new Set([...(termChapters.get(n)||[]),...f.clues.flatMap(c=>c[7]||[])])];
 const all=f.partSites||[...new Set([...(chapterSites.get(n)||[]),...(mentioned.get(n)||[])])];
 const related=all.filter(i=>!f.points.includes(i));
 const horseStep=horseScenes.findIndex(scene=>spans(scene[1]).some(([a,b=a])=>n>=a&&n<=b));
 const horse=horseStep<0?'':chip('对读 · 祖瓦罗买马','data-figure="horses-'+(horseStep+1)+'"');
 const scene=f.compareViews?.find(v=>v[0]===f.compare);
 const notes=f.clues.map(q=>'<p><b>'+esc(q[2])+'</b><br>'+esc(q[3])+'</p>').join('');
 return '<div class="guideHeader chapterHead">'+head(f.title,scene?'切换场景查看对应地点':f.context?'金圈标出参照地点，现场位置待考':f.points.length+' 处关联地点 · 金圈标出方位',bookmarkButton(chapterMark(f)))+
  '<div class="figDetail"><div class="figNav"><button data-chapter="'+n+'">'+icon('book')+'本章线索</button>'+
  '<button data-fitfig="1">'+icon('target')+'全览</button>'+go(prev,'left','上一张章节地图')+go(next,'right','下一张章节地图')+'</div>'+figureTabs(f)+'</div></div>'+
  '<article class="fieldDetail figDetail">'+chapterParts(n,f.part)+
  (scene||f.partNote?'<div class="compareNote" aria-live="polite">'+esc(f.partNote||scene[2])+'</div>':'')+
  (chapterCaution(n)&&f.part<0?'<p class="chapterNotice">'+esc(chapterCaution(n))+'</p>':'')+
  (f.context===2?'<p class="chapterNotice">故事发生在勘察加。港口只作方位参照，山中营地和西岸河流另见下文。</p>':'')+
  '<div class="wrap figPlaces chapterPoints">'+
  f.points.map(i=>readingSpot(i,n)).join('')+horse+'</div>'+chapterFigures(n)+notes+
  (vocabulary.length?'<h3>按书中叫法查方位</h3><div class="wrap figPlaces">'+vocabulary.map(id=>termChip(gazetteer.get(id),n)).join('')+'</div>':'')+
  (related.length?'<h3>'+(f.part>=0?'本篇还涉及':'本章还涉及')+'</h3><div class="wrap figPlaces chapterAside">'+related.map(i=>readingSpot(i,n)).join('')+'</div>':'')+
  (f.context?'':'<aside class="basisNote">金圈也包括谈话、计划或回忆中提到的地方。具体行程请对照本章的路线站次。</aside>')+
  (rid>=0?'<div class="wrap fieldActions">'+action('resume','route','继续行程','soft')+'</div>':'')+'</article>';
}
function fitChapter(f,instant){
 if(!f.points.length)return;
 if(f.context===2)return fly(aimed(158.55,merc(54.7),compact()?5.58:6.05),instant);
 if(f.points.length>1)return fitLine(f.points.map(i=>P[i].co),instant);
 const p=P[f.points[0]];
 fly(aimed(p.co[0],merc(p.co[1]),Math.min(f.context?8.2:10.5,p.target)-(compact()?.32:0)),instant);
}
