// Stationhouse bunny: one soft body that bends and squashes, ears on springs. svg(emote, frame)
const FPS=20, C={p:'#ffa6a3',pd:'#ec7a7c',ear:'#ff8285',r:'#cf3b34',rd:'#a92824',rl:'#e2574c',cr:'#fff1d8',k:'#451a1c',ch:'#ff7470',y:'#ffc83a',g:'#2f5d4c',w:'#fffaf0',belly:'#ffc9c2',tail:'#ffd3cc'};
const sin=Math.sin,cos=Math.cos,PI=Math.PI,f=n=>(+n).toFixed(1);
const ease=u=>u*u*(3-2*u), back=u=>1+2.7*(u-1)**3+1.7*(u-1)**2;
// k(t, time,value, time,value,...) smooth keyframes; add 'b' after a value to overshoot into it
function k(t,...a){const q=[];for(let i=0;i<a.length;){const o={t:a[i],v:a[i+1]};i+=2;if(a[i]==='b'){o.b=1;i++}q.push(o)}
 if(t<=q[0].t)return q[0].v;for(let i=1;i<q.length;i++)if(t<=q[i].t){let u=(t-q[i-1].t)/(q[i].t-q[i-1].t);u=q[i].b?back(u):ease(u);return q[i-1].v+(q[i].v-q[i-1].v)*u}return q[q.length-1].v}
const step=(t,...a)=>{let v=a[1];for(let i=0;i<a.length;i+=2)if(t>=a[i])v=a[i+1];return v};
function curve(p,closed){let n=p.length,g=i=>closed?p[(i+n)%n]:p[Math.max(0,Math.min(n-1,i))],d=`M${f(p[0][0])} ${f(p[0][1])}`;
 for(let i=0;i<(closed?n:n-1);i++){const a=g(i-1),b=g(i),c=g(i+1),e=g(i+2),s=1/6;d+=`C${f(b[0]+(c[0]-a[0])*s)} ${f(b[1]+(c[1]-a[1])*s)} ${f(c[0]-(e[0]-b[0])*s)} ${f(c[1]-(e[1]-b[1])*s)} ${f(c[0])} ${f(c[1])}`}return d+(closed?'Z':'')}
