/* พื้นหลังเคลื่อนไหวชุดเดียวกันทุกหน้าของร้าน (ฟิล์ม ปุ่มเล่น ไมค์ คลื่นเสียง ประกาย หุ่นยนต์ลอย) · ใส่ <script src="bgfx.js" defer></script> */
(()=>{const SRC=document.currentScript?document.currentScript.src:location.href;
 if(!document.getElementById('bgfx-css')){const st=document.createElement('style');st.id='bgfx-css';st.textContent=`#bgfx{position:fixed;inset:0;width:100%;height:100%;z-index:0;pointer-events:none;display:block}
body::before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;background:radial-gradient(700px 420px at 10% 20%,rgba(255,212,0,.07),transparent 70%),radial-gradient(800px 500px at 90% 80%,rgba(63,211,255,.06),transparent 70%)}
body>main,body>footer,body>section,body>header{position:relative;z-index:1}`;document.head.appendChild(st)}
 const go=()=>/* ---- พื้นหลังเคลื่อนไหว: ฟิล์ม ปุ่มเล่น ไมค์ คลื่นเสียง ประกาย และหุ่นยนต์ลอยไปมา ---- */
(()=>{let c=document.getElementById('bgfx');if(!c){c=document.createElement('canvas');c.id='bgfx';c.setAttribute('aria-hidden','true');document.body.prepend(c)}const x=c.getContext('2d');if(!x)return;const RM=matchMedia('(prefers-reduced-motion: reduce)').matches;
 let W,H,D=Math.min(devicePixelRatio||1,2),P=[],run=true;const Y='255,212,0',B='63,211,255';
 const imgs=['sara','kin','adeet'].map(k=>{const i=new Image();i.src=new URL(`../../assets/mascots/${k}_o0.png`,SRC).href;return i});
 const TYPES=['film','play','spark','wave','mic','clap','dot','dot','spark','play','bot'];
 function size(){W=innerWidth;H=innerHeight;c.width=W*D;c.height=H*D;x.setTransform(D,0,0,D,0,0);
  const n=Math.round(Math.min(34,Math.max(16,W*H/26000)));P=[];for(let i=0;i<n;i++)P.push(mk(true))}
 function mk(any){const t=TYPES[Math.floor(Math.random()*TYPES.length)],z=.35+Math.random()*.9;
  return{t,z,x:Math.random()*W,y:any?Math.random()*H:H+60,s:(t==='bot'?46:t==='dot'?3:16)*z+(t==='dot'?0:8),r:Math.random()*6.28,vr:(Math.random()-.5)*.006,
   vy:-(.12+Math.random()*.25)*z,ph:Math.random()*6.28,col:Math.random()<.78?Y:B,a:(t==="bot"?.2:.3)*z+.06,im:imgs[Math.floor(Math.random()*3)]}}
 function rr(a,b,w,h,r){x.beginPath();x.roundRect?x.roundRect(a,b,w,h,r):x.rect(a,b,w,h)}
 function draw(p,t){const s=p.s;x.save();x.translate(p.x+Math.sin(t*.6+p.ph)*10*p.z,p.y-scrollY*.06*p.z);x.rotate(p.r);x.globalAlpha=p.a;x.strokeStyle=x.fillStyle=`rgb(${p.col})`;x.lineWidth=1.6;
  switch(p.t){
  case'film':rr(-s,-s*.6,s*2,s*1.2,3);x.stroke();for(let i=-3;i<=3;i++){x.fillRect(i*s*.28-2,-s*.5,4,3);x.fillRect(i*s*.28-2,s*.38,4,3)}x.strokeRect(-s*.45,-s*.25,s*.9,s*.5);break;
  case'play':rr(-s,-s*.7,s*2,s*1.4,s*.35);x.stroke();x.beginPath();x.moveTo(-s*.25,-s*.35);x.lineTo(s*.4,0);x.lineTo(-s*.25,s*.35);x.closePath();x.fill();break;
  case'spark':{const k=1+Math.sin(t*3+p.ph)*.25;x.scale(k,k);x.beginPath();for(let i=0;i<8;i++){const a=i*Math.PI/4,l=i%2?s*.18:s*.7;x.lineTo(Math.cos(a)*l,Math.sin(a)*l)}x.closePath();x.fill();break}
  case'wave':for(let i=0;i<5;i++){const h=s*(.3+.7*Math.abs(Math.sin(t*4+i*.9+p.ph)));x.fillRect(-s+i*s*.45,-h/2,s*.22,h)}break;
  case'mic':rr(-s*.28,-s*.8,s*.56,s*.95,s*.28);x.stroke();x.beginPath();x.arc(0,-s*.1,s*.5,0,Math.PI);x.stroke();x.beginPath();x.moveTo(0,s*.4);x.lineTo(0,s*.75);x.moveTo(-s*.3,s*.75);x.lineTo(s*.3,s*.75);x.stroke();break;
  case'clap':x.strokeRect(-s,-s*.3,s*2,s*1.1);x.save();x.translate(-s,-s*.3);x.rotate(-.35-.25*Math.max(0,Math.sin(t*2+p.ph)));rr(0,-s*.45,s*2,s*.45,2);x.stroke();for(let i=0;i<4;i++){x.beginPath();x.moveTo(s*.25+i*s*.45,-s*.45);x.lineTo(s*.45+i*s*.45,0);x.stroke()}x.restore();break;
  case'dot':x.beginPath();x.arc(0,0,s,0,6.28);x.fill();x.globalAlpha=p.a*.25;x.beginPath();x.arc(0,0,s*3.5,0,6.28);x.fill();break;
  case'bot':if(p.im.complete&&p.im.naturalWidth){x.rotate(-p.r+Math.sin(t+p.ph)*.12);x.drawImage(p.im,-s,-s,s*2,s*2)}break}
  x.restore()}
 function frame(ts){if(!run)return;const t=ts/1000;x.clearRect(0,0,W,H);
  x.globalAlpha=.07;x.fillStyle=`rgb(${Y})`;const g=34,oy=(t*8+scrollY*.15)%g;for(let a=g/2;a<W;a+=g)for(let b=-g+(g-oy);b<H;b+=g)x.fillRect(a,b,1.6,1.6);x.globalAlpha=1;
  for(let i=0;i<P.length;i++){const p=P[i];if(!RM){p.y+=p.vy;p.r+=p.vr}draw(p,RM?0:t);if(p.y<-80-scrollY*.06*p.z-200)P[i]=mk(false)}
  if(!RM)requestAnimationFrame(frame)}
 size();addEventListener('resize',()=>{clearTimeout(size.t);size.t=setTimeout(size,200)});
 if(RM){addEventListener('scroll',()=>requestAnimationFrame(frame),{passive:true})}
 document.addEventListener('visibilitychange',()=>{run=!document.hidden;if(run)requestAnimationFrame(frame)});
 requestAnimationFrame(frame)})();;
 if(document.body)go();else document.addEventListener('DOMContentLoaded',go)})();
