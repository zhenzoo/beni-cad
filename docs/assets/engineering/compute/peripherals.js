(()=>{
"use strict";
const D=window.beniRecovery, P=window.beniPads, C=D.counts;
const el=id=>document.getElementById("pn-"+id);
const write=(id,s)=>el(id).textContent=s;
const ns="http://www.w3.org/2000/svg";
const white="#fffaf1",orange="#ff925e",green="#8ce6cc",fog="#a7b7bc",dim="#425459",ink="#111a1d";
function add(svg,tag,props={},content){
 const q=document.createElementNS(ns,tag);
 for(const [k,v] of Object.entries(props))q.setAttribute(k,String(v));
 if(content!==undefined)q.textContent=content;
 svg.append(q);
 return q;
}
const label=(svg,x,y,s,fill=white,size=16,align="start")=>add(svg,"text",{x,y,fill,"text-anchor":align,"font-size":size},s);
const seg=(svg,x1,y1,x2,y2,stroke=dim,size=1,dash="")=>add(svg,"line",{x1,y1,x2,y2,stroke,"stroke-width":size,"stroke-dasharray":dash});
const box=(svg,x,y,w,h,fill,rx=0,stroke="none",sw=.8)=>add(svg,"rect",{x,y,width:w,height:h,fill,rx,stroke,"stroke-width":sw});
const dot=(svg,cx,cy,r,fill,stroke="none",width=1)=>add(svg,"circle",{cx,cy,r,fill,stroke,"stroke-width":width});
const group=(svg,transform)=>add(svg,"g",{transform});
const fmt=(n,d=2)=>Number(n).toFixed(d);
const percent=v=>fmt(v*100)+"%";
const join=a=>a.join("、");
const clock=(s,id)=>{const a=el(s);a.replaceChildren();a.dataset.key=id;return a};
const count=n=>n.toLocaleString("en-US");
const select=(id,pairs,key)=>{
 const q=el(id);
 q.replaceChildren(...pairs.map(([k,t])=>new Option(t,k)));
 q.value=key;
};
function choices(id,pairs,key,action){
 const root=el(id);
 const buttons=pairs.map(([value,txt])=>{
  const b=document.createElement("button");
  b.type="button";
  b.textContent=txt;
  b.value=value;
  b.addEventListener("click",()=>go(value));
  return b;
 });
 const go=x=>{
  for(const b of buttons)b.setAttribute("aria-pressed",String(b.value===x));
  action(x);
 };
 root.replaceChildren(...buttons);
 go(key);
}
const boards=new Map(D.boards.map(row=>[row.net_id||row.instance,row]));
const idOf=p=>p.split(".")[0];
const topics={bc2:"机身",Charge:"充电接口",Pair:"双目汇接",CPU:"视觉计算",ISP:"影像处理",Sensor:"主摄",EyeCamL:"左目",EyeCamR:"右目",IMU:"惯性测量",Fan:"风扇",gauge_4s:"电量",UWB:"测距",Yaw:"云台",Encoder:"编码器",EyeL:"左灯",EyeR:"右灯",Mic1:"麦克风 1",Mic2:"麦克风 2",Mic3:"麦克风 3"};
const caption=k=>topics[k]||boards.get(k).roles.at(-1);
const sizes=row=>row.board_uv_mm||[row.radius*2,row.radius*2];
function board(svg,key,panel,chosen,path=[]){
 const row=boards.get(key),raw=P.book[key];
 const [w,h]=sizes(row);
 const [x,y,width,height]=panel;
 const zoom=Math.min((width-8)/w,(height-8)/h);
 const g=group(svg,"translate("+(x+width/2)+" "+(y+height/2)+") scale("+zoom+" "+(-zoom)+")");
 g.setAttribute("data-board",key);
 const edge="#588f82",resist="#1b463e";
 if(row.outline?.length){
  add(g,"polygon",{points:row.outline.map(p=>p.join(",")).join(" "),fill:resist,stroke:edge,"stroke-width":1.5/zoom});
 }else if(row.radius){
  dot(g,0,0,row.radius,resist,edge,1.5/zoom);
  if(row.bore)dot(g,0,0,row.bore,ink,edge,1/zoom);
 }else box(g,-w/2,-h/2,w,h,resist,row.corner||0,edge,1.5/zoom);
 for(const [u,v,r] of row.holes||[])dot(g,u,v,r,ink,"#bd9d6e",.8/zoom);
 for(const [ref,val,pop,u,v,angle,a,b,layer] of raw.parts){
  if(!(a>0&&b>0))continue;
  const f=group(g,"translate("+u+" "+v+")");
  const r=box(f,-a/2,-b/2,a,b,pop==="DNP"?"none":layer?"#1e3331":"#101f20",Math.min(a,b)*.05,pop==="DNP"?orange:"#54776e",pop==="DNP"?2/zoom:.55/zoom);
  if(pop==="DNP")r.setAttribute("stroke-dasharray",2/zoom);
  add(f,"title",{},ref+" · "+val);
 }
 const focus=raw.lands.find(p=>p[0]===chosen);
 const selected=new Set(path);
 const priority=r=>r[0]===chosen?3:selected.has(r[0])?2:focus&&focus[1]===r[1]?1:0;
 const pads=raw.lands.slice().sort((a,b)=>priority(a)-priority(b));
 for(const r of pads){
  const [code,net,u,v,layer,a,b]=r;
  const grade=priority(r);
  const fill=grade===3?white:grade===2?green:grade===1?orange:layer?"#80938d":"#cfb281";
  const pad=box(g,u-a/2,v-b/2,a,b,fill,Math.min(a,b)*.19);
  if(grade){
   pad.setAttribute("data-pin",code);
   pad.setAttribute("data-grade",grade);
   dot(g,u,v,Math.max(a,b)*.6+(grade===3?6:2)/zoom,"none",fill,(grade===3?2:1.4)/zoom);
  }else pad.setAttribute("opacity",chosen ? .54 : .84);
 }
 if(focus){
  const ax=x+width/2+focus[2]*zoom,ay=y+height/2-focus[3]*zoom;
  const sign=focus[2]>0?-1:1;
  const ydir=ay>y+height*.52?-1:1;
  const lx=ax+sign*27,ly=ay+ydir*36;
  const tag=chosen.slice(key.length+1);
  const bw=tag.length*10+18;
  seg(svg,ax,ay,lx,ly,white,1.1);
  box(svg,sign<0?lx-bw:lx,ly-13,bw,26,white,3);
  label(svg,lx+sign*8,ly+5.5,tag,ink,15,sign<0?"end":"start");
 }
 return focus;
}
let scene=1,full=false,track="";
const active=()=>D.scenes[scene];
const allNames=Object.keys(P.paths).sort((a,b)=>a.localeCompare(b,"en"));
function paintJourney(key){
 const sites=P.paths[P.alias[key]||key].filter(p=>!p.includes(":"));
 const root=el("journey");
 root.replaceChildren();
 const cluster=[];
 sites.forEach(point=>{
  const id=idOf(point);
  if(cluster.at(-1)?.id!==id)cluster.push({id,batch:[]});
  cluster.at(-1).batch.push(point);
 });
 const buttons=[];
 const focus=(name,activeButton)=>{
  const k=idOf(name),row=boards.get(k);
  const svg=clock("board",name);
  const p=board(svg,k,[36,54,488,311],name,sites);
  label(svg,20,29,caption(k)+"  /  "+k,white,17);
  label(svg,540,29,row.layers+" L",green,16,"end");
  label(svg,20,391,sizes(row).map(v=>fmt(v)).join(" × ")+" mm",fog,16);
  label(svg,540,391,"NET   "+p[1],orange,16,"end");
  const same=P.book[k].lands.filter(r=>r[1]===p[1]);
  const peers=same.filter(r=>r[0]!==name).slice(0,3).map(r=>r[0].slice(k.length+1));
  const pos="u "+fmt(p[2])+" mm，v "+fmt(p[3])+" mm";
  const part=P.book[k].parts.find(q=>q[0]===name.split(".")[1]);
  const owner=part?" · "+part[1]:"";
  write("position",name+owner+"　"+pos+"。"+(peers.length?"本板共 "+same.length+" 个同网点，另见 "+join(peers)+(same.length>4?" 等。":"。"):"本板没有其他同网点。"));
  for(const q of buttons)q.setAttribute("aria-pressed",String(q===activeButton));
 };
 for(const entry of cluster){
  const group=document.createElement("div"),title=document.createElement("strong"),tabs=document.createElement("div");
  title.textContent=caption(entry.id);
  group.append(title,tabs);
  for(const name of entry.batch){
   const key=document.createElement("button");
   key.type="button";
   key.textContent=name;
   key.addEventListener("click",()=>focus(name,key));
   buttons.push(key);
   tabs.append(key);
  }
  root.append(group);
 }
 focus(sites[0],buttons[0]);
}
function display(key){
 const item=full?D.scenes.find(r=>Object.keys(r.traces).some(v=>(P.alias[v]||v)===key)):active();
 track=key;
 el("trace").value=key;
 const path=P.paths[P.alias[key]||key];
 const from=idOf(path[0]),to=idOf(path.at(-1));
 write("name",item?.name||caption(from)+"　·　"+caption(to));
 write("basis",item?.basis||"首轮逻辑网络");
 write("note",item?.finding||"这里展示两个端点之间的一条连通路径，支路和其他并联导体可能未画出。路径次序不表示收发方向。");
 write("how",item?.measure||"顺序核对线束两侧接点、插座朝向和所在电压域。");
 write("stop",item?.stop||"存在重名或导体分叉时，不能据此判定实物线序、载流或通信能力。");
 paintJourney(key);
}
function menu(focus){
 const traces=full?allNames:Object.keys(active().traces);
 const name=traces.includes(focus)?focus:traces[0];
 el("scene").value=full?"all":String(scene);
 const list=traces.map(k=>{
  const v=P.paths[P.alias[k]||k];
  return [k,k+"　"+v[0]+" → "+v.at(-1)];
 });
 select("trace",list,name);
 el("all").textContent=full?"返回模块":"全部 "+C.unique+" 条";
 el("all").setAttribute("aria-pressed",String(full));
 display(name);
}
select("scene",[["all","全部模块"],...D.scenes.map((s,i)=>[i,s.title])],scene);
el("trace").onchange=e=>display(e.target.value);
el("scene").onchange=e=>{full=e.target.value==="all";if(!full)scene=Number(e.target.value);menu(full?(P.alias[track]||track):null)};
el("all").onclick=()=>{full=!full;menu(P.alias[track]||track)};
write("count",C.legacy+" 条既有路径，本轮补入 "+C.new+" 条，去重后共 "+C.unique+" 条");
menu("stereo.RD-");
function thickness(key){
 const svg=clock("layers",key);
 const r=boards.get(key),art=P.book[key];
 const ratio=296/r.finished_mm;
 const mids=[];
 const x0=344;
 board(svg,key,[16,58,293,290]);
 label(svg,19,32,caption(key),white,19);
 label(svg,540,32,r.layers+" 层   "+fmt(r.finished_mm,3)+" mm",white,17,"end");
 label(svg,160,385,sizes(r).map(n=>fmt(n,2)).join(" × ")+" mm",fog,16,"middle");
 let y=56;
 const stripe=(h,tint)=>{
  if(!h)return;
  const d=h*ratio;
  box(svg,x0,y,68,d,tint);
  y+=d;
 };
 stripe(r.mask_mm,"#79d5ad");
 for(const [j,cu] of r.copper_mm.entries()){
  mids.push(y+cu*ratio/2);
  stripe(cu,"#f2ad72");
  stripe(r.dielectric_mm[j],j%2?"#436066":"#354c52");
 }
 stripe(r.mask_mm,"#79d5ad");
 mids.forEach((mid,j)=>{
  const yy=61+286*j/(mids.length-1);
  seg(svg,x0+68,mid,436,yy,"#89958f",1);
  label(svg,442,yy+5.25,"L"+(j+1),white,14);
  label(svg,545,yy+5.25,Math.round(1000*r.copper_mm[j])+" µm",orange,14,"end");
 });
 label(svg,442,386,"铜箔厚度",fog,15,"middle");
 write("cardname",join(r.roles));
 write("stocknum",r.pads+" 焊盘　"+r.vias+" 过孔");
 write("board-info","模型板芯 "+fmt(r.core_mm,3)+" mm，外铜两面共 "+fmt((r.copper_mm[0]+r.copper_mm.at(-1))*1000,0)+" µm，"+(r.mask_mm?"每面阻焊 "+fmt(1000*r.mask_mm,0)+" µm。":"该叠层未计阻焊。"));
 write("fastening","固定方式 · "+r.mount+"。");
 const r7=art.parts.find(q=>q[0]==="R7");
 if(r7&&key!=="gauge_4s"){
  const center=art.lands.filter(p=>p[0].startsWith(key+".R7."));
  const scale=Math.min(285/sizes(r)[0],282/sizes(r)[1]);
  const sum=j=>center.reduce((v,p)=>v+p[j],0)/center.length;
  const x=162.5+scale*sum(2),yy=203-scale*sum(3);
  const tint=r7[2]==="DNP"?orange:green;
  dot(svg,x,yy,17,"none",tint,2);
  seg(svg,x+16,yy+8,202,337,tint,1.4);
  box(svg,201,324,101,28,ink,4,tint);
  label(svg,251,344,r7[2]==="DNP"?"R7 不装":"R7 120 Ω",tint,16,"middle");
 }
 write("hold",!r.net_id?"无源相线汇流，布线层索引 "+r.active.join(" / ")+"，实装铜层共 "+r.layers+" 层。":key==="Charge"?"此处独立贴装清单为空。插座和外壳在装配模型中另列。":"按模型拟装 "+r.installed+" 个位置。"+(r7&&key!=="gauge_4s"?(r7[2]==="DNP"?"R7 留焊盘，装配时跳过。":"轮端 R7 拟装 "+r7[1]+"。"):(r.rounding_mm>.001?"归档板芯尺寸按 0.01 mm 记录。":"需复核两板间器件高度与安装公差。")));
 write("layer-caption",r.instance+"　·　"+(r.radius?"圆形轮廓":"板框投影")+"与叠层按各自比例绘制。铜箔厚度以 µm 表示。");
}
write("pcb-n",C.boards+" 块板，"+count(C.parts)+" 个候选位号");
write("ledger",C.networks+" 块板的逻辑网表有 "+count(C.lands)+" 个焊盘，另两块轮端汇流板有 "+(C.physical-C.lands)+" 个。合计 "+count(C.physical)+" 个实体焊盘。"+count(C.parts)+" 个候选位号剔除 "+C.vacant+" 个不装位，拟装 "+count(C.fitted)+" 个。");
select("card",Array.from(boards.entries()).map(([k,r])=>[k,caption(k)+"　"+r.instance]),"foc_knee_left");
el("card").onchange=e=>thickness(e.target.value);
thickness(el("card").value);
function graph(id,series,xmax,ymax,xstep,ystep,axis,levels=[]){
 const svg=clock(id,series[0].name);
 const X=v=>62+v/xmax*462,Y=v=>290-v/ymax*220;
 const stepCount=Math.round(xmax/xstep);
 for(let j=0;j<=stepCount;j++){
  const nx=X(j*xstep);
  seg(svg,nx,70,nx,290);
  label(svg,nx,313,j*xstep,fog,15,"middle");
 }
 for(let j=0;j<=Math.floor(ymax/ystep+.001);j++){
  const v=j*ystep;
  seg(svg,62,Y(v),524,Y(v));
  label(svg,50,Y(v)+5,fmt(v,1),fog,15,"end");
 }
 label(svg,524,338,"时间 / ns",fog,15,"end");
 label(svg,18,338,axis,fog,15);
 for(const [v,s] of levels){
  seg(svg,62,Y(v),524,Y(v),fog,1.4,"6 4");
  box(svg,472,Y(v)-12,51,24,ink);
  label(svg,517,Y(v)+5,s,white,15,"end");
 }
 for(const [j,r] of series.entries()){
  const tx=26+j*(series.length===3?173:244);
  seg(svg,tx,33,tx+27,33,r.color,3,r.dash);
  label(svg,tx+36,39,r.name,r.color,16);
  const points=r.x.map((t,i)=>[t,r.y[i]]).filter(p=>p[0]<=xmax);
  add(svg,"polyline",{points:points.map(([x,y])=>X(x)+","+Y(y)).join(" "),fill:"none",
      stroke:r.color,"stroke-width":r.dash?1.65:2.65,"stroke-linejoin":"round","stroke-dasharray":r.dash||""});
 }
}
function cap(key){
 const [a,b]=D.signals.filter(r=>r.pf===Number(key)).sort((a,b)=>b.ohm-a.ohm);
 const max=key<=50?700:1400;
 graph("rc",[a,b].map((q,j)=>({x:q.time_ns,y:q.voltage_V,name:fmt(q.ohm/1000,1)+" kΩ",color:j?green:orange})),
      max,1.9,max/7,.6,"线电压 / V",[[.54,"30%"],[1.26,"70%"]]);
 const old=a.spice_rise_ns,now=b.spice_rise_ns;
 write("rise",fmt(old,1)+" → "+fmt(now,1)+" ns");
 write("rise-note","负载 "+key+" pF 时，允许范围 "+b.minimum_ns+"–300 ns。"+(old>300?"旧值慢了 "+fmt(old-300,1)+" ns。":"原上拉在标称条件下已满足上升时间。")+"候选距离最近边界还有 "+fmt(Math.min(300-now,now-b.minimum_ns),1)+" ns。");
}
choices("cap",D.signals.filter(s=>s.ohm===D.candidate.nominal).map(s=>[String(s.pf),s.pf+" pF"]),"100",cap);
write("envelope","在 20–200 pF 的五档负载上，4.7 kΩ 有 "+D.previous.failures+" / "+D.previous.trials+" 组超限。本次比较的阻值中，全部通过的最大值是 1.6 kΩ。但如果实际负载只有 "+D.small.pf+" pF，标称上升时间只有 "+fmt(D.small.spice_rise_ns,2)+" ns，短于下限 "+D.small.minimum_ns+" ns。");
write("pdm","假定时钟 3.072 MHz、占空比 45%–55%、负载约 "+D.bounds.load_pF+" pF，接收端要求建立 "+D.bounds.host_setup_ns+" ns、保持 "+D.bounds.host_hold_ns+" ns。偏斜 ±2 ns 时，约束求解得到最小建立余量 "+fmt(D.calculated.valid_margin_ns.minimum,2)+" ns、保持余量 "+D.calculated.hold_margin_ns.minimum+" ns。把偏斜放宽到 ±5 ns，后者变成 "+D.offset.hold_margin_ns.minimum+" ns，接收端可能读错。");
const samples=D.gauge.filter(row=>row.top_ohm===150000&&row.base_ohm===15000);
write("sense","按 150 kΩ、15 kΩ 和 10 nF，采样端空载时，"+samples.map(r=>r.volts+" V 对应 "+fmt(r.simulated_V,3)+" V").join("，")+"。电阻各偏差 1% 时，最大约 "+fmt(Math.max(...D.gauge.map(r=>r.equivalent_V)),3)+" V。采样端允许范围和保护方式缺证据，不能接入实物。");
let leg="Right",state="layout",variant="rise";
function resistor(svg,x,y,active,tag,above=false){
 const paint=active?orange:dim;
 const group=add(svg,"g",{"data-location":tag,"data-fitted":active});
 seg(group,x,y,x,y+40,paint,2.7,active?"":"3 3");
 box(group,x-7.5,y+8,15,24,active?"#623920":ink,2,paint,1.8);
 for(const step of [0,40])dot(group,x,y+step,3.7,active?paint:fog);
 label(group,x,y+(above?-13:67),tag,white,16,"middle");
 label(group,x,y+(above?66:89),active?"120 Ω":"空位",paint===dim?fog:paint,15,"middle");
}
function bus(){
 const a=D.arms[leg],test=D.rs[leg].population[state];
 const svg=clock("bus",test.deck);
 const fit=role=>test.positions.includes(role);
 seg(svg,55,170,508,170,green,2.6);
 seg(svg,55,210,508,210,green,2.6);
 for(const [x,y] of [[184,70],[210,110]]){
  const yy=y+100;
  seg(svg,x,yy,x,y,green,2.6);
  seg(svg,x,y,309,y,green,2.6);
  dot(svg,x,yy,4,green);
 }
 box(svg,198,162,24,16,ink);
 add(svg,"path",{d:"M 196 170 L 201 170 A 9 9 0 0 1 219 170 L 224 170",stroke:green,"stroke-width":2.6,fill:"none"});
 seg(svg,210,178,210,202,green,2.6);
 seg(svg,210,174,210,183,green,2.6);
 label(svg,30,50,leg==="Left"?"左侧":"右侧",fog,17);
 label(svg,31,176,"A",green,17);
 label(svg,31,216,"B",green,17);
 resistor(svg,95,170,fit("cpu"),"上板 "+a.station);
 resistor(svg,271,70,fit("hip"),"髋 R7",true);
 resistor(svg,338,170,fit("knee"),"膝 R7");
 resistor(svg,472,170,fit("end"),"轮 R7");
 label(svg,390,93,"机身板分支",fog,16);
 write("load-value",test.ohm+" Ω　"+(state==="layout"?"位置相符":"拒绝"));
 write("load-note",{
  layout:"示意中，上层板和轮端各装一颗，髋、膝保留焊盘。静态负载在范围内，还需检查支线回波。",
  extra:"髋部多装一颗，三路并联，低于候选收发器负载下限。",
  all:"把预留焊位全部贴上，四路并联，负载过重。",
  wrong_end:"电阻数量没变，测值也一样。但终端停在膝板，后面到轮子的线还没有终端。",
  missing:"只剩上层板一颗，远端缺少终端。只靠负载下限会漏判。"
 }[state]);
}
function echo(){
 const m=D.rs[leg],base=m.rise[1],line=variant==="rise"?base:m[variant];
 const s=leg==="Left"?"左髋":"右髋";
 const lengths=D.arms[leg].length_mm.Hip_Drop;
 graph("echo",[{name:"无支线",x:line.ns,y:line.ideal,color:fog,dash:"5 5"},
     {name:"分支点",x:line.ns,y:line.tee,color:green},{name:s+"端",x:line.ns,y:line.end,color:orange}],
     12,1.2,2,.3,"相对幅度");
 write("offset",s+"　"+percent(line.worst_main_delta));
 write("line","分支点偏离无支线波形的最大幅度，占参考稳态值的比例。"+({
  rise:"A、B 线长分别为 "+fmt(lengths[0])+" 和 "+fmt(lengths[1])+" mm。模型取平均 "+fmt(base.length_mm)+" mm。",
  short_example:"仅将同一支线缩至 10 mm，保持高阻输入。这个长度还没有装配方案。",
  extra:"髋端并入 120 Ω。回波减小，但加载后稳态幅度也降到原来的约三分之二。"
 })[variant]);
 write("response","保持首轮线长和高阻输入，若换成 250 ns 慢边沿，最大偏差约 "+percent(m.slow.worst_main_delta)+"。候选 THVD1410 的上限为 500 kbps，能否满足实际速率未知。");
 write("delay",s+"的模型往返延时约 "+fmt(2*base.oneway_ns,3)+" ns。TI 正文用往返时间对照上升时间的十分之一，即 0.30 ns。按同页公式用单程估算，建议长度为 "+fmt(base.equation_mm,0)+" mm。两种口径下原支线都偏长。");
}
choices("load",[["layout","首轮"],["wrong_end","移到膝板"],["extra","多装髋部"],["all","装满"],["missing","漏装轮端"]],state,x=>{state=x;bus()});
choices("scenario",[["rise","原线长"],["short_example","缩至 10 mm"],["extra","髋端加 120 Ω"]],variant,x=>{variant=x;echo()});
choices("side",[["Left","左腿"],["Right","右腿"]],leg,x=>{leg=x;bus();echo()});
})();