const S=(d,w,c,x='')=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${x}/>`, F=(d,c,x='')=>`<path d="${d}" fill="${c}" ${x}/>`;
const base={x:0,y:0,rot:0,sq:0,lean:0,fx:0,fy:0,eye:'dot',brow:0,mouth:'w',open:0,L:[-92,-52,10],R:[92,-52,-10],Lf:1,Rf:1,eL:-9,eLb:-6,eR:20,eRb:125,collar:0,feet:'stand',fl:0,fr:0,cheek:1,shadow:1,tilt:0,ground:0,wide:1,head:0,eyeX:35,tail:0,feetLine:1};
const OUT=[[0,3],[54,1],[92,-20],[103,-60],[94,-102],[83,-132],[93,-166],[89,-204],[63,-236],[28,-252],[0,-255]];
function make(P,ear,E){
 const H=253,sy=1+P.sq,sx=(1/(1+P.sq*.85))*P.wide,rr=P.rot*PI/180,le=P.lean*PI/180;
 const W=(x,y)=>{x*=sx;y*=sy;const c=cos(rr),s=sin(rr);return[200+P.x+x*c-y*s,388-P.y+x*s+y*c]};
 const B=(x,y)=>{const u=-y,th=le*u/H;return W(le*u*u/(2*H)+x*cos(th),-(u-le*le*u*u*u/(6*H*H))+x*sin(th))};
 const top=rr+le; let o='';
 const pl=a=>a.map(([x,y])=>B(x,y));
 const sym=(a)=>[...a,...a.slice(1,-1).reverse().map(([x,y])=>[-x,y])];
 const face=(x,y)=>{const n=(x+P.fx*1.0)/95;const xx=95*sin(Math.max(-1.45,Math.min(1.45,n)))*.98;return B(xx,y+P.fy-P.head)};
 if(P.shadow)o+=`<ellipse cx="${f(200+P.x)}" cy="406" rx="${f(86*sx*P.shadow*(1-P.y/260))}" ry="8" fill="#6b3a26" opacity=".13"/>`;
 o+=E.behind?E.behind(B,W):'';
 {const[x,y]=B(97,-34);o+=`<g fill="${C.tail}" transform="rotate(${f(P.tail)} ${f(x-20)} ${f(y)})"><circle cx="${f(x)}" cy="${f(y)}" r="19"/><circle cx="${f(x+9)}" cy="${f(y-10)}" r="12"/><circle cx="${f(x+13)}" cy="${f(y+5)}" r="12"/><circle cx="${f(x+2)}" cy="${f(y+13)}" r="11"/></g>`}
 // feet
 const foot=(s,l)=>{ if(P.feet==='stand'){const[x,y]=W(s*43,4);return`<ellipse cx="${f(x+s*4)}" cy="${f(y+4-l)}" rx="29" ry="17" fill="${C.p}" transform="rotate(${f(P.rot+s*-4-l*.5*s)} ${f(x)} ${f(y)})"/>`}return''};
 o+=foot(-1,P.fl)+foot(1,P.fr);
 // arms
 const arm=(s,h)=>{const a=B(s*76,-106),b=B(h[0],h[1]),dx=b[0]-a[0],dy=b[1]-a[1],L=Math.hypot(dx,dy)||1,m=[(a[0]+b[0])/2-dy/L*h[2]*1.6,(a[1]+b[1])/2+dx/L*h[2]*1.6];
  const at=u=>[(1-u)**2*a[0]+2*u*(1-u)*m[0]+u*u*b[0],(1-u)**2*a[1]+2*u*(1-u)*m[1]+u*u*b[1]];
  const seg=(u,v)=>curve([0,.25,.5,.75,1].map(q=>at(u+(v-u)*q)));
  const A=L*(1+Math.abs(h[2])*.004),c=Math.max(.3,1-24/A),d=Math.max(.2,1-36/A);return{a,b,full:seg(0,1),low:seg(.3,1),sl:seg(0,d),cuff:seg(d,c),paw:seg(d,1)}};
 const drawArm=(s,h,front)=>{const q=arm(s,h);let z='';if(front)z+=`<g clip-path="url(#bd)">${S(q.low,45,C.pd)}</g>`;return z+S(q.full,39,C.p)};
 const defs=`<clipPath id="bd"><path d="${curve(pl(sym(OUT)),1)}"/></clipPath>`;
 if(!P.noArms&&!P.Lf)o+=drawArm(-1,P.L,0); if(!P.noArms&&!P.Rf)o+=drawArm(1,P.R,0);
 // ears
 const earD=(s,e,wide,from,to,col)=>{const b=B(s*35,-228),L=[44,42,40],pts=[[b[0]-sin(top+e.a)*16,b[1]+cos(top+e.a)*16]];let A=top+e.a;pts.push(b);let c=b;[0,.5,1].forEach((q,i)=>{const g=A+e.b*q;c=[c[0]+sin(g)*L[i],c[1]-cos(g)*L[i]];pts.push(c)});
   const dense=[];for(let i=0;i<pts.length-1;i++){const a=pts[Math.max(0,i-1)],p=pts[i],q=pts[i+1],r=pts[Math.min(pts.length-1,i+2)];for(let u=0;u<1;u+=.0625){const u2=u*u,u3=u2*u;dense.push([0,1].map(j=>.5*(2*p[j]+(q[j]-a[j])*u+(2*a[j]-5*p[j]+4*q[j]-r[j])*u2+(3*p[j]-a[j]-3*q[j]+r[j])*u3)))}}dense.push(pts[4]);
   const n=dense.length-1,l=[],r=[];for(let i=0;i<=n;i++){const u=i/n;if(u<from||u>to)continue;const p=dense[Math.max(0,i-1)],q=dense[Math.min(n,i+1)],dx=q[0]-p[0],dy=q[1]-p[1],d=Math.hypot(dx,dy)||1,v=(u-from)/(to-from),w=wide*(from>0?Math.sqrt(Math.max(0,1-(2*v-1)**2))*.95:(.74+.36*sin(PI*Math.min(1,u*.9)))*(u>.8?Math.sqrt(Math.max(0,1-((u-.8)/.2)**2)):1));l.push([dense[i][0]-dy/d*w,dense[i][1]+dx/d*w]);r.push([dense[i][0]+dy/d*w,dense[i][1]-dx/d*w])}
   if(!from){let z='';for(let i=0;i<n;i++)for(const h of [0,.5]){const u=(i+h)/n,w=wide*(.74+.36*sin(PI*Math.min(1,u*.9)));if(u>1-w/130)continue;z+=`<circle cx="${f(dense[i][0]+(dense[i+1][0]-dense[i][0])*h)}" cy="${f(dense[i][1]+(dense[i+1][1]-dense[i][1])*h)}" r="${f(w)}"/>`}return `<g fill="${col||C.p}">${z}</g>`}return curve([...l,...r.reverse().slice(1)],1)};
 const ears=()=>[[1,ear.R,P.eRb],[-1,ear.L,P.eLb]].map(([s,e,b])=>`<circle cx="${f(B(s*35,-228)[0])}" cy="${f(B(s*35,-228)[1])}" r="22" fill="${C.p}"/>`+(P.earFront&&Math.abs(e.a)>1.6?`<g clip-path="url(#bd)">${earD(s,e,28.5,0,1,C.pd)}</g>`:'')+earD(s,e,25,0,1)+(Math.abs(e.b)<1.2&&Math.abs(e.a)<1.6?F(earD(s,e,12.5,.3,.86),C.ear):"")).join('');
 const earFold=(e,s)=>{const b=B(s*36,-236),A=top+e.a,q=[b[0]+sin(A)*46,b[1]-cos(A)*46],g=A+e.b*.62,n=[q[0]+sin(g)*30,q[1]-cos(g)*30];return[[q[0]+(n[0]-q[0])*.35,q[1]+(n[1]-q[1])*.35+20*Math.sign(1)],[n[0],n[1]+12]]};
 if(!P.earFront)o+=ears();
 // body, lighter tummy, two short lines where the feet start
 const body=curve(pl(sym(OUT)),1); o+=F(body,C.p);
 o+=F(curve(pl(sym([[0,-14],[34,-18],[56,-42],[54,-76],[32,-101],[0,-108]])),1),C.belly);
 if(P.feet==='stand'&&P.feetLine)for(const s of[-1,1])o+=S(curve(pl([[s*22,4],[s*42,2],[s*62,-1]])),3,C.pd);
 // face
 const e=(x,y)=>face(x,y);let z='';
 if(P.cheek)for(const s of [-1,1]){const[x,y]=e(s*60,-160);z+=`<ellipse cx="${f(x)}" cy="${f(y)}" rx="${f(15*P.cheek)}" ry="${f(10.5*P.cheek)}" fill="${C.ch}" transform="rotate(${f(top*57)} ${f(x)} ${f(y)})"/>`}
 for(const s of [-1,1]){const[x,y]=e(s*P.eyeX,-182),R=top*180/PI,T=`transform="translate(${f(x)} ${f(y)}) rotate(${f(R)})"`,ey=typeof P.eye==='object'?P.eye[(s+1)/2]:P.eye;
  z+=`<g ${T}>`+(ey==='dot'?`<ellipse rx="7" ry="9.500" fill="${C.k}"/>`:ey==='big'?`<ellipse rx="9.500" ry="12.500" fill="${C.k}"/><circle cx="3" cy="-4.500" r="3.200" fill="#fff"/>`:ey==='blank'?`<ellipse rx="9" ry="6.500" fill="${C.k}"/>`+S('M-9 17q8 4 17 0',3.2,C.pd):ey==='half'?`<path d="M-9 0H9A9 6.500 0 0 1-9 0Z" fill="${C.k}"/>`+S('M-11 0h22',4,C.k):ey==='tiny'?`<circle r="4.200" fill="${C.k}"/>`:ey==='blink'?S('M-8 1h16',5,C.k):ey==='happy'?S('M-10 4Q0-11 10 4',5.5,C.k):ey==='shut'?S('M-10-2Q0 9 10-2',5.5,C.k):ey==='squeeze'?S(s<0?'M-8-8L6 0L-8 8':'M8-8L-6 0L8 8',5.5,C.k):ey==='star'?`<path d="M0-15l4.200 9.600 10.400 1-7.900 6.800 2.400 10.200-9.100-5.400-9.100 5.400 2.400-10.200-7.900-6.800 10.400-1z" fill="${C.y}" stroke="${C.y}" stroke-width="3" stroke-linejoin="round"/>`:'')
   +(P.brow==='one'?(s>0?S('M-9-24Q0-32 10-26',4.5,C.k):''):P.brow?S(`M${-8} ${f(-22-s*P.brow*-1)}L8 ${f(-22-s*P.brow)}`,4,C.k):'')+'</g>'}
 {const[x,y]=e(0,-170),R=top*180/PI;let m='';const q=P.open;
  if(P.mouth==='w')m=S('M-11 11q5.500 8 11 0q5.500 8 11 0',4.2,C.k);
  if(P.mouth==='o')m=`<ellipse cy="17" rx="${f(5+q*3)}" ry="${f(6+q*6)}" fill="#8c1f2b"/>`;
  if(P.mouth==='gape')m=S('M0 5V15',3.6,C.k)+`<path d="M0 13Q9 20 11 ${f(27+q*6)}Q0 ${f(33+q*8)}-11 ${f(27+q*6)}Q-9 20 0 13Z" fill="#8c1f2b"/><path d="M-6 17.500h12v${f(5+q*3)}q0 2-2 2h-8q-2 0-2-2z" fill="#fff"/>`;
  if(P.mouth==='flat')m=S('M-7 15h13',4.2,C.k);
  if(P.mouth==='wob')m=S('M-14 16q4-7 8 0t8 0t8 0',4.2,C.k);
  if(P.mouth==='open'){const h=8+q*24;m=`<path d="M-17 9Q0 14 17 9Q19 ${f(9+h)} 0 ${f(10+h)}Q-19 ${f(9+h)} -17 9Z" fill="#8c1f2b"/>`+(q>.35?`<path d="M-10 ${f(6+h*.86)}Q0 ${f(2+h*.55)} 10 ${f(6+h*.86)}Q0 ${f(12+h)} -10 ${f(6+h*.86)}Z" fill="#ff7d7a"/>`:'')+`<path d="M-6 11h12v${f(4+q*5)}q0 3-3 3h-6q-3 0-3-3z" fill="#fff"/>`}
  z+=`<g transform="translate(${f(x)} ${f(y)}) rotate(${f(R)})">${m}<path d="M-7 -3Q0-8 7-3Q6 5 0 7Q-6 5-7-3Z" fill="${C.k}"/></g>`}
 o+=z;
 o+=E.mid?E.mid(B,W):'';
 if(P.earFront)o+=ears();
 if(P.feet==='sit')for(const s of [-1,1]){const l=s<0?P.fl:P.fr,[x,y]=W(s*50,-18-l);o+=`<g transform="translate(${f(x)} ${f(y)}) rotate(${f(s*16+P.rot)})"><ellipse cy="2" rx="26" ry="32" fill="${C.pd}"/><ellipse rx="25" ry="31" fill="${C.p}"/><ellipse cy="9" rx="12" ry="11" fill="${C.ear}"/><circle cx="-11" cy="-11" r="4.500" fill="${C.ear}"/><circle cy="-16" r="4.500" fill="${C.ear}"/><circle cx="11" cy="-11" r="4.500" fill="${C.ear}"/></g>`}
 if(!P.noArms&&P.Lf)o+=drawArm(-1,P.L,1); if(!P.noArms&&P.Rf)o+=drawArm(1,P.R,1);
 o+=E.front?E.front(B,W):'';
 return`<svg xmlns="http://www.w3.org/2000/svg" viewBox="-32 -70 464 510" width="500" height="550"><defs>${defs}</defs>${o}</svg>`}
const blink=(t,...a)=>a.some(b=>t>b&&t<b+.12);
const {EM}=require('./emotes.js');
const ctx={k,step,sin,cos,PI,S,F,curve,C,f,blink,ease};
function sim(name){ // ears follow the body with springs; run two loops to settle
 const m=EM[name],D=m.d,N=Math.round(D*FPS),sub=6,dt=1/(FPS*sub),out=[];let L=null,R=null,pv=null,pp=null;
 for(let i=0;i<N*3*sub;i++){const t=(i*dt)%D,q=m.f(t,ctx),P={...base,...q.P};
  const u=253*(1+P.sq),a=(P.rot+P.lean*.5)*PI/180,hx=P.x+u*sin(a),hy=P.y+u*cos(a),top=(P.rot+P.lean)*PI/180,ta={L:[P.eL*PI/180,P.eLb*PI/180],R:[P.eR*PI/180,P.eRb*PI/180]};
  const mk=z=>({a:z[0],b:z[1],va:0,vb:0});L=L||mk(ta.L);R=R||mk(ta.R);
  let ax=0,ay=0,vx=0,vy=0;if(pp){vx=(hx-pp[0])/dt;vy=(hy-pp[1])/dt;if(pv){ax=Math.max(-6e3,Math.min(6e3,(vx-pv[0])/dt));ay=Math.max(-6e3,Math.min(6e3,(vy-pv[1])/dt))}pv=[vx,vy]}pp=[hx,hy];
  for(const [e,z] of[[L,ta.L],[R,ta.R]]){const w=top+e.a,wb=w+e.b*.7,st=P.stiff||1;
   e.va+=dt*(st*170*(z[0]-e.a)-15*e.va-.012*(ax*cos(w)-ay*sin(w)*1));e.vb+=dt*(st*95*(z[1]-e.b)-8.5*e.vb-.03*(ax*cos(wb)-ay*sin(wb)));e.a+=dt*e.va;e.b+=dt*e.vb;e.b=Math.max(-2.7,Math.min(2.7,e.b))}
  if(i>=N*2*sub&&i%sub===0)out.push(make(P,{L:{...L},R:{...R}},q))}
 return out}
module.exports={sim,EM,FPS};
