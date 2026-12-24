(()=>{
"use strict"
const by=id=>document.getElementById(id)
const host=by("stack3d"), note=by("probeNote"), split=by("spread")
const fixtures=window.BeniFixtures
const records={...window.BeniChanges,...fixtures.studies}
const root="../deliveries/prototype/mechanics/"
const groups={
 Insertion:{eye:[-.22,-.61,.93],head:"捏住窄颈，直线进出",label:"手指与线缆",path:"assembly/Insertion",start:0,text:"宽 12.35 mm 的握柄靠近插座时，较粗的食指会碰到仓壁。握持处缩至 8 mm，指尖退到距插口 22 mm 的位置，扫过全程还剩 "+fixtures.witness.clearance.toFixed(3)+" mm。真实线材硬度、弯曲半径和手指施力待测。",tip:"橙色是成年男性 P95 手指包络。向右拖动让线缆和手指一起退出。"},
 ServiceBezel:{eye:[-.87,-.38,.34],head:"维护时保留四处支撑",label:"开窗压板",path:"assembly/ServiceBezel",start:25,text:"只靠下方两颗螺钉，插拔试算没有合适的预紧范围。上方换成开窗压板，座口露出，原四处支撑能保留。这里只显示压板对位和下方螺钉，未验证实际锁紧。断电操作，结束后换回封闭挡片。",tip:"绿色是独立压板。浏览器叠加插接量规，下载文件只含压板。"},
 RoofFit:{eye:[.88,-.88,.47],head:"先拆双耳，再从上方落座",label:"顶部支架",path:"assembly/RoofFit",start:54,text:"候选件用左右两处固定座，上端接三爪。拖动时先退出两侧手拧件，再抬起支架。保留双耳会干涉，不能把顶部触点当作承力点。安装孔和螺纹仍需实测。",tip:"支架按头部安装面重建，图中 M4 只用于检查空间。"},
 Camera:{eye:[.78,-1,.52],head:"主摄改用非对称定位耳",label:"主摄座",text:"图 27 的圆孔和斜槽决定正反方向。反装时，支耳与定位座重叠 1.163 mm³。板宽 16 mm 是设计输入，标尺尚缺。",tip:"分开展示保护片、支座和感光板，排线末端保留在原侧。"},
 Service:{eye:[-1,-.49,.32],head:"电池取下后还有一层挡片",label:"隐藏接口",text:"按拆机次序从电池侧观察。将候选 USB-C 放回旧仓壁会产生 8.63 mm³ 干涉。改孔后，座壳与挡片名义间隙 0.29 mm。上行 18 路保留未接状态。",tip:"从仓内看挡片与小板。可隐藏仓壁，放大观察座子。"},
 Reducer:{eye:[-.38,-1,.36],head:"同一根轴上排两段齿",label:"膝部减速",text:"保留太阳轮的 20 齿。四组双联行星轮各有两段 30 齿，分别与太阳轮和 100 齿齿圈啮合。固定齿圈后，输入 6 圈、输出 1 圈。实物齿数仍待核。",tip:"拆开后看两段节圆。孔位偏移 0.065 mm 的反例已经发生齿面干涉。"},
 HipLimit:{eye:[.52,-1,.54],head:"两个挡块依次带动活动环",label:"髋部限位",text:"在原法兰和轴承罩之间加活动环。候选总行程 544°，相对仿真关节范围两端各留约 2°。当前只验证静态限位，撞击强度未定。",tip:"橙色是活动环。沿髋轴分层观察挡块。"}
}
let view,scene,camera,control,group,scale=1,active="",sequence=0
const bin=new Map()
async function geometry(info){
 const raw=Uint8Array.from(atob(info.data),c=>c.charCodeAt(0))
 const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"))
 const data=await new Response(stream).arrayBuffer()
 if(data.byteLength!==12*(info.n+info.f))throw Error("length")
 const g=new THREE.BufferGeometry()
 g.setAttribute("position",new THREE.BufferAttribute(new Float32Array(data,0,3*info.n),3))
 g.setIndex(new THREE.BufferAttribute(new Uint32Array(data,12*info.n,3*info.f),1))
 const flat=g.toNonIndexed()
 flat.computeVertexNormals()
 flat.computeBoundingBox()
 g.dispose()
 return flat
}
function range(id,key,a=1){
 if(key==="Insertion")return [/^(Hand_|Lead_|PlugGauge)/.test(id)?-52*a:0,0,0]
 if(key==="ServiceBezel")return [id==="OpenBezel"?-24*a:0,0,0]
 if(key==="RoofFit"){
  const lift=Math.max(0,(a-.38)/.62)*35,turn=Math.min(1,a/.38)*10
  return [0,id==="FastenL"?turn:id==="FastenR"?-turn:0,/^(Bridge|Fasten)/.test(id)?lift:0]
 }
 if(key==="Camera")return [id==="ChangeGlass"?14:id==="ChangeSeal"?11:id==="GuardFrame"?8:id==="SeatBond"?5:id==="CameraRegister"||id==="CameraSeatFilm"?1:id==="CameraLug"?-3:id.startsWith("PrimeTie")?-13:-7,0,0]
 if(key==="Reducer")return [0,id==="RevAnnulus"?8:id==="RevSun"?-9:0,0]
 if(key==="HipLimit")return [0,id==="RevCowl"?-17:id==="RevDriver"?17:0,0]
 return [id==="BayGuard"?-13:/^BayScrew[24]$/.test(id)?-21:id==="BayRevision"?0:8,0,0]
}
function color(id,ref){
 if(["TravelRing","RevSun","ServiceShell","CameraLug"].includes(id))return 0xea8938
 if(id.startsWith("RevPlanet"))return 0x429787
 if(id==="ChangeGlass")return 0x52bdcd
 return parseInt(ref,16)
}
function draw(){
 if(view&&group)view.render(scene,camera)
}
function resize(){
 if(!view||!group)return
 const w=host.clientWidth,h=host.clientHeight,a=w/h
 view.setSize(w,h,false)
 const s=scale*Math.max(1,1/a)
 camera.left=-s*a
 camera.right=s*a
 camera.top=s
 camera.bottom=-s
 camera.updateProjectionMatrix()
 draw()
}
function separate(){
 const a=Number(split.value)/100
 by("amount").value=split.value+"%"
 if(!group)return
 group.children.forEach(o=>{
  o.position.fromArray(range(o.name,active,a)).multiplyScalar(groups[active].path?1:a)
  o.visible=!((o.name==="BayRevision"||o.name==="DoorSample")&&by("bare").checked)
  if(active==="Insertion"&&o.name==="Hand_palm"&&!by("wholeHand").checked)o.visible=false
 })
 group.updateMatrixWorld(true)
 draw()
}
function aim(){
 if(!group||!group.children.length)return
 const dir=new THREE.Vector3(...groups[active].eye).normalize()
 const right=new THREE.Vector3().crossVectors(new THREE.Vector3(0,0,1),dir).normalize()
 const up=new THREE.Vector3().crossVectors(dir,right)
 const box=new THREE.Box3()
 for(const part of group.children.filter(o=>o.visible)){
  const points=part.geometry.attributes.position
  const q=new THREE.Vector3(),mapped=new THREE.Vector3()
  const shift=new THREE.Vector3(...range(part.name,active))
  const motion=new THREE.Vector3(right.dot(shift),up.dot(shift),dir.dot(shift))
  for(let i=0;i<points.count;i++){
   q.fromBufferAttribute(points,i)
   if(active==="Insertion"&&!by("wholeHand").checked&&(q.x< -100||q.z<5))continue
   if(active==="ServiceBezel"&&(q.x< -49||q.z<11||Math.abs(q.y+3)>20))continue
   mapped.set(right.dot(q),up.dot(q),dir.dot(q))
   box.expandByPoint(mapped)
   box.expandByPoint(mapped.add(motion))
  }
 }
 const c=box.getCenter(new THREE.Vector3())
 const mid=right.multiplyScalar(c.x).addScaledVector(up,c.y).addScaledVector(dir,c.z)
 const size=box.getSize(new THREE.Vector3())
 const aspect=host.clientWidth/host.clientHeight
 scale=.57*Math.max(size.x/aspect,size.y)/Math.max(1,1/aspect)
 camera.position.copy(mid).addScaledVector(dir,320)
 camera.up.set(0,0,1)
 camera.zoom=1
 control.target.copy(mid)
 camera.lookAt(mid)
 control.update()
 resize()
}
function fallback(){
 host.dataset.ready="offline"
 note.textContent="此浏览器未能显示三维画面。下方可直接打开同版 FreeCAD 和 STEP。"
}
async function choose(id){
 const version=++sequence
 active=id
 const v=groups[id], data=records[id].components
 host.dataset.ready="loading"
 by("stackHead").textContent=v.head
 by("stackBody").textContent=v.text
 by("stackFocus").textContent=data.length+" 件 · "+data.reduce((n,x)=>n+x.count,0)+" 个实体"
 const file=v.path||id+"/"+id
 by("nativeFile").href=root+file+".FCStd"
 by("stepFile").href=root+file+".step"
 by("bareLabel").hidden=!["Service","Insertion","ServiceBezel"].includes(id)
 by("bare").checked=["Service","ServiceBezel"].includes(id)
 by("handLabel").hidden=id!=="Insertion"
 by("wholeHand").checked=false
 by("spreadLabel").textContent={Insertion:"拔出",ServiceBezel:"移开",RoofFit:"卸下"}[id]||"拆分"
 by("viewerScope").textContent=v.path?"图中滑杆只表达取放方向。量规用于核对外形，孔径、触点和强度仍需实测。":"画面来自同版 FreeCAD 实体。滑杆沿各自轴向展开零件，实际装配顺序另验。"
 by("stackPick").querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.id===id)))
 note.textContent=v.tip
 if(!view){fallback();return}
 if(!bin.has(id)){
  const obj=new THREE.Group()
  const parts=await Promise.all(data.map(async row=>{
   const g=await geometry(row.mesh)
   const cover=row.id==="ChangeGlass"||row.id==="DoorSample"
   const mat=new THREE.MeshStandardMaterial({color:new THREE.Color(color(row.id,row.rgb)).convertSRGBToLinear(),roughness:.61,metalness:.22,
    transparent:cover,opacity:cover ? .38 : 1,depthWrite:!cover,side:THREE.DoubleSide})
   const o=new THREE.Mesh(g,mat)
   o.name=row.id
   o.userData.title=row.title
   return o
  }))
  obj.add(...parts)
  bin.set(id,obj)
 }
 if(version!==sequence)return
 if(group)scene.remove(group)
 group=bin.get(id)
 scene.add(group)
 split.value=String(v.start??64)
 separate()
 aim()
 host.dataset.ready=id
}
Object.keys(groups).forEach(id=>{
 const b=document.createElement("button")
 b.type="button"
 b.dataset.id=id
 b.textContent=groups[id].label
 b.addEventListener("click",()=>choose(id).catch(fallback))
 by("stackPick").append(b)
})
try{
 view=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
 view.setPixelRatio(Math.min(devicePixelRatio,2))
 view.outputEncoding=THREE.sRGBEncoding
 scene=new THREE.Scene()
 camera=new THREE.OrthographicCamera(-50,50,50,-50,.01,800)
 host.appendChild(view.domElement)
 control=new THREE.OrbitControls(camera,view.domElement)
 control.enablePan=false
 control.minZoom=.35
 control.maxZoom=8
 control.addEventListener("change",draw)
 scene.add(new THREE.HemisphereLight(0xffffff,0xc6cfdb,.73))
 for(const [x,y,z,p] of [[4,-6,7,.75],[-5,2,4,.46],[-1,4,-3,.32]]){
  const lamp=new THREE.DirectionalLight(0xfff6eb,p)
  lamp.position.set(x,y,z)
  scene.add(lamp)
 }
 new ResizeObserver(resize).observe(host)
 by("resetStack").onclick=aim
 by("bare").onchange=by("wholeHand").onchange=()=>{separate();aim()}
 split.oninput=separate
 const ray=new THREE.Raycaster()
 view.domElement.addEventListener("pointermove",e=>{
  if(!group||e.buttons)return
  const b=host.getBoundingClientRect()
  ray.setFromCamera({x:2*(e.clientX-b.left)/b.width-1,y:1-2*(e.clientY-b.top)/b.height},camera)
  const hit=ray.intersectObjects(group.children.filter(o=>o.visible),false)[0]
  note.textContent=hit?hit.object.userData.title:groups[active].tip
 })
 view.domElement.addEventListener("pointerleave",()=>{if(groups[active])note.textContent=groups[active].tip})
}catch(e){view=null}
document.querySelectorAll("[data-inspect]").forEach(el=>el.addEventListener("click",()=>{
 choose(el.dataset.inspect).then(()=>by("rebuild").scrollIntoView({block:"start"})).catch(fallback)
}))
choose("Camera").catch(fallback)
})()
