// @name-keys
// @horse-scenes
const detail=el('[data-preview]'),leave=el('[data-return]');
let directory,briefs,openItem=null,decide,transfer;
const places=[],chapterRows=new Map(),stationAliases=new Map();
function indexLocation(row,key,i){
 const name=row.t||row.name,ref=row.v||row.region||row.en;
 const site=key==='P',term=key==='gazetteer';
 const fragment=site?'place='+(i+1):term?'figure='+row.id+(row.prefer?'&compare='+row.prefer:''):'landmark='+row.id;
 const kind={water:'水系',land:'陆地',mountain:'山脉',ice:'冰川'}[row.type];
 const record={key,i,fragment,name,title:periodTitle(row)||row.seat&&row.label||name,ref:site?[row.storySpelling?'括号内为小说名':'',row.seat,row.group].filter(Boolean).join(' · ')||ref:ref,chapter:row.n||row.chapters,
  type:row.mapGuide&&!row.chapters?'见图，章次待核':row.historic?'史料参照':row.basis||kind||row.type,area:row.group,term,unlocated:row.unlocated,
  primary:normalize(name),secondary:normalize(ref),
  aliases:row.aliases.split(/\s+/).filter(Boolean).map(normalize)};
 places.push(record);
 if(site)for(const word of record.aliases){
  if(!stationAliases.has(word))stationAliases.set(word,new Set());
  stationAliases.get(word).add(name);
 }
 if(site||term){
  const hits=directory.mentions[site?i:i+directory.P.length];
  // Use the same union as the full map. Chapter references also cover
  // plans and contextual places with no literal name match.
  for(const [a,b=a] of [...spans(record.chapter),...spans(hits)])for(let n=a;n<=b;n++){
   if(!chapterRows.has(n))chapterRows.set(n,new Set());
   chapterRows.get(n).add(record);
  }
 }
}
function single(k,title,subtitle,action){
 const b=document.createElement('button'),line=document.createElement('small');
 b.type='button';b.textContent=title;line.textContent=subtitle;b.append(line);
 // A record has one stable ID even when a particular tab opens first.
 b.dataset.record=k.split('&',1)[0];b.onclick=action;
 return b;
}
function renderDetail(r){
 const note=briefs?.partFocus[r.piece]?.[1]||r.text||briefs?.[r.key]?.[r.i]?.info||briefs?.[r.key]?.[r.i]?.note;
 el('[data-name]').textContent=r.title||r.name;
 el('[data-kind]').textContent=[r.type,r.area].filter(Boolean).join(' · ');
 el('[data-ref]').textContent=r.ref;
 el('[data-story]').textContent=note||'正在读取地点说明…';
 el('[data-when]').textContent=r.chapter?'第 '+r.chapter+' 章':'';
}
const horseReading={name:'祖瓦罗买马',fragment:'figure=horses',type:'六段对读',chapter:'1461–1569',
   ref:'满泾卫 · 哈儿蛮卫 · 福余卫 · 黑河',
   text:'先听说满泾卫的印信，后来才遇到哈儿蛮卫的阿力。去福余卫找牧群是提议，真正接洽的是黑河边的河边部。'};
