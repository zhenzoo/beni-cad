"use strict"
const $=key=>document.getElementById(key)
const sample=window.jf27
const svg=$("tracks")
const stack=sample.tools.kicad.detail.measured.layers_mm
const versions=Array.from(new Set(Object.values(sample.tools).map(v=>v.detail.measured.reader)))
$("step-reader").textContent="FreeCAD "+versions.join(" / ")
for(const [field,spec] of [["kicad",sample.tools.kicad],["libre",sample.tools.librepcb]]){
    const measured=spec.detail.measured
    $(field+"-z").textContent=measured.size_mm[2].toFixed(2)+" mm"
    $(field+"-delta").textContent=measured.delta_mm3.toFixed(2)+" mm³"
}
for(const cell of document.querySelectorAll("[data-layer]")){
    cell.textContent=stack[cell.dataset.layer].toFixed(3)+" mm"
}
const palette={plain:"#558777",gold:"#e1b77e",active:"#92ffe7",wrong:"#ff885f",text:"#e3f2ee",dim:"#a9bcba"}
const chooser=$("contact")
let scenario="swap"
const make=(tag,attributes,value)=>{
    const node=document.createElementNS("http://www.w3.org/2000/svg",tag)
    for(const [name,v] of Object.entries(attributes))node.setAttribute(name,v)
    if(value!==undefined)node.textContent=value
    svg.append(node)
    return node
}
const text=(x,y,value,color,size=17,anchor="middle")=>make("text",{x,y,fill:color,"font-size":size,"text-anchor":anchor},value)
const rule=(x1,y1,x2,y2,color,width=1)=>make("line",{x1,x2,y1,y2,stroke:color,"stroke-width":width})
function show(){
    const rec=sample.cases[scenario]
    const selected=Number(chooser.value)
    const group=rec.pads.filter(p=>p[2]==="J1").sort((a,b)=>a[3]-b[3])
    const focus=group.find(p=>p[3]===selected)
    const mate=rec.pads.find(p=>p[2]==="J2"&&p[4]===focus[4])
    const aim=sample.cases.reference.pads.find(p=>p[2]==="J2"&&p[4]===focus[4])
    const wrong=mate[3]!==aim[3]
    const tint=wrong?palette.wrong:palette.active
    const x=p=>43+p*27
    const y=p=>486-p*27
    const wide=rec.box[0]
    const span=wide*27
    const bad=new Set(rec.mismatches.map(row=>row[3]))
    svg.replaceChildren()
    make("title",{}, "JF27 "+focus[4]+"  J1."+selected+" → J2."+mate[3])
    make("rect",{x:43,y:54,width:span,height:432,rx:1,fill:"#17372f",stroke:"#65887c","stroke-width":1.4})
    if(scenario==="resize"){
        const edge=x(sample.cases.reference.box[0])
        make("rect",{x:edge,y:54,width:x(wide)-edge,height:432,fill:palette.active,opacity:.22})
        make("line",{x1:edge,x2:edge,y1:54,y2:486,stroke:palette.active,"stroke-dasharray":"4 6"})
    }
    for(const [px,py,d] of rec.holes){
        make("circle",{cx:x(px),cy:y(py),r:d*13.5,fill:"#101214",stroke:"#82a699","stroke-width":1.2})
        rule(x(px)-6,y(py),x(px)+6,y(py),"#718781")
        rule(x(px),y(py)-6,x(px),y(py)+6,"#718781")
    }
    for(const [x0,y0,x1,y1,signal,,width] of rec.lines){
        const color=signal===focus[4]?tint:bad.has(signal)?palette.wrong:palette.plain
        rule(x(x0),y(y0),x(x1),y(y1),color,width*27)
    }
    for(const [px,py,ref,pin,signal,,w,h] of rec.pads){
        const color=signal===focus[4]?tint:bad.has(signal)?palette.wrong:palette.gold
        make("rect",{x:x(px-w/2),y:y(py+h/2),width:w*27,height:h*27,fill:color})
    }
    for (const pad of [mate,focus]){
        const dx=x(pad[0]),dy=y(pad[1])
        const up=pad[2]==="J2"
        const caption=up?109:448
        text(dx,caption,pad[2]+"."+pad[3],tint,25)
        rule(dx,caption+(up?8:-28),dx,dy+(up?-20:20),tint,1.5)
    }
    text(69,167,"J2",palette.text,22,"start")
    text(548,385,"J1",palette.text,22,"end")
    text(71,268,focus[4],tint,23,"start")
    text(71,292,"TEST",palette.dim,14,"start")
    const ax=x(focus[0])
    rule(134,262,ax-6,262,tint)
    make("circle",{cx:ax,cy:262,r:4,fill:tint})
    rule(43,30,43+span,30,palette.dim)
    for(const px of [43,43+span])rule(px,23,px,38,palette.dim)
    make("rect",{x:43+span/2-57,y:10,width:114,height:32,fill:"#101214"})
    text(43+span/2,35,wide.toFixed(1)+" mm",palette.text,20)
    const left=x(group[0][0]),right=x(group[group.length-1][0])
    rule(left,512,right,512,palette.gold)
    for(const px of [left,right])rule(px,503,px,521,palette.gold)
    make("rect",{x:(left+right)/2-62,y:500,width:124,height:23,fill:"#101214"})
    text((left+right)/2,518,((right-left)/27).toFixed(1)+" mm",palette.gold,19)
    for(const p of group){
        const target=make("rect",{x:x(p[0])-5.4,y:140,width:10.8,height:262,fill:"transparent",cursor:"pointer"})
        target.addEventListener("click",()=>{chooser.value=p[3];show()})
    }
    $("pair").textContent="J1."+selected+" → J2."+mate[3]
    $("pair").style.color=tint
    $("focus-note").textContent=wrong?
        "按重建针序应到 J2."+aim[3]+"，输出却到了 J2."+mate[3]+"。":
        "第 "+selected+" 路与重建针序相符。"
    $("conclusion").textContent=scenario==="swap"?
        "原理图和封装同时改错，板内检查都通过。与原始针序核对后，J2 有 "+rec.mismatches.length+" 个脚位对不上。":
        scenario==="resize"?"右边缘移出 1 mm。两孔未动。KiCad 板体增加 "+sample.tools.kicad.detail.measured.delta_mm3.toFixed(2)+" mm³，LibrePCB 增加 "+sample.tools.librepcb.detail.measured.delta_mm3.toFixed(2)+" mm³。":
        "两份铜层输出有 "+rec.pads.length+" 个焊盘和 "+rec.lines.length+" 条走线。逐点对照，错配为 "+rec.mismatches.length+" 处。"
    $("path-label").textContent="J1 第 "+selected+" 针"
    chooser.setAttribute("aria-valuetext","第 "+selected+" 针")
    for(const b of document.querySelectorAll("[data-scenario]"))b.setAttribute("aria-pressed",String(b.dataset.scenario===scenario))
}
chooser.addEventListener("input",show)
for (const button of document.querySelectorAll("[data-scenario]")){
    button.addEventListener("click",()=>{
        scenario=button.dataset.scenario
        if(scenario==="swap")chooser.value=13
        show()
    })
}
show()
for(const b of document.querySelectorAll("[data-scene]")){
    b.addEventListener("click",async()=>{
        const video=$("a07")
        video.currentTime=Number(b.dataset.scene)
        try{await video.play()}catch(e){$("clip-status").textContent="请确认已取回 A07 原片。"}
    })
}
for(const [name,t] of Object.entries(sample.tools)){
    $(name+"-name").textContent=name==="kicad"?"KiCad "+t.detail.engine:t.detail.engine.replace(" CLI Version","")
    $(name+"-times").textContent=t.runs.map(r=>r.seconds.toFixed(1)+" 秒").join(" / ")
    for(const key of ["erc","open","clearance"])$(name+"-"+key).textContent=t.detail.native[key]+" 条"
}
function chargePlot(data){
    const canvas=$("charge")
    const slider=$("charge-time")
    const axis="#a9b8bd", grid="#3a454a"
    const scaleX=t=>52+444*t/.005
    const scaleY=v=>264-219*v/3.3
    function add(tag,attrs,value){
        const el=document.createElementNS(canvas.namespaceURI,tag)
        for(const [k,v] of Object.entries(attrs)) el.setAttribute(k,v)
        if(value!==undefined)el.textContent=value
        canvas.append(el)
        return el
    }
    function label(x,y,value,fill=axis,align="middle"){
        add("text",{x,y,fill,"font-size":"16","text-anchor":align},value)
    }
    function path(source,colour){
        const d=source.time.map((t,i)=>[scaleX(t).toFixed(3),scaleY(source["v(out)"][i]).toFixed(3)].join(",")).join(" ")
        add("polyline",{points:"52,264 "+d,fill:"none",stroke:colour,"stroke-width":3,"stroke-linejoin":"round"})
    }
    for(const v of [0,1,2,3.3]){
        const y=scaleY(v)
        add("line",{x1:52,x2:496,y1:y,y2:y,stroke:grid,"stroke-dasharray":v?"5 4":"none"})
        label(40,y+5,v,axis,"end")
    }
    for(let t=0;t<5;t++)label(scaleX(t/1000),287,t)
    label(40,20,"V",axis,"end")
    label(507,287,"5 ms",axis,"end")
    for(const [x,col,cap] of [[135,palette.active,"100 nF"],[299,palette.wrong,"10 nF"]]){
        add("line",{x1:x-42,x2:x-9,y1:15,y2:15,stroke:col,"stroke-width":3})
        label(x,20,cap,col,"start")
    }
    path(data.drift,palette.wrong)
    path(data.ok,palette.active)
    const cursor=add("line",{y1:34,y2:264,stroke:"#e2e7e5","stroke-width":1.2,"stroke-dasharray":"3 3"})
    const marks=[palette.active,palette.wrong,"none"].map((col,i)=>add("circle",{r:i===2?8:5,fill:col,stroke:i===2?"white":"#15191b","stroke-width":1.7}))
    function interp(a,t){
        const i=a.time.findIndex(k=>k>=t)
        if(i<0)return a["v(out)"].at(-1)
        const y=a["v(out)"], left=i?a.time[i-1]:0, low=i?y[i-1]:0
        return low+(y[i]-low)*(t-left)/(a.time[i]-left)
    }
    function draw(){
        const t=Number(slider.value)/100000
        const x=scaleX(t)
        const values=[interp(data.ok,t),interp(data.drift,t),3.3*(1-Math.exp(-t/.001))]
        cursor.setAttribute("x1",x)
        cursor.setAttribute("x2",x)
        marks.forEach((mark,i)=>{
            mark.setAttribute("cx",x)
            mark.setAttribute("cy",scaleY(values[i]))
        })
        $("clock-reading").textContent=(t*1000).toFixed(2)+" ms"
        slider.setAttribute("aria-valuetext",$("clock-reading").textContent)
        $("rc-right").textContent=values[0].toFixed(4)+" V"
        $("rc-wrong").textContent=values[1].toFixed(4)+" V"
    }
    slider.addEventListener("input",draw)
    draw()
    function crossing(trace){
        const y=trace["v(out)"], t=trace.time
        const n=y.findIndex(v=>v>=2.97)
        if(n<=0)throw new Error("No 90% crossing")
        return 1000*(t[n-1]+(t[n]-t[n-1])*(2.97-y[n-1])/(y[n]-y[n-1]))
    }
    const nominal=crossing(data.ok), early=crossing(data.drift)
    $("rc-t90").textContent="达到 2.97 V，设计值需 "+nominal.toFixed(2)+" ms。错填电容后只需 "+early.toFixed(2)+" ms，提前了 "+(nominal-early).toFixed(2)+" ms。"
    $("divider-ok").textContent=(data.v*1000).toFixed(2)+" mV"
    $("divider-bad").textContent=(data.wrong*1000).toFixed(2)+" mV"
    $("rc-error").textContent="按设计值求解的 "+data.points.toLocaleString("en-US")+" 个时刻，逐点与充电公式比较，最大偏差为 "+(data.peak*1e6).toFixed(2)+" µV。"
}
chargePlot(window.rcBench)

