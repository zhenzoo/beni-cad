(()=>{
"use strict"
const w=window.BeniFixtures,$=key=>document.getElementById(key)
const reel=$("revisionFilm"),stops=Array.from($("reel12").querySelectorAll("[data-seek]"))
const markClip=()=>{
 const active=stops.filter(b=>Number(b.dataset.seek)<=reel.currentTime).pop()
 for(const b of stops)b.setAttribute("aria-current",String(b===active))
}
for(const b of stops)b.addEventListener("click",()=>{
 reel.currentTime=Number(b.dataset.seek)
 markClip()
 reel.play().catch(()=>reel.focus())
})
for(const name of ["loadedmetadata","timeupdate","seeked"])reel.addEventListener(name,markClip)
markClip()
const out=(k,t)=>{$(k).textContent=t}, f=(t,n=2)=>Number(t).toFixed(n)
out("lateBoard","装配顺序反过来，小板和配电板重叠 "+f(w.witness.board)+" mm³。")
out("pressSeat","压头路径最小余量 "+f(w.witness.seat,3)+" mm。按双层静态弯曲筛查，排线还剩 0.538 mm，实际铜层待核。")
out("handSource",w.witness.credit)
$("handSource").href=w.witness.source
out("slotEvidence","四个固定脚的槽口按标称尺寸可插入，独立偏差叠加后出现 "+f(-w.first.adverse_mm,3)+" mm 干涉。原焊盘比较 "+w.slot_count+" 组尺寸，未找到兼顾插入和孔边留铜的解。先量金属脚圆角与孔位。")
const teal="#87dac5",muted="#a6b5b1",red="#ff8450",white="#f5f3ed"
const letter=(x,y,s,c=white,sz=17,a="start")=>'<text x="'+x+'" y="'+y+'" font-size="'+sz+'" text-anchor="'+a+'" fill="'+c+'">'+s+'</text>'
const path=(p,c,width=2)=>'<path d="'+p+'" fill="none" stroke="'+c+'" stroke-linecap="round" stroke-linejoin="round" stroke-width="'+width+'"/>'
const box=(x,y,l,h,r,c)=>'<rect x="'+x+'" y="'+y+'" width="'+l+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
const arrow=(x,y,dx,c)=>path("M"+x+" "+y+"h"+dx+"m"+(-Math.sign(dx)*9)+" -7l"+Math.sign(dx)*9+" 7l"+(-Math.sign(dx)*9)+" 7",c,3)
let load=3
const update=()=>{
 const loss=$("lostLatch").checked,p=w.shake[load],a=p.axial_each_N
 $("gSelect").querySelectorAll("button").forEach((el,i)=>el.setAttribute("aria-pressed",String(i===load)))
 const pull=p.max_axial_N.value,right=loss?p.lost_left.remaining_N:a[1]
 $("latchPlot").innerHTML=[
 box(122,37,213,156,22,"#384548"),box(135,51,187,128,18,"#202a2c"),
 ...[0,1,2,3].map(n=>box(150+41*n,66,34,98,10,"#31443f")),
 box(206,27,56,19,5,loss?"#654639":teal),box(206,184,56,19,5,teal),
 arrow(142,116,-Math.min(126,52+pull*3),red),
 letter(10,95,f(pull)+" N",red,17),
 letter(229,107,f(w.mass)+" g",white,18,"middle"),letter(229,134,"电池",white,16,"middle"),
 loss?path("M261 24l16 16m0 -16l-16 16",red,3):arrow(264,34,43,teal),
 letter(324,32,loss?"左侧脱开":"左 "+f(a[0])+" N",loss?red:teal),
 arrow(264,193,loss?75:43,teal),letter(451,222,"右 "+f(right)+" N",teal,17,"end"),
 loss?path("M312 81Q347 103 315 148M316 133L315 148L331 147",red,3):"",
 letter(12,216,"后方 ←",muted,15)
 ].join("")
 out("packLoss",loss?"右扣单独受力，绕扣合处产生 "+f(Math.abs(p.lost_left.single_right_yaw_Nmm)*.001,3)+" N·m 的偏转力矩。导轨能否抑制扭转未证实，停止使用。":"锁定时每侧可贴合平面 "+f(w.press[0].area_mm2)+" mm²。按下 0.86 mm 后只剩 "+f(w.press[2].area_mm2)+" mm²。半按仍会挂住。")
 const h=Number($("cameraArm").value), k=Number($("friction").value)
 const trial=w.mount[h].find(r=>r.effective_g===p.effective_g&&r.mu===[.12,.25,.4][k])
 $("armValue").value=[15,30,45][h]+" mm"
 $("muValue").value=f(trial.mu)
 $("clampLoad").innerHTML="<span>"+p.effective_g+" 倍自重下每侧所需剩余夹力</span><strong>"+f(trial.minimum_residual_per_pad_N.value,1)+" N</strong>"
 out("compareSlip","只看平移需要 "+f(trial.without_twist_N,1)+" N。计入绕侧轴的转动，单垫还要抵抗约 "+f(trial.peak_twist_Nmm,1)+" N·mm 的扭矩。")
 const g=w.guard.find(z=>z.region==="leg_L")
 out("guardDemand","每侧腿部护件按 "+g.mass_g+" g 计算，"+p.effective_g+" 倍自重时各需抵抗约 "+f(g.gravity_N*p.effective_g)+" N。先核扣口深度和冲击脱开力。")
}
w.shake.forEach((v,i)=>{
 const button=document.createElement("button")
 button.textContent=i===0?"仅重力":v.effective_g+" 倍自重"
 button.addEventListener("click",()=>{load=i;update()})
 $("gSelect").appendChild(button)
})
for(const k of ["lostLatch","cameraArm","friction"])$(k).addEventListener("input",update)
out("massChange","按拆下双耳、装 "+w.rig.g+" g 支架与假设 "+w.camera.g+" g 相机，整机从 "+f(w.normal.g)+" g 变为 "+f(w.mounted.g)+" g。相机重心在销轴上方 30 mm 时，整机重心升高 "+f(w.shift)+" mm。")
update()
const v=w.spring,curve=v.profile
const x=t=>42+419*t/curve.at(-1)[0],y=a=>209-9.1*a
let axes=[letter(39,22,"电池电流 / A",muted,15),letter(460,22,"正常",teal,15,"end"),letter(396,22,"左簧失效",red,15,"end")]
for(const a of [0,5,10,15]){
 axes.push(path("M42 "+y(a)+"H461",a===15?"#b17962":"#374244",1.2),letter(31,y(a)+5,a,muted,15,"end"))
}
for(const n of [0,.25,.5,.75,1])axes.push(letter(x(n),233,f(n,2),muted,14,"middle"))
axes.push(letter(457,233,"s",muted,14))
for(const j of [1,2])axes.push(path(curve.map((v,i)=>(i?"L":"M")+f(x(v[0]))+" "+f(y(v[j]))).join(" "),j===1?teal:red,2.4))
const cursor=$("coilTime")
cursor.max=curve.length-1
cursor.value=curve.reduce((q,r,j)=>r[2]>curve[q][2]?j:q,0)
function scrub(){
 const r=curve[cursor.value]
 const px=x(r[0])
 $("coilPlot").innerHTML=axes.join("")+path("M"+px+" 32V209",muted,1)+
  [1,2].map(j=>'<circle cx="'+px+'" cy="'+y(r[j])+'" r="4" stroke="#171819" fill="'+(j===1?teal:red)+'"/>').join("")
 $("coilValue").value=f(r[0],3)+" s"
 out("coilDetail","此时正常 "+f(r[1])+" A　左簧失效 "+f(r[2])+" A。驱动电压余量 "+f(r[3])+" V。横线标出 15 A 预算。")
}
cursor.addEventListener("input",scrub)
$("coilPlot").addEventListener("pointerdown",e=>{
 const c=$("coilPlot").getScreenCTM().inverse(),p=new DOMPoint(e.clientX,e.clientY).matrixTransform(c)
 cursor.value=curve.reduce((j,r,i)=>Math.abs(x(r[0])-p.x)<Math.abs(x(curve[j][0])-p.x)?i:j,0)
 scrub()
})
scrub()
out("coilResult","全程正常峰值 "+f(v.baseline.pack_A)+" A。左簧失效需 "+f(v.tests.left.peak_A)+" A，右簧失效需 "+f(v.tests.right.peak_A)+" A。左侧失效时，最低驱动电压余量出现在 "+f(v.tests.left.minimum_time_s,3)+" s，为 "+f(v.tests.left.signed_min_margin_V)+" V。左簧只损失一半助力也需 "+f(v.tests.weaker.peak_A)+" A。")
out("loadPeak","正常起跳时，电池惯性与重力合成的最大载荷约为自重的 "+f(v.load.pack_load_in_g.value)+" 倍。沿抽出方向峰值 "+f(v.load.pack_axial_N.value)+" N，需另测导轨横向受力。")
const [old,next,last]=w.limits
out("stopFace","固定侧接触面 "+f(old.area,3)+" mm²。按 1.375 N·m 静载，平均接触压力从 "+f(old.pressure,1)+" 降至 "+f(next.pressure,1)+" MPa，仍超过比较基准。再加宽会与相邻套筒重叠 "+f(last.overlap)+" mm³。两版都不能据此放行。")
const r=w.fixed
out("carrySame","按集中质量复用原轨迹，腾空时还需要约 "+f(r.unmatched_air_force_N,1)+" N 的外力才能保持姿态。强制沿该轨迹计算，供电需求达 "+f(r.peak_pack_A,1)+" A。原轨迹已否决。")
if(w.payload){
 const a=w.payload.posture,cases=w.payload.cases
 const controls=$("jumpTabs"),seek=$("carryTime")
 const ids=["bridge","lower","ceiling","fine","coarse"]
 const short={bridge:"18.5 cm",lower:"17 cm",ceiling:"寻找上限",fine:"17 cm 初解",coarse:"17 cm 粗网格"}
 const tall=cases.bridge,small=cases.lower,failed=[cases.full,cases.warm,cases.direct]
 out("carryStand","同一站姿，加装后最高点由 "+f(a.standard_mm,0)+" mm 变为 "+f(a.fitted_mm,1)+" mm。沿用旧外廓会把初始膝角算成 "+f(a.first_wrong_knee_deg,1)+"°，超过 "+f(a.knee_max_deg,0)+"° 上限。以原机身为基准后恢复至 "+f(a.adjusted_knee_deg,1)+"°。")
 out("carryRuns","固定 20 cm，先用细网格，再用两个不同的带载初值。三轮各迭代 "+failed.map(c=>c.decision.steps).join("、")+" 次，均未收敛。由求解器在 20 cm 内自由选高，得到 "+f(cases.ceiling.motion.height_mm/10,2)+" cm，但复算后被否决。现有结果不足以确定物理上限。")
 out("carryScreen","增加支撑阶段的俯仰力矩约束后，17 cm 峰值 "+f(small.verification.metrics.pack_A)+" A，18.5 cm 峰值 "+f(tall.verification.metrics.pack_A)+" A。密集采样由每秒 7,200 点提高到 14,400 点，再检查换向和边界时刻，两组峰值差都小于 0.01 A。")
 let current
 function render(){
  const c=cases[current],v=c.trace,m=c.motion,limit=c.spec.limit
  const i=Number(seek.value),[t,amp,h]=v[i]
  const x=t=>39+402*t/v.at(-1)[0],y=a=>198-10.5*a
  const tint=c.reject.length?red:teal
  const grid=[0,5,10].map(a=>path("M39 "+y(a)+"H441","#344143",1)+letter(27,y(a)+6,a,muted,16,"end")).join("")
  $("carryPlot").innerHTML=[
   box(x(m.liftoff_s),24,x(m.landing_s)-x(m.liftoff_s),194,1,"#223133"),
   letter((x(m.liftoff_s)+x(m.landing_s))/2,20,"腾空",muted,16,"middle"),grid,
   path("M39 "+y(limit)+"H441","#e7b075",1.6),
   letter(5,y(limit)+5,"A",muted),letter(442,y(limit)-8,"14.7 A","#e7b075",16,"end"),
   path(v.map(([t,a],j)=>(j?"L":"M")+x(t)+" "+y(a)).join(""),tint,2.35),
   path("M"+x(t)+" 24V218",white,1),
   '<circle cx="'+x(t)+'" cy="'+y(amp)+'" r="5" fill="'+tint+'" stroke="white"/>',
   letter(39,238,"0 s",muted,16),letter(443,238,f(v.at(-1)[0],2)+" s",muted,16,"end")
  ].join("")
  out("carryValue",f(t,4)+" s")
  out("carrySample",(t<m.liftoff_s?"起跳前":t<=m.landing_s?"腾空":"落地后")+"　电池 "+f(amp)+" A，六路驱动中电压余量最小为 "+f(h)+" V。横线为电流目标，色带为腾空段。")
 }
 function select(id){
  current=id
  const c=cases[id],v=c.trace,m=c.motion,read=c.verification.metrics
  const bad=c.reject.length>0,why=[]
  if(c.reject.includes("bus"))why.push("电流超过目标 "+f(read.pack_A-c.spec.limit)+" A")
  if(c.reject.includes("backfeed"))why.push("出现 "+f(-read.minimum_pack_A,3)+" A 回流")
  if(c.reject.includes("pitch"))why.push("俯仰力矩残差达 "+f(m.pitch_residual_Nm,5)+" N·m")
  if(c.reject.includes("contact"))why.push("地面支持力低至 "+f(m.normal_N[0])+" N")
  if(c.reject.includes("slip"))why.push("摩擦力缺 "+f(-m.friction_margin_N)+" N")
  $("carryState").style.color=bad?red:teal
  out("carryState","轮底 "+f(m.height_mm/10,2)+" cm　/　"+(bad?"否决":"模型候选"))
  out("carryPeak","峰值 "+f(read.pack_A)+" A")
  out("carryFault",bad?why.join("，")+"。":"电流还剩 "+f(c.spec.limit-read.pack_A)+" A 余量，摩擦力最小余量 "+f(m.friction_margin_N)+" N。四组供电条件下均未触发否决。")
  out("carryWeak","驱动电压最小余量 "+f(read.six_channel_voltage_reserve_V)+" V。假定摩擦系数 "+f(c.loads.roof_mu)+"，顶部接触垫最多需 "+f(c.loads.roof_pad_N.value,1)+" N 正压力。保持能力待实测。")
  for(const button of controls.children)button.setAttribute("aria-pressed",String(button.dataset.trial===id))
  seek.max=v.length-1
  seek.value=v.reduce((p,r,i)=>r[1]>v[p][1]?i:p,0)
  render()
 }
 for(const key of ids){
  const el=document.createElement("button")
  el.dataset.trial=key
  el.textContent=short[key]
  el.addEventListener("click",()=>select(key))
  controls.appendChild(el)
 }
 seek.addEventListener("input",render)
 select("bridge")
 $("payloadFile").href="../deliveries/prototype/mechanics/assembly/payload/screen.json"
 $("payloadFile").hidden=false
}
})()
