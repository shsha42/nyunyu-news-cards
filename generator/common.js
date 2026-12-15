function mascot(color,face,size){
 const eyes={shock:'<circle cx="80" cy="95" r="13" fill="#fff" stroke="#222" stroke-width="5"/><circle cx="140" cy="95" r="13" fill="#fff" stroke="#222" stroke-width="5"/><circle cx="80" cy="95" r="5" fill="#222"/><circle cx="140" cy="95" r="5" fill="#222"/>',
  sad:'<path d="M66 98 q14 -10 28 0" stroke="#222" stroke-width="6" fill="none"/><path d="M126 98 q14 -10 28 0" stroke="#222" stroke-width="6" fill="none"/>',
  happy:'<path d="M66 98 q14 -16 28 0" stroke="#222" stroke-width="6" fill="none"/><path d="M126 98 q14 -16 28 0" stroke="#222" stroke-width="6" fill="none"/>',
  curious:'<circle cx="80" cy="95" r="8" fill="#222"/><circle cx="140" cy="95" r="8" fill="#222"/>'}[face];
 const mouth={shock:'<ellipse cx="110" cy="135" rx="14" ry="18" fill="#222"/>',sad:'<path d="M92 140 q18 -14 36 0" stroke="#222" stroke-width="6" fill="none"/>',
  happy:'<path d="M88 128 q22 26 44 0 z" fill="#222"/>',curious:'<circle cx="110" cy="135" r="8" fill="#222"/>'}[face];
 const extra=face==='sad'?'<path d="M175 70 q6 14 0 20 q-6 -6 0 -20" fill="#7cc4ff" stroke="#222" stroke-width="3"/>':face==='shock'?'<path d="M20 40 l20 15 M200 40 l-20 15" stroke="#222" stroke-width="6"/>':'';
 return `<svg width="${size}" height="${size}" viewBox="0 0 220 230">${extra}
 <ellipse cx="110" cy="125" rx="88" ry="92" fill="${color}" stroke="#222" stroke-width="7"/>
 <path d="M40 60 L110 5 L180 60 Z" fill="#fff" stroke="#222" stroke-width="6"/><path d="M70 45 h80 M80 35 h60" stroke="#999" stroke-width="5"/>
 <ellipse cx="62" cy="122" rx="14" ry="8" fill="#ff9aa2" opacity=".7"/><ellipse cx="158" cy="122" rx="14" ry="8" fill="#ff9aa2" opacity=".7"/>
 ${eyes}${mouth}</svg>`;}
document.querySelectorAll('[data-m]').forEach(e=>{const [c,f,s]=e.dataset.m.split(',');e.innerHTML=mascot(c,f,+s)});
