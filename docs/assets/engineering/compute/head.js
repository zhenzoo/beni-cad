(()=>{
const D=window.beniHead
const $=id=>document.getElementById('hd-'+id)
const boardInfo={
 CPU:['主控板','A13　·　52.33 秒','X5 与 LPDDR4 之间是信号走线。','原来的正面布局保留。实际移动的是背面两颗电容 C362 和 C363，接地端的铜皮也已补回。'],
 ISP:['影像板','05　·　13.58 秒','A350 和 LPDDR5 对应中部与左侧。','沿用原有位置。闪存 U3 的底部金属区用 EP 标记，厂商定义的 8 个端子与它分开核对。'],
 Sensor:['主摄板','05　·　8.33 秒','这是旧版背面的 27 触点假设。','接触区实拍已推翻单排假设。保留旧图做历史复查，等双排座子完成测绘才改连接。']
}
let active='CPU',view='layers'
function painter(canvas,cx,cy,sw,sh){
 const c=canvas.getContext('2d'),W=canvas.width,H=canvas.height
 const k=Math.min(W/sw,H/sh),x=u=>W/2+(u-cx)*k,y=v=>H/2-(v-cy)*k
 c.clearRect(0,0,W,H)
 const g=c.createRadialGradient(W*.47,H*.47,W*.07,W*.5,H*.5,W*.69)
 g.addColorStop(0,'#182b30')
 g.addColorStop(1,'#061113')
 c.fillStyle=g
 c.fillRect(0,0,W,H)
 function rect(a,b,w,h,fill,edge='',r=.04,pen=1.4){
  c.beginPath()
  c.roundRect(x(a-w/2),y(b+h/2),w*k,h*k,Math.min(r*k,w*k/2,h*k/2))
  if(fill){c.fillStyle=fill;c.fill()}
  if(edge){c.strokeStyle=edge;c.lineWidth=pen;c.stroke()}
 }
 function dot(u,v,r,fill,edge='',pen=1){
  c.beginPath()
  c.arc(x(u),y(v),r*k,0,Math.PI*2)
  if(fill){c.fillStyle=fill;c.fill()}
  if(edge){c.strokeStyle=edge;c.lineWidth=pen;c.stroke()}
 }
 function wire(a,b,d,e,w,color){
  c.beginPath();c.moveTo(x(a),y(b));c.lineTo(x(d),y(e))
  c.lineWidth=Math.max(w*k,1);c.strokeStyle=color;c.lineCap='round';c.stroke()
 }
 function word(text,u,v,px,color='#faffee'){
  c.fillStyle=color;c.font='600 '+px+'px Geist, monospace';c.textAlign='center';c.textBaseline='middle';c.fillText(text,x(u),y(v))
 }
 function pour(points,color,border){
  c.beginPath();points.forEach(([a,b],i)=>i?c.lineTo(x(a),y(b)):c.moveTo(x(a),y(b)))
  c.closePath();c.fillStyle=color;c.fill()
  if(border){c.strokeStyle=border;c.lineWidth=3;c.stroke()}
 }
 return {c,k,x,y,rect,dot,wire,word,pour}
}
function faces(key,idx,canvas){
 const data=D.models[key],s=data.stats
 const {c,k,rect,dot,wire,word,pour}=painter(canvas,0,0,s.width_mm+2.4,s.height_mm+3)
 pour(data.outline,idx?'#153f3d':'#104539','#578a79')
 for(const [l,net,a,b,d,e,w] of data.tracks){
  if(l===idx) wire(a,b,d,e,w,net==='GND'?'#347668':'#4a9682')
 }
 if(!idx&&data.tie.length)pour(data.tie,'#599773')
 for(const [u,v,a,b,d] of data.vias)if(a===idx||b===idx)dot(u,v,d/2,'#778677')
 for(const [u,v,r] of data.holes){
  dot(u,v,r+.37,'#29413b','#c0ad7e',2)
  dot(u,v,r,'#050e10','#cbb483',1.5)
 }
 for(const [,pin,l,u,v,w,h,type] of data.pads){
  if(l===idx&&type!=='limit')rect(u,v,w,h,'#bdae88')
 }
 for(const [ref,label,pkg,lay,u,v,w,h,raw] of data.parts){
  if(lay!==idx)continue
  if(raw==='U1'){
   c.setLineDash([10,6])
   rect(u,v,w,h,'#143338d9','#ffb47e',.32,3)
   c.setLineDash([])
   word(label,u,v+.07*h,Math.min(k*w*.16,49),'#f5f7f0')
   word('BND ONLY',u,v-.19*h,Math.min(27,k*w*.085),'#ffc189')
  }else if(['C','R','L','FB'].includes(pkg)){
   const color={C:'#f4bf64',R:'#142024',L:'#83c9ff',FB:'#c8c3d5'}[pkg]
   rect(u,v,w,h,color,'#151d1f',.06,.8)
   if(pkg==='L')rect(u,v,.64*w,.62*h,'#417fa0')
  }else if(pkg==='TP'){
   dot(u,v,Math.min(w,h)/2,'#d8b98c')
  }else if(pkg==='ZIF'||pkg==='WIRE'||pkg==='SD'){
   rect(u,v,w,h,'#d6d7cb','#0f2224',.2)
   rect(u,v,w*.8,h*.52,'#233335')
   if(w>9)word(raw,u,v,Math.min(25,k*h*.29))
  }else if(pkg!=='IFA'){
   rect(u,v,w,h,'#141f23','#6d807e',.13)
   if(w>=4&&h>=3)word(({LP4:'LPDDR4',LP5:'LPDDR5',EMMC:'eMMC',W25N:'NAND'})[pkg]||raw,u,v,Math.min(32,k*h*.26,w*k*.19))
  }
 }
}
function detail(canvas,version){
 const data=D.models.CPU
 const kx=-1.56,ky=4.11
 const {c,k,x,y,wire,rect,dot,word}=painter(canvas,kx,ky,2.87,2.615)
 rect(kx,ky,2.9,2.65,'#153c37')
 const motion=ref=>ref==='C362'?version.dv_each_mm:ref==='C363'?-version.dv_each_mm:0
 for(const [l,net,a,b,d,e,w] of data.tracks)if(l===11)wire(a,b,d,e,w,'#5d9f8b')
 for(const [ref,lbl,pkg,side,u,v,w,h] of data.parts){
  if(side!==11||Math.abs(u-kx)>2||Math.abs(v-ky)>1.65)continue
  const target=Object.hasOwn(D.old,ref)
  const pos=target?D.old[ref]+motion(ref):v
  rect(u,pos,w,h,target?'#e1a456':'#3b6259','#142824',.035,3)
  word(ref,u,pos,Math.max(21,Math.min(34,k*w/3.4)),target?'#0e2423':'#b5cbc6')
 }
 for(const [ref,pin,l,u,v,w,h] of data.pads){
  if(l!==11||!Object.hasOwn(D.old,ref))continue
  const delta=motion(ref)-D.versions[2].dv_each_mm*(ref==='C362'?1:-1)
  rect(u,v+delta,w,h,'#fdce82b5','#ffdfaa',.01,3)
 }
 for(const [u,v,a,b,d,t] of data.vias){
  if(b!==11||Math.abs(u-kx)>1.45||Math.abs(v-ky)>1.3)continue
  const failed=version.opens>0&&Math.abs(u+1.85)<.001&&[3.9,4.4].includes(v)
  dot(u,v,d/2,failed?'#f45e4a':'#144039',failed?'#ff9e92':'#d0e6dd',failed?8:3)
  dot(u,v,t/2,'#071512')
 }
 const top=D.old.C362+version.dv_each_mm-.15
 const low=D.old.C363-version.dv_each_mm+.15
 const align=-1.07
 wire(-1.26,top,align+.08,top,.006,'#f8e4b6')
 wire(-1.26,low,align+.08,low,.006,'#f8e4b6')
 wire(align,top,align,low,.006,'#f8e4b6')
 word(version.pair_gap_mm.toFixed(4),-.68,(low+top)/2,39,'#f8e4b6')
}
function choose(set,attr,value){
 for(const b of $(set).querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset[attr]===value))
}
function screen(){
 const name='assets/engineering/screens/head-'+active.toLowerCase()+'-'+view+'.png'
 $('raw').href=name
 $('screen').src=name
 const sn=boardInfo[active][0]+{front:'正面',back:'背面',layers:'叠层',in2:'内层 In2'}[view]
 $('screen').alt='KiCad · '+sn
 $('caption').textContent=sn+'。走线和过孔以 KiCad 状态栏为准。未布线为 0 仅指已定义的物理焊盘。'
 choose('layers','headLayer',view)
}
function refresh(){
 const [label,t,notes,change]=boardInfo[active]
 const data=D.models[active],s=data.stats,counts=s.parts_by_side
 $('film-ref').textContent=t+'　/　'+label
 $('headline').textContent=label+'的 '+s.parts+' 个位号，一面看不全'
 $('sum').textContent=s.width_mm+' × '+s.height_mm+' mm　·　'+s.layers+' 层候选叠构　·　'+s.segments.toLocaleString('en')+' 段走线　·　'+s.vias.toLocaleString('en')+' 个过孔'
 $('still').src='assets/engineering/screens/head-'+active.toLowerCase()+'-film.png'
 $('old').className='hd-photo hd-'+active.toLowerCase()
 $('side').textContent=notes
 $('delta').textContent=change
 $('name').textContent=label+' · 原生工程'
 for(const side of ['front','back']){
  const front=side==='front'
  faces(active,front?0:s.layers-1,$(side))
  $(side+'-count').textContent=(front?'正面':'背面')+'　/　'+(front?s.fronts:s.backs)+' 个位号'
  const data=counts[front?'F.Cu':'B.Cu']
  $(side+'-info').textContent=['C','L','R','FB'].filter(k=>data[k]).map(k=>data[k]+' 个'+({C:'电容',L:'电感',R:'电阻',FB:'磁珠'})[k]).join(' · ')
 }
 $('stats').replaceChildren()
 for(const [a,b] of [['图内网络',s.named+' 个'],['单端网络',s.single_net+' 个'],['候选铜接触区',s.pads+' 个'],['芯片逻辑端点',s.logical_u1+' 个'],['铜线或过孔悬空',s.boundary_warnings+' 处'],['安装孔',s.holes+' 个']]){
  const nm=document.createElement('dt'),v=document.createElement('dd')
  nm.textContent=a;v.textContent=b;$('stats').append(nm,v)
 }
 for(const [id,ext] of [['project','pro'],['sheet','sch'],['layout','pcb']])$(id).href='../deliveries/prototype/compute/head-review/'+active+'/'+active+'.kicad_'+ext
 $('status').textContent=label+'的 '+s.named+' 个网络中，有 '+s.physical_pairs+' 个在该板至少有两个候选铜端点。其余只有单个铜端点，或需要接到未核实的 U1。'
 screen()
 choose('tabs','key',active)
}
for(const [i,v] of D.versions.entries()){
 const wrap=document.createElement('figure')
 wrap.className=['','hd-bad','hd-good'][i]
 const c=document.createElement('canvas')
 c.width=1080;c.height=984
 c.setAttribute('aria-label','C362 和 C363 间隙 '+v.pair_gap_mm+' mm')
 detail(c,v)
 const cap=document.createElement('figcaption'),strong=document.createElement('strong')
 strong.textContent=['旧版 · 未移动','试移 · 各 '+v.dv_each_mm+' mm','候选 · 各 '+v.dv_each_mm+' mm'][i]
 const b=v.body
 cap.append(strong,'整板最小间隙 '+b.min_mm+' mm',document.createElement('br'),b.pair.join(' 与 ')+'，'+v.opens+' 处未连')
 wrap.append(c,cap);$('variants').append(wrap)
}
$('tabs').addEventListener('click',e=>{if(e.target.dataset.key){active=e.target.dataset.key;refresh()}})
$('layers').addEventListener('click',e=>{if(e.target.dataset.headLayer){view=e.target.dataset.headLayer;screen()}})
$('sources').addEventListener('click',async()=>{
 const files=['27-img12.jpg','28-img14.jpg']
 const host=$('reality').querySelector('.hd-triple')
 const src=files.map(name=>'../reference/beni-product-research/media/images/'+name)
 const frames=host.querySelectorAll('figure')
 if(host.dataset.full){
  frames[1].replaceWith(frames[1]._initial)
  frames[2].replaceWith(frames[2]._initial)
  delete host.dataset.full
  $('sources').textContent='读取本机拆机原图 27、28'
  $('load').textContent=''
  return
 }
 $('sources').disabled=true
 try{
  const imgs=await Promise.all(src.map(async path=>{
   const img=new Image()
   img.src=path
   await img.decode()
   return img
  }))
  imgs.forEach((img,i)=>{
   const v=document.createElement('figure'),pic=document.createElement('div'),cap=document.createElement('figcaption')
   const b=document.createElement('strong')
   pic.className='hd-photo hd-whole'
   b.textContent=i?'图 28　/　主摄与排线':'图 27　/　主摄背部'
   img.alt=b.textContent
   pic.append(img)
   cap.append(b,i?'PF00024-02。座子两排各见 20 个位置。':'可见金属压片和两侧安装耳，板上器件被遮挡。')
   v.append(pic,cap);v._initial=frames[i+1]
   frames[i+1].replaceWith(v)
  })
  host.dataset.full='1'
  $('sources').textContent='返回触点特写'
  $('load').textContent='已读取本机资料包中的原图，仅在本地显示。'
 }catch{
  $('load').textContent='此处需要原始 Beni Product Research 资料包。上方仍可查看原片中引用的接触区特写。'
 }finally{$('sources').disabled=false}
})
refresh()
})()
