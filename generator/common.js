function mascot(color,face,size){
 // 표정: happy(밝음) curious(궁금) neutral(담담) shock(놀람) sad(슬픔·눈물) sorry(안타까움)
 const brows='<path d="M60 80 L96 68" stroke="#222" stroke-width="7" stroke-linecap="round"/><path d="M160 80 L124 68" stroke="#222" stroke-width="7" stroke-linecap="round"/>';
 const eyes={shock:'<circle cx="80" cy="95" r="13" fill="#fff" stroke="#222" stroke-width="5"/><circle cx="140" cy="95" r="13" fill="#fff" stroke="#222" stroke-width="5"/><circle cx="80" cy="95" r="5" fill="#222"/><circle cx="140" cy="95" r="5" fill="#222"/>',
  sad:brows+'<circle cx="80" cy="100" r="8" fill="#222"/><circle cx="140" cy="100" r="8" fill="#222"/>',
  sorry:brows+'<path d="M66 98 q14 12 28 0" stroke="#222" stroke-width="7" fill="none" stroke-linecap="round"/><path d="M126 98 q14 12 28 0" stroke="#222" stroke-width="7" fill="none" stroke-linecap="round"/>',
  neutral:'<circle cx="80" cy="97" r="8" fill="#222"/><circle cx="140" cy="97" r="8" fill="#222"/>',
  happy:'<path d="M66 98 q14 -16 28 0" stroke="#222" stroke-width="6" fill="none"/><path d="M126 98 q14 -16 28 0" stroke="#222" stroke-width="6" fill="none"/>',
  curious:'<circle cx="80" cy="95" r="8" fill="#222"/><circle cx="140" cy="95" r="8" fill="#222"/>'}[face];
 const mouth={shock:'<ellipse cx="110" cy="135" rx="14" ry="18" fill="#222"/>',
  sad:'<path d="M88 150 q22 -22 44 0" stroke="#222" stroke-width="7" fill="none" stroke-linecap="round"/>',
  sorry:'<path d="M92 148 q18 -14 36 0" stroke="#222" stroke-width="7" fill="none" stroke-linecap="round"/>',
  neutral:'<path d="M94 140 h32" stroke="#222" stroke-width="7" stroke-linecap="round"/>',
  happy:'<path d="M88 128 q22 26 44 0 z" fill="#222"/>',curious:'<circle cx="110" cy="135" r="8" fill="#222"/>'}[face];
 const extra=face==='shock'?'<path d="M20 40 l20 15 M200 40 l-20 15" stroke="#222" stroke-width="6"/>':'';
 const tear=face==='sad'?'<path d="M72 112 q-9 16 0 22 q9 -6 0 -22 z" fill="#7cc4ff" stroke="#222" stroke-width="3"/>':'';
 const blush=(face==='happy'||face==='curious')?'<ellipse cx="62" cy="122" rx="14" ry="8" fill="#ff9aa2" opacity=".7"/><ellipse cx="158" cy="122" rx="14" ry="8" fill="#ff9aa2" opacity=".7"/>':'';
 return `<svg width="${size}" height="${size}" viewBox="0 0 220 230">${extra}
 <ellipse cx="110" cy="125" rx="88" ry="92" fill="${color}" stroke="#222" stroke-width="7"/>
 <path d="M40 60 L110 5 L180 60 Z" fill="#fff" stroke="#222" stroke-width="6"/><path d="M70 45 h80 M80 35 h60" stroke="#999" stroke-width="5"/>
 ${blush}${eyes}${mouth}${tear}</svg>`;}
document.querySelectorAll('[data-m]').forEach(e=>{const [c,f,s]=e.dataset.m.split(',');e.innerHTML=mascot(c,f,+s)});
