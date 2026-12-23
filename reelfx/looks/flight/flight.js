/* The flying camera of Halo. Words are pinned in the room; the camera goes to them. DATA (from halo.py): W, H, dur, dim, cams, objs, flash, dive, blur.
   Everything is a function of the time t: draw(t) gives the same picture whenever it is asked. */
const {W,H,dur}=DATA,KX=W/1080,$=(i)=>document.getElementById(i),cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),lp=(a,b,k)=>a+(b-a)*k;
const out=(x)=>1-Math.pow(1-x,4),soft=(x)=>x*x*(3-2*x),back=(x,c=1.5)=>1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2);
const OV=38*KX;
/* cams: [time, x, y, zoom, turn, seconds to get there, zoom drift a second]: what the camera looks at */
function cam(t){const K=DATA.cams;let i=0;while(i<K.length-1&&t>=K[i+1][0])i++;
 const at=(j,T)=>{const k=K[j],b=k.slice(1,5);if(!j)return b;const a=at(j-1,k[0]),u=cl((T-k[0])/k[5]),e=k[5]>.3?back(u,.55):out(u),v=a.map((x,q)=>lp(x,b[q],e));v[2]*=1+k[6]*Math.max(0,T-k[0]-k[5]*.6);return v;};
 const v=at(i,t);v[2]=Math.max(v[2],1.075);const hw=(W/2+OV)/v[2],hh=(H/2+OV)/v[2];v[0]=cl(v[0],hw,W-hw);v[1]=cl(v[1],hh,H-hh);if(v[2]<1.12)v[3]=0;return v;}
const esc=(s)=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const O=DATA.objs.map((o,n)=>{const d=document.createElement('div');d.className='e '+(o.k||'');d.setAttribute('data-layout-ignore','');let h='';
 if(o.type==='hero')h=o.text.match(/(?:[\u0915-\u0939]\u093c?\u094d)*.[\u0900-\u0903\u093a-\u093c\u093e-\u094f\u0951-\u0957\u0962\u0963]*/gsu).map(c=>`<i><b class="x d">${esc(c)}</b><b class="x l">${esc(c)}</b><b class="g">${esc(c)}</b></i>`).join('');
 else if(o.type==='curve')h=`<svg width="${W}" height="${H}"><path id="fp${n}" d="${o.d}" fill="none"/><g class="t"><text font-size="${o.fs}"><textPath href="#fp${n}" startOffset="50%" text-anchor="middle">${o.words.map(w=>`<tspan data-t="${w.t}" fill="${w.hot?DATA.hot:'#fff'}" fill-opacity="0">${esc(w.w)}</tspan>`).join(' ')}</textPath></text></g></svg>`;
 else if(o.type==='line')h=`<svg width="${W}" height="${H}">${o.d.map(p=>`<path d="${p}" stroke="${o.color}" stroke-width="${o.wd}" stroke-linecap="round" fill="none" ${o.lit?`style="filter:drop-shadow(0 0 ${12*KX}px ${o.color}) drop-shadow(0 0 ${28*KX}px ${o.color})"`:''}/>`).join('')}</svg>`;
 else if(o.type==='box')h=`<svg width="${W}" height="${H}"><rect x="${o.x-o.w/2}" y="${o.y-o.h/2}" width="${o.w}" height="${o.h}" fill="none" stroke="#fff" stroke-width="${2.4*KX}" stroke-dasharray="${9*KX} ${7*KX}"/></svg>`;
 else if(o.type==='finder'){const a=o.x-o.w/2,b=o.x+o.w/2,c=o.y-o.h/2,e=o.y+o.h/2,q=68*KX;h=`<svg width="${W}" height="${H}" fill="none" stroke="#fff" stroke-width="${6*KX}" stroke-linecap="round"><path d="M${a},${c+q}V${c}H${a+q}M${b-q},${c}H${b}V${c+q}M${b},${e-q}V${e}H${b-q}M${a+q},${e}H${a}V${e-q}"/><circle cx="${a+30*KX}" cy="${e-22*KX}" r="${10*KX}" fill="#ff3b30" stroke="none"/></svg>`;}
 else if(o.type==='bubble')h=`<div class="card" style="padding:.52em .68em;border-radius:.8em .8em .8em .2em;flex-direction:row"><span class="ty"></span></div>`;
 else if(o.type==='tile')h=`<div class="card" style="width:${o.w}px;height:${o.h}px;border-radius:${10*KX}px;font-family:Anton;font-weight:400;letter-spacing:0">${esc(o.text)}</div>`;
 else if(o.type==='panel')h=`<div style="position:relative;width:${o.w}px;height:${o.h}px;border-radius:${26*KX}px;background:#15110dee;box-shadow:0 ${26*KX}px ${60*KX}px rgba(0,0,0,.6),inset 0 0 0 ${2*KX}px rgba(255,255,255,.14)"><div style="position:absolute;left:3.5%;right:3.5%;top:7%;height:10%;background:repeating-linear-gradient(90deg,rgba(255,255,255,.5) 0 ${2*KX}px,transparent ${2*KX}px ${27*KX}px)"></div><div style="position:absolute;left:3%;right:3%;top:23%;height:41%;border-radius:${12*KX}px;background:#ffffff12"></div>${[...Array(64)].map((_,i)=>`<i style="position:absolute;left:${3+i*1.47}%;bottom:9%;width:${5*KX}px;height:${(10+36*Math.abs(Math.sin(i*1.7)*Math.cos(i*.6)))*KX}px;background:#ffffff66;border-radius:3px"></i>`).join('')}</div>`;
 else if(o.type==='shot')h=`<div style="width:${o.w}px;height:${o.h}px;border-radius:${12*KX}px;border:${4*KX}px solid ${DATA.hot};background:url(${o.src}) center ${o.py}%/cover;box-shadow:0 ${12*KX}px ${30*KX}px rgba(0,0,0,.5)"></div>`;
 else if(o.type==='bar')h=`<div style="width:${5*KX}px;height:${o.h}px;background:#ff3b30;border-radius:3px;box-shadow:0 0 ${14*KX}px #ff3b30"></div>`;
 else h=`<span>${esc(o.text)}</span>`;
 d.innerHTML=h;d.style.fontSize=(o.fs||60)+'px';$(o.L||'L3').append(d);return Object.assign({in:.22,ex:.13,from:{},to:{},r:0,x:0,y:0,sy:1},o,{d,abs:['curve','line','box','finder'].includes(o.type)});});
