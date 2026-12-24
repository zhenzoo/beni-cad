"use strict"
const data=JSON.parse(document.getElementById("drop-record").textContent)
const at=id=>document.getElementById(id)
const xs=data.seats.map(v=>v[0])
const gain=Math.max(...xs.map(Math.abs))/xs.reduce((s,x)=>s+x*x,0)
const limit=data.current[0].limit_N
const force=(m,d)=>m*9.80665*(1+data.pulse_factor*data.drop_m*1000/d)*(1/xs.length+gain*data.arm_mm)
const critical=m=>data.pulse_factor*data.drop_m*1000/(limit/(m*9.80665*(1/xs.length+gain*data.arm_mm))-1)
const unitD=d=>53+(d-2)/6*429
const unitF=f=>219-f/1750*205
const toxy=(d,m)=>unitD(d).toFixed(2)+","+unitF(force(m,d)).toFixed(2)
for(const [idx,m] of [data.head_kg,.44].entries()){
  const anchor=idx?data.upper_440g:data.current
  if(!anchor.every(v=>Math.abs(force(m,v.stop_mm)-v.max_N)<1e-7 && (v.exceeds==="sat")===(v.max_N>limit))) throw new Error("reference mismatch")
  at("curve"+idx).setAttribute("d","M"+Array.from({length:121},(_,i)=>toxy(2+i*.05,m)).join(" L"))
}
const threshold=at("level")
threshold.setAttribute("y1",unitF(limit))
threshold.setAttribute("y2",unitF(limit))
at("limit-label").setAttribute("y",unitF(limit)-7)
function display(){
 const high=at("mass").value==="max"
 const m=high ? .44:data.head_kg
 const d=Number(at("stop").value)
 const f=force(m,d)
 at("distance").textContent=d.toFixed(2)+" mm"
 at("value").textContent=f.toFixed(2)+" N"
 at("classification").textContent=(f>limit?"超出假定限值 ":"距假定限值还差 ")+Math.abs(f-limit).toFixed(2)+" N"
 at("classification").className=f>limit?"hot":"cool"
 at("bound").textContent=critical(m).toFixed(3)+" mm"
 at("dot").setAttribute("cx",unitD(d))
 at("dot").setAttribute("cy",unitF(f))
 at("dot").setAttribute("fill",f>limit?"#ff8450":"#87dac5")
 at("curve0").style.opacity=high?".23":"1"
 at("curve1").style.opacity=high?"1":".23"
}
at("stop").addEventListener("input",display)
at("mass").addEventListener("change",display)
display()
