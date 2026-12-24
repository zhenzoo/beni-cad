(() => {
"use strict"
const $=key=>document.getElementById(key)
const ref=window.beniField
const prefix="../reference/beni-product-research/"
const origin=n=>prefix+ref.images[n-1].path
const pad=n=>String(n).padStart(2,"0")
const ink="#f5f3ed", green="#87dac5", orange="#ff8450", line="#475356"
function text(x,y,value,anchor="start",tint=ink){
  return '<text x="'+x+'" y="'+y+'" style="fill:'+tint+'" text-anchor="'+anchor+'">'+value+'</text>'
}
function path(d,color,w=1){
  return '<path d="'+d+'" fill="none" stroke="'+color+'" stroke-linejoin="round" stroke-width="'+w+'"/>'
}
function circle(x,y,r,color,fill="none",w=1){
  return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" stroke="'+color+'" fill="'+fill+'" stroke-width="'+w+'"/>'
}
function press(block,selector,prop,hot){
  $(block).querySelectorAll(selector).forEach(b=>b.setAttribute("aria-pressed",String(b.dataset[prop]===String(hot))))
}
function missing(){ $("noSource").hidden=false }
document.querySelectorAll("[data-img]").forEach(pic=>{
  pic.onerror=()=>{missing();pic.hidden=true}
  pic.src=origin(+pic.dataset.img)
})
document.querySelectorAll("[data-photo]").forEach(el=>el.href=origin(+el.dataset.photo))
$("scanPhoto").setAttribute("href",origin(28))
const n=ref.scans[1].x.length
$("summaryPins").textContent="2 × "+n
$("pin").max=n
$("deltaX").textContent=Math.max(...ref.scans[1].x.map((x,i)=>{
  const xx=ref.scans.map(s=>s.x[i])
  return Math.max(...xx)-Math.min(...xx)
}))+" 像素"
let band=1
function chart() {
  const g=$("marks"), curve=$("scanline"), pos=Number($("pin").value)-1
  press("bands","button","band",band)
  curve.hidden=band<0
  $("pin").parentElement.hidden=band<0
  curve.style.display=band<0?"none":"block"
  if(band<0){
    g.innerHTML=""
    $("slope").textContent="图 28 局部。两排金色触点左、右两端之外还有固定结构。"
    return
  }
  const scan=ref.scans[band], sx=x=>16+(x-390)/268*528, sy=y=>79-y*.33
  let svg="", graph=path("M16 7V79H544",line)
  const y=(scan.lo+scan.hi-1)*.5
  ref.scans.forEach((s,r)=>{
    const center=(s.lo+s.hi-1)/2
    s.x.forEach((x,i)=>{
      const c=i===pos?orange:r===band?green:"#e0e6e7"
      svg+='<g class="mark" data-pos="'+(i+1)+'">'
      svg+=circle(x,center,r===band?4.2:2.6,"#101214","none",2)
      svg+=circle(x,center,r===band?4.2:2.6,c,"transparent",r===band?1.5:.9)
      svg+='<rect x="'+(x-6)+'" y="'+(center-7)+'" width="12" height="14" fill="transparent"/></g>'
    })
  })
  scan.x.forEach((x,i)=>{
    if(i===pos){
      svg+=path("M"+x+" 1073V"+(y-6)+"M"+x+" "+(y+6)+"V1182",orange,1.1)
      graph+=path("M"+sx(x)+" 8V79",orange,1.4)
    }
    if([0,4,9,14,19].includes(i)){
      svg+=text(x,1073,i+1,"middle","#fff")
      graph+=text(sx(x),98,x,"middle")
    }
  })
  graph+=path(scan.line.map((v,i)=>(i?"L":"M")+sx(390+i).toFixed(2)+" "+sy(v).toFixed(2)).join(""),green,1.8)
  scan.x.forEach((x,i)=>{graph+=circle(sx(x),sy(scan.line[x-390]),i===pos?4:2.6,"none",i===pos?orange:ink)})
  g.innerHTML=svg
  curve.innerHTML=graph
  $("sample").textContent="第 "+(pos+1)+" 列 · x "+scan.x[pos]+" px"
  $("slope").textContent="横轴为原图像素，纵轴为平均亮度。此带取 y="+scan.lo+" 至 "+(scan.hi-1)+"，列距拟合为 "+scan.step.toFixed(2)+" 像素，最大偏差 "+scan.error.toFixed(2)+" 像素。"
}
$("marks").addEventListener("click",event=>{
  const el=event.target.closest("[data-pos]")
  if(el){$("pin").value=el.dataset.pos;chart()}
})
$("bands").addEventListener("click",event=>{
  const el=event.target.closest("[data-band]")
  if(el){band=+el.dataset.band;chart()}
})
$("pin").addEventListener("input",chart)
chart()
const port=ref.ports.Sensor
$("pads").innerHTML=Object.values(ref.ports).map((p,k)=>{
  const y=10+45*k
  return text(0,y+13,k?"影像板":"感光板")+p.x.map((x,i)=>{
    const xc=69+i*9.9
    return '<rect x="'+xc+'" y="'+y+'" width="5.1" height="17" fill="'+(k?orange:green)+'"/>'+
           (i%13===0?text(xc+2.55,y+31,p.pins[i],"middle"):"")
  }).join("")
}).join("")
$("padInfo").textContent="按板上 X 坐标排列，两端各 "+port.x.length+" 个焊盘，编号方向相反。设计间距 "+port.step+" mm，首尾中心距 "+port.span+" mm。"
const power=ref.power
$("energy").textContent=power.volts+" V × "+(power.mah/1000).toFixed(2)+" Ah = "+power.product.toFixed(3)+" Wh"
$("wh").textContent="标称容量 "+power.mah+" mAh，限制充电电压 "+power.limit+" V。按标称值相乘比铭牌 "+power.printed+" Wh 小 "+power.delta.toFixed(3)+" Wh。乘积只用于核对量级，不能代替放电实测。"
const m=ref.motion
function gears(){
  const a=m.driven*.85, b=m.driver*.85, x=140, y=94, xt=31
  const phi=Math.asin((a-b)/(x-xt)), dx=Math.sin(phi), dy=Math.cos(phi)
  let out=circle(x,y,a,green,"#17302e",2)+circle(xt,y,b,green,"#17302e",2)
  for(const s of [-1,1]) out+=path("M"+(x-a*dx)+" "+(y+s*a*dy)+"L"+(xt-b*dx)+" "+(y+s*b*dy),green,2)
  out+=text(xt,y+5,m.driver,"middle")+text(x,y+5,m.driven+" T","middle")+text(116,202,"髋部同步带　"+m.modelHip+" ∶ 1","middle",green)
  const r=81, u=r*m.sun/m.ring, p=r*m.planet/m.ring
  out+=circle(374,94,r+5,line,"#182125",3)+circle(374,94,r,green)+circle(374,94,u,orange,"#442c20",1.5)
  for(let k=0;k<m.planets;k++){
    const t=k*2*Math.PI/m.planets
    const xx=374+(u+p)*Math.cos(t), yy=94+(u+p)*Math.sin(t)
    out+=circle(xx,yy,p,green,"#19312e",1.3)+text(xx,yy+5,m.planet+" T","middle")
  }
  return out+text(374,99,m.sun,"middle")+text(452,31,m.ring+" T","middle",green)+text(374,202,"旧膝关节　"+m.modelKnee+" ∶ 1","middle",orange)
}
$("gears").innerHTML=gears()
$("ratio").textContent="髋部用 "+m.driven+" ÷ "+m.driver+" 得 "+m.modelHip+"。膝部旧方案用 1 + "+m.ring+" ÷ "+m.sun+" 得 "+m.modelKnee+"。若实物确为 "+m.knee+" 倍减速，同样输出转速下，转子要多转 "+Math.round(100*(m.knee/m.modelKnee-1))+"%。"
function speed(){
  const rpm=+$("rpm").value
  $("outRpm").textContent=rpm+" r/min"
  $("rpmMath").innerHTML=[m.modelKnee,m.knee].map((v,i)=>'<div><span>'+(i?"拆机记录":"旧模型")+'</span><i style="width:'+100*v/m.knee+'%"></i><b>'+v*rpm+' r/min</b></div>').join("")
}
$("rpm").addEventListener("input",speed)
speed()
const rows=[
["髋部传动","保留","hip","同步带减速 "+m.modelHip+" 倍","附录 B 也记为 "+m.hip+" 倍。仅能互证比值。","逐一数两带轮的齿，量齿距与有效带宽。目前的 16 齿、88 齿和 6 mm 带宽仍是重建值。"],
["膝部行星级","修正","knee","四行星轮，减速 5 倍","附录 B 记录减速 6 倍。仿真模型仅限制膝角 "+m.limits.L2[0]+"° 至 +"+m.limits.L2[1]+"°。","保留 5 倍基线。对照 6 倍候选，复核轴孔、轮齿根部和电机转速。齿数组合待拆机确认。"],
["轮组与电机","待测","rotor","轮毂直驱，四类轴按各自空间建模","附录 B 记载髋与云台同型、膝与车轮同型，轮端直驱，霍尔测速。","逐一对外径、轴长、孔距、引线、极对数和霍尔相位。同型不保证端盖及轴可互换。"],
["腿部限位与支杆","修正","knee","单弹簧，髋角取仿真范围","附录 B 描述活动塑料环配合硬限位，可超过一圈。OpenBeni 髋关节跨度约 "+Math.round(m.limits.L1[1]-m.limits.L1[0])+"°。","对活动环加止挡接触检查。实物起止角、跨圈走线和弹簧刚度要另测。"],
["外壳与载荷","保留","structure","站立 166 × 215 × 218 mm，标准轮约 1.8 kg","§1.1 约 215 × 180 × 180 mm、1.75 kg，姿态和测量口径未齐。仿真连杆合计 "+m.simulationMass.toFixed(3)+" kg。","整机边界用手册。整机外挂上限 300 g 与报告所引顶部低于 200 g 分开。动态测试需记录安装高度。",2],
["收纳与触点","待测","structure","收纳高度 165 mm","§1.1、§1.4 展示螺纹安装孔、另一处四触点及收腿时的支撑。","核两视图方向、触点位置及压缩量。先量螺纹，未据此定义底座供电。",3,6],
["电池与配电","保留","bus","9 位插接，旧设计分长短片","图 09 和首轮拆机图 05 的接触区相符。铭牌支持 4 串规格。","保留插接位置数量。先后接触、单体型号、保护板尺寸和各片分配仍要核实。",9],
["隐藏接口","修正","m5","机身外部 USB-C 与电池接触座","附录 B 另记一块被结构件挡住的 USB-C 小板，18 芯向上连接。","用两块独立载板分别验证线束和标准插座。缺板端正反面、线序与协议，暂不合并。"],
["板卡与双目","待测","m2","工程复原包含 X5、A350、DDR 和存储","附录 B 描述下层多颗微控制器、双目送上层计算板。没有清晰的主芯片顶标。","32 GB 容量不能推出存储芯片型号。核上下板朝向、排线和双目同步接口，再定最小系统。"],
["相机固定","修正","camera","感光板和旧单排 JF，前脸含透明件","图 27–28 显示偏置安装耳和双排接口。§1.3 记录已切掉磨损的保护玻璃。","恢复带保护片的基准。评估可换、内退方案，检查边缘遮光和触地包络。",5,27,28],
["偏航与取景","保留","gimbal","水平转角 ±270°，身体俯仰 ±20°","§2 记录缺独立俯仰。仿真偏航约 ±"+m.limits.head_yaw_joint[1].toFixed(1)+"°，另设小幅横滚。","保留手册行程。仿真限位不能给真实线束增加行程。核卡扣、走线和端点余量。",7],
["定位与三麦","待测","m4","三麦阵列，拾音板、声孔和定位板均有候选件","图 07 可读 UWB 和测试焊盘标识，能看到左右小板、屏蔽材料和泡棉。","逐个确认三路声孔与拾音板的对应关系。照片不能给出滤网阻抗、麦克风料号或射频隔离。",7,8],
["前脸灯与控制","待测","interaction","眼部灯效按成像位置重建","§1.2 显示亮点会随手势移动。附录 B 仅称结构简单。","核灯珠数量、扩散片和下层控制板。App 动作入口不能证明控制芯片型号。",4,22],
["运动与地面","保留","motion","铺装最高 8 m/s，铺装跟随最高 6 m/s","手册将草地 5 m/s 限于越野轮与平整短草。自动避障要求限速设置低于 5 m/s。","分开验证轮胎和驱动模式。手册跳高 25 cm、产品页 25.4 cm 与单次实拍各自记录。"]
]
function matrix(filter){
  press("filters","button","filter",filter)
  const visible=rows.filter(d=>filter==="全部"||d[1]===filter)
  $("showCount").textContent=visible.length+" / "+rows.length+" 项"
  $("matrix").innerHTML=visible.map(([name,tag,key,old,evidence,todo,...pics])=>{
    const code=tag==="修正"?"revise":tag==="待测"?"hold":"keep"
    const links=pics.map(i=>'<a href="'+origin(i)+'">图 '+pad(i)+'</a>').join("")
    return '<div class="matrixRow"><div><h3>'+name+'</h3><span class="tag '+code+'">'+tag+'</span></div><div><label>旧模型与规格</label>'+old+'<div class="fine"><a href="SPEC-002-产品规格书.html#'+key+'">原规格 ↗</a></div></div><div><label>新证据</label>'+evidence+'<div class="fine">'+links+'</div></div><div><label>设计处理</label>'+todo+'</div></div>'
  }).join("")
}
$("filters").innerHTML=["全部","修正","保留","待测"].map(k=>'<button data-filter="'+k+'">'+k+'</button>').join("")
$("filters").onclick=ev=>{if(ev.target.dataset.filter)matrix(ev.target.dataset.filter)}
matrix("全部")

function jumping(){
  const {jump,curves,fixed}=window.BeniMotion
  const labels={before:"20 · 原约束",lower:"20 · 只降上限",switch:"20 · 调整换向",hot:"20 · 热态",brake:"20 · 热态落地",margin:"20 · 全程预留",air:"20 · 热态修正",nominal:"21",edge:"21.5",reserve:"21.5 · 调整换向",higher:"22",control:"25 · 对照"}
  const kNames={take20_trace:"跳跃 25 cm",eco05_trace:"跳跃 20 cm",sprint02:"冲刺 02",sprint19:"冲刺 19",sprint51:"冲刺 51",follow07:"跟随 07",rollin02:"滚入 02"}
  const pk=k=>jump[k].with_events.metrics.pack_A.toFixed(2)
  const t=jump.switch
  const old=fixed.eco05_trace
  const amps=a=>a.electrical.pack_A.toFixed(2)
  $("underLoad").textContent="公开整机约 1.75 kg。标准轮模型从 "+old.legacy.kg.toFixed(3)+" kg 变为 "+old.candidate.kg.toFixed(3)+" kg。同一段 20 cm 动作的电池峰值从 "+amps(old.legacy)+" A 升至 "+amps(old.candidate)+" A，还出现回流。重算低压动作后，膝关节换向附近仍超预算。约束换向前后的功率后，全程峰值从 "+pk("before")+" A 降到 "+pk("switch")+" A。升到 65 ℃ 后需重新调整动作，修正后峰值 "+pk("air")+" A。"
  const picker=$("timePick"),graph=$("loadPlot")
  $("jumpList").innerHTML=Object.keys(jump).map(k=>'<button data-jump="'+k+'">'+labels[k].replace(/^[.\d]+/,n=>n+" cm")+'</button>').join("")
  const row=cells=>'<div>'+cells.map(s=>'<span>'+s+'</span>').join("")+'</div>'
  $("fixedTrace").innerHTML=row(["旧动作","原模型 A","换件 A","换件后"]) + Object.entries(fixed).map(([k,s])=>{
    const n=s.candidate,p=n.electrical
    return row([kNames[k],amps(s.legacy),amps(n),p.pack_A>15?"电流超限":p.minimum_pack_A<0?"出现回流":Object.keys(p.issues).length?"驱动告警":"未触发电气告警"])
  }).join("")
  let currentKey,zoom="all",display=[],abscissa
  const fixedN=(x,n=2)=>x.toFixed(n)
  function report(key){
    currentKey=key
    const trial=jump[key],d=trial.decision
    press("jumpList","button","jump",key)
    $("noMotion").hidden=d.converged
    $("leapGrid").hidden=$("sampleDetail").hidden=!d.converged
    if(!d.converged){
      const why=d.status==="Maximum_Iterations_Exceeded"?"本轮已达到迭代次数上限。":"本轮没有收敛。"
      $("noMotion").textContent=(d.goal*100).toFixed(1)+" cm · 第 "+d.steps+" 轮没有得到可回放动作。"+why+"记录的约束残差为 "+d.residual[0].toPrecision(4)+"。无法给出电池峰值，也无法据此判断最高跳跃能力。"
      return
    }
    const cfg=trial.input.spec, a=trial.with_events.metrics,p=trial.replay["7200"].motion, event=trial.switches[0], cold=trial.corners["14.40V-22mOhm"]
    const commentary={
      before:"换向时，平滑功率估算把驱动和反拖混在一起，漏掉了短峰。",
      lower:"仅把求解上限从 14.35 A 降到 14.20 A，换向一侧依然超限。",
      switch:"在换向段补查驱动侧功率，并额外留出 "+t.input.guard.reserve_W+" W。峰值移到落地后。",
      hot:"将绕组温度设为 65 °C 后重新求解。落地瞬间仍需核对两个求解节点之间的电流。",
      brake:"保持 65 °C。再为落地后九个区间留出功率余量，观察峰值是否转移。",
      margin:"为整段多留 "+trial.input.reserve_W+" W。腾空后出现另一个短峰，比只修落地段更高。继续检查腾空相邻节点之间的功率。",
      air:"保留换向和落地约束，在腾空初段单独限制功率。每秒 14,400 点复算仍低于预算。最差工况只有 "+fixedN(cfg.limit-a.pack_A)+" A 余量，仍需实测。",
      nominal:"电压较高时留有电流余量，降到 14.4 V 后同一动作超限。",
      edge:"以 14.70 A 为预算的求解器给出动作。细看换向，短峰越过 15 A。",
      reserve:"同样高度，在换向区间增加独立约束。还要逐项比较弱电池和落地情况。",
      higher:"该组结果只适用于列出的初始速度和供电。",
      control:"将优化器上限放宽至 "+cfg.limit+" A 以保留反例。过流持续时间按采样积分估算。"
    }
    $("attempt").textContent=cfg.voltage.toFixed(2)+" V · 单芯 "+(cfg.cell*1000).toFixed(0)+" mΩ · "+cfg.temp+" °C"
    $("ampResult").textContent=pk(key)+" A 峰值　/　"+cfg.limit.toFixed(2)+" A 预算"
    $("jumpInfo").textContent=commentary[key]+(event?" 膝换向 "+(event.time_s*1000).toFixed(2)+" ms，电流从 "+event.current_A.map(x=>x.toFixed(2)).join(" A 到 ")+" A。":"")+(a.over15_ms>0?" 高于 15 A 约 "+fixedN(a.over15_ms)+" ms。":"")
    $("corners").innerHTML=row(["电源组合","单芯 17 mΩ","单芯 22 mΩ"])+[15.95,14.4].map(volts=>row([volts.toFixed(2)+" V",...[17,22].map(cell=>{
      const v=trial.corners[volts.toFixed(2)+"V-"+cell+"mOhm"]
      return '<b class="'+(v.reject.length?"hot":"")+'">'+v.metrics.pack_A.toFixed(2)+" A"+(v.reject.length?" ×":"")+'</b>'
    })])).join("")
    const warm=trial.warm
    $("thermal").textContent=warm?"旧规格热态 · 65 ℃、14.4 V、单芯 21 mΩ。"+(warm.metrics?"峰值 "+warm.metrics.pack_A.toFixed(2)+" A"+(warm.reject.length?"，有越界。":"。"):"电源迭代未收敛。"+fixedN(warm.time_s*1000,2)+" ms 已需 "+fixedN(warm.required_W)+" W，按 15 A 最多供 "+fixedN(warm.source_at_15A_W)+" W。热态峰值未知。"):""
    $("lowWarn").textContent="× 表示至少一项越界。"+(cold.reject.length?"低电压高内阻组合需换动作或重新评估驱动能力。":"低电压高内阻组合下，六路驱动最少还有 "+cold.metrics.six_channel_voltage_reserve_V.toFixed(3)+" V 电压余量。")
    $("reserves").innerHTML=["每秒 1,800 点的峰值 "+fixedN(d.power.pack_A,3)+" A，每秒 7,200 点为 "+fixedN(trial.replay["7200"].power.pack_A,3)+" A。"+(trial.replay["14400"]?"每秒 14,400 点为 "+fixedN(trial.replay["14400"].power.pack_A,3)+" A。":"")+"补查 "+trial.additional_samples+" 个着地阶段采样点后为 "+fixedN(a.pack_A,3)+" A。",
      "起始速度 "+trial.input.initial+" m/s，重心离地瞬间的竖直速度 "+fixedN(p.velocity_m_s[1],3)+" m/s。轮胎底部最高 "+fixedN(p.height_mm,1)+" mm，重心在空中升高 "+fixedN(p.com_rise_mm,1)+" mm。",
      "整段电池输出 "+fixedN(p.e_pack_J)+" J，整机动能峰值 "+fixedN(p.peak_kinetic_J)+" J。辅助负载 "+cfg.load+" W，电机磁通密度 "+cfg.field+" T，母线温度 "+cfg.bus_temp+" °C。",
      "膝峰值扭矩 "+fixedN(p.knee_torque_Nm,3)+" N·m，最小驱动电压余量 "+fixedN(a.six_channel_voltage_reserve_V,3)+" V。摩擦系数 "+cfg.mu+"，最小切向余量 "+p.friction_margin_N.toPrecision(3)+" N。俯仰力矩残差峰值 "+fixedN(p.pitch_residual_Nm,4)+" N·m，未证明完全自由平衡。"].map(s=>"<p>"+s+"</p>").join("")
    plot()
  }
  function position(index){
    picker.value=index
    const [time,value,z,speed,bus]=display[index]
    $("cursor").setAttribute("transform","translate("+abscissa(time)+",0)")
    $("tamp").textContent=(time*1000).toFixed(2)+" ms"
    $("jumpLabel").textContent="电池 "+fixedN(value)+" A　母线 "+fixedN(bus)+" V　离地 "+fixedN(z,1)+" mm　膝角速度 "+fixedN(speed,2)+" rad/s"
  }
  function plot(){
    const points=curves[currentKey],trial=jump[currentKey],a=trial.with_events.metrics
    const pivot=zoom==="knee"&&trial.switches.length?trial.switches[0].time_s:a.pack_peak_s
    display=zoom==="all"?points:points.filter(v=>Math.abs(v[0]-pivot)<(zoom==="knee" ? .006 : .032))
    press("stretch","button","domain",zoom)
    const begin=display[0][0],end=display.at(-1)[0],x=t=>51+(t-begin)*496/(end-begin)
    abscissa=x
    const top=Math.max(18,Math.ceil(Math.max(...display.map(v=>v[1]))+1)),lo=zoom==="all"?0:Math.min(13,Math.floor(Math.min(...display.map(v=>v[1]))))
    const y=i=>147-(i-lo)*119/(top-lo),h=z=>268-z*.255
    let svg=text(51,15,"电池电流 · A","start",green)+text(51,182,"轮胎底部离地 · mm","start",ink)
    const stroke=(key,axis,tint)=>path(display.map((r,i)=>(i?"L":"M")+x(r[0])+" "+axis(r[key])).join(""),tint,2.25)
    for(let n of [lo,15,top])svg+=text(40,y(n)+5,n,"end",n===15?orange:ink)+path("M51 "+y(n)+"H547",n===15?orange:line)
    for(let n of [0,100,200])svg+=text(40,h(n)+5,n,"end")+path("M51 "+h(n)+"H547",line)
    for(let n=0;n<=4;n++){
      const t=begin+(end-begin)*n/4
      svg+=text(x(t),296,(t*1000).toFixed(zoom==="all"?0:1)+(n===4?" ms":""),n===4?"end":n===0?"start":"middle")
    }
    graph.innerHTML=svg+stroke(1,y,green)+stroke(2,h,ink)+'<g id="cursor">'+path("M0 23V272",orange,1.5)+'</g>'
    picker.max=display.length-1
    position(display.reduce((i,v,n)=>Math.abs(v[0]-pivot)<Math.abs(display[i][0]-pivot)?n:i,0))
  }
  graph.onclick=e=>{
    const box=graph.getBoundingClientRect(), px=(e.clientX-box.left)*570/box.width
    position(display.reduce((i,v,j)=>Math.abs(abscissa(v[0])-px)<Math.abs(abscissa(display[i][0])-px)?j:i,0))
  }
  picker.oninput=()=>position(+picker.value)
  $("jumpList").onclick=e=>{if(e.target.dataset.jump)report(e.target.dataset.jump)}
  $("stretch").onclick=e=>{if(e.target.dataset.domain){zoom=e.target.dataset.domain;plot()}}
  report("air")
}
if(window.BeniMotion)jumping()

const shots=[
["前空翻","§3.3 软垫边有尺。用于看起跳、翻转和落地次序。",4.7],
["后空翻","同场地反向翻转。不能从文件帧率直接反推执行器转速。",4.6],
["地毯侧翻","落地后末段有人手接触。动作完成与外力扶持要分开标注。",27,43],
["垂直跳跃","04 是直跳。原文把同组图注标成 22 mm 以上，尺子与轮子不在同一测量平面。按图中轮心复查，绝对高度待标定。",0,159,216],
["水泥侧翻","落地后姿态调整明显。与地毯段对看，地面会改变恢复过程。",10.1],
["水泥侧翻失衡","先触地失衡，后续重新直立。把两次姿态分开，不能只看末帧。",14.65,25.03],
["坡面往返","§3.3 标注 30°。可见坡面往返，镜头透视无法独立校准坡角。",16.6],
["C2242 · 翻滚","两条弯形物先后与机身分离。注意靠上那条的翻转和下方那条的落点。末段在中间踏步恢复直立。",16,19,23.96],
["C2243 · 退落","方形物原先紧贴机头，随后与机头间出现空隙并向左移动。机身翻落下层后重新站起。",17.15,22.56],
["C2244 · 回落","左上踏步从首帧就有一个方形物体。不能据此再记一次脱落，也未确认它与 09 中的物体相同。",13.7,19,22.3],
["C2246 · 两级通过","同一条片中连续登上两级。供比较落脚位置和姿态。",6.2,10.48],
["低机位拍摄","§4.1 从贴地机位拍摄另一台样机。不能把画面中的主体当作拍摄设备。",5.2],
["户外跟拍","能看到运动中的人物和背景。文件本身不包含控制器模式日志。",5.3],
["Pilot 模式切换","这是屏幕录制。界面显示可选项，不说明下层已经完成了动作。",19,33],
["侧方跟随","§5 标注为 Side。留意横向距离的变化。",6,13],
["焦点跟随","§5 标注为 Spotlight。观察画面里主体保持的位置。",5.3,11],
["环绕","§5 标注为 Circle。结合地面和背景判断相机运动。",7.2,23],
["室内跟拍 · 短版","和 19 的开头属于同一次过程。注意楼梯口掉落时画面方向。",36,40.5],
["室内跟拍 · 完整版","人物出画后护栏方向突变，后续可见人手进入。没有目标跟踪、双目深度和驱动日志，不能判定是跟拍、避障还是平衡环节先失效。",36,40.5,46.7]
]
const clip=$("clip"), movie=$("movie"), jump=ref.videos[3], points=jump.centres
const apex=points.findIndex(t=>t[2]===Math.min(...points.map(p=>p[2])))
const duration=v=>v.seconds.toFixed(2)+" s"
$("rise").textContent=jump.rise.toFixed(2)
$("riseText").textContent="视频 04 按原比例缩到 306 × 544 像素。首帧到第 "+points[apex][0]+" 帧，同侧轮心上移 "+jump.pixels+" 像素。轮径中位数 "+jump.diameter+" 像素。这个比例描述画面位移，不能直接得出整机重心或离地高度。"
clip.innerHTML=shots.map(([title],i)=>'<option value="'+(i+1)+'">'+pad(i+1)+'　'+title+'</option>').join("")
let v, target, current=0
const axisX=n=>44+429*n/points[points.length-1][0]
const axisY=p=>119-(points[0][2]-p[2])*.363
function renderTrace(){
  let h=""
  for(const d of [0,80,160,240]){
    const y=119-d*.363
    h+=path("M44 "+y+"H476",line)+text(36,y+5,d,"end")
  }
  h+=text(44,15,"上移 · px")
  for(const f of [0,100,159,216])h+=text(axisX(f),145,(f/v.fps).toFixed(2)+"s","middle")
  h+=path(points.map((p,j)=>(j?"L":"M")+axisX(p[0])+" "+axisY(p)).join(""),green,2)
  for(const p of points)h+=circle(axisX(p[0]),axisY(p),p[0]===current?6:3,ink,p[0]===current?orange:green)
  $("trace").innerHTML=h
}
function syncFrame(which){
  current=Math.min(v.count-1, Math.max(0,which))
  $("clock").textContent="视频 "+pad(v.id)+"　"+(current/v.fps).toFixed(3)+" s　/　"+duration(v)+"　·　帧 "+current+"　·　"+v.fps.toFixed(2)+" fps"
  $("tracking").innerHTML=""
  $("play").textContent=movie.paused?"播放":"暂停"
  detail()
  for(const b of $("storyRow").children)b.setAttribute("aria-pressed",String(+b.dataset.n===current))
  if(v.id!==4)return
  let nearest=0
  for(let j=0;j<points.length;j++)if(Math.abs(points[j][0]-current)<Math.abs(points[nearest][0]-current))nearest=j
  const [n,x,y,r]=points[nearest]
  $("frame").value=nearest
  $("frameout").textContent=(n===current?"":"邻近 ")+"F"+n+" · "+(points[0][2]-y)+" px"
  if(n===current&&movie.paused&&!movie.error){
    $("tracking").innerHTML=circle(x,y,r,"#191f1f","none",3)+circle(x,y,r,orange,"none",1.7)+circle(x,y,2,ink,orange)+
      path("M"+(x-10)+" "+y+"h20M"+x+" "+(y-10)+"v20",ink,1.2)
  }
  renderTrace()
}
function seek(n){
  movie.pause()
  const point=Math.max(0,Math.min(v.count-1,Math.round(n)))
  target=point
  if(movie.readyState>=1)movie.currentTime=(point+.25)/v.fps
  syncFrame(point)
}
const evidence=[4,8,9,10,11,18,19]
const records={4:"直跳",8:"翻滚",9:"头顶分离",10:"已有物体",11:"连续上阶",18:"跟拍短段",19:"跟拍长段"}
const focal={4:159,8:441,9:338,10:0,11:205,18:1194,19:1194}
$("record").innerHTML=evidence.map(n=>'<button data-record="'+n+'">'+pad(n)+' '+records[n]+'</button>').join("")
$("record").onclick=event=>{
  const id=+event.target.dataset.record
  if(id)open(id,focal[id])
}
function detail(){
  const figure=$("enlarge"), mark=(v.cues||[]).find(r=>r.frame===current)
  for(const item of $("cue").querySelectorAll("[data-time]"))item.setAttribute("aria-pressed",String(+item.dataset.time===current))
  const roi=mark?.roi
  figure.hidden=!roi||!movie.paused||movie.seeking||movie.readyState<2||target!==undefined||readClock()!==current||!!movie.error
  if(figure.hidden)return
  const canvas=$("detail")
  canvas.width=roi[2]
  canvas.height=roi[3]
  canvas.getContext("2d").drawImage(movie,...roi,0,0,roi[2],roi[3])
  const [x,y,w,h]=roi
  const bbox=[x,y,w,h].map((a,i)=>a*(i%2?544/v.h:306/v.w))
  $("tracking").innerHTML='<rect x="'+bbox[0]+'" y="'+bbox[1]+'" width="'+bbox[2]+'" height="'+bbox[3]+'" fill="none" stroke="'+orange+'" stroke-width="1.6"/>'
  $("detailText").textContent=pad(v.id)+"　F"+current+"　"+mark.label+" · 橙框内的原始画面"
}
function refreshStrip(){
  const rail=$("storyRow")
  rail.replaceChildren()
  const video=document.createElement("video")
  if(activeGallery){
    activeGallery.onseeked=activeGallery.onloadedmetadata=null
    activeGallery.removeAttribute("src")
    activeGallery.load()
  }
  activeGallery=video
  rail.hidden=!v.cues
  if(rail.hidden)return
  const library=v, frames=v.cues
  const shots=frames.map(item=>{
    const b=document.createElement("button")
    b.type="button"
    b.dataset.n=item.frame
    b.innerHTML='<canvas width="288" height="192"></canvas><span>F'+item.frame+'</span><b>'+item.label+'</b>'
    b.onclick=()=>seek(item.frame)
    rail.appendChild(b)
    return b
  })
  let next=0
  const set=()=>{video.currentTime=(frames[next].frame+.25)/library.fps}
  video.onloadedmetadata=set
  video.onseeked=()=>{
    if(activeGallery!==video||v!==library||video.seeking||next>=shots.length)return
    const item=frames[next]
    if(Math.floor(video.currentTime*library.fps+.00001)!==item.frame)return
    const button=shots[next]
    const canvas=button.firstElementChild
    const ctx=canvas.getContext("2d")
    const [x,y,w,h]=item.roi||[0,0,library.w,library.h]
    const scale=Math.min(canvas.width/w,canvas.height/h)
    ctx.drawImage(video,x,y,w,h,(canvas.width-w*scale)*.5,(canvas.height-h*scale)*.5,w*scale,h*scale)
    button.dataset.ready="true"
    if(++next<shots.length)set()
    else{
      video.onloadedmetadata=video.onseeked=null
      video.removeAttribute("src")
      video.load()
      activeGallery=null
    }
  }
  video.muted=true
  video.playsInline=true
  video.preload="auto"
  video.src=prefix+library.path
  video.load()
}
let activeGallery=null
function open(id,place){
  v=ref.videos[id-1]
  const [title,body,...cue]=shots[id-1]
  movie.pause()
  $("scene").textContent=title
  $("observation").textContent=body
  $("trajectory").hidden=id!==4
  const cues=v.cues?v.cues.map(item=>item.frame):cue.map(t=>Math.round(t*v.fps))
  press("record","button","record",id)
  refreshStrip()
  $("cue").hidden=!!v.cues
  $("cue").innerHTML=v.cues?"":cues.map(n=>'<button data-time="'+n+'">'+(n/v.fps).toFixed(2)+" s"+'</button>').join("")
  $("selected").textContent=v.count.toLocaleString()+" 帧解码 · "+v.selected.length+" 帧分窗取样 · "+v.w+" × "+v.h+([8,9,10,11].includes(id)?" · 8 倍慢放":"")
  clip.value=String(id)
  $("rawMovie").href=prefix+v.path
  const start=place??focal[id]??cues[0]
  target=start
  movie.src=prefix+v.path
  movie.load()
  syncFrame(start)
}
movie.addEventListener("loadedmetadata",()=>{if(target!==undefined)seek(target)})
movie.addEventListener("error",()=>{
  if(movie.error){
    $("enlarge").hidden=true
    $("tracking").innerHTML=""
    $("clock").textContent="原片未载入。可用右侧原文件链接核对路径或解码器。"
  }
})
const readClock=()=>Math.min(v.count-1,Math.floor(movie.currentTime*v.fps+.00001))
movie.addEventListener("seeked",()=>{
  if(!movie.seeking&&target!==undefined&&readClock()===target)target=undefined
  syncFrame(readClock())
})
movie.addEventListener("play",()=>{target=undefined;syncFrame(readClock())})
movie.addEventListener("pause",()=>{if(target===undefined)syncFrame(readClock())})
movie.addEventListener("timeupdate",()=>{if(!movie.paused)syncFrame(readClock())})
$("play").onclick=()=>{if(movie.paused)movie.play().catch(missing);else movie.pause()}
$("cue").onclick=e=>{if(e.target.dataset.time)seek(+e.target.dataset.time)}
$("prev").onclick=()=>seek(current-1)
$("next").onclick=()=>seek(current+1)
$("frame").oninput=e=>seek(points[+e.target.value][0])
$("trace").addEventListener("click",e=>{
  const x=500*(e.clientX-$("trace").getBoundingClientRect().left)/$("trace").getBoundingClientRect().width
  const p=points.reduce((a,b)=>Math.abs(axisX(a[0])-x)<Math.abs(axisX(b[0])-x)?a:b)
  seek(p[0])
})
clip.addEventListener("change",()=>open(+clip.value))
movie.addEventListener("loadeddata",detail)
open(4)
function article(){
  const cases=window.BeniObservation
  const groups=[...new Set(cases.map(r=>r[1]))]
  $("groupSelect").innerHTML=groups.map(name=>'<button data-group="'+name+'">'+name+" · "+cases.filter(r=>r[1]===name).length+'</button>').join("")
  function show(name){
    press("groupSelect","button","group",name)
    $("fieldCases").innerHTML=cases.filter(r=>r[1]===name).map(([key,group,title,section,what,need,film])=>
      '<div data-case="'+key+'"><div><b>'+title+'</b><small>'+section+'　·　待测</small></div><p>'+what+'</p><p>'+need+'</p><div>'+(film?'<button data-demo="'+film+'">原片 '+pad(film)+' ↗</button>':'')+'</div></div>').join("")
  }
  $("fieldCases").onclick=ev=>{
    const id=+ev.target.dataset.demo
    if(id){
      open(id)
      $("record").scrollIntoView({block:"start",behavior:"instant"})
    }
  }
  $("groupSelect").onclick=ev=>{if(ev.target.dataset.group)show(ev.target.dataset.group)}
  show(groups[0])
}
if(window.BeniObservation)article()
const o=ref.overlap
$("overlap").textContent="18 与 19 从开头逐帧对齐。前 "+o.seconds+" 秒的 "+o.frames.toLocaleString()+" 帧里，"+o.exact.toLocaleString()+" 帧解码像素完全相同。差异最大一帧的平均绝对色阶差仅 "+o.max.toFixed(2)+"，满量程为 255。长版多出 "+(ref.videos[18].seconds-o.seconds)+" 秒。"
const topAcc=Math.max(...ref.accelerations.slice(1).flatMap(r=>r.slice(1).map(Number)))
$("accel").innerHTML=ref.accelerations.map((row,j)=>"<div>"+row.map((x,i)=>"<span"+(j&&i?' class="value" style="--width:'+(100*x/topAcc).toFixed(3)+'%"':"")+">"+x+"</span>").join("")+"</div>").join("")
function optical(k){
  const e=ref.eis[k], scale=1.68, mid=250, a=mid-ref.width*.5*scale, b=mid+ref.width*.5*scale
  let g=path("M"+a+" 36H"+b,ink,2)+text(250,23,ref.width+" cm","middle")
  g+=path("M250 36V262",line)
  for(const [i,c] of [[0,green],[k,orange]]){
    const y=36+ref.eis[i].cm*scale
    g+='<polygon points="'+a+',36 '+b+',36 250,'+y+'" fill="'+c+'" opacity=".07"/>'
    g+=path("M"+a+" 36L250 "+y+"L"+b+" 36",c,2)+circle(250,y,5,c,ink)
    g+=text(i?268:232,y+5,ref.eis[i].cm+" cm",i?"start":"end",c)
    if(!k)break
  }
  $("rays").innerHTML=g+text(250,291,"水平取景俯视","middle")
  $("fov").innerHTML="<b>"+e.mode+"档　"+e.fov.toFixed(1)+"°　/　"+e.cm+" cm</b><p>与基础档相比，相机后退 "+(e.cm-ref.eis[0].cm)+" cm 才能取到相同宽度。若位置不动，可拍宽度约为基础档的 "+e.percent.toFixed(1)+"%。</p>"
  press("mode","button","mode",k)
}
$("mode").innerHTML=ref.eis.map((p,k)=>'<button data-mode="'+k+'">'+p.mode+'</button>').join("")
$("mode").onclick=e=>{if(e.target.dataset.mode)optical(+e.target.dataset.mode)}
optical(2)
const missingDims=ref.images.filter(i=>i.w!==i.documentWidth||i.h!==i.documentHeight).length
const pics=["产品外观","站立与收纳","螺孔与四触点","新手引导","磨损位置","收腿接触点","UWB 与线束","通话设置","电池铭牌","图传干扰提示","曝光设置","户外同期画面","室内同期画面","室外局部","室内局部","亮度变化","Pilot · 同图 10","驾驶界面","按键图解","遥控器","跟随引导","交互动作","游戏入口","吃金币","拔河","体感","主摄背面","镜头与排线"]
$("photos").innerHTML=ref.images.map((im,i)=>'<a href="'+origin(i+1)+'"><img loading="lazy" src="'+origin(i+1)+'" alt="'+pics[i]+'"><span>'+pad(i+1)+'　'+pics[i]+'</span><small>'+im.w+' × '+im.h+' px</small></a>').join("")
const sum=key=>ref.videos.reduce((s,v)=>s+key(v),0)
$("stats").textContent="文档版本 "+ref.revision+" · 正文 "+ref.counts.tables+" 张表，"+ref.images.length+" 张图，"+ref.videos.length+" 段视频。共 "+sum(v=>v.seconds).toFixed(2)+" 秒、"+sum(v=>v.count).toLocaleString()+" 帧，按运动变化分窗选 "+sum(v=>v.selected.length)+" 帧查看。图 10 与 17 文件内容完全一致。"+missingDims+" 张图的文档尺寸小于原图，取证按原始像素。"
})()