/* face tiles */
let R=3;const rnd=()=>(R=(R*16807)%2147483647)/2147483647-.5,TL=(DATA.tiles||[]).map(q=>[...Array(9)].map((_,i)=>{const g=q.g,x=q.x-g*1.5+(i%3)*g,y=q.y-g*1.45+Math.floor(i/3)*g,d=document.createElement('div');d.style.cssText=`position:absolute;left:${x}px;top:${y}px;width:${g}px;height:${g}px;background:url(${q.src}) ${-x}px ${-y}px/${W}px ${H}px;opacity:0;box-shadow:0 6px 20px rgba(0,0,0,.5)`;$('tiles').append(d);return {d,t:q.t,o:[...Array(5)].map(()=>[rnd()*g,rnd()*g*.8])};}));
/* the dive: the opening words hang at different depths and the camera flies through them */
const DV=DATA.dive,fly=(t)=>DV?.10*cl((t-DV.a+.4)/.42)+(DV.far-.105)*Math.pow(cl((t-DV.a)/(DV.z-DV.a)),2.1):0;
function fit(){O.forEach(o=>{if(o.type==='hero'){const n=o.d.scrollWidth||1,f=parseFloat(o.d.style.fontSize)*o.w/n;o.d.style.fontSize=f+'px';o.sy=Math.min(o.h/(f*.86),2.3);o.hh=f*.86*o.sy;if(o.y0===undefined)o.y0=o.y;o.y=o.y0+(o.h-o.hh)/2;}
 else if(o.type==='curve'){const x=o.d.querySelector('text'),l=o.d.querySelector('path').getTotalLength()*.97,w=x.getComputedTextLength();if(w>l)x.setAttribute('font-size',parseFloat(x.getAttribute('font-size'))*l/w);}
 else if(o.max){const w=o.d.offsetWidth;if(w>o.max)o.d.style.fontSize=parseFloat(o.d.style.fontSize)*o.max/w+'px';}});}
