// Compact line symbols for navigation and the legend.
const shapes={
 back:'M20 12H4M11 5l-7 7 7 7',down:'m6 9 6 6 6-6',nearby:'M12 2 22 12 12 22 2 12zM8 16v-3a2 2 0 0 1 2-2h6m-3-3 3 3-3 3',
 menu:'M3.5 6h17M3.5 12h17M3.5 18h17',
 search:'M17.3 10.1a7.2 7.2 0 1 1-14.4 0 7.2 7.2 0 1 1 14.4 0M15.2 15.2l5.5 5.5',
 close:'M6 6l12 12M18 6 6 18', plus:'M4.5 12h15M12 4.5v15',minus:'M4.5 12h15',
 route:'M8 6A2.5 2.5 0 1 1 3 6a2.5 2.5 0 1 1 5 0M21 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M8 6h9.5a3 3 0 0 1 0 6h-11a3 3 0 0 0 0 6H16',
 bridge:'M2 7h20M3 4v5m6-5v3m6-3v3m6-3v5M3 19a9 9 0 0 1 18 0M3 7v12M21 7v12M1 21h5m12 0h5',
 gate:'M3 20V9h18v11h-6v-4a3 3 0 0 0-6 0v4H3ZM2 9l5-3h10l5 3M8 6V3h8v3',
 palace:'m3 9 3-1 3-3h6l3 3 3 1M2 12h20M6 12v7m4-7v7m4-7v7m4-7v7M3 19h18M2 22h20M9 5l3-3 3 3',
 temple:'m2 9 10-6 10 6zM4 18h16M2 21h20M6 10v7M10 10v7M14 10v7M18 10v7',
 pyramid:'M3 20v-3h3v-4h3V8h6v5h3v4h3v3zM10 8V4h4v4M11 19l1-8 1 8',
 pin:'M20 10c0 5-8 12-8 12s-8-7-8-12a8 8 0 0 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 globe:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M2.5 12h19M12 2.5q-8 9.5 0 19 8-9.5 0-19',
 anchor:'M14.6 5a2.6 2.6 0 1 1-5.2 0 2.6 2.6 0 1 1 5.2 0M12 8v13M7 10h10M3 13q0 6 9 8 9-2 9-8M2 16l1-3 3 2m12 0 3-2 1 3',
 layers:'m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 full:'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6',
 shrink:'M9 3v6H3M15 3v6h6M15 21v-6h6M9 21v-6H3',
 target:'M19.5 12a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M12 1.6v3M12 19.4v3M1.6 12h3M19.4 12h3M14.4 12a2.4 2.4 0 1 1-4.8 0 2.4 2.4 0 1 1 4.8 0',
 ruler:'M2 15 15 2l7 7L9 22zM6 11l2 2M9 8l3 3M12 5l2 2',
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 undo:'M4 10h10a6 6 0 0 1 0 12h-3M10 4l-6 6 6 6',
 delete:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7',
 chevron:'M6 9l6 6 6-6',right:'m9 5 7 7-7 7',left:'m15 5-7 7 7 7',up:'m6 15 6-6 6 6',
 city:'M3 21h18M5 21V4h9v17M14 11h5v10M8 8h2M8 12h2M8 16h2',
 hut:'M3 10l9-7 9 7M5 9v11h14V9M10 20v-7h4v7',
 island:'M2 19q10-8 20 0M3 21h18M12 16Q14 11 11 7M4 8q3-7 7-1 6-5 9 2M6 12q0-5 5-5 5 0 6 5',
 square:'M5 4h14v16H5zM8 8h8M8 12h8M10 16h4',
 fort:'M4 21V4h3v4h3V4h4v4h3V4h3v17h-6v-6h-4v6z',
 mountain:'M2 19 10 4l5 9 3-5 5 11zM7 10l3 2 2-3',
 waves:'M2 7q2 3 5 0t5 0 5 0 5 0M2 12q2 3 5 0t5 0 5 0 5 0M2 17q2 3 5 0t5 0 5 0 5 0',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 copy:'M9 9h12v12H9zM5 15H3V3h12v2',
 play:'M7 4v16l13-8z',pause:'M7 4h3v16H7zM15 4h3v16h-3z',
 save:'M4 3h13l4 4v14H4zM8 3v6h8V3M8 21v-7h9v7',
 photo:'M3 4h18v16H3zM3 16l6-6 6 7 3-3 3 3M17 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
 history:'M3 10a9 9 0 1 1 1.6 7M3 5v5h5M12 7v6l4 2',
 info:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M12 11v6M12 7v.5',
 cursor:'M4 3l16 8-7 2-3 8z',map:'m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15',
 text:'M4 8V4h16v4M12 4v16M8 20h8',eye:'M2 12Q12-3 22 12 12 27 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 bookmark:'M6 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17l-6-4-6 4z',
 snow:'M12 2v20M9 4l3 3 3-3M9 20l3-3 3 3M3 7l18 10M3 17 21 7M3 10l4-1-1-4M21 14l-4 1 1 4M6 19l1-4-4-1M18 5l-1 4 4 1',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'
};
const icon=key=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+(shapes[key]||shapes.pin)+'"/></svg>';
for(const el of all('[data-icon]')){
 el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon));
 if(el.title&&!el.textContent.trim())el.setAttribute('aria-label',el.title);
}
const ico=(type,title,attr)=>'<button class="icon smallIcon" title="'+title+'" aria-label="'+title+'" '+attr+'>'+icon(type)+'</button>';
const action=(key,type,t,cl='soft',other='')=>'<button class="'+cl+' smallAction" data-do="'+key+'" '+other+'>'+icon(type)+t+'</button>';
const row=(attr,glyph,txt,sub='',tone='',cls='')=>'<button '+attr+' class="item '+cls+'"><span class="dotIcon '+tone+'">'+icon(glyph)+'</span><span><b>'+esc(txt)+'</b>'+(sub?'<small>'+esc(sub)+'</small>':'')+'</span>'+icon('right')+'</button>';
const head=(t,sub='',extra='',tools='')=>'<div class="panelTop"><div><h1>'+esc(t)+'</h1>'+(sub?'<small>'+esc(sub)+'</small>':'')+'</div>'+extra+ico('close','关闭面板','data-do="close"')+tools+'</div>';
const ext=(href,text)=>'<a href="'+esc(href)+'" rel="noreferrer noopener" target="_blank">'+esc(text)+'</a>';
const chip=(t,attr,on=false)=>'<button class="token" '+attr+' aria-pressed="'+on+'">'+esc(t)+'</button>';
const pad2=k=>String(k).padStart(2,'0');
