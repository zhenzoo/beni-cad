(()=>{
"use strict"
const d=window.BeniInterfaces
const el=id=>document.getElementById(id)
const put=(id,text)=>{el(id).textContent=text}
const base="../deliveries/prototype/interfaces/"
const fmt=(value,places=3)=>Number(value).toFixed(places)
const vol=v=>fmt(v)+" V"
const mm=v=>fmt(v)+" mm"
const orange="#ff925a",mint="#8edcc8",paper="#f6f4eb",fog="#9fadad"
const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;")
const line=(x1,y1,x2,y2,color,width,dash="")=>`<line x1="${x1}" x2="${x2}" y1="${y1}" y2="${y2}" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-dasharray="${dash}"/>`
const circle=(x,y,r,fill)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`
const rect=(x,y,w,h,fill,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" rx="${r}"/>`
const label=(x,y,text,size,color=fog,anchor="start")=>`<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${color}" font-size="${size}">${esc(text)}</text>`
const press=(selector,attr,value)=>document.querySelectorAll(selector).forEach(b=>b.setAttribute("aria-pressed",String(b.dataset[attr]===value)))
const hook=(selector,attr,fn)=>document.querySelectorAll(selector).forEach(b=>b.addEventListener("click",()=>fn(b.dataset[attr])))
let which="Map18",view="trace",active="CC1",pin="cc1",offer="USB",rise=0
const desc={
 CC1:"J1.A5 直通 TP1。D1 与 R1 并联到地，R1 提供 5.1 kΩ 下拉。",
 CC2:"J1.B5 直通 TP2。D2 与 R2 并联到地，翻面后通过 B5 检测插入。",
 VBUS:"四个电源触脚汇在两处铜面。TP3 观察电容 C1 充电和 R3 上的电压。",
 GND:"TP4 连接背面地铜。7 个过孔、4 个外壳槽和 TP4 的通孔，把正面 12 处地铜接在一起。"
}
function drawBoard(b,net){
 const svg=el("port-svg"),m=b.model,w=m.width,h=m.height
 svg.setAttribute("viewBox",(view==="detail"?[w/2-8.7,h-11.8,17.4,12.4]:[-1,-1.1,w+2,h+2.2]).join(" "))
 let s=rect(0,0,w,h,"#223d39",.26)
 const isMap=b.name==="Map18"
 const chosen=net
 if(net==="GND")for(const contour of b.planes){
  const pts=contour.map(([x,y])=>x+","+(h-y)).join(" ")
  s+=`<polygon points="${pts}" fill="#386b60" fill-rule="evenodd"/>`
 }
 for(const z of m.guards){
  if(z[0].length!==2)continue
  const dots=z[1].map(q=>q[0]+","+(h-q[1])).join(" ")
  s+=`<polygon points="${dots}" stroke="#51746c" stroke-width=".066" fill="#1b302e" stroke-dasharray=".28 .22"/>`
 }
 const trace=(t,color,width)=>line(t[0],h-t[1],t[2],h-t[3],color,width)
 for(const selected of [false,true]){
  for(const [face,n,t] of m.tracks){
   if(face!=="F.Cu"||selected!==(n===net))continue
   if(selected)s+=trace(t,"#7c4727",t[4]+.25)
   s+=trace(t,selected?orange:"#81a799",t[4]+(selected ? .055 : 0))
  }
 }
 let strokes=""
 for(const pad of m.pads){
  const x=pad.x,y=h-pad.y
  if(pad.kind!=="np_thru_hole"){
   const r=pad.shape==="circle"||pad.shape==="oval"?Math.min(pad.w,pad.h)*.5:pad.ratio*Math.min(pad.w,pad.h)
   const color=pad.net===chosen?orange:pad.net.startsWith("unconnected")?"#718884":"#d0bb81"
   s+=rect(x-pad.w/2,y-pad.h/2,pad.w,pad.h,color,r)
  }
  if(pad.hole)strokes+=trace(pad.hole,"#0f1b1a",pad.hole[4])
  if(pad.ref.startsWith("TP")){
   const c=pad.net===chosen?orange:paper
   s+=label(x,y-1.52,isMap?pad.pin:pad.net,isMap?1.13:1.06,c,"middle")
   if(pad.net===chosen){
    const tip=b.access.points.find(p=>p.net===chosen)
    strokes+=circle(tip.x,h-tip.y,.12,paper)
    if(isMap){
     const i=Number(pad.pin)
     const insideX=23.75+(i-1)*.50
     strokes+=line(insideX,31.2,insideX,33.65,orange,.125)
     strokes+=label(insideX,35.45,"J1."+i,1.28,orange,"middle")
    }
   }
  }
 }
 for(const [name,q] of Object.entries(b.housings)){
  const [x0,x1,y0,y1]=q
  s+=`<rect x="${x0}" y="${h-y1}" width="${x1-x0}" height="${y1-y0}" fill="none" stroke="#d2e7dc" opacity=".46" stroke-width=".08" stroke-dasharray=".28 .24"/>`
  if(name!=="J1"&&view!=="detail")s+=label((x0+x1)*.5,h-y1-.54,name,.96,paper,"middle")
 }
 if(isMap){
  s+=label(28,3.1,"MAP 18    /    NO POWER",1.28,mint,"middle")
  const zoom=view==="detail"
  s+=label(zoom?22.6:16.8,zoom ? 31.98 : 32.32,"01",zoom ? .74 : 1.16,paper,"end")+label(zoom?33.4:39.2,zoom ? 31.98 : 32.32,"18",zoom ? .74 : 1.16,paper)
 }else{
  s+=label(21,3.1,"SENSE C    /    5 V",1.22,mint,"middle")
  s+=label(21,33.73,"USB-C",1.2,paper,"middle")
  if(view==="detail"){
   for(const [x,key] of [[19.75,"A5"],[22.75,"B5"]])s+=label(x,31.74,key,.72,key===(net==="CC1"?"A5":net==="CC2"?"B5":"")?orange:paper,"middle")
  }
  s+=label(10,18.07,chosen,1.6,orange,"middle")
  s+=label(10,19.82,"TOP",.92,fog,"middle")
 }
 svg.innerHTML=s+strokes
 svg.setAttribute("aria-label",b.name+" 顶层铜线，已选 "+net)
}
function route(){
 const b=d.boards[which],isMap=which==="Map18",m=b.model,s=b.stats
 const num=Number(el("map-pin").value),net=isMap?"M"+String(num).padStart(2,"0"):active
 const routeLength=fmt(s.wire_mm[net],2)
 const dir=base+which+"/"
 press("[data-pcb]","pcb",which)
 press("[data-port-view]","portView",view)
 press("[data-port-net]","portNet",active)
 el("map-scale").hidden=!isMap
 el("sense-traces").hidden=isMap
 el("port-svg").toggleAttribute("hidden",view==="model")
 el("port-render").hidden=view!=="model"
 if(el("port-render").getAttribute("src")!==dir+"output/top.png")el("port-render").src=dir+"output/top.png"
 el("port-render").alt=which+" 同版 KiCad 俯视装件图"
 put("port-id",which+"　/　"+m.width+" × "+m.height+" mm")
 put("port-name",isMap?"每一个焊盘，只去一个测试环":"两根配置线，各有一个测试点")
 put("map-idx",net)
 put("port-route",isMap?`J1 的第 ${num} 针沿 ${net} 到 TP1 的第 ${num} 环。三段铜线中心线合计 ${routeLength} mm。`:desc[net])
 put("port-limit",isMap?"无电源、无地平面。09 号与 10 号紧挨着，但不共享铜面。":"顶层走信号，背面为地平面。D+、D− 与两根辅助线留空。")
 el("port-dims").innerHTML=[["最小线宽",mm(s.width_mm)],["不同网络最小间距",mm(s.clearance_mm[0])],["板边到铜",mm(s.copper_edge_mm)],["直径 5.6 mm 工具净空",mm(b.access.driver_margin_mm)]].map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")
 put("port-caption",view==="model"?which+" · KiCad 顶视装配，缩放只用于阅读。":
  view==="detail"&&isMap?"局部顶视图。中间 18 片为触点，两侧宽焊盘用于固定。":
  view==="detail"? "插座局部。四条长圆槽固定外壳，两处小圆孔用于定位。":
  net==="GND"?"顶视透看。青色为背面实际地铜，橙色为顶层接地焊盘与连线。":
  "板顶视图，插口朝下。橙色表示选中的顶层铜线，虚线框标器件边界及四角工具区。")
 el("port-open").innerHTML=[[which+".pdf","原理图"],["output/copper.pdf","铜层与丝印"],[which+".kicad_pro","KiCad 工程"],["output/"+which+"-installed.step","装配 STEP"],["output/order.csv","物料"],["output/endpoints.csv","针表"],["checks.json","测量记录"]].map(([u,t])=>`<a href="${dir+u}">${t}</a>`).join("")
 drawBoard(b,net)
}
hook("[data-pcb]","pcb",x=>{which=x;view="trace";if(which==="SenseC"&&active.startsWith("CC"))active=pin.toUpperCase();route()})
hook("[data-port-view]","portView",x=>{view=x;route()})
hook("[data-port-net]","portNet",x=>{active=x;if(view==="model")view="trace";if(x.startsWith("CC"))pin=x.toLowerCase();route();cc()})
el("map-pin").addEventListener("input",()=>{if(view==="model")view="trace";route()})
const usb=d.boards.SenseC
put("slot-edge",mm(usb.stats.hole_edge_mm))
put("ring-margin",mm(Math.min(...d.boards.Map18.access.points.map(t=>t.contact_mm))))
put("gap-new",mm(usb.stats.min_foreign_hole_mm[0]))
put("gap-old",fmt(d.initial,4)+" mm")
for(const fault of d.bad) put("cc-"+({restored:"correct",open:"open",low:"low"}[fault.case]),vol(fault.voltage))
const ratings={USB:["默认",56],"1A5":["1.5 A",22],"3A":["3 A",10]}
function cc(){
 press("[data-orient]","orient",pin)
 press("[data-offer]","offer",offer)
 const X=v=>82+v/2.2*427
 let s=label(18,26,pin.toUpperCase(),16,paper)
 for(const v of [0,.5,1,1.5,2])s+=line(X(v),42,X(v),252,"#374845",1)+label(X(v),277,v+" V",15,fog,"middle")
 for(const [i,g] of d.groups.filter(z=>z.pin===pin).entries()){
  const y=76+78*i,a=g.offer===offer,shade=a?orange:"#90aa9e"
  const [title,r]=ratings[g.offer]
  const v=5*5.1/(r+5.1)
  s+=label(15,y+6,title,17,a?paper:fog)
  s+=rect(X(g.limits[0]),y-12,X(g.limits[1])-X(g.limits[0]),24,"#4f605f",4)
  s+=rect(X(g.low),y-6,X(g.high)-X(g.low),12,shade,2)
  s+=label((X(g.low)+X(g.high))*.5,y-24,fmt(g.low)+" – "+fmt(g.high),16,a?paper:fog,"middle")
  if(!a)continue
  s+=circle(X(v),y,5,paper)
  put("cc-readout",pin.toUpperCase()+"　"+vol(g.low)+" 到 "+vol(g.high))
  put("cc-explain",`按 5 V、${r} kΩ 上拉计算，标称点是 ${vol(v)}。这一档 ${g.count} 组求解值距示例边界最近还有 ${fmt(g.margin*1000,1)} mV。`)
 }
 el("cc-svg").innerHTML=s
}
hook("[data-orient]","orient",x=>{pin=x;cc();if(which==="SenseC"){active=pin.toUpperCase();route()}})
hook("[data-offer]","offer",x=>{offer=x;cc()})
function slew(snap){
 const a=d.ramps[rise],samples=a.trace,slider=el("slew-at"),stop=samples.at(-1)[0]
 slider.max=samples.length-1
 if(snap)slider.value=samples.findIndex(r=>Math.abs(r[2]-a.peak_ma)<1e-7)
 const [t,volts,ma]=samples[Number(slider.value)]
 press("[data-slew]","slew",String(rise))
 const x=us=>65+us/stop*447,y=v=>252-v/120*199
 let path=""
 for(const n of [0,30,60,90,120])path+=line(65,y(n),512,y(n),"#344341",1)+label(50,y(n)+5,n,16,fog,"end")
 path+=label(17,25,"mA",16,paper)+label(512,25,"VIN  0 → 5 V",15,fog,"end")
 for(const part of [0,.25,.5,.75,1])path+=label(x(stop*part),280,fmt(stop*part,0)+(part===1?" µs":""),15,fog,part===1?"end":"middle")
 path+=line(x(t),45,x(t),252,"#a7cabc",1,"4 5")
 path+=`<polyline points="${samples.map(p=>x(p[0])+","+y(p[2])).join(" ")}" fill="none" stroke="${orange}" stroke-linejoin="round" stroke-width="3"/>`
 path+=circle(x(t),y(ma),5,paper)
 el("slew-svg").innerHTML=path
 put("slew-time",fmt(t,2)+" µs")
 put("slew-readout",`此刻电流 ${fmt(ma,2)} mA，电压 ${vol(volts)}。本次峰值 ${fmt(a.peak_ma,2)} mA，稳定后 ${fmt(a.load_ma,2)} mA。`)
}
hook("[data-slew]","slew",x=>{rise=Number(x);slew(true)})
el("slew-at").addEventListener("input",()=>slew(false))
const faults={
 reverse:["排线反序","原理图和封装同时改错，仍能互相吻合。按试验夹具的方向逐针查，第一针实际去了第 18 环。"],
 pin:["互换 A5 与 B5","两张图里的针名都被换过。按座子触脚定义，A5 应接 CC1，B5 应接 CC2。"],
 value:["R2 错值","把 5.1 kΩ 写成 510 Ω，连通性没有变化。额定值检查和电压窗口都能发现错误。"],
 edge:["安装孔越界","直径 2.4 mm 的安装孔中心只离边 0.5 mm。把钻孔轮廓叠到板框，发现孔外伸 0.7 mm。"],
 omit:["漏画连接","漏掉测绘座第 9 针的原理图连线，两个端点悬空，板图仍保留旧网络。"],
 open:["测绘线断路","M09 缺一条通路，座子第 9 针和测试环分离。"],
 broken:["反插断路","删去 B5 到保护器件的第一段铜线，反插时 CC2 与下拉断开。"],
 short:["两线短接","在两只电阻之间加一条错线，CC1 与 CC2 短接，同时引发交叉和阻焊桥接。"],
 legacy:["孔距不足","旧排位导致四处电源或地的铜面靠孔太近。每处有两个共焊盘触脚，软件按触脚分别报告。"]
}
el("fault-chooser").innerHTML=Object.entries(faults).map(([key,p])=>`<button type="button" data-fixture-fault="${key}">${p[0]}</button>`).join("")
function fault(key){
 press("[data-fixture-fault]","fixtureFault",key)
 const n=d.errors[key]
 put("fault-label",(n?"原生检查共 "+n+" 条告警。":"原生检查未报错。")+faults[key][1])
}
hook("[data-fixture-fault]","fixtureFault",fault)
route()
cc()
slew(true)
fault("reverse")
})()
