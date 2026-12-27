// what each emote does over time. angles in degrees, positions from the feet (y up is negative inside the body)
const EM={
wave:{d:2.4,f(t,{k,sin,PI,blink,S,C}){const w=sin(t*PI*2/.6),a=k(t,0,0,.25,1,1.85,1,2.15,0);
 return{P:{lean:k(t,0,0,.12,6,.4,-15,'b',1.8,-15,2.2,0),sq:k(t,0,0,.12,-.09,.35,.06,'b',.6,0,1.9,0,2.1,-.05,2.4,0)+.012*w*a,x:k(t,.1,0,.4,-10,1.8,-10,2.2,0),fr:k(t,.2,0,.4,14,1.8,14,2.1,0),L:[-96,-44,14],R:[96+a*(52+24*w),-52-a*(162-Math.abs(w)*12),-10-a*4],Rf:0,eL:-9+a*w*13,eLb:a*w*-22-6,fx:4*a,eye:t>.3&&t<1.9?'happy':'dot',mouth:'open',open:k(t,0,.2,.35,.95,1.8,.8,2.4,.2)}}}},
listen:{d:3,f(t,{k,sin,PI,blink,S,C}){const n=sin(t*PI*2/1),a=1;const b=3*sin(t*PI*2/1.5);
 return{P:{lean:12+2*n,sq:.015*n,fx:7,fy:-2,L:[-94,-46,14],R:[124,-206+b,-34],Rf:0,eR:40+b*.6,eRb:14,eL:-24,eLb:-30,eye:blink(t,1.1,1.35)?'blink':'big',mouth:'w'},
 front(B){let o='';for(let i=0;i<3;i++){const u=((t/1.5+i/3)%1),r=16+u*34;const[x,y]=[318,62];o+=S(`M${x+r*.72} ${y-r*.7}A${r} ${r} 0 0 1 ${x+r*.98} ${y+r*.2}`,5,C.y,`opacity="${Math.min(1,3*(1-u)*Math.min(1,u*5)).toFixed(2)}"`)}return o}}}},
point:{d:2.4,f(t,{k,sin,PI,blink,S,C}){const h=k(t,.3,0,.5,20,.7,0,.85,20,1.05,0),p=k(t,0,0,.18,-.3,.42,1,'b',1.9,1,2.3,0);
 return{P:{y:h,sq:k(t,0,0,.2,-.13,.42,.08,.7,-.07,.85,.06,1.05,-.08,1.25,0,'b'),lean:-20*p,x:14*Math.max(0,p),fx:-20*p,L:[-96-p*66,-52-p*78,8*p],Lf:0,R:[86,-60+10*p,-16],eL:-12-34*p,eLb:-6-28*p,eR:20-20*p,eRb:125,fr:12*Math.max(0,p),eye:p>.5?'star':'dot',mouth:'open',open:k(t,0,.2,.5,.8,1.9,.7,2.4,.2)}}}},
think:{d:3.6,f(t,{k,sin,PI,step,blink,S,C}){const s=sin(t*PI*2/3.6),q=k(t,.2,0,.8,1,'b',2.9,1,3.3,0);
 return{P:{lean:9+3*s,rot:2*s,fx:step(t,0,-10,1.7,14,3,-10),fy:-7,sq:.012*sin(t*PI*2/1.2),L:[14,-74,14],R:[24,-126+3*sin(t*PI*2/.9),-30],eL:-14,eLb:-10,eR:28-4*q,eRb:125+q*40,brow:'one',eye:blink(t,1.62,2.95)?'blink':'dot',mouth:'flat'},
 front(){const y=6*sin(t*PI*2/1.8);return`<g opacity="${q.toFixed(2)}" transform="translate(332 ${(64+y).toFixed(1)}) scale(${(.4+.6*q).toFixed(2)}) rotate(10)">`+S('M-17-14C-17-34 17-36 18-14C18 2 0 2 0 20',12,C.g)+`<circle cy="40" r="7.500" fill="${C.g}"/></g>`}}}},
read:{d:4,f(t,{k,sin,PI,blink,S,F,C}){const e=((t%1)/1),fl=k(t,2.55,0,2.95,1),no=sin(t*PI*2/2);
 return{P:{feet:'sit',sq:-.1+.012*no,y:-2,fy:12,fx:k(t%1.25,0,-7,1.05,7,1.25,-7),head:0,L:[-62,-66,-22],R:[62,-66,22],eL:-22+3*no,eLb:-24,eR:26,eRb:118,fl:4*Math.max(0,sin(t*PI*2/.8)),fr:4*Math.max(0,-sin(t*PI*2/.8)),eye:blink(t,1.22,3.2)?'blink':'dot',mouth:'w'},
 mid(B,W){const c=W(0,-62),x=c[0],y=c[1];let o=`<g transform="translate(${x} ${y})"><path d="M-66-34Q-34-44 0-32Q34-44 66-34V28Q34 18 0 30Q-34 18-66 28Z" fill="${C.w}"/>`;
  o+=S('M0-31V28',3,'#e2cfb4');for(const s of[-1,1])for(let i=0;i<4;i++)o+=S(`M${s*14} ${-20+i*11}Q${s*34} ${-26+i*11} ${s*(i==3?34:54)} ${-22+i*11}`,3.4,i==1&&s<0?C.y:'#d9c3a6');
  if(fl>0&&fl<1){const w=66*Math.cos(fl*PI);o+=`<path d="M0-32Q${w*.5} ${-52} ${w}-${40+18*Math.sin(fl*PI)}V${22-14*Math.sin(fl*PI)}Q${w*.5} ${12} 0 30Z" fill="#f3e2c6"/>`}return o+'</g>'}}}},
talk:{d:2.8,f(t,{k,sin,PI,blink}){const m=Math.abs(sin(t*PI*2/.56))*.6*k(t,0,1,1.9,1,2.1,.1,2.4,.1,2.6,1),a=sin(t*PI*2/1.4);
 return{P:{lean:6*a,sq:.02*sin(t*PI*2/.7),fx:7*a,L:[-104-10*a,-84-24*Math.max(0,a),12],R:[104-10*a,-84-24*Math.max(0,-a),-12],Lf:0,Rf:0,eL:-10-3*a,eLb:-8,eye:blink(t,.9,2.2)?'blink':'dot',mouth:'open',open:m+.12}}}},
hug:{d:3.8,f(t,{k,sin,PI,S,F,C}){const o=k(t,0,1,.55,1,.9,0,'b',3.3,0,3.75,1),s=k(t,.9,0,1.2,1,3.1,1,3.4,0),r=sin((t-.9)*PI*2/1.1)*s;
 return{P:{rot:4.5*r,sq:k(t,0,0,.5,.05,.85,-.08,1.15,.0,'b',3.4,0,3.8,0)-.015*s*Math.abs(r),fy:4*s,fx:3*r,L:[-24-118*o,-46-90*o,22-12*o],R:[24+118*o,-34-100*o,-22+12*o],Lf:1,Rf:1,eL:-14-18*s,eLb:-10-30*s,eR:24,eRb:120,cheek:1+.3*s,eye:s>.4?'shut':'happy',mouth:s>.4?'w':'open',open:.7},
 mid(B,W){const c=W(0,-84),q=s;let z=`<g transform="translate(${c[0]} ${c[1]}) rotate(${4*r-5}) scale(${(1+.05*q).toFixed(3)} ${(1-.06*q).toFixed(3)})"><path d="M-50-50Q-52-58-44-58H30L52-37V44Q52 53 43 53H-42Q-51 53-51 44Z" fill="${C.w}"/><path d="M30-58V-43Q30-37 36-37H52Z" fill="#e6d3b6"/>`;
  for(const e of[-1,1])z+=q>.5?S(`M${e*17-7} -8q7-9 14 0`,4.5,C.k):`<circle cx="${e*17}" cy="-10" r="4.800" fill="${C.k}"/>`+S(e<0?'M-25-23L-10-18':'M25-23L10-18',4,C.k);
  z+=q>.5?`<ellipse cx="-29" cy="2" rx="7" ry="5" fill="${C.ch}" opacity=".7"/><ellipse cx="29" cy="2" rx="7" ry="5" fill="${C.ch}" opacity=".7"/>`+S('M-7 4q7 8 14 0',4.5,C.k):S('M-9 10q9-10 18 0',4.5,C.k);
  return z+'</g>'},
 front(){let z='';for(let i=0;i<3;i++){const u=(t-1.2-i*.5)/1.3;if(u>0&&u<1){const x=[40,352,20][i]+8*sin(u*8),y=150-110*u;z+=`<path transform="translate(${x} ${y}) scale(${.5+.5*Math.min(1,u*5)})" opacity="${Math.min(1,3*(1-u))}" d="M0 14C-24-4-14-20 0-9C14-20 24-4 0 14Z" fill="${i==1?C.y:C.r}"/>`}}return z}}}},
cheer:{d:1.9,f(t,{k,sin,PI,S,C}){const u=(t-.32)/.62,air=u>0&&u<1,h=air?4*u*(1-u)*84:0,a=k(t,0,0,.28,-.3,.45,1,1.0,1,1.5,0);
 return{P:{y:h,sq:k(t,0,0,.26,-.24,.36,.14,.6,.03,.92,.08,1.02,-.22,1.22,.08,1.4,-.03,1.6,0),L:[-96-32*a,-52-150*a,10],R:[96+32*a,-52-150*a,-10],Lf:0,Rf:0,eL:-9-10*a,eR:20-6*a,eRb:125-70*a,rot:air?6*sin(u*PI*2):0,eye:a>.4?'squeeze':'happy',mouth:'open',open:.4+.6*Math.max(0,a)},
 behind(){if(t<.42||t>1.5)return'';const u=(t-.42)/1.08,q=1-(1-u)**2.4;let z='';for(let i=0;i<9;i++){const an=-PI*(.08+i*.105),r=60+150*q,x=200+r*Math.cos(an)*1.02,y=210+r*Math.sin(an)+60*u*u;const c=[C.y,C.r,C.g][i%3];z+=i%2?`<circle cx="${x}" cy="${y}" r="${7*(1-u*.6)}" fill="${c}" opacity="${Math.min(1,3*(1-u))}"/>`:S(`M${x} ${y}l${10*Math.cos(an+u*5)} ${10*Math.sin(an+u*5)}`,7,c,`opacity="${Math.min(1,3*(1-u))}"`)}return z}}}},
hide:{d:3.8,f(t,{k,sin,PI,step}){const c=k(t,.35,0,.75,1,'b',3.1,1,3.5,0),p=k(t,1.7,0,1.95,1,'b',2.75,1,2.88,0),q=c>.9?sin(t*42)*(p<.2?1:.2):0;
 return{P:{earFront:c>.12?1:0,sq:-.09*c,x:1.2*q,rot:-3*p,fx:-8*p,eye:t<.4?'dot':p>.3?'big':'tiny',mouth:t<.5||t>3.3?'wob':'w',
  L:[-92+(48-54*p)*c,-52-(62+84*p)*c,10-32*c+30*p],R:[92-48*c,-52-62*c,-10+32*c],eL:-9-(164-68*p)*c,eLb:-6*(1-c)-8*p,eR:20+153*c,eRb:125*(1-c),stiff:2.2,brow:t<.5?-5:0,cheek:1.15}}}},
melt:{d:4,f(t,{k,sin,PI,C,S}){const m=k(t,0,0,.25,.03,1.5,1,2.95,1,3.05,1.08,3.25,-.12,3.5,.05,3.7,0),q=Math.max(0,m);
 return{P:{sq:-.62*q+(m<0?-m*1.2:0),wide:1-.34*q,y:m<0?-m*220:0,fy:18*q,L:[-92-34*q,-52+30*q,10],R:[92+34*q,-52+30*q,-10],eL:-9-84*q,eLb:-6-14*q,eR:20+74*q,eRb:125-105*q,stiff:.8,eye:q>.75?(t<2.7?'shut':'dot'):q>.3?'blink':'dot',mouth:q>.4?'o':'flat',open:.2+.25*sin(t*4),cheek:1},
 front(){if(t<1.7||t>2.9)return'';const u=(t-1.7)/1.2;return S(`M${196+4*sin(u*9)} ${232-40*u}q-9-10 0-19t0-19`,6,C.g,`opacity="${Math.min(1,3*(1-u)*Math.min(1,u*6))}"`)}}}},
sleep:{d:5.2,f(t,{k,sin,PI,step,F,S,curve,C}){
 // asleep on the pillow, the sun comes up, it lifts its head, stares at nothing, drops back down
 const up=k(t,1.1,0,1.65,1,'b',4.0,1,4.2,0),br=sin(t*PI*2/2.6)*(1-up),hit=k(t,4.12,0,4.22,1,4.6,0),sun=k(t,.5,0,1.1,1,'b',4.3,1,4.75,0),sway=sin((t-1.6)*PI*2/2.4)*up;
 const eyes=up<.45?'shut':t<2.05?['half','half']:t<2.55?'blank':t<2.8?['half','blank']:t<2.98?['shut','half']:t<3.75?'blank':['half','half'];
 const wob=Math.floor(t*5),j=(i,a)=>a*sin(i*12.9+wob*7.3);
 return{P:{feet:'none',shadow:0,y:k(up,0,-5,1,-8),sq:-.55+.43*up+.015*br-.08*hit,wide:1-.27*(1-up)+.03*hit,rot:-3-2*sway,lean:-7*up+2*sway,fx:-6,fy:-12+12*up,eyeX:41,
  L:[-300,0,0],R:[300,0,0],noArms:1,eL:-40+22*up,eLb:-52+30*up,eR:52-26*up,eRb:96+20*up,eye:eyes,mouth:up<.45?'o':'gape',open:up<.45?.1:.5+.3*sway,cheek:1.05},
 behind(B){let z='';if(sun>.02)z+=`<circle cx="338" cy="${(34+26*(1-sun)).toFixed(1)}" r="${(80*sun).toFixed(1)}" fill="#ffe08c"/>`;
  return z},
 mid(B){ // bed hair
  const h=(x,a,l)=>{const[p,q]=[B(x-7,-249),B(x+7,-249)],T=B(x+a,-252-l);return F(`M${p[0]} ${p[1]+6}Q${(p[0]+T[0])/2-3} ${(p[1]+T[1])/2} ${T[0]} ${T[1]}Q${(q[0]+T[0])/2+3} ${(q[1]+T[1])/2+3} ${q[0]} ${q[1]+6}Z`,C.p)};
  let z=h(-10,-17,30)+h(-1,1,46)+h(8,17,32);
  if(t>1.25&&t<2.3){const u=(t-1.25)/1.05;for(let i=0;i<5;i++){const a=(-90+i*72)*PI/180,r=15+9*u;z+=S(`M${30+r*Math.cos(a)} ${190+r*Math.sin(a)}l${11*Math.cos(a)} ${11*Math.sin(a)}`,5.5,C.k,`opacity="${Math.min(1,3*(1-u))}"`)}}
  return z},
 front(B){const d=10*hit+7*(1-up),y=y=>y;
  const P=[[48,330],[112,318+d*.5],[200,316+d],[290,319+d*.5],[352,326],[374,352],[362,388],[330,402],[200,406],[70,403],[36,390],[28,356]].map((p,i)=>[p[0]+j(i,1.3)+(p[0]-200)*.03*hit,p[1]+j(i+20,1.3)]);
  const D=curve(P,1);let z=F(D,'#fffdf8')+S(D,6,C.k,'stroke-dasharray="560 16 330 12"')+S(`M62 352q14 5 22 14M346 366q-14 1-22 8`,4,C.k);
  // paws hang over the edge
  for(const s of[-1,1]){const x=200+s*(74+6*(1-up)),yy=326+d*.8+(s>0?0:3);z+=`<g transform="rotate(${s*-10} ${x} ${yy})"><ellipse cx="${x}" cy="${yy}" rx="25" ry="18" fill="${C.p}"/>`+S(`M${x-7} ${yy+7}v7M${x+6} ${yy+7}v7`,3,C.pd)+'</g>'}
  if(up<.3&&t<1.1)for(let i=0;i<2;i++){const u=(t+1.0)/2.1-i*.42;if(u>0&&u<1){const s=8+9*u,x=92-34*u,q=200-110*u;z+=S(`M${x-s} ${q-s}h${2*s}L${x-s} ${q+s}h${2*s}`,6,C.g,`opacity="${Math.min(1,3*(1-u)*Math.min(1,u*6))}"`)}}
  return z}}}},
aboard:{d:1.6,f(t,{k,sin,PI,S,F,C}){const w=sin(t*PI*2/.8),st=Math.abs(w);
 return{P:{y:12*st,sq:.05*st-.045*(1-st),rot:5*w,fl:w>0?22*st:0,fr:w<0?22*st:0,L:[-94-14*w,-60-24*Math.max(0,-w),12],R:[118,-150-26*w,-18],Rf:0,eL:-26+4*w,eLb:-14,eR:34,eRb:112,eye:'happy',mouth:'open',open:.35+.5*st},
 behind(B){const h=B(118,-150-26*w),b=[h[0]+26,h[1]-92];return S(`M${h[0]-4} ${h[1]+22}L${b[0]} ${b[1]}`,7,'#8a4b33')+F(`M${b[0]} ${b[1]-4}q18 ${-10+10*w} 34 ${2}q14 6 26 ${-6*w}l-9 50q-14 6-26 0t-36-2z`,C.g)+`<path transform="translate(${b[0]+27} ${b[1]+23+3*w})" d="M-9 9V-3L0-11L9-3V9Z" fill="${C.y}" stroke="${C.y}" stroke-width="3" stroke-linejoin="round"/>`}}}},
};
module.exports={EM};
