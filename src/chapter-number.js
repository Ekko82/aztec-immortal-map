// Keep year ranges, quantities and numbered place names out of chapter search.
function chapterWithName(raw){
 const text=raw.normalize('NFKC').trim();
 const suffix=text.match(/(?:第\s*([\d,零〇一二两三四五六七八九十百千]+)\s*[章回]|#\s*(\d{1,5}))$/u);
 if(suffix?.index){
  const hint=text.slice(0,suffix.index).replace(/[\s，,、·]+$/u,'');
  if(hint&&!/[章回]/.test(hint))return [suffix[1]||suffix[2],hint];
 }
 const short=text.match(/^(?:第|#)?\s*(\d{1,5}|\d{1,2},\d{3})\s+(?!世纪|公里|年代|[年月日名位艘斤座枚个])([^\s\d章回\-–—].+)$/u);
 return short?[short[1],short[2]]:null;
}
function chapterNumber(str){
 str=chapterWithName(str)?.[0]||str;
 let s=str.normalize('NFKC').replace(/[\s“”‘’「」『』《》【】\[\]"']/g,'').replace(/^(第|#)/,'').replace(/^([\d,零〇一二两三四五六七八九十百千]+)[章回].*$/,'$1');
 if(/^\d{1,2},\d{3}$/.test(s))s=s.replace(',','');
 if(/^\d{1,5}$/.test(s))return +s;
 if(!/^[零〇一二两三四五六七八九十百千]+$/.test(s))return -1;
 let n=0,v=0;
 for(const t of s.replaceAll('两','二').replaceAll('〇','零')){
  const rank={'千':1000,'百':100,'十':10}[t];
  if(rank){n+=(v||1)*rank;v=0}else v=v*10+'零一二三四五六七八九'.indexOf(t);
 }
 return n+v;
}
// Use the same ranking in the small pre-reader and in the full map.
// 835 starts the return leg, at a port the outward leg mentions as well.
function chapterRank(text,n,turn,i){
 let best=3;
 for(const span of text?.match(/\d+(?:[-–]\d+)?/g)||[]){
  const [a,b=a]=span.split(/[-–]/).map(Number);
  if(a<=n&&n<=b)best=Math.min(best,a===b?1:2);
 }
 return best<3&&n===835&&turn!=null&&i===turn+1?0:best;
}

// Preserve pre-1.5 links and local saves after restoring calls at Nassau,
// Faial, Samaná, Borikén, the Orinoco, Otoro and Nexpa.
function tripEdition(r){return r===3?4:r===7||r===8||r===17||r===18?3:0}
function currentStop(r,j,edition){
 if(j<0||!Number.isInteger(j))return j;
 // The author adds the shipyard, Harbin and Yierguli along the return.
 if(r===3&&!(+edition>=4))return [0,2,4,5,6,8][j]??j;
 if(+edition>=3)return j;
 if(r===17&&j>=1&&j<=4)return j+1;
 if(r===18&&j>=5&&j<=7)return j+1;
 if(r===7&&j>=8&&j<=9)return j===8?9:11;
 if(r===8&&j<18)return j+(j<9?1:j===9?2:4);
 return j;
}