function bindCircuitFilm(){
    const video=$("circuitFilm")
    const controls=Array.from($("reel13").querySelectorAll("[data-seek]"))
    const status=$("circuitContext")
    const captions=[
        status.textContent,
        "实拍能数出两排触点。针距与每一脚的功能仍要测。旧的 27 针方案只保留为工具对照。",
        "把第 14 路从 J1 追到 J2。左侧端子和网名取自 KiCad 导出的原理图，右侧是同一位置的焊盘。",
        "移除 T14，27 路只剩 26 路。布线规则能发现缺口，补回铜线后再次检查。",
        "原理图和封装同时互换两脚。两套软件内检都没报错，独立针表指出 J2 的第 14 和 15 脚。",
        "从主控经过排线，追到左灯板驱动。接线来自重建网络，仍需核对实物。",
        "1.8 V、200 pF 下，模拟上升时间从 796 ns 降到 271 ns，低于本次设置的 300 ns 上限。",
        "电池后面的挡件下还有独立接口板。拆机记录给出 18 芯排线，没有给出针序。",
        "断电测绘板把每根线单独引出来。第 14 脚直达第 14 个测点，不预先指定用途。",
        "独立 USB-C 试板的输入从 0 升到 5 V。只改变上升时间，观察浪涌峰值怎样变化。",
        "独立 X5 载板分配 3 A。加宽走线并调整电阻后，同工况最重的一脚从 301.05 降到 293.69 mA。",
        "把第 260 脚的接触电阻降到 10 mΩ，其余地脚设为 90 mΩ。该脚分到 305.64 mA，超过 300 mA。",
        "三块试板的交接副本修正了 12 处贴装角度。首件未测，制造文件只供评审。"
    ]
    const mark=()=>{
        if(video.error)return
        const i=controls.findLastIndex(b=>Number(b.dataset.seek)<=video.currentTime+.0001)
        if(i<0)return
        controls.forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)))
        status.textContent=captions[i]
    }
    const missing=()=>{status.textContent="A13 无法播放。请先用 Git LFS 取回原片，再重新打开本页。"}
    if(video.error)missing()
    video.addEventListener("error",missing)
    for(const event of ["loadedmetadata","timeupdate","seeked"])video.addEventListener(event,mark)
    for(const b of controls)b.addEventListener("click",async()=>{
        if(video.error)return missing()
        video.currentTime=Number(b.dataset.seek)
        mark()
        const box=video.getBoundingClientRect()
        if(box.top<0||box.bottom>innerHeight)video.scrollIntoView({block:"center"})
        try{await video.play()}catch(error){
            if(error.name!=="AbortError")status.textContent="按播放器左下角的播放键，继续观看所选片段。"
        }
    })
    for(const [player,other] of [[video,$("a07")],[$("a07"),video]]){
        player.addEventListener("play",()=>other.pause())
    }
}
bindCircuitFilm()
function showNativeTrial(key){
    const hit=key==="overlap"
    const file="assets/engineering/screens/sensec-"+(hit?"overlap":"nominal")+".svg"
    const verdict=$("native-verdict")
    $("native-copper").setAttribute("href",file)
    $("native-full").setAttribute("href",file)
    $("authoring").classList.toggle("placed-on-cap",hit)
    $("authoring").querySelector(".read-box").setAttribute("transform",hit?"translate(27.95 21.4)":"translate(28.4625 16)")
    $("native-xy").textContent=hit?"127.95 × 90.4 mm":"128.4625 × 85 mm"
    $("native-space").textContent=hit?"1 处":"0 处"
    const copy={
        matched:["R3 和 C1 分开","R3 和 C1 都跨接在 VBUS 与地之间。只检查通断，无法判断它们能否同时焊上去。"],
        overlap:["两件占了同一位置","R3 的装配边界与 C1 重叠，原位置还留有一段悬空铜线。未接通项目仍是 0 项。"],
        restored:["重新打开工程，回到原设计","R3 回到原位，阻值恢复为 1 kΩ。叠放和悬空告警消失，原理图与 PCB 一致。"]
    }
    verdict.querySelector("h3").textContent=copy[key][0]
    verdict.querySelector("p").textContent=copy[key][1]
    for(const b of $("authoring").querySelectorAll("[data-trial]"))b.setAttribute("aria-pressed",String(b.dataset.trial===key))
}
for(const b of $("authoring").querySelectorAll("[data-trial]"))b.addEventListener("click",()=>showNativeTrial(b.dataset.trial))
function bindNativeScreens(root){
    const buttons=root.querySelectorAll("button[data-screen]")
    const img=root.querySelector("img")
    const label=root.querySelector("h3").textContent
    const readout=root.querySelector("figcaption span")
    for(const b of buttons)b.addEventListener("click",()=>{
        const file="assets/engineering/screens/"+b.dataset.screen+".png"
        for(const link of root.querySelectorAll("a"))link.href=file
        img.alt=label+" · "+b.textContent
        img.src=file
        readout.textContent=b.dataset.readout
        for(const other of buttons)other.setAttribute("aria-pressed",String(other===b))
    })
}
for(const root of document.querySelectorAll(".native-tools"))bindNativeScreens(root)
