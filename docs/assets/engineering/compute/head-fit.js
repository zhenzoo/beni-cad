(()=>{
const f=window.beniFit
const el=k=>document.getElementById("ft-"+k)
const say=(k,v)=>el(k).textContent=v
const put=(k,v)=>el(k).innerHTML=v
const n=(v,p=3)=>Number(v).toFixed(p)
const {exchange:E,geometry:G,flex_checks:R,bridge:B,paths:history,section:S,port:P,guide:A,power:V}=f
const F=G.variants.candidate,H=f.posts[0],S0=f.straight.PCB_ISP_JX,T=f.pairs.length
const black="#071315",white="#e9f4f1",blue="#9abdd6",mint="#6debba",red="#ff866e",cream="#ffcd76",ash="#91aaa9",pi="#bc6b32",copper="#ffda78",sea="#245f58"
function surface(key){
  const canvas=el(key),g=canvas.getContext("2d"),w=canvas.width,h=canvas.height
  g.resetTransform()
  g.fillStyle=black
  g.fillRect(0,0,w,h)
  g.lineJoin="round"
  function line(x,y,u,v,color,width=3,dash=[]){
    g.beginPath();g.moveTo(x,y);g.lineTo(u,v)
    g.strokeStyle=color;g.lineWidth=width;g.setLineDash(dash);g.stroke();g.setLineDash([])
  }
  function text(s,x,y,size=34,color=white,align="left",bold=500){
    g.font=bold+" "+size+"px 'Segoe UI','Microsoft YaHei',sans-serif"
    g.textAlign=align;g.textBaseline="middle"
    g.fillStyle=color;g.fillText(s,x,y)
  }
  function box(x,y,u,v,color){
    g.fillStyle=color;g.fillRect(x,y,u,v)
  }
  function disc(x,y,r,fill,edge=null,width=3){
    g.beginPath();g.arc(x,y,r,0,Math.PI*2)
    if(fill){g.fillStyle=fill;g.fill()}
    if(edge){g.lineWidth=width;g.strokeStyle=edge;g.stroke()}
  }
  function grid(){
    for(let x=0;x<w;x+=50)line(x,0,x,h,"#142427",1)
    for(let y=0;y<h;y+=50)line(0,y,w,y,"#142427",1)
  }
  function project(xmin,zmin,k,dx=0,dy=0){
    const x=u=>dx+(u-xmin)*k,y=v=>h-dy-(v-zmin)*k
    function poly(s,color,stroke=null){
      g.beginPath()
      for(let loop of s){
        loop.forEach(([u,v],i)=>i?g.lineTo(x(u),y(v)):g.moveTo(x(u),y(v)))
        g.closePath()
      }
      g.fillStyle=color;g.fill("evenodd")
      if(stroke){g.strokeStyle=stroke;g.lineWidth=1.5;g.stroke()}
    }
    return {x,y,poly}
  }
  return {g,w,h,line,text,box,disc,grid,project}
}
function picker(key,titles,initial,fn){
  let group=el(key)
  group.replaceChildren()
  const buttons=titles.map((title,j)=>{
    const b=document.createElement("button")
    b.type="button";b.textContent=title;b.addEventListener("click",()=>change(j))
    group.appendChild(b)
    return b
  })
  function change(index){
    buttons.forEach((b,j)=>b.setAttribute("aria-pressed",String(j===index)))
    fn(index)
  }
  change(initial)
}
function setup(){
  let [a,b]=f.registration.gap_mm
  const phy=E.CPU
  say("turn","从主控 JI 的第 1 脚，沿同一根铜线走到影像 JX 的第 "+T+" 脚。两端按各自的首脚读数。")
  say("sdgap","最窄处距卡槽约 "+n(R.fine.sd_mm)+" mm。这个数只代表插好后的距离。")
  put("rail",'<span><b>'+n(H.standoff_mm,2)+' mm</b>隔套高度</span><span><b>'+n(B.span,2)+' → '+n(F.length,2)+' mm</b>排线中心线长度</span><span><b>'+n(a,4)+' → '+n(b,4)+' mm</b>C362 与 C363 的间距</span>')
  say("plane","主控和影像板从零件坐标一起上移 "+n(f.cards.CPU.transform.lift,2)+" mm。保留背面、转角和板厚后，三份旧版板图的 "+Object.values(f.cards).reduce((s,q)=>s+q.holes.length,0)+" 个安装孔都对上旧基准。两颗 100 nF 电容各移动 "+n(Math.abs(f.registration.parts.C362.delta[0]),4)+" mm，副本重开后复查本体、端头与焊点。")
  say("gauge","主控板导出的 STEP 实体厚 "+n(phy.thickness)+" mm，外侧铜与阻焊合计 "+n(phy.skin)+" mm。成品厚 "+n(phy.finished)+" mm 用于装配，螺杆与板相交体积仅按导出的实体算。")
  say("camera","旧主摄尺寸 "+f.camera.retired_size.slice(0,2).join(" × ")+" mm。8 层板重布前后，孔位没有变。装配中的候选宽 "+f.camera.active_size[0]+" mm，旧孔全在轮廓外。两侧胶层和支座只是名义贴合，固定强度与实物尺寸都待核。")
  say("drive","对 "+f.tool.driver.length+" 个螺钉位置，各用直径 "+n(f.tool.driver[0].radius*2,0)+" mm 的直杆检查从上方进入。装上顶盖后四处均被挡住。移开顶盖后，在所查体积里没有第二个挡件，尚未证明批头能啮合或把手有空间。")
  say("shoulder","螺杆和隔套内壁单边相距 "+n(H.shank_gap)+" mm，铜柱与支座单边只剩 "+n(H.seat_gap)+" mm。两者都还没有扣制造误差。")
  say("explain","同一位置比较两种装法。滑动下方进给量，跟踪排线尖端从插座口向右前进 "+n(S0.depth)+" mm。比较平直推进与沿弯道送入。")
  say("alert","弯入方案刚开始只能留 "+n(A.initial_straight)+" mm 直段。补强片超过这个长度就会进入弯区，必须先量实物。")
  say("grip","两组成年男性手指包络在距口 "+n(f.hand.grip_back_mm,0)+" mm 处捏持，直进姿态均碰到影像板。没有验证锁扣全程、工具或插拔力，暂不放行手装。")
  say("bend-source","总厚 "+n(B.gauges.reduce((a,b)=>a+b))+" mm，初筛最小内半径 "+n(G.settings.min_inside,2)+" mm。旧路径为 "+n(R.legacy.min_inside)+" mm，仅修正触面后仍只有 "+n(R.facing.min_inside)+" mm。重新分配转弯和卡槽的空间后，最小内半径为 "+n(R.candidate.min_inside)+" mm。")
  say("cover","按真实三维轮廓求距。每个转角用 12、36 和 72 段离散，卡槽间隙分别为 "+[R.coarse,R.candidate,R.fine].map(t=>n(t.sd_mm,4)).join("、")+" mm。假设末段可以弯曲，沿 "+n(A.length_mm,2)+" mm 局部路径检查 11 个位置和扫掠空间。直推使用长 "+n(S0.section)+" mm 的平直端段。仅检查局部邻件，已排除板面铜箔与阻焊细节。")
  say("count","路径表原有 "+history.original+" 条，补了 "+history.new+" 条。"+history.rows+" 行扣除 "+history.aliases.length+" 个别名后是 "+history.unique+" 条独立路径，其中 "+history.crossing.length+" 条经过本排线。此前 23 项按工程验证主题统计。连接路径和主题数量都不能代表完成了多少次返工。")
}
function axial(){
 const d=surface("axial"),{x,y,poly}=d.project(-42.45,65,30)
 d.grid()
 for(const [k,color] of [["Head_Bed1_Upper","#406172"],["Head_Post1_Foot","#c89043"],["CPU_BareStep",sea],["ISP_BareStep",sea],["Head_Post1","#51717c"],["Head_Post1_M2","#bbd2db"]]){
   poly(S[k],color,"#88bdb9")
 }
 for(const [z,title,style] of [[86.13,"主控板",mint],[80.35,"M2 螺杆",white],[77.1,"隔套",blue],[70.58,"影像板",mint],[68.8,"铜柱",cream]]){
   const from=z===80.35?-32:z===77.1?-30.33:-29.95
   d.line(x(from),y(z),578,y(z),style,2)
   d.disc(x(from),y(z),5,style)
   d.box(588,y(z)-23,200,46,black)
   d.text(title,602,y(z),33,style)
 }
 const top=f.cards.CPU.verification.mask_bounds[2],bottom=f.cards.ISP.verification.mask_bounds[5]
 d.line(860,y(top),860,y(bottom),cream)
 for(let z of [top,bottom])d.line(836,y(z),884,y(z),cream)
 d.text(n(H.standoff_mm,2),958,y((top+bottom)/2)-16,44,cream,"center",650)
 d.text("mm",958,y((top+bottom)/2)+29,29,cream,"center")
 d.text("H2  /  安装剖面",34,43,30,ash)
 d.text("导出实体",1038,700,27,ash,"right")
}
function drill(j){
 const q=f.drill[j],d=surface("radial"),{line,disc,text,box,g}=d
 d.grid()
 const step=185,xx=326,yy=377,r=step*q.radius,cut=step*f.cards.CPU.holes.find(h=>h.key==="H2").radius
 const tx=xx+step*q.offset,err=!q.fixed_fit,paint=err?red:mint
 box(0,77,621,594,sea)
 disc(tx,yy,cut,black,"#92dac8",3)
 disc(xx,yy,r,"#688392","#d0e0e7")
 if(err){
  g.save();g.beginPath();g.arc(xx,yy,r,0,Math.PI*2);g.clip()
  g.beginPath();g.rect(0,0,d.w,d.h);g.arc(tx,yy,cut,0,Math.PI*2);g.fillStyle=red;g.fill("evenodd");g.restore()
 }
 line(xx,yy-r-60,xx,yy+r+62,"#dbe6ea",2,[10,9])
 line(75,yy,567,yy,"#dbe6ea",2,[10,9])
 disc(xx,yy,7,white);disc(tx,yy,5,cream)
 text("M2",xx,yy-51,42,white,"center",700)
 text("安装孔 Ø "+n(2*cut/step,2)+" mm",32,43,30,ash)
 text("H2 孔心偏移",675,154,32,ash)
 text(n(q.offset,2)+" mm",675,209,51,white,"left",650)
 text(err?"孔壁侵入":"单边余量",675,323,32,ash)
 text(n(Math.abs(q.margin))+" mm",675,382,50,paint,"left",650)
 text("实体相交",675,493,32,ash)
 text(n(q.volume)+" mm³",675,550,48,paint,"left",650)
 if(err){
   line(xx-r+8,yy-28,65,235,red,4)
   text("干涉",62,205,31,red,"center",650)
 }
 text(j===3?"回退后重新导出":"原轴线固定",30,708,28,ash)
 text("KiCad 硬错误 "+Object.entries(E.CPU.readback.issues.drc).reduce((s,[k,v])=>s+(k.startsWith("error.")?v:0),0)+" 项",1065,707,30,mint,"right")
 el("delta").className=err?"ft-bad":"ft-good"
 put("delta","<strong>"+(err?"螺杆与板相交":j===2?"勉强避开，公差未扣":"名义位置有余量")+"</strong>"+(err?"红色显示螺杆进入板内的区域。圆弓面积乘以板厚，和 FreeCAD 实体求交一致。":"H2 与其余三个安装孔同时按原轴线检查。这里只判断名义几何。"))
 say("pair","H2 与 H4 孔距 "+n(q.pitch,2)+" mm，螺杆相距 "+n(q.pair_span,2)+" mm。两孔合计只能让出 "+n(f.drill[0].pair_gap,2)+" mm。"+(q.pair_gap<0?"还差 "+n(-q.pair_gap,2)+" mm，整板平移或转动都补不上。":"两孔的间距差未超出这项上限。"))
}
function face(isNew){
 const d=surface(isNew?"new":"old"),{poly,x,y}=d.project(-25.92,71.189,1050)
 const q=isNew?R.candidate:R.legacy, ink=isNew?mint:red,space=q.contacts.ISP.max_mm
 d.grid()
 poly(P.PCB_ISP_JX_Case,"#33484d")
 poly(P.PCB_ISP_JX_Fingers,"#958360",cream)
 const parts=isNew?[P.Study_Core,P.Study_Copper,P.Study_Seal]:P.before
 parts.forEach((a,i)=>poly(a,[pi,copper,"#adbdc8"][i]))
 const z=isNew?71.451:71.561
 d.line(x(-25.52),y(z),x(-25.62),153,ink,3)
 d.text(isNew?"露铜":"铜线",x(-25.62),121,32,ink,"center",650)
 d.line(x(-25.43),y(71.444),x(-25.28),490,cream,3)
 d.text("簧片",x(-25.25),509,31,cream)
 d.disc(x(-25.47),y(71.451),9,ink)
 d.box(37,32,185,62,"#10252a")
 d.text(isNew?"修正后":"原模型",129,64,32,white,"center",650)
 d.text(n(space)+" mm",1060,68,47,ink,"right",650)
 if(!isNew){
  const a=x(-25.406)
  d.line(a,y(z),a,y(71.451),red,5)
  for(let h of [z,71.451])d.line(a-14,y(h),a+14,y(h),red,4)
  d.text("铜面间隙",1060,121,30,ash,"right")
 }else d.text("几何贴合",1060,121,30,ash,"right")
 d.text("影像 JX　/　第 "+f.pairs[14].JX+" 脚",31,579,28,white)
 d.line(797,564,1007,564,white,4);d.text("0.2 mm",901,592,25,ash,"center")
 put(isNew?"new-text":"old-text","<strong>"+Object.values(q.contacts).reduce((s,k)=>s+k.count,0)+" / "+(T*2)+" 处几何接触</strong>"+(isNew?"三维复开后两个插座各 "+T+" 处贴合。没有测到接触压力或实际导通。":"簧片朝着绝缘层，离铜线 "+n(space)+" mm。只看网络名就会漏掉它。"))
}
function circuit(){
 const s=el("net")
 for(const a of [...f.pairs].reverse())s.add(new Option("JI "+a.JI+"　→　JX "+a.JX+"　"+a.net,String(a.JI)))
 function show(){
  const wire=f.pairs.find(t=>t.JI===Number(s.value)),d=surface("wires")
  d.text("主控 JI　/　背面",38,44,32,white)
  d.text("影像 JX　/　正面",38,380,32,white)
  d.text(wire.net,1165,46,33,mint,"right",650)
  for(const q of f.pairs){
   const k=q.index,h=64+k*39.7,mark=q.index===wire.index
   const color=mark?mint:q.net==="GND"?"#385f6a":q.net==="HEAD_5V"?"#b78641":"#48605d"
   d.box(h-11,119,22,184,mark?mint:color)
   for(let y of [119,280])d.box(h-11,y,22,23,mark?white:cream)
   if(mark||k===0||k===T-1||((k+1)%5===0&&Math.abs(k-wire.index)>1)){
    d.text(q.JI,h,90,mark?32:27,mark?mint:white,"center",600)
    d.text(q.JX,h,329,mark?32:27,mark?mint:white,"center",600)
   }
  }
  d.text("按物理顺序展开",1160,380,28,ash,"right")
  say("route","两端节距 "+n(B.pitch,1)+" mm。簧片完全落在铜宽内的名义横向余量只有 "+n(f.nominal_centre_allowance_mm,4)+" mm。还需核连接器公差和装配偏差。")
 }
 s.value=String(f.pairs[14].JI)
 s.onchange=show
 show()
}
function insertion(step,bend){
 const ctrl=A.feed_states[step],here=S0.steps[step],d=surface(bend?"guide":"flat")
 const {poly,y,x}=d.project(-30.3,70.54,141)
 d.grid()
 d.box(0,y(71.08),1100,720,sea)
 for(const [k,c] of [["JS_Case","#48616c"],["JS_Cover","#849da7"],["JX_Case","#516874"],["JX_Fingers","#c5a16a"],["JX_Latch","#b0c3c2"]]){
  poly(P["PCB_ISP_"+k],c)
 }
 const layers=ctrl.sections,collide=here.collides.PCB_ISP_JS_Case||0
 let style=bend?mint:collide?red:mint
 if(bend){
  layers.forEach((b,j)=>poly(b,j?copper:mint))
  d.line(x(ctrl.start[0]),y(ctrl.start[2]),x(ctrl.start[0]),95,mint,3,[8,7])
 }else{
  const edge=x(ctrl.tip[0]),head=edge-141*S0.section
  d.box(head,y(ctrl.tip[2]+.052),edge-head,S0.height*141,cream)
  if(collide){
    const a=Math.min(edge,x(G.settings.x_sd))
    const span=Math.max(0,a-head)
    d.g.save()
    d.g.beginPath()
    d.g.rect(head,y(ctrl.tip[2]+.052),span,S0.height*141)
    d.g.clip()
    poly(P.PCB_ISP_JS_Case,red)
    d.g.restore()
    const wall=P.PCB_ISP_JS_Case.flat().filter(p=>p[1]>ctrl.tip[2]).map(p=>x(p[0]))
    const left=Math.max(head,Math.min(...wall)),right=Math.min(a,Math.max(...wall))
    const anchor=left<right?(left+right)/2:(head+a)/2
    d.disc(anchor,y(71.53),36,null,red,4)
    d.line(anchor,y(71.53)-35,190,295,red,3)
    d.text("干涉位置",190,264,30,red,"center")
  }
 }
 d.line(x(G.settings.x_mouth),183,x(G.settings.x_mouth),y(71.08),white,2,[8,8])
 d.text("插座口",x(G.settings.x_mouth)+16,187,30,white)
 d.text("microSD",139,437,30,white,"center",650)
 d.text("JX",x(-24.92),y(72.052),32,black,"center",700)
 d.text("影像板",39,680,29,white)
 d.disc(x(ctrl.tip[0]),y(ctrl.tip[2]),10,style)
 d.text(bend?"沿弯道送入":"平直推进",29,48,34,white,"left",600)
 d.text(bend?n(ctrl.sd_gap_mm)+" mm":n(collide)+" mm³",1063,49,44,style,"right",650)
 d.text(bend?"距卡槽":"与卡座相交",1063,104,29,ash,"right")
 if(bend)put("bend-text","<strong>弯入　/　假设端部可弯</strong>离卡槽最近约 "+n(A.min_sd_mm)+" mm。"+(ctrl.bent_exposed?"此刻有 "+n(ctrl.bent_exposed)+" mm 插入段还没有展直。":"插入段已展直。仍需核对之前的弯入动作。"))
 else put("flat-text","<strong>直插　/　"+(collide?"卡座挡住了平直段":"此刻避开卡座")+"</strong>"+(collide?"圈出排线与卡座重叠的位置。相交体积按完整三维实体计算。":"只核插到底的位置会漏掉途中干涉。"))
}
function travel(){
 const slider=el("travel"),play=el("play")
 slider.max=A.feed_states.length-1
 let timer
 function show(){
  const k=Number(slider.value)
  insertion(k,false);insertion(k,true)
  say("readout",n(A.feed_states[k].advance)+" mm")
 }
 function stop(){
  window.clearInterval(timer)
  timer=undefined
  play.textContent=slider.value===slider.max?"重新演示":"逐步插入"
 }
 slider.oninput=()=>{stop();show()}
 play.onclick=()=>{
  if(timer){stop();return}
  if(slider.value===slider.max)slider.value=0
  play.textContent="暂停"
  show()
  timer=setInterval(()=>{
    slider.stepUp()
    show()
    if(slider.value===slider.max)stop()
  },450)
 }
 show()
}
function electricity(){
 const names=["四路接通","断开一路","恢复连接"]
 const stages=Object.values(V.sensitivity)
 const rise=(stages[1].round_trip_mOhm/stages[0].round_trip_mOhm-1)*100
 say("ohm","在这根 28 芯排线上，"+stages[0].feed.length+" 条铜线标为 HEAD_5V，另有 "+V.returns.length+" 条地线。只改变一条供电铜线的状态，往返电阻增加 "+n(rise,1)+"%。")
 say("limit","20 ℃ 铜导体模型。用 1 A 作为归一化计算输入，求每安培的电压降。真实工作电流、触点和负载未测。")
 say("derived","单线宽 "+n(V.section_mm[0],4)+" mm、铜厚 "+n(V.section_mm[1])+" mm。两端触点之间的铜长约 "+n(F.between_contacts,2)+" mm，考虑斜向过渡段的有效线宽后，按 "+n(F.equivalent_length,2)+" mm 等效长度计算，单线 "+n(V.stripe_mOhm,1)+" mΩ。供电和回流分别并联，再把两段电阻相加。")
 stages.forEach((v,i)=>{
   const row=document.createElement("div")
   row.innerHTML="<span>"+names[i]+"</span><i></i><b>"+n(v.round_trip_mOhm,1)+" mΩ</b>"
   row.children[1].style.width=(v.round_trip_mOhm/stages[1].round_trip_mOhm*100)+"%"
   el("bars").appendChild(row)
 })
 picker("faults",["接通","断开","恢复"],1,index=>{
  const d=surface("loop"),v=stages[index]
  d.text("主控板",35,54,36,white,"left",650);d.text("影像板",1200,54,36,white,"right",650)
  d.text("板间排线  /  供电与回流",615,54,32,ash,"center")
  d.box(34,110,185,457,sea);d.box(1021,110,185,457,sea)
  stages[0].feed.forEach((id,i)=>{
    const y=151+i*48,off=!v.feed.includes(id)
    d.text("JI "+id,124,y,30,white,"center")
    d.text("JX "+f.pairs.find(q=>q.JI===id).JX,1113,y,30,white,"center")
    const c=off?red:cream
    d.line(220,y,off?558:1020,y,c,12)
    if(off){
      d.line(680,y,1020,y,c,12)
      d.line(602,y-17,636,y+17,c,7);d.line(602,y+17,636,y-17,c,7)
    }
  })
  d.text(n(v.outgoing_mOhm,1)+" mΩ  →",621,349,34,cream,"center",650)
  V.returns.forEach((id,i)=>d.line(220,392+13*i,1020,392+13*i,"#79b9cb",6))
  for(let x of [126,1112])d.text("GND",x,456,31,white,"center")
  d.text("←  "+n(v.return_mOhm,1)+" mΩ",621,570,34,blue,"center",650)
  say("change","当前共 "+v.feed.length+" 路供电，往返 "+n(v.round_trip_mOhm,2)+" mΩ。"+(index===1?"断点在 JI "+stages[0].feed[0]+"，回流路径未变。":index===0?"并联支路按等电阻计算。":"重算值回到断开前的水平。"))
 })
}
setup()
axial()
picker("holes",["原孔位","偏移 0.25 mm","偏移 0.10 mm","复原重验"],1,drill)
face(false);face(true);circuit();travel();electricity()
})()