function chapterScene(n,compare){
 const scenes=briefs?.scenes[n];
 if(scenes){
  const i=Number(/^scene(\d+)$/.exec(compare)?.[1])-1;
  const [name,text]=scenes[i]||scenes[0];
  const fragment='figure=chapter-'+n+(scenes[i]&&i?'&compare=scene'+(i+1):'');
  return {fragment,name,text,type:'第 '+n+' 章 · 分场对读',ref:'地图中可切换 '+scenes.length+' 个场景'};
 }
 if(!briefs||!n||directory.parts[n])return;
 const found=briefs.clues.filter(([a,b])=>a<=n&&n<=b);
 if(!found.length)return;
 // A title or an unlocated mention is still readable during loading.
 const mapped=found.some(c=>c[4].length);
 const [a,b,title,summary,,kind]=found[0];
 return {fragment:(mapped?'figure=chapter-':'chapter=')+n,name:title,type:'第 '+n+' 章 · '+(mapped?'地图线索':'阅读线索'),
  ref:kind||'章节对照',text:summary+(a===b?'':'\n本条合读第 '+a+'–'+b+' 章。')};
}
function horsePart(fig){
 if(fig==='horses')return horseReading;
 const step=/^horses-([1-6])$/.exec(fig);
 if(!step)return;
 const [name,chapter,text]=horseScenes[step[1]-1];
 return {fragment:'figure='+fig,type:'祖瓦罗买马',ref:'第 '+step[1]+' 段，共 6 段',name,chapter,text};
}
function chapterPart(n,i,title){
 return {name:title,piece:n+'-'+(i+1),type:'第 '+n+' 章',ref:i?'同号后篇':'同号前篇',fragment:'figure=chapter-'+n+'-'+(i+1),
  text:'此章号有两篇。地图载入后会打开所选篇目的场景。'};
}
// A direct link may be useful to read before the first terrain tiles arrive.
// Do not rewrite it or hide the option to look up a different name.
function visitRecord(r,event){
 if(!event)return r;
 const fragment=r.fragment+(event.key==='base'?'':'&compare='+event.key);
 return {...r,fragment,text:event.text,chapter:event.refs,type:r.type+' · '+event.title};
}
function linkedDetail(){
 const q=new URLSearchParams(source.slice(1)),fig=q.get('figure');
 if(['route','district','area'].some(k=>q.has(k)))return;
 const part=/^chapter-(\d+)-([12])$/.exec(fig);
 const title=part&&directory?.parts[part[1]]?.[part[2]-1];
 const key=['figure','landmark','place'].find(k=>q.has(k));
 const number=q.has('chapter')?chapterNumber(q.get('chapter')):Number(/^chapter-(\d+)$/.exec(fig)?.[1]);
 openItem=horsePart(fig)||chapterScene(number,q.get('compare'))||(title?chapterPart(part[1],part[2]-1,title):
  key&&places.find(r=>r.fragment.split('&')[0]===key+'='+q.get(key)));
 if(openItem?.term){
  const record=directory.gazetteer[openItem.i];
  const event=cityView(record,q.get('compare'))||(record.encounters||record.legs)?.find(e=>e.key===q.get('compare'));
  openItem=visitRecord(openItem,event);
 }
 detail.hidden=!openItem;
 if(openItem){leave.hidden=true;renderDetail(openItem)}
}
function selectRecord(r){
 const q=new URLSearchParams(source.slice(1)),target=new URLSearchParams(r.fragment);
 // Keep a shared itinerary and its flags, but centre the new record.
 for(const k of ['route','stop','edition','layers','era','canal','rivers','runoff','grades','county']){
  if(q.has(k))target.set(k,q.get(k));
 }
 if(q.has('route')&&target.has('place'))target.set('placeOnly','1');
 openItem=r;leave.hidden=false;
 history.replaceState(null,'','#'+target);
 start.hidden=lookup.hidden=el('article').hidden=true;
 detail.hidden=false;query.blur();renderDetail(r);
 root.scrollTop=0;leave.focus({preventScroll:true});
}
leave.onclick=()=>{
 history.replaceState(null,'',source||location.pathname+location.search);
 openItem=null;detail.hidden=true;lookup.hidden=false;
 findVisits();query.focus({preventScroll:true});
};
function namedResults(text,n,visits){
 const q=normalize(text),number=n>0;
 let phrase=false,sound=false;
 let results=[];
 if(number){
  const rows=[...(chapterRows.get(n)||[])],hint=chapterHint(text);
  const suggestions=hint&&nameSuggestions(hint,places,directory?.syllables,new Set(rows));
  const focus=hint&&new Set(suggestions.hits);
  sound=suggestions?.sound;
  results=rows.map(r=>[r,focus&&focus.has(r)?-1:0]).sort((a,b)=>a[1]-b[1]);
 }else if(q&&n<0){
  for(const r of places){
   const rank=r.primary===q?0:r.aliases.includes(q)||r.secondary===q?1:r.primary.startsWith(q)?2:r.primary.includes(q)?3:
     q.length>1&&(r.aliases.some(s=>s.includes(q))||r.secondary.includes(q))?4:5;
   if(rank<5)results.push([r,rank]);
  }
  results.sort((a,b)=>a[1]-b[1]);
  if(!results.length&&!visits.length&&directory){
   const suggestions=nameSuggestions(text,places,directory.syllables);
   results=suggestions.hits.map(r=>[r,1]);
   sound=suggestions.sound;phrase=!!results.length;
  }
 }
 const options=n<0?homonyms.get(q):null;
 const choices=options&&results.filter(([r])=>options.has(r.name));
 if(choices?.length>1){
  const order=[...options.keys()];
  const listed=new Set(choices.filter(([r])=>r.term).map(([r])=>directory.gazetteer[r.i].site));
  results=[...choices.sort(([a],[b])=>order.indexOf(a.name)-order.indexOf(b.name)),...results.filter(([r])=>!options.has(r.name)&&!(r.key==='P'&&listed.has(r.i)))];
 }
 const parts=directory?.parts[n],steps=[];
 if(parts)parts.forEach((title,i)=>{
  const r=chapterPart(n,i,title);
  steps.push(single(r.fragment,r.name,r.type+' · '+r.ref,()=>selectRecord(r)));
 });
 const scene=number&&chapterScene(n);
 if(scene)steps.push(single(scene.fragment,scene.name,scene.type,()=>selectRecord(scene)));
 const guide=horseQuery.has(q);
 if(guide||phrase&&q.includes('买马')||directory&&['福余卫','满泾卫','哈儿蛮卫'].includes(q)){
  const r=horseReading;
  steps.push(single(r.fragment,r.name,'卫印、牧群与交易 · 六段对读',()=>selectRecord(r)));
 }
 const cards=(number?results:results.slice(0,18)).map(([r,rank])=>{
  const src=directory?.[r.key]?.[r.i];
  const key=r.term?src?.id:r.key==='P'?r.i:null;
  const match=rank===1&&key!=null&&q!==r.secondary?matchedForm(q,r.name,src.aliases,directory.forms[key]):'';
  const hit=visitRecord(r,encounterFor(src,q,n));
  return single(r.fragment,r.title||r.name,
   options?.get(r.name)||[match,src?.encounters||src?.views||src?.mapGuide&&!r.chapter?hit.type:r.unlocated?'仅有文字':r.term?'查方位':r.type,r.ref,r.chapter&&!number&&!match?'第 '+r.chapter+' 章':''].filter(Boolean).join(' · '),()=>selectRecord(hit));
 });
 const exact=results[0]?.[1]===0;
 let lead=0;
 while(lead<cards.length&&results[lead][1]<=(number?-1:1))lead++;
 const top=cards.splice(0,lead);
 // A named result should be in the same position as the Enter action.
 if(parts||guide)matches.prepend(...steps,...top);
 else matches.prepend(...top,...steps);
 matches.append(...cards);
 const info=[];
 if(choices?.length>1)info.push('同名地点，请选地区');
 if(parts)info.push('同号两篇，请选篇目');
 if(scene)info.push('章节线索');
 if(visits.length)info.push(visits.length+' 个站次');
 if(results.length)info.push((sound?'读音相近 ':number?'本章相关地名 ':phrase?'输入中找到的地名 ':'地名 ')+results.length+' 条'+(!number&&results.length>18?'，列前 18 条':''));
 if(!info.length&&steps.length)info.push('专题对读');
 count.textContent=info.join(' · ')||(!directory?'正在读入全部地名，稍后自动查找。':'没找到对应的地名或站次。地图就绪后会继续搜索。');
 if(number&&results.length)count.textContent+='。含计划、转述与方位参照。';
 if(parts||choices?.length>1)return null;
 if(number&&top.length)return top.length===1?top[0]:null;
 // A number is a chapter request. Only a deliberate click starts a listed voyage.
 if(number)return scene?steps[0]:null;
 if(guide)return steps[0];
 if(!directory)return null;
 // A place name on another route is not an instruction to leave this trip.
 if(exact&&results[1]?.[1]!==0&&visits.filter(x=>normalize(x.name)===q).length<=1)return top[0];
 if(visits.length>1||results.length>1&&results[0][1]===results[1][1])return null;
 return top[0]||steps[0]||null;
}
root.receive=id=>{
 if(id==='lookups'){
  directory=atlasSection(id);
  for(const key of ['P','gazetteer','landmarks'])directory[key].forEach((r,i)=>indexLocation(r,key,i));
  if(!lookup.hidden){
   if(query.value.trim())findVisits();
   else linkedDetail();
  }
 }else{
  briefs=atlasSection(id);
  if(openItem)renderDetail(openItem);
  else if(!lookup.hidden){
   if(!query.value.trim())linkedDetail();
   else if(chapterNumber(query.value)>0&&!matches.contains(document.activeElement))findVisits();
  }
 }
};
root.handoff=readLink=>{
 const entered=location.hash;
 transfer=()=>{
  if(location.hash!==entered)readLink(location.hash||'#area=mexico');
 };
};
