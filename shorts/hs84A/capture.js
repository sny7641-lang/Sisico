const {chromium}=require('playwright');const fs=require('fs');
const FPS=15; const cfg=JSON.parse(fs.readFileSync('scenes.json','utf8'));
const only=process.argv.slice(2).map(Number);
(async()=>{
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:540,height:960},deviceScaleFactor:2,colorScheme:'light'});
await p.goto('file://'+process.cwd()+'/page.html#hs-84A');
await p.waitForFunction(()=>window.__T&&window.__T.P>0);await p.waitForTimeout(3000);
for(const [si,s] of cfg.scenes.entries()){
 if(only.length&&!only.includes(si+1))continue;
 const n=Math.round(s.dur*FPS);
 await p.evaluate(sh=>{__T.h.setViewOffset(540,960,0,sh*960,540,960);},s.shift||0);
 await p.evaluate(hot=>{document.querySelectorAll('.lbl').forEach((e,i)=>{e.classList.toggle('hot',hot.includes(i));e.classList.toggle('dimmed',hot.length>0&&!hot.includes(i));});},s.hot);
 for(let k=0;k<n;k++){
  const u=n>1?k/(n-1):0, e=0.5-0.5*Math.cos(Math.PI*u);
  const [A,B]=s.cam, L=(a,b)=>a+(b-a)*e;
  const pose={cx:L(A.c[0],B.c[0]),cy:L(A.c[1],B.c[1]),az:L(A.az,B.az),el:L(A.el,B.el),d:L(A.d,B.d)};
  await p.evaluate(q=>{const T=__T,[tx,tz]=T.Y(q.cx,q.cy),r=q.d*T.P,az=q.az*Math.PI/180,el=q.el*Math.PI/180;
   T.d.target.set(tx,0,tz);T.h.position.set(tx+r*Math.cos(el)*Math.sin(az),r*Math.sin(el),tz+r*Math.cos(el)*Math.cos(az));T.draw();},pose);
  await p.screenshot({path:`build/frames/s${String(si+1).padStart(2,'0')}_${String(k).padStart(4,'0')}.jpg`,type:'jpeg',quality:92});
 }
 console.log('scene',si+1,'done',n,'frames',new Date().toISOString());
}
await b.close();})();
