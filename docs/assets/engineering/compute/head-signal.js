(()=>{
const {boards:B,sim:S,tests,pairs,steps,trials,attempts}=window.beniSignal
const $=id=>document.getElementById('si-'+id)
const say=(id,value)=>$(id).textContent=value
const fmt=(n,p=2)=>Number(n).toFixed(p)
const sign=n=>(n>0?'+':'')+fmt(n)
const names={CPU:'主控板',ISP:'影像板',Sensor:'主摄板'}
const mint='#75eac0',sea='#174441',gold='#ffcb76',sky='#78bdff',red='#ff8473',white='#f1f5f4',muted='#a2b8bd',dim='#30454b',bg='#081215'
function el(type,parent,value,clr){
 const node=document.createElement(type)
 if(value!=null)node.textContent=value
 if(clr)node.style.color=clr
 parent.append(node)
 return node
}
function switcher(id,options,first,update){
 const wrap=$(id)
 for(const [key,label] of Object.entries(options)){
  const b=el('button',wrap,label)
  b.type='button'
  b.dataset.siKey=key
  b.onclick=()=>{
   for(const it of wrap.children)it.setAttribute('aria-pressed',String(it===b))
   update(key)
  }
 }
 wrap.querySelector('[data-si-key="'+first+'"]').click()
}
function drawing(id){
 const canvas=$(id),c=canvas.getContext('2d'),w=canvas.width,h=canvas.height
 const fill=(x,y,W,H,color)=>{c.fillStyle=color;c.fillRect(x,y,W,H)}
 fill(0,0,w,h,bg)
 const line=(x1,y1,x2,y2,color,width=2,style=[])=>path([[x1,y1],[x2,y2]],color,width,style)
 function text(v,x,y,size,col=white,align='left'){
  c.textAlign=align;c.textBaseline='middle';c.fillStyle=col
  c.font='550 '+size+'px Geist,"Microsoft YaHei",sans-serif'
  c.fillText(v,x,y)
 }
 function path(points,color,width,style=[],close=false){
  c.beginPath()
  points.forEach(([x,y],j)=>j?c.lineTo(x,y):c.moveTo(x,y))
  c.lineJoin='round';c.lineCap='round'
  if(close){c.closePath();c.fillStyle=color;c.fill()}
  else{c.setLineDash(style);c.strokeStyle=color;c.lineWidth=width;c.stroke();c.setLineDash([])}
 }
 function dot(x,y,r,fill,stroke,pen=2,dash=[]){
  c.beginPath();c.arc(x,y,r,0,Math.PI*2)
  if(fill){c.fillStyle=fill;c.fill()}
  if(stroke){c.strokeStyle=stroke;c.lineWidth=pen;c.setLineDash(dash);c.stroke();c.setLineDash([])}
 }
 return {c,w,h,line,text,path,dot,fill}
}
function plane(id,u0,v0,span){
 const d=drawing(id)
 const {c,w,h,line,text,path,fill,dot}=d
 const k=w/span,x=u=>w/2+(u-u0)*k,y=v=>h/2-(v-v0)*k,pt=([u,v])=>[x(u),y(v)]
 const wire=([net,u,v,s,t,width],color)=>line(x(u),y(v),x(s),y(t),color,width*k)
 function grid(){
  const delta=span>4?1:.1
  for(let q=-16;q<=16;q++){
   line(x(u0+q*delta),0,x(u0+q*delta),h,'#1a2c31')
   line(0,y(v0+q*delta),w,y(v0+q*delta),'#1a2c31')
  }
 }
 function circle([net,u,v,D,drill],color=gold){
  dot(x(u),y(v),D*k/2,color,'#100f0c',2)
  dot(x(u),y(v),drill*k/2,bg,'#030810',1)
 }
 function frame(u,v,a,b,color,weight=5){
  c.strokeStyle=color;c.lineWidth=weight;c.strokeRect(x(u),y(b),k*(a-u),k*(b-v))
 }
 function ruler(len){
  const x=w-53-len*k
  fill(x-21,h-105,len*k+42,98,'#071013ef')
  text(len+' mm',(x+w-53)/2,h-67,36,white,'center')
  line(x,h-29,w-53,h-29,white,5)
  for(const a of [x,w-53])line(a,h-39,a,h-19,white,4)
 }
 return {...d,k,pt,x,y,frame,wire,circle,ruler,grid}
}
const clockColor=net=>net==='CLK+'?gold:net==='CLK-'?sky:null
function board(id,edge){
 const model=window.beniHead.models.Sensor,d=plane(id,0,0,26.5)
 const {k,pt,path,wire,dot,circle,x,y,fill,frame,ruler}=d
 path(model.outline.map(pt),sea,0,[],true)
 for(const t of B.new.lines)wire(t,clockColor(t[0])||'#6db799')
 for(const a of B.new.vias)circle(a,clockColor(a[0])||'#bdbe99')
 for(const [u,v,r] of model.holes)dot(x(u),y(v),k*r,bg,'#a9b292',3)
 for(const [,n,l,u,v,a,b,type] of model.pads)if(l===0&&type!=='limit')fill(x(u-a/2),y(v+b/2),k*a,k*b,'#c8b284')
 const [,u,v]=edge.via
 dot(x(u),y(v),k*1.45,'#11201f95',white,5)
 path(edge.after.map(pt),mint,9)
 dot(x(u),y(v),12,gold,bg,3)
 const end=x(u)+(u>0?-195:195),height=y(v)+(v<0?-116:116)
 d.line(x(u),y(v),end,height,white,3)
 fill(end-139,height-37,278,74,bg)
 d.text('L'+(edge.layer+1)+'   '+edge.net,end,height,39,white,'center')
 ruler(5)
}
function detour(key){
 const d=B.edges[Number(key)]
 board('plan',d)
 const [net,u,v,diameter]=d.via
 for(const [old,color,id] of [[true,red,'prev'],[false,mint,'redo']]){
  const {x,y,pt,k,grid,path,dot,circle,text,ruler,line,fill}=plane(id,u,v,1.32)
  grid()
  const points=(old?d.before:d.after).map(pt)
  dot(x(u),y(v),k*(diameter/2+d.gate),old?'#ed786214':'#3873662a','#d2b58c',4,[15,14])
  path(points,color,k*d.width)
  circle(d.via)
  const cx=x(u),cy=y(v)
  let point,dist=Infinity
  for(let i=1;i<points.length;i++){
   const [ax,ay]=points[i-1],[bx,by]=points[i],dx=bx-ax,dy=by-ay
   const t=Math.max(0,Math.min(1,((cx-ax)*dx+(cy-ay)*dy)/(dx*dx+dy*dy)))
   const qx=ax+dx*t,qy=ay+dy*t,r=Math.hypot(qx-cx,qy-cy)
   if(r<dist){dist=r;point=[qx,qy]}
  }
  const ux=(point[0]-cx)/dist,uy=(point[1]-cy)/dist
  const a=k*diameter/2,b=dist-k*d.width/2
  if(Math.abs((b-a)/k-(old?d.first:d.last))>1e-6)throw Error('via distance')
  line(cx+a*ux,cy+a*uy,cx+b*ux,cy+b*uy,white,5)
  for(const l of [a,b]){
   const px=cx+ux*l,py=cy+uy*l
   line(px-uy*14,py+ux*14,px+uy*14,py-ux*14,white,4)
  }
  const side=ux>0?-1:1
  const px=cx+side*302
  line(cx+side*77,cy+97,px,cy+219,gold,3)
  fill(px-115,cy+222,230,59,bg)
  text(net,px,cy+252,41,gold,'center')
  const margin=ux<0?1007:53
  text(fmt(old?d.first:d.last,4)+' mm',margin,72,58,color,ux<0?'right':'left')
  ruler(.2)
 }
 say('position','第 '+(d.layer+1)+' 层的 '+d.net+' 靠近 '+net+' 过孔。')
 say('before','绕行前　/　'+fmt(d.first,4)+' mm')
 say('after','绕行后　/　'+fmt(d.last,4)+' mm')
 say('off','少了 '+fmt((d.gate-d.first)*1000,1)+' µm。两条网络需要更大间隔。')
 say('on','留出 '+fmt((d.last-d.gate)*1000,1)+' µm 余量。起点和终点不动。')
}
say('pad-count',tests.pads.errors)
say('gate','以 '+fmt(B.edges[0].gate,4)+' mm 为筛选线，埋孔缩小后仍有 '+steps.compact.via_track_events+' 处不足。局部重排 '+B.edges.length+' 段供电线后，剩 '+B.final.via_track_events+' 处。')
switcher('edge-tabs',Object.fromEntries(B.edges.map((q,i)=>[i,'L'+(q.layer+1)+' · '+q.net+'　'+(i+1)])),'1',detour)
for(const [key,from,to] of [['铜线段',B.initial.segments,B.final.segments],['异网孔边不足',B.initial.via_track_events,B.final.via_track_events],['最小孔线间距 / mm',fmt(B.initial.min_via_track_mm,3),fmt(B.final.min_via_track_mm,3)],['同轴叠孔位置',null,B.segments.stacked_sites]]){
 const part=el('div',$('counters'))
 el('span',part,key)
 el('strong',part,(from===null?'':from+' → ')+to)
}
say('stack','中间四层埋孔从孔径 0.166 mm、焊盘 0.328 mm 缩到 0.150 mm、0.303 mm，KiCad 的 '+steps.large.drc.errors.clearance+' 处间距报错消失。最终板有 '+B.final.vias+' 段过孔，分布在 '+B.segments.columns+' 个位置。首次填铜报 '+steps.detour.reported_pairs+' 条同位置提示，重开后报 '+B.segments.reported_pairs+' 条。按坐标合并后，均是 '+B.segments.stacked_sites+' 个叠孔位置，逐层核对了 '+B.segments.adjacent_joins+' 个同网连接。')
function traceMap(id,key,detail){
 const q=detail?plane(id,4.6,2.94,1.56):plane(id,4.22,-.36,9.35)
 const {x,y,text,frame,ruler,line,wire,circle,grid}=q,mask=B[key]
 grid()
 for(const t of mask.lines)wire(t,clockColor(t[0])||'#284746')
 for(const a of mask.vias)circle(a,clockColor(a[0])||'#426262')
 for(const gap of mask.gaps)wire(gap,red)
 if(!detail){
  const [x1,x2]=S.cases.selected.geometry.x_mm,[y1,y2]=S.assumptions.y_mm
  frame(x1-.16,y1,x2+.16,y2,mint)
  frame(3.82,2.23,5.38,3.65,red)
  text('CLK±',x(3.5),y(.08),48,white,'right')
  text(S.assumptions.length_mm+' mm',x(3.5),y(-1.28),43,mint,'right')
  line(x(3.72),y(-1.28),x(4.16),y(-1.28),mint,3)
  ruler(2)
 }else{
  for(const a of mask.vias.filter(v=>clockColor(v[0]))){
   text(a[0],x(a[1]),y(a[2]+.32),45,clockColor(a[0]),'center')
   line(x(a[1]),y(a[2]+.255),x(a[1]),y(a[2]+.129),clockColor(a[0]),3)
  }
  ruler(.2)
 }
}
traceMap('locate','new',false)
traceMap('gap1','old',true)
traceMap('gap2','new',true)
say('basegap','原版 CLK+　/　'+fmt(B.clock.old.gap_mm,3)+' mm')
say('newgap','候选 CLK+　/　'+fmt(B.clock.new.gap_mm,3)+' mm')
const titles={original:'原板',thin:'过窄',wide:'加宽',protected:'重布',refine:'微调线宽',other:'拉开间距',selected:'候选'}
const comparison='selected'
const label=(key,r)=>titles[key]+'　'+fmt(r.geometry.width_mm,3)+' / '+fmt(r.geometry.pitch_mm,3)+' mm'
function field(key){
 const {c,w,h,text,line,fill}=drawing('map')
 for(const [idx,which] of [key,comparison].entries()){
  const row=S.cases[which],heat=row.heat,y=idx*380
  text(label(which,row),46,y+54,37,idx?mint:gold)
  text(fmt(row.field.z_pair_ohm)+' Ω',w-46,y+54,47,idx?mint:gold,'right')
  const map=document.createElement('canvas')
  map.width=heat.columns;map.height=heat.rows
  const p=map.getContext('2d'),im=p.createImageData(map.width,map.height)
  heat.signed_potential.forEach((r,j)=>r.forEach((v,i)=>{
   const a=4*((map.height-1-j)*map.width+i)
   const col=v>0?[255,154,52]:[50,140,255],b=[13,32,40]
   for(let k=0;k<3;k++)im.data[a+k]=Math.round(b[k]+(col[k]-b[k])*Math.pow(Math.abs(v)/100,.74))
   im.data[a+3]=255
  }))
  p.putImageData(im,0,0)
  const xl=105,span=w-xl*2,s=span/heat.width_mm,baseline=y+360
  c.drawImage(map,xl,baseline-s*heat.height_mm,span,s*heat.height_mm)
  line(xl,baseline,w-xl,baseline,'#8fccbb',6)
  const a=S.assumptions.geometry
  for(const side of [-1,1]){
   const xx=w/2+s*row.geometry.pitch_mm*side/2
   const ww=s*row.geometry.width_mm,hh=a.foil_mm*s
   const yy=baseline-(a.outer_mm+a.foil_mm)*s
   c.strokeStyle=white;c.lineWidth=2.5;c.strokeRect(xx-ww/2,yy,ww,hh)
   text(side<0?'−':'+',xx,yy+hh/2,34,white,'center')
  }
 }
}
function wave(key){
 const {w,h,text,line,path,dot}=drawing('curve')
 const a=S.cases[key].response,b=S.cases[comparison].response
 const domain=Math.max(.5,...[a,b].map(q=>Math.abs(q.first_error_mv)))
 const tick=[.1,.2,.5,1,2,4,5,10,20].find(n=>2*n>=domain)
 const x=v=>146+(v-55)*(w-222)/80,y=v=>377-121*v/tick
 text('负载偏差  /  mV',64,58,40,white)
 for(const [t,label,color] of [[736,titles[key],gold],[1015,titles[comparison],mint]]){
  line(t-57,58,t-16,58,color,8);text(label,t,58,36,color)
 }
 for(let j=-2;j<=2;j++){
  const v=j*tick
  line(x(55),y(v),x(135),y(v),j?dim:'#b1c4c5',2,j?[]:[12,9])
  text(String(v),x(55)-25,y(v),34,muted,'right')
 }
 for(let u=55;u<=135;u+=20){
  line(x(u),y(2*tick),x(u),y(-2*tick),'#273b41',2)
  text(u,x(u),y(-2*tick)+52,36,muted,'center')
 }
 text('时间  /  ps',w/2+38,h-31,36,muted,'center')
 for(const [r,col] of [[a,gold],[b,mint]]){
  const pts=r.load_v.map((v,i)=>[i*r.plot_step_ps,(v-r.settled_v)*1000]).filter(([t])=>t>=55&&t<=135)
  path(pts.map(([t,v])=>[x(t),y(v)]),col,7)
  dot(x(59),y(r.first_error_mv),10,col,bg,3)
 }
}
const explanation={
 wide:'原版 '+fmt(S.cases.original.field.z_pair_ohm)+' Ω。故意加宽后，KiCad 检出 '+tests.wide.errors+' 处硬错误，阻抗却跌出参考带。调整线宽和间距后，首波更接近稳态。',
 original:'原值已在参考带内。线宽离 3 mil 的工艺筛选线还差 1.2 µm，需要先让布线满足工艺约束。',
 thin:'KiCad 查出 '+tests.thin.errors+' 段线宽不足。截面计算也显示阻抗偏高，放弃这组尺寸。',
 protected:'重排后避开地孔，最小异网孔线间距为 '+fmt(trials.protected.min_via_track_mm,4)+' mm。进一步调小线宽，阻抗向目标靠近。',
 refine:'线宽固定，中心距增加 0.050 mm，阻抗从略低于目标变成略高，绝对偏差更小。',
 other:'继续拉开后，偏差再次增大。回到中间的 0.350 mm 中心距。'
}
function showField(key){
 field(key);wave(key)
 const holder=$('fields')
 holder.replaceChildren()
 for(const [j,name] of [key,comparison].entries()){
  const a=S.cases[name],color=j?mint:gold,block=el('div',holder)
  el('b',block,titles[name]+'　'+fmt(a.field.z_pair_ohm)+' Ω',color)
  el('span',block,'负载反射 '+sign(a.response.signed_reflection_pct)+'%')
  el('span',block,'首波偏差 '+sign(a.response.first_error_mv)+' mV')
 }
 say('explain',explanation[key])
}
say('span',S.assumptions.length_mm+' mm')
switcher('tabs',Object.fromEntries(['original','thin','wide','protected','refine','other'].map(k=>[k,titles[k]])),'wide',showField)
const winner=S.cases[comparison],range=S.sensitivity.filter(v=>v.layout===comparison).map(v=>v.z_pair_ohm)
say('choice','截面上方的两个尺寸分别是线宽与中心距。先剔除未接通、制造间距不足和没有连续参考地的直段，再比较各方案阻抗与 100 Ω 的差。入选值的边缘间距是 '+fmt(winner.geometry.gap_mm,3)+' mm。向最佳方案注入漏检地孔的间距错误后，自动改选 '+fmt(S.cases[S.veto_trial.next].field.z_pair_ohm)+' Ω 的方案。')
say('tolerance','假定介质厚 59 µm、相对介电常数 4.5，铜厚 26 µm，阻焊厚 17 µm、相对介电常数 3.8。依次单独改变线宽 ±5 µm、介质厚度 ±10%、两种介电常数各 ±0.4，得到 '+fmt(Math.min(...range))+' 至 '+fmt(Math.max(...range))+' Ω。线宽减小 5 µm 后会越过制造筛选线。这些扰动只测敏感性，实际公差需由板厂给出。')
say('check','候选截面网格从 2 µm 细化到 1 µm，结果变动 '+fmt(winner.mesh_change_ohm)+' Ω。去掉阻焊并拉远两线，单线结果与 scikit-rf '+S.skrf+' 模型最大相差 '+fmt(Math.max(...S.microstrip.map(v=>v.delta_pct)),3)+'%。用反射波叠加复算 ngspice 的七组响应，最大残差 '+fmt(Math.max(...Object.values(S.cases).map(v=>v.response.analytic_max_error_uv)))+' µV。')
const select=$('select')
for(const [i,item] of pairs.entries()){
 const [a,b]=item.traces
 const opt=el('option',select,names[item.board]+'　'+a.name+' / '+b.name)
 opt.value=i;opt.selected=a.name==='D4_CK_t_B'
}
function redraw(){
 const a=pairs[Number(select.value)]
 const {w,h,dot,line,path,text}=drawing('path')
 const span=Math.max(...a.traces.map(q=>q.length))
 const x=t=>118+t/span*(w-218),y=l=>112+509*l/(a.layers-1)
 text('铜层',36,48,37,white)
 text('沿走线与孔轴累计的距离　/　mm',w-52,48,36,white,'right')
 for(let j=0;j<a.layers;j++){
  line(x(0),y(j),x(span),y(j),dim,2)
  text('L'+(j+1),x(0)-27,y(j),33,muted,'right')
 }
 for(let i=0;i<=5;i++){
  const t=span*i/5
  text(fmt(t),x(t),h-68,36,muted,'center')
 }
 $('legs').replaceChildren()
 for(const [j,t] of a.traces.entries()){
  const color=j?sky:gold,offset=j?5:-5
  const pts=t.profile.map(([s,l])=>[x(s),y(l)+offset])
  path(pts,color,7)
  for(const [u,v] of pts)dot(u,v,9,color,bg,2)
  const block=el('div',$('legs'))
  el('b',block,t.name,color)
  el('span',block,t.start+' → '+t.end)
  el('span',block,'平面 '+fmt(t.flat,4)+' mm')
  el('span',block,t.vias+' 段过孔　'+fmt(t.length-t.flat,4)+' mm')
  el('strong',block,'总长 '+fmt(t.length,4)+' mm')
 }
 const delta=a.skew<.0001?'小于 0.0001':fmt(a.skew,4)
 const reason=a.matched?'两线用到的层集合与过孔跨度相同，仍需核介质、间距和参考平面。':'两根线用到的层或过孔跨度不同，接近等长也不能保证同时到达。'
 say('outcome','补长前相差 '+fmt(a.before,4)+' mm，补长后模型长度差'+delta+' mm。'+reason+'端点沿用重建假设，实际封装球位待核。')
}
select.onchange=redraw
redraw()
say('summary','对照三块原版板图的 '+pairs.length+' 对线路，有 '+pairs.filter(p=>!p.matched).length+' 对使用的铜层或过孔跨度不同。图上两根线略作上下错开，按层号读。')
for(const [name,rows] of Object.entries(attempts)){
 const b=el('div',$('attempts'))
 el('span',b,names[name]+'　/　'+rows[0].connections+' 条待连路径')
 el('strong',b,rows.map(k=>k.misses).join(' → ')+' 条未连通')
 el('span',b,'末轮示例　'+rows[rows.length-1].sample[0].net)
}
})()
