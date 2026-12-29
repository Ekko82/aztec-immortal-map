// The start panel and the full web map share one copy of each name.
// A saved web map still has these records but no start panel.
function atlasSection(id){
 const tag=document.getElementById(id);
 if(tag.decoded)return tag.decoded;
 const raw=atob(tag.textContent),b=new Uint8Array(raw.length);
 for(let i=0;i<b.length;i++)b[i]=raw.charCodeAt(i);
 const n=new DataView(b.buffer).getUint32(0,true);
 tag.decoded=JSON.parse(new TextDecoder().decode(atlasInflate(b.subarray(4),new Uint8Array(n))));
 return tag.decoded;
}
function restoreDirectory(d){
 const index=atlasSection('lookups'),notes=atlasSection('briefs');
 for(const key of ['P','gazetteer','landmarks']){
  d[key].forEach((p,i)=>Object.assign(p,index[key][i],notes[key][i]));
 }
 d.syllables=index.syllables;
 d.mentions=index.mentions;d.clues=notes.clues;d.reading.aliases=index.forms;
 for(const key of ['scenes','partFocus'])d.reading[key]=notes[key];
 delete document.getElementById('lookups').decoded;
 delete document.getElementById('briefs').decoded;
}
