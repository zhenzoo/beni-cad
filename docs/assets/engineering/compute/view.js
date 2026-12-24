(()=>{
"use strict";
const D=window.x5Review;
const node=id=>document.getElementById("x5-"+id);
const write=(id,value)=>node(id).textContent=value;
const ns="http://www.w3.org/2000/svg";
const peach="#ff905f", mint="#8ce2cc", cream="#fffaf1", line="#3c484d";
const mark=(parent,tag,attrs={},label)=>{
 const el=document.createElementNS(ns,tag);
 for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));
 if(label!==undefined)el.textContent=label;
 parent.append(el);
 return el;
};
const label=(svg,x,y,txt,fill=cream,anchor="start",size=16)=>mark(svg,"text",{x,y,fill,"text-anchor":anchor,"font-size":size},txt);
const stroke=(svg,x1,y1,x2,y2,color=line,size=1,dash="")=>mark(svg,"line",{x1,y1,x2,y2,stroke:color,"stroke-width":size,"stroke-dasharray":dash,"stroke-linecap":"round"});
const ring=(svg,cx,cy,r,stroke,thick,fill="none")=>mark(svg,"circle",{cx,cy,r,stroke,"stroke-width":thick,fill});
const pressed=(key,val)=>document.querySelectorAll("[data-"+key+"]").forEach(b=>b.setAttribute("aria-pressed",String(b.getAttribute("data-"+key)===String(val))));
function switches(key,fn){document.querySelectorAll("[data-"+key+"]").forEach(b=>b.addEventListener("click",()=>fn(b.getAttribute("data-"+key))))}
const C=D.photo.pin_to_px;
const xy=(x,y)=>[0,1].map(i=>x*C[0][i]+y*C[1][i]+C[2][i]);
const pos=p=>xy(...D.points[p.address]);
let pin=105, detail=false;
const img=node("map");
const layer=node("tracks");
function highlight(md){
 pin=Number(md);
 const row=D.pins[pin-1];
 const [x,y]=pos(row), mag=detail ? .14 : 1;
 const w=D.photo.width*mag,h=D.photo.height*mag;
 const ax=Math.max(0,Math.min(D.photo.width-w,x-w/2)),ay=Math.max(0,Math.min(D.photo.height-h,y-h/2));
 img.setAttribute("viewBox",[ax,ay,w,h].join(" "));
 layer.replaceChildren();
 const net=row.net;
 const neighbors=D.terminals[net]||[];
 const focus=["USB_DP","USB_DN"].includes(net)?["USB_DP","USB_DN"]:[net];
 for(const n of focus){
  if(!n||n==="GND")continue;
  const color=n===net?peach:mint;
  for(const [x1,y1,x2,y2,width,face] of D.routes[n]||[]){
   const a=xy(x1,y1),b=xy(x2,y2);
   stroke(layer,...a,...b,color,Math.max(width*C[0][0],5*mag),face==="F.Cu"?"":"10 6");
  }
  for(const addr of D.terminals[n]||[]){
   const [u,v]=xy(...D.points[addr]);
   ring(layer,u,v,Math.max(6*mag,1.5),cream,1.4*mag,color);
  }
 }
 if(detail)for(const r of D.pins){
  const [u,v]=pos(r);
  if(Math.abs(u-x)>w||Math.abs(v-y)>h)continue;
  if(r.md!==pin)ring(layer,u,v,1.22,"none",0,r.net?cream:"#8eabad");
 }
 ring(layer,x,y,23*mag,"#0d1518",9*mag);
 ring(layer,x,y,23*mag,peach,5.4*mag);
 ring(layer,x,y,4.2*mag,cream,2.2*mag,peach);
 const sign=x>ax+w*.59?-1:1,dir=y>ay+h*.60?-1:1;
 const u=x+sign*128*mag,v=y+dir*100*mag;
 stroke(layer,x+sign*16*mag,y+dir*16*mag,u,v,peach,3.2*mag);
 mark(layer,"rect",{x:u-86*mag,y:v-34*mag,width:172*mag,height:68*mag,rx:8*mag,fill:peach});
 label(layer,u,v+13*mag,"MD "+pin,"#151718","middle",39*mag);
 node("number").value=pin;
 node("less").disabled=pin===1;
 node("more").disabled=pin===D.pins.length;
 write("index","MD "+pin+"  /  "+row.address);
 write("name",row.signal||"保留位置");
 const domain=row.domain||row.reference;
 const delay=row.delay_ns==null?"":"　模组延时 "+(row.delay_ns*1000).toFixed(1)+" ps";
 write("description",(domain||"原表未列电平域")+delay);
 const ends=neighbors.filter(q=>q!==row.address);
 const signalText=net==="GND"?"地网共用铜面。71 个模组地脚都接回地网，电流分配见下方。":
 net?net+"　连接 "+ends.join("、"):"试板留空。原表信号名仅用于定位，当前板上没有对应的走线。";
 write("ends",signalText);
 const p=D.pins.filter(r=>r.address.split(".")[0]===row.address.split(".")[0]);
 const from=i=>p[i].md;
 write("range",row.address.split(".")[0]+"　MD "+from(0)+"–"+from(p.length-1));
 write("zoom",detail?"看整块板":"放大接触排");
 node("zoom").setAttribute("aria-pressed",String(detail));
 pressed("x5-md",pin);
}
node("less").onclick=()=>highlight(Math.max(1,pin-1));
node("more").onclick=()=>highlight(Math.min(D.pins.length,pin+1));
node("number").addEventListener("input",e=>highlight(e.target.value));
node("zoom").addEventListener("click",()=>{detail=!detail;highlight(pin)});
switches("x5-md",highlight);
img.addEventListener("click",e=>{
 const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(img.getScreenCTM().inverse());
 const candidates=D.pins.map(r=>{const [x,y]=pos(r);return [r.md,Math.hypot(p.x-x,p.y-y)]}).sort((a,b)=>a[1]-b[1]);
 if(candidates[0][1]<(detail?19:70))highlight(candidates[0][0]);
});
const posNames={ref:"原线宽与 1.0 Ω",match:"加宽后与 1.1 Ω",worst:"温度与线宽偏差",ten:"地针单点 10 mΩ",fifteen:"地针单点 15 mΩ",limit:"15 mΩ 下界的最差样本"};
function spread(id){
 pressed("x5-case",id);
 const r=D.branches[id],ground=r.bank.length>11;
 const svg=node("bars");
 svg.replaceChildren();
 const n=r.bank.length, base=ground?0:260;
 const sy=v=>286-(v-base)*220/(320-base),slots=465/n;
 const tick=(v,str)=>{stroke(svg,62,sy(v),529,sy(v),v===300?peach:line,1,v===300?"6 5":"");label(svg,51,sy(v)+5,str,cream,"end",15)};
 for(const value of ground?[0,100,200,300]:[260,280,300,320])tick(value,value);
 label(svg,62,23,"单针电流  /  mA",cream);
 label(svg,529,23,"MD "+r.md+"   "+(r.peak_A*1000).toFixed(2)+" mA",r.peak_A>.3?peach:mint,"end");
 label(svg,525,sy(300)-7,"300 mA",peach,"end",14);
 r.bank.forEach((md,i)=>{
  const v=r.max_each_A[i]*1000,x=64+(i+.5)*slots,h=sy(v);
  const c=v>300?peach:mint;
  const rect=mark(svg,"rect",{x:x-slots*.30,y:h,width:slots*.60,height:Math.max(.1,286-h),rx:ground ? .6 : 2,fill:c,opacity:md===r.md?1:.72,"data-md":md});
  mark(rect,"title",{},"MD "+md+"   "+v.toFixed(3)+" mA");
  rect.addEventListener("click",()=>{highlight(md);node("board").scrollIntoView({block:"center"})});
  if(!ground||i===0||i===n-1||i%12===0&&i<n-4)label(svg,x,309,md,cream,"middle",14);
 });
 label(svg,529,337,"模组引脚  /  MD",cream,"end",14);
 write("peak",(r.peak_A*1000).toFixed(2)+" mA");
 node("peak").dataset.status=r.peak_A>.3?"bad":"within";
 const delta=Math.abs(r.peak_A*1000-300);
 write("limit",posNames[id]+"，"+r.temp_C+"°C。MD "+r.md+(r.peak_A>.3?" 超出上限 ":" 低于上限 ")+delta.toFixed(2)+" mA。");
 write("legend",ground?"71 根地针轮流取较低接触电阻，其余取 90 mΩ。虚线为单针上限，各柱取本针的峰值。":"11 根供电针。每个柱子取本针在 2,048 种组合中的最高值，各柱不能相加。");
 node("locate").onclick=()=>{highlight(r.md);node("board").scrollIntoView({block:"center"})};
}
switches("x5-case",spread);
const rows=node("trade");
for(const r of D.comparisons)for(const [i,txt] of [(r.geometry==="wide"?"加宽":"原线")+"　"+r.ohm.toFixed(1)+" Ω · "+(r.tol*100).toFixed(1)+"%",(r.peak_A*1000).toFixed(2),(r.margin_V*1000).toFixed(1)].entries()){
 const el=document.createElement("span");el.textContent=txt;
 if(i===1&&r.peak_A>.3)el.className="hot";
 rows.append(el);
}
function chart(id, domain, series, low, high, ticks, unit, xlabel, limit=null){
 const target=node(id);target.replaceChildren();
 const left=61,right=523,top=42,bottom=265,end=domain.at(-1);
 const X=t=>left+(t-domain[0])*(right-left)/(end-domain[0]);
 const Y=y=>bottom-(y-low)*(bottom-top)/(high-low);
 label(target,left,22,unit,cream);
 for(const tick of ticks){
  stroke(target,left,Y(tick),right,Y(tick),tick===limit?peach:line,1,tick===limit?"6 6":"");
  label(target,left-11,Y(tick)+5,String(tick),tick===limit?peach:cream,"end",15);
 }
 for(let i=0;i<5;i++){
  const t=domain[0]+(end-domain[0])*i/4;
  label(target,X(t),292,domain[0]===0?t.toFixed(0):t.toFixed(1),cream,"middle",15);
 }
 label(target,right,319,xlabel,cream,"end",14);
 for(const [samples,color,opacity] of series)
  mark(target,"polyline",{points:domain.map((t,i)=>[X(t).toFixed(2),Y(samples[i]).toFixed(2)].join(",")).join(" "),stroke:color,"stroke-width":2.45,opacity,fill:"none","stroke-linejoin":"round"});
 return {target,X,Y};
}
const rail=D.rail, t=rail.before.plot.time_us;
function railAt(i){
 const vb=rail.before.plot.rail[i],va=rail.after.plot.rail[i];
 const c=chart("wave",t,[[rail.before.plot.rail,peach,1],[rail.after.plot.rail,mint,1]],4.56,5.11,[4.6,4.75,4.9,5.05],"核心板输入  /  V","时间  /  µs",4.75);
 stroke(c.target,c.X(t[i]),41,c.X(t[i]),265,cream,1.2,"4 4");
 ring(c.target,c.X(t[i]),c.Y(vb),4.6,cream,1.2,peach);
 ring(c.target,c.X(t[i]),c.Y(va),4.6,cream,1.2,mint);
 write("clock",t[i].toFixed(1)+" µs");
 write("v1",vb.toFixed(3)+" V");
 write("v2",va.toFixed(3)+" V");
}
node("seek").max=t.length-1;
node("seek").addEventListener("input",e=>railAt(+e.target.value));
const near=t.map((v,i)=>[i,Math.abs(v-rail.before.min_at_us)]).sort((a,b)=>a[1]-b[1])[0][0];
node("seek").value=near;
function series(id){
 pressed("x5-wave",id);
 const selected=D.usb[id],samples=selected.trace;
 const orig=D.usb.normal.trace.V;
 chart("link",samples.ns,[[orig,cream,id==="normal"?0:.45],[samples.V,id==="normal"?mint:peach,1]],-.58,.58,[-.4,0,.4],"D+ 减 D−  /  V","时间  /  ns");
 write("errors",selected.inverted_samples+" / "+D.usb.swapped.inverted_samples);
 node("errors").dataset.status=selected.inverted_samples?"bad":"within";
 write("sense",id==="normal"?"去掉首 3 个和末尾 1 个码元，余下的中点极性与输入一致。":"把 D+ 和 D− 对调，波形上下翻转。灰线保留正确接法。");
}
switches("x5-wave",series);
for(const [id,vals] of Object.entries(D.process))write(id,vals.map(v=>v.toFixed(1)).join("–")+" Ω");
for(const [id,counts] of Object.entries(D.rails))write(id,counts[1]+" / "+counts[0]);
highlight(pin);
spread("ref");
railAt(near);
series("normal");
})();
