(()=>{
"use strict"
const {paper,checks,boards}=window.BeniHandoff
const $=id=>document.getElementById(id)
const txt=(id,v)=>{$(id).textContent=v}
const num=(x,n=4)=>String(+Number(x).toFixed(n))
const pair=v=>v.map(x=>num(x)).join("，")
const link=(label,url,dl=false)=>{
 const a=document.createElement("a")
 a.textContent=label+(dl?" ↓":" ↗")
 a.href=url
 if(dl)a.setAttribute("download","")
 return a
}
function options(id,values,title,action){
 const buttons=Object.keys(values).map(key=>{
  const b=document.createElement("button")
  b.dataset.name=key
  b.textContent=title(key)
  b.addEventListener("click",()=>action(key))
  return b
 })
 $(id).replaceChildren(...buttons)
}
const press=(id,key,attr="name")=>{
 for(const button of $(id).children)button.setAttribute("aria-pressed",String(button.dataset[attr]===key))
}
const repo="../deliveries/prototype/",mech=repo+"mechanics/",base=mech+"drawings/"
const obj={
 AS:["量规定位","顶部两孔定位压板。小板一圆一槽，固定脚从 B 向看。省去壳体和螺钉，未攻牙的背夹只用于断电试配。","drawings/AS","drawings/AS"],
 BX:["开窗压板","从电池仓看沉头座。左、右孔的横向坐标为 2.45 和 21.35 mm。大端直壁深 0.247 mm，锥面终深 1.107 mm。","assembly/ServiceBezel","assembly/ServiceBezel"],
 BT:["背夹底孔","四个底孔直径 1.6 mm，圆柱段深 4.95 mm。沿 A–A 核对钻尖，开窗处薄带仅 0.24 mm，攻牙与强度均待定。","assembly/TapBlank","assembly/TapBlank"],
 PC:["小板孔槽","用圆孔定位置，长槽允许一个方向的位移。四个壳脚需另测金属脚和孔位公差。这里是机械孔图，不含电气布线。","Service/Service","drawings/PC"]
}
function sheet(k){
 const p=paper[k],i=Object.keys(paper).indexOf(k)+1
 const url="assets/beni-evidence/sheet-"+k+".svg"
 $("pdfPreview").src=url
 $("pdfPreview").alt=p.name+"的第一角工程图"
 $("largeSheet").href=base+"Beni-port-A3.pdf#page="+i
 txt("sheetLegend","点图打开 PDF 第 "+i+" 页。图面比例 "+p.ratio+"∶1，DXF 模型空间 1∶1。")
 txt("sheetId",p.id+"　/　A3　·　"+p.size_mm.join(" × ")+" mm")
 txt("sheetHeading",p.name)
 txt("sheetNote",obj[k][1])
 txt("sheetChecks","回读 "+p.native_dimensions+" 处线性尺寸、"+p.arrows+" 个实心箭头"+(p.holes?"、"+p.holes+" 条孔槽记录":"")+"。全套做过 "+Object.keys(checks).length+" 种错误注入，国标全项及人工签审尚未完成。")
 $("sheetLinks").replaceChildren(link(k=="PC"?"原装配":"FreeCAD",mech+obj[k][2]+".FCStd",true),link("STEP",mech+obj[k][3]+".step",true),link("DXF",base+k+".dxf",true))
 press("sheetPicker",k)
}
options("sheetPicker",paper,k=>obj[k][0],sheet)
sheet("AS")
const limits={
 Map18:["仅作断电测绘。原线两端脱离设备后先量厚度、触点间距及露铜面。18 路测试编号不代表原厂针序。","确认下接触座、0.30 mm 试验排线与实际接触余量。原座只有外形模型。通孔测试环不能按器件采购。"],
 SenseC:["独立 5 V 负载，仅评审正反插和保护路径。没有接回 Beni 的 18 芯排线。禁止据此认定原机调试口或充电协议。","核四个金属固定脚的孔槽及镀层，再核插座出板方向和两只 CC 电阻。装后测正反插与保护，不能把插座锚点直接当作吸取点。"],
 X5Bench:["采用独立核心板评估供电、串口及调试。尚未接通原机 CPU、DDR、eMMC 或相机。首次启动先在原厂载板核对。","核三只板间座的平面配准、高度和压缩量，向板厂确认叠层与阻抗。J8 为焊线位置，外购模组、隔柱和跳线另核。"]
}
const results=window.BeniHandoff.status
const distribution=results.module.screening
function showLimit(key){
 const test=distribution.uncertainty[key]
 press("contactOptions",key)
 const blocked=test.blocked.length>0
 const graph=$("currentDot")
 graph.style.left=(test.peak_ma-280)/40*100+"%"
 graph.classList.toggle("over",blocked)
 const delta=test.peak_ma-distribution.limit_ma
 txt("contactPeak","回流上界 "+num(test.peak_ma,2)+" mA，"+(blocked?"超出":"低于")+"筛查线 "+num(Math.abs(delta),2)+" mA。"+(blocked?"暂停后续检查。":"仍需核对测量记录。"))
 txt("contactReason","假设读数 11 ± "+test.radius_mohm+" mΩ，实际可能低至 "+num(11-test.radius_mohm,1)+" mΩ。路径电阻越低，这一脚分担的电流就越大。")
}
options("contactOptions",distribution.uncertainty,k=>"±"+distribution.uncertainty[k].radius_mohm+" mΩ",showLimit)
showLimit("1")
txt("contactCross","另把其余地脚固定在 90 mΩ、铜面取标称值。两档网格算得第 260 脚在约 "+num(distribution.fine,2)+" 和 "+num(distribution.coarse,2)+" mΩ 达到 300 mA。这个交点只适用于上述条件，不能作元件采购规格。")
function boardTrial(id){
 const v=results.module
 const current=num(v.contact*1000,2)
 const facts={
  Map18:["只做断电测绘","从板上读回 "+results.pins+" 条独立通路。试板 M01 到 M18 只是测点编号，原机排线的功能与针序仍未知。","interfaces"],
  SenseC:["先查插座与地线","独立 5 V 负载的仿真中，电压上升时间从 "+num(results.ramps[0][0])+" µs 放慢到 "+num(results.ramps[1][0]/1000)+" ms，峰值从 "+num(results.ramps[0][1],2)+" mA 降到 "+num(results.ramps[1][1],2)+" mA。真实保护器件与插拔瞬态待测。","attachment"],
  X5Bench:["地脚分流仍会超限","负载 3 A、20 ℃ 下，设第 "+v.pin+" 脚接触电阻 10 mΩ，其余地脚 90 mΩ，这一脚达到 "+current+" mA，超过 300 mA 筛查线 "+num(v.contact*1000-300,2)+" mA。接触电阻与模组回流未测，保持断电。","x5-power"]
 }
 const [action,detail,target]=facts[id]
 $("mapProof").hidden=id!=="Map18"
 $("mapProof").open=false
 $("returnProof").hidden=id!=="X5Bench"
 $("returnProof").open=false
 txt("trialName",id+"　"+action)
 txt("trialLimit",detail)
 $("trialSource").href="RESEARCH-020-beni-eda.html#"+target
 $("trialSteps").replaceChildren(...results.first[id].map(r=>{
  const item=document.createElement("article")
  for(const [tag,line] of [["span",r.status],["h4",r.title],["p",r.action],["p",r.measurement]]){
   const el=document.createElement(tag)
   el.textContent=line
   item.appendChild(el)
  }
  return item
 }))
}
txt("trialNative","三块试板的 KiCad "+results.kicad+" 均检查了错误和警告。启用的检查项未发现问题。独立电路求解另核 USB-C 负载 "+results.port_jobs+" 组、X5 载板 "+results.module.jobs+" 组。")
txt("reviewHand",results.tests+" 条路径中，窄柄方案给手指保留 "+num(results.gap,3)+" mm 扫掠余量。主摄先压排线再叠板，压头余量 "+num(results.tool,3)+" mm。定位、插拔力和夹紧力仍需实测。")
txt("reviewJump","附件使重心上移 "+num(results.added_height,2)+" mm。绕组 65 ℃、电池 14.4 V、每芯 22 mΩ 时，标准轮空载跳 20 cm 的模拟峰值为 "+num(results.air,2)+" A。带载跳 18.5 cm 为 "+num(results.load.bridge.current,2)+" A，带载 20 cm 的 "+results.no_solution+" 次求解均未收敛。")
txt("pendingNow","尚待实测的项目包括试板 "+results.pending["board-record.csv"]+" 项、手装 "+results.pending["fit-record.csv"]+" 项和整机 "+results.pending["first-article.csv"]+" 项。另存一份填写，附原始记录。表内符合记录的项目仍须复核。")
const urlParams=new URLSearchParams(location.search)
let name,ref,showOld=false
const colors={gold:"#e6bc7a",accent:"#89e0c8",warn:"#ff9560",ink:"#f4f2ed",muted:"#a3b5b2"}
const label=(x,y,value,color=colors.ink,align="start",size=14)=>'<text x="'+x+'" y="'+y+'" text-anchor="'+align+'" style="font-size:'+size+'px;fill:'+color+'">'+value+'</text>'
const rect=(x,y,w,h,c,r=0,stroke="none",sw=1)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>'
const dot=(x,y,r,color,width=1,fill="none")=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" stroke="'+color+'" fill="'+fill+'" stroke-width="'+width+'"/>'
const line=(x,y,x2,y2,c,w=1)=>'<line x1="'+x+'" y1="'+y+'" x2="'+x2+'" y2="'+y2+'" stroke="'+c+'" stroke-width="'+w+'" stroke-linecap="round"/>'
function projection(b,w,h,area){
 const [xmin,ymin,xmax,ymax]=area
 const s=Math.min(w/(xmax-xmin),h/(ymax-ymin))
 const x=u=>b[0]+w/2+(u-(xmin+xmax)/2)*s
 const y=v=>b[1]+h/2-(v-(ymin+ymax)/2)*s
 return {x,y,s}
}
function apertures(t,section,sw){
 const {x,y,s}=section
 return t.drills.map(q=>{
  const [a,b,u,v,d]=q.cut
  return line(x(a),y(b),x(u),y(v),q.kind==="NPTH"?"#a9bdba":"#e1bc79",Math.max(1,d*s+sw))+line(x(a),y(b),x(u),y(v),"#101619",Math.max(.8,d*s))
 }).join("")
}
function body(p,axis,color,edge,sw){
 const {x,y,s}=axis,[a,b,u,v]=p.bounds_mm
 return rect(x(a),y(v),(u-a)*s,(v-b)*s,color,1.4,edge,sw)
}
function lands(p,axis,focus){
 const {x,y,s}=axis
 return [...p.contacts].sort((a,b)=>Number(a.label===p.reference)-Number(b.label===p.reference)).map(q=>{
  if(q.mount==="np_thru_hole")return ""
  let c=focus&&q.label===p.reference?colors.accent:colors.gold
  const r=Math.min(q.w,q.h)*s
  return rect(x(q.x-q.w/2),y(q.y+q.h/2),q.w*s,q.h*s,c,q.form==="circle"||q.form==="oval"?r/2:q.form==="roundrect"?r*.12:0)
 }).join("")
}
function plan(t){
 const [w,h]=t.size_mm,axis=projection([22,35],365,267,[0,0,w,h]),{x,y,s}=axis
 let z=rect(x(0),y(h),w*s,h*s,"#163b35",1,"#72948a")
 const nodes=Object.entries(t.packages)
 for(const [r,p] of nodes){
  z+=body(p,axis,"#455356","#6b817f",.75)+lands(p,axis,false)
 }
 z+=apertures(t,axis,1.3)
 const selected=t.packages[ref]
 z+=body(selected,axis,"#274c43","#98f6da",1.7)+lands(selected,axis,true)
 for(const [r,p] of nodes){
  const [a,b,c,d]=p.bounds_mm
  const width=Math.max(8,(c-a)*s),high=Math.max(8,(d-b)*s)
  z+='<g data-ref="'+r+'"><title>'+r+'</title>'+rect(x((a+c)/2)-width/2,y((b+d)/2)-high/2,width,high,"transparent",1)+'</g>'
 }
 const [a,b]=selected.anchor
 const px=x(a),py=y(b),dx=px<205?1:-1,dy=py<171?1:-1
 const tx=px+dx*31,ty=py+dy*40
 z+='<g pointer-events="none">'+dot(px,py,9,colors.accent,1.6)+line(px,py,tx,ty,colors.accent,1.6)+rect(tx-23,ty-13,46,26,colors.accent,5)+label(tx,ty+5,ref,"#0b2520","middle",16)+'</g>'
 z+=label(17,22,name,colors.ink)+label(392,22,w+" × "+h+" mm",colors.muted,"end")
 z+=label(x(0),327,"0, 0",colors.muted)+label(x(w),327,"TOP",colors.muted,"end")
 $("posDiagram").innerHTML=z
}
function closeup(t,p,old){
 const [a,b,c,d]=p.bounds_mm
 const low=(coord,size,edge)=>Math.min(edge,...p.contacts.map(q=>q[coord]-q[size]*.5))
 const high=(coord,size,edge)=>Math.max(edge,...p.contacts.map(q=>q[coord]+q[size]*.5))
 const area=[low("x","w",a),low("y","h",b),high("x","w",c),high("y","h",d)]
 const axis=projection([28,58],282,163,area),{x,y}=axis
 let z=label(17,25,ref+"　"+p.reference+" 脚",colors.ink,"start",16)
 const wrong=Boolean(old&&t.corrected[ref])
 z+=label(322,25,wrong?"方向错位":old?"原稿同位":"复核同位",wrong?colors.warn:colors.accent,"end")
 z+=body(p,axis,"#213738","#799c94",1.1)+lands(p,axis,true)
 z+=apertures({...t,drills:t.drills.filter(q=>q.ref===ref)},axis,1.1)
 const [u,v]=p.anchor,[kx,ky]=p.index
 z+=line(x(u)-7,y(v),x(u)+7,y(v),"#f2efec",1.6)+line(x(u),y(v)-7,x(u),y(v)+7,"#f2efec",1.6)
 const r=wrong?[u+t.corrected[ref][1][0],v+t.corrected[ref][1][1]]:p.index
 const turnTint=wrong?colors.warn:colors.accent
 if(wrong){
  z+=line(x(kx),y(ky),x(r[0]),y(r[1]),colors.warn,1.2)
  z+=dot(x(kx),y(ky),5,colors.accent,2,"#12231e")
 }
 z+=dot(x(r[0]),y(r[1]),9,"#101619",4)+dot(x(r[0]),y(r[1]),9,turnTint,2.4)
 z+=label(169,256,p.reference+" 脚　"+pair(r)+" mm",turnTint,"middle",15)
 $("partDiagram").innerHTML=z
 $("partDiagram").dataset.index=pair(r)
 $("leadMessage").dataset.failed=String(wrong)
 const shift=Math.hypot(kx-r[0],ky-r[1])
 const note=wrong?"旧稿首脚与板图相差 "+num(shift)+" mm，不能用于贴装。":
   t.corrected[ref]?"共用封装在 IPC 内旋转 180°，首脚与实绘焊盘重合。":"该位号的首脚方向在两版中一致。"
 txt("leadMessage",note)
 const info=[
  ["板面","顶面"],["设计锚点",pair(p.anchor)+" mm"],
  ["外廓中心",pair(p.center_mm)+" mm"],["焊盘 "+p.reference,pair(p.index)+" mm"],
  ["库内角度",p.embedded_deg+"°"],["板上旋转",p.place_deg+"°"],["IPC 相对角",(old?0:p.ipc_turn_deg)+"°"]]
 const rows=info.map(([name,value])=>{
  const row=document.createElement("div")
  const key=document.createElement("dt"),val=document.createElement("dd")
  key.textContent=name
  val.textContent=value
  row.append(key,val)
  return row
 })
 $("placementNumbers").replaceChildren(...rows)
 const delta=Math.hypot(u-p.center_mm[0],v-p.center_mm[1])
 txt("placeRemark",(delta>.001?"外廓中心偏离锚点 "+num(delta)+" mm。":"")+"IPC 相对角只作用于交换文件中的封装。外廓中心不能代替吸取位置。")
}
function focus(id){
 ref=id
 $("selectFoot").value=id
 const t=boards[name]
 plan(t)
 closeup(t,t.packages[id],showOld)
}
function mode(value){
 showOld=value==="prior"
 press("transferMode",value,"file")
 closeup(boards[name],boards[name].packages[ref],showOld)
}
function launch(id,wanted){
 name=id
 const t=boards[id],files=repo+(id==="X5Bench"?"compute/platform/":"interfaces/")+id+"/"
 press("transferBoards",id)
 const ids=Object.keys(t.packages).sort((a,b)=>a.localeCompare(b,"en",{numeric:true}))
 const count=Object.keys(t.corrected).length
 txt("boardName",id+" · "+t.purpose)
 txt("downloadBoard","下载评审包　"+num(t.bytes/1e6,2)+" MB")
 $("downloadBoard").href=repo+"handoff/"+t.archive
 const d=t.drills.length,holes=t.drills.filter(q=>q.kind==="NPTH").length
 const slots=t.drills.filter(q=>q.cut[0]!==q.cut[2]||q.cut[1]!==q.cut[3]).length
 txt("boardFacts",t.copper.length+" 层铜　·　"+ids.length+" 个器件　·　"+d+" 处孔槽　·　"+t.ipc_pads.layer_pads+" 个顶层焊盘位置")
 txt("gaugeMessage",limits[id][0])
 boardTrial(id)
 txt("boardMaker",limits[id][1])
 txt("boardOrigin","板框中心线与三维板体均为 "+t.size_mm.join(" × ")+" mm。作业尺寸 "+t.job_size_mm.join(" × ")+" mm 包含 "+num(t.edge_pen_mm)+" mm 线宽。")
 txt("boardStack","板厚标称 "+num(t.nominal_mm)+" mm。叠至阻焊外表面为 "+num(t.mask_mm,5)+" mm，减去外层铜和阻焊，STEP 板体为 "+num(t.step.measured_mm,5)+" mm。")
 txt("boardDrill","金属化 "+(d-holes)+" 处，非金属化 "+holes+" 处。"+(slots?"其中长槽 "+slots+" 处。":"")+"校验过孔径、中心、槽向与实体切除体积。")
 txt("wrongBoard",id+" 共拒绝 "+Object.keys(t.controls).length+" 种错误。"+(count?"首脚改向的 "+count+" 个位号为 "+Object.keys(t.corrected).sort().join("、")+"。":"该试板未发现首脚错位。")+"测试焊盘和焊线点不列采购位号。")
 $("reviewLinks").replaceChildren(link("原理图",files+id+".pdf"),link("铜层与顶面丝印",files+"output/copper.pdf"),link("三维装配",files+"output/"+id+"-installed.step",true),link("顶面渲染",files+"output/top.png"))
 $("selectFoot").replaceChildren(...ids.map(k=>{
  const o=document.createElement("option")
  o.value=k
  o.textContent=k+"　"+t.packages[k].mpn+(t.corrected[k]?"　· 已修正":"")
  return o
 }))
 showOld=false
 press("transferMode","review","file")
 focus(ids.includes(wanted)?wanted:ids.includes("D2")?"D2":ids[0])
}
$("posDiagram").addEventListener("click",e=>{
 const target=e.target.closest("[data-ref]")
 if(target)focus(target.dataset.ref)
})
$("selectFoot").addEventListener("change",e=>focus(e.target.value))
for(const b of $("transferMode").children)b.addEventListener("click",()=>mode(b.dataset.file))
options("transferBoards",boards,k=>k,k=>launch(k))
launch(Object.hasOwn(boards,urlParams.get("board"))?urlParams.get("board"):"SenseC",urlParams.get("ref"))
})()
