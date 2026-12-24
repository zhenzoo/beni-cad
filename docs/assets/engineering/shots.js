"use strict"
const player=document.getElementById("shot")
const caption=document.getElementById("caption")
const direct=document.getElementById("direct")
const choices=document.querySelectorAll("[data-clip]")
for(const btn of choices){
 btn.addEventListener("click",()=>{
  for(const other of choices) other.setAttribute("aria-pressed",String(btn===other))
  const url="../deliveries/modules/"+btn.dataset.clip+".mp4"
  const when=Number(btn.dataset.second)
  const next=new URL(url,location.href).href
  if(player.src!==next)player.src=next
  direct.href=url+"#t="+when
  caption.textContent=btn.dataset.caption
  player.currentTime=when
  player.play().catch(()=>player.pause())
 })
}