function draw(t){
 const c=cam(t),p=cam(t-1/60),q=cam(t+1/60);
 [['L0',1],['L1',.94],['L2',1],['L3',1.06]].forEach(([id,m])=>{const s=1+(c[2]-1)*m;$(id).style.transform=`translate(${W/2}px,${H/2}px) rotate(${c[3]}deg) scale(${s}) translate(${-c[0]}px,${-c[1]}px)`;});
 const vz=(q[2]-p[2])/c[2]*520*KX,jump=DATA.cams.some(k=>k[5]<.02&&Math.abs(t-k[0])<.03),bx=jump?0:Math.min(26*KX,Math.abs(q[0]-p[0])*c[2]*.36+Math.abs(vz)*.13),by=jump?0:Math.min(26*KX,Math.abs(q[1]-p[1])*c[2]*.36+Math.abs(vz)*.13);
 $('mbg').setAttribute('stdDeviation',`${bx.toFixed(1)} ${by.toFixed(1)}`);$('stage').style.filter=bx+by>1.2?'url(#mb)':'none';
 const B=DATA.blur,bg=B?soft(cl((t-B[0])/.16))*(1-soft(cl((t-B[1])/.13)))*11*KX:0;$('L0').style.filter=$('L2').style.filter=bg>.4?`blur(${bg}px)`:'none';
 for(const o of O){const on=t>=o.t-.001&&t<o.z;if(!on){o.d.style.opacity=0;if(o.dup)o.dup.style.opacity=0;continue;}
  const u=cl((t-o.t)/o.in),e=o.in>.15?back(u):out(u),f=o.from,x1=cl((t-(o.z-o.ex))/o.ex),g=o.to,xi=x1*x1*x1,v=1-e;
  let dx=(f.dx||0)*v+(g.dx||0)*xi,dy=(f.dy||0)*v+(g.dy||0)*xi,s=lp(f.s||1,1,e)*lp(1,g.s||1,xi),r=o.r+(f.rr||0)*v,b=(f.b||0)*Math.pow(1-u,1.6)+(g.b||0)*xi,op=Math.min(1,u*3.2+.02)*(1-(g.s?x1*x1:x1));
  if(o.dep){const D=fly(t),k=o.dep/Math.max(o.dep-D,1e-4),fx=o.x+dx,fy=o.y+dy;dx=DV.x+(fx-DV.x)*k-o.x;dy=DV.y+(fy-DV.y)*k-o.y;b+=Math.min(13,(fly(t+1/60)-fly(t-1/60))/Math.max(o.dep-D,.03)*30)*KX/Math.max(1,k*.55);s*=k;op=D>=o.dep-.045?0:Math.min(1,u*3.2+.02)*(1-cl((k-17)/9));}
  if(o.run){dx=lp(o.run[0],o.run[1],cl((t-o.run[2])/(o.run[3]-o.run[2])))-o.x;}
  if(o.abs){if(o.turn){const a=-24*(1-out(cl((t-o.t)/.7))),h=o.d.firstChild;h.style.transformOrigin=`${o.turn[0]}px ${o.turn[1]}px`;h.style.transform=`rotate(${a}deg)`;}o.d.style.transform='none';}
  else o.d.style.transform=`translate(${o.x+dx}px,${o.y+dy}px) translate(${o.left?'0':'-50%'},-50%) rotate(${r}deg) scale(${s},${s*o.sy})`;
  o.d.style.filter=b>.5?`blur(${b.toFixed(1)}px)`:'none';o.d.style.opacity=op;
  if(o.k==='w'||o.k==='c'){const w=1-cl((t-o.t-.05)/.5);o.d.style.textShadow=`0 0 ${.05+.22*w}em rgba(255,255,255,${.7*w}),0 .03em .16em rgba(0,0,0,.42)`;}
  if(o.k==='s'){const w=t-o.t<.07,k=o.d.firstChild;k.style.background=w?'#fff':'none';k.style.boxShadow=w?'0 0 18px #fff':'none';}
  if(o.type==='hero'){[...o.d.children].forEach((l,i)=>{const a=cl((t-o.t-i*Math.min(.032,.2/o.text.length))/.24);l.style.transform=`scaleY(${Math.max(.02,back(a))}) translateX(${(1-out(a))*-18*KX}px)`;l.style.opacity=a>0?1:0;l.lastChild.style.backgroundPosition=`${100-((t-o.t)*62+i*11)%100}% 0`;l.style.filter=a<1?`brightness(${1+1.6*(1-a)}) blur(${(1-a)*5*KX}px)`:'none';});
   if(o.slice){const z=out(cl((t-o.t-.18)/.14));if(!o.dup){o.dup=o.d.cloneNode(true);o.d.parentNode.append(o.dup);}
    if(z>0){[...o.d.children].forEach((l,i)=>{o.dup.children[i].style.cssText=l.style.cssText;o.dup.children[i].lastChild.style.cssText=l.lastChild.style.cssText;});const T=o.d.style.transform;o.d.style.clipPath='polygon(-10% -10%,110% -10%,110% 38%,-10% 60%)';o.dup.style.cssText=o.d.style.cssText;o.dup.style.clipPath='polygon(-10% 60%,110% 38%,110% 115%,-10% 115%)';o.d.style.transform=T+` translate(${-z*.1}em,${-z*.02}em)`;o.dup.style.transform=T+` translate(${z*.12}em,${z*.045}em)`;}else{o.dup.style.opacity=0;o.d.style.clipPath='none';}}}
  if(o.type==='line')o.d.querySelectorAll('path').forEach((h,i)=>{const n=h.getTotalLength(),k=out(cl((t-o.t-i*.08)/o.draw));h.style.strokeDasharray=n;h.style.strokeDashoffset=n*(1-k);h.style.opacity=k>0?1:0;});
  o.d.querySelectorAll('tspan').forEach(h=>h.setAttribute('fill-opacity',cl((t-h.dataset.t)/.09)));
  if(o.type==='bubble'){const n=Math.floor(cl((t-o.t-.04)*o.cps,0,o.text.length));o.d.querySelector('.ty').textContent=o.text.slice(0,n)+(n<o.text.length?'|':'');}
 }
 if(BX){const o=BX.o,g=out(cl((t-o.t)/.34)),w=o.w*g+36*KX,h=(o.hh||o.h)*lp(.3,1,g)+36*KX;BX.d.style.opacity=t>=o.t&&t<o.z?1-cl((t-o.z+.13)/.13):0;BX.d.style.left=o.x-o.w/2-18*KX+'px';BX.d.style.top=o.y+(o.hh||o.h)/2+18*KX-h+'px';BX.d.style.width=w+'px';BX.d.style.height=h+'px';}
 TL.forEach(S=>S.forEach(q=>{const a=t-q.t,i=Math.floor(a/.075),on=a>=0&&i<5;q.d.style.opacity=on?1:0;if(on)q.d.style.transform=`translate(${q.o[i][0]*(1-i/5)}px,${q.o[i][1]*(1-i/5)}px)`;}));
 $('flash').style.opacity=Math.max(0,...DATA.flash.map(T=>t>=T-.04&&t<T+.21?(t<T?(t-T+.04)/.04:Math.pow(1-(t-T)/.21,1.6)):0));
}
const bo=O.find(o=>o.type==='hero'&&o.box),BX=bo&&{o:bo,d:document.createElement('div')};if(BX){BX.d.style.cssText=`position:absolute;border:${3*KX}px dashed rgba(255,255,255,.85);opacity:0`;BX.d.innerHTML=['left:-9px;top:-9px','right:-9px;top:-9px','left:-9px;bottom:-9px','right:-9px;bottom:-9px'].map(q=>`<i style="position:absolute;width:15px;height:15px;background:#fff;${q}"></i>`).join('');$('L1').append(BX.d);}
const clock={t:0};fit();Promise.all([document.fonts.load('100px Anton'),document.fonts.load('700 100px "Inter Tight"')]).then(()=>document.fonts.ready).then(()=>{fit();draw(clock.t);});
tl.to(clock,{t:dur,duration:dur,ease:'none',onUpdate:()=>draw(clock.t)},0);draw(0);
