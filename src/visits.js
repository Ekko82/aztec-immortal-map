// The build includes this separate script only on the hosted map.
// No query, chapter number, URL, map location, or visitor ID leaves the page.
(()=>{
 'use strict';
 if(location.origin!=='https://ekko82.github.io'||!/^\/aztec-immortal-map\/(?:index\.html)?$/.test(location.pathname)||
    navigator.webdriver||window.__atlasProbe||navigator.globalPrivacyControl||navigator.doNotTrack==='1'||window.doNotTrack==='1'||
    /bot\b|spider|crawler|preview|prefetch|playwright|puppeteer|headless|lighthouse|codex/i.test(navigator.userAgent))return;
 const endpoint='https://aztec-map-count.atlas-private-traffic.workers.dev/v1';
 const sent=new Set();
 let pending=Promise.resolve(),stopped=false,reading=false,spent=0,since=null,alarm,ready,state;
 function once(kind){
  if(stopped||sent.has(kind))return;
  sent.add(kind);
  pending=pending.then(async()=>{
   if(stopped)return;
   const abort=new AbortController(),timeout=setTimeout(()=>abort.abort(),7000);
   try{
    const r=await fetch(endpoint,{method:'POST',body:kind,credentials:'omit',referrerPolicy:'no-referrer',
     signal:abort.signal,mode:'cors',keepalive:true,redirect:'error',priority:'low'});
    if(!r.ok)stop();
    else if(kind==='open'){started=true;resume()}
   }catch{stop()}finally{clearTimeout(timeout)}
  });
 }
 function stop(){
  stopped=true;clearTimeout(alarm);
  for(const name of events)document.removeEventListener(name,action,true);
  document.removeEventListener('visibilitychange',visibility);
 }
 function resume(){
  if(stopped||document.hidden||sent.has('active'))return;
  if(since===null)since=performance.now();
  clearTimeout(alarm);
  const left=31000-spent-(performance.now()-since);
  if(left>0)alarm=setTimeout(resume,Math.ceil(left));
  else if(reading&&sent.has('loaded'))once('active');
 }
 function visibility(){
  if(document.hidden){
   if(since!==null)spent+=performance.now()-since;
   since=null;clearTimeout(alarm);return;
  }
  if(!sent.has('open'))once('open');
  else if(started)resume();
  if(ready&&!sent.has('loaded'))loaded();
 }
 let started=false,poll;
 function loaded(){
  clearTimeout(poll);
  if(stopped||document.hidden||sent.has('loaded'))return;
  if(ready()){once('loaded');if(started)resume()}
  else poll=setTimeout(loaded,450);
 }
 function use(kind){
  if(stopped||document.hidden||!sent.has('open'))return;
  reading=true;once(kind);
  if(started&&!sent.has('active'))resume();
 }
 // Use real UI events. Deep links, restoring progress, and playback alone
 // must not be counted as a deliberate action.
 function action(e){
  if(!e.isTrusted||document.hidden||stopped)return;
  const el=e.target;
  if(e.type==='input'){
   if(el.id==='search'&&state){
    clearTimeout(debounce);
    debounce=setTimeout(()=>{if(state().chapter)use('chapter')},400);
   }
   return;
  }
  if(e.type==='click'&&el.closest?.('[data-chapter],[data-chapter-map]'))use('chapter');
  if(!state){
   if(e.type==='click'){
    if(el.closest?.('[data-begin],[data-visit],[data-next],[data-back]'))use('route');
    else if(el.closest?.('[data-record]'))use('place');
   }
   return;
  }
  if(e.type==='keydown'&&!['Enter','ArrowRight','ArrowLeft',' '].includes(e.key))return;
  if(e.type==='pointerup'&&el.id!=='ink')return;
  const before=state();
  setTimeout(()=>{
   const after=state();
   if(after.route>=0&&(before.route!==after.route||before.step!==after.step))use('route');
   else if(after.spot>=0&&before.spot!==after.spot)use('place');
   if(!before.chapter&&after.chapter)use('chapter');
  },e.type==='pointerup'?350:0);
 }
 let debounce;
 const events=['click','change','pointerup','keydown','input'];
 for(const name of events)document.addEventListener(name,action,true);
 document.currentScript.observeMap=(painted,current)=>{ready=painted;state=current;loaded()};
 document.addEventListener('visibilitychange',visibility);
 visibility();
})();
