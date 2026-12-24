"use strict"
const byId = id => document.getElementById(id)
const list = window.beniCatalog
const el = (tag, value) => Object.assign(document.createElement(tag),{textContent:value})
const topic = byId("topic")
const search = byId("search")
const context = byId("context")
const items = byId("files")
const more = byId("more")
const count = byId("count")
let match = []
let shown = 0
for (const group of new Set(list.map(row => row[1]).sort())) {
  topic.add(new Option(group,group))
}
function showMore() {
  const page = match.slice(shown,shown+18)
  for(const [path,group,packages,symbols] of page){
    const item = document.createElement("article")
    const name = document.createElement("div")
    const link = el("a",path)
    link.href="../"+path
    name.append(link,el("small",[group,...packages].join("　·　")))
    item.append(name,el("code",symbols.join("  ·  ") || "模块级脚本"))
    items.append(item)
  }
  shown+=page.length
  count.textContent=match.length+" / "+list.length+" 份"
  more.hidden=shown>=match.length
  more.textContent="再看 "+Math.min(18,match.length-shown)+" 份"
}
function reset(){
  const terms=search.value.toLowerCase().trim().split(/\s+/)
  match=list.filter(row=>(!topic.value || row[1]===topic.value) && (!context.value || row[0].startsWith(context.value+"/")) &&
    terms.every(t=>row.flat(1).join(" ").toLowerCase().includes(t)))
  shown=0
  items.replaceChildren()
  if(!match.length) items.append(el("p","没有匹配的文件。可缩短搜索词或清空筛选。"))
  showMore()
}
search.addEventListener("input",reset)
topic.addEventListener("change",reset)
context.addEventListener("change",reset)
byId("clear").addEventListener("click",()=>{topic.value="";context.value="";search.value="";reset();search.focus()})
more.addEventListener("click",showMore)
reset()
const cover=byId("cover")
for(const btn of document.querySelectorAll("[data-view]")){
  btn.addEventListener("click",()=>{
    for(const other of document.querySelectorAll("[data-view]"))other.setAttribute("aria-pressed",String(btn===other))
    cover.src="assets/engineering/"+btn.dataset.view+".png"
    cover.alt=btn.getAttribute("aria-label")
    byId("pose").textContent=btn.dataset.text
  })
}
const caseButtons = [...document.querySelectorAll("[data-cases]")]
const jobs = [...document.querySelectorAll("details[data-job]")]
const matchesCase = (btn, job) => {
  const group = btn.dataset.cases
  if (group === "all") return !job.startsWith("jf_") && !job.startsWith("head_")
  if (group === "bench") return job !== "release"
  return group.split(" ").includes(job)
}
function selectCases(btn) {
  const group = btn.dataset.cases
  for (const other of caseButtons) other.setAttribute("aria-pressed",String(btn===other))
  for (const card of jobs) {
    card.hidden = !matchesCase(btn,card.dataset.job)
    card.open = !card.hidden && (group === "all" ? card.id === "cad" : group !== "bench")
  }
  byId("selected").textContent = btn.dataset.suite
    ? "powershell.exe -NoProfile -NonInteractive -File .\\scripts\\engineering_setup.ps1 -Suite " + btn.dataset.suite
    : "& $py -X utf8 scripts/engineering_loop.py --only " + group
}
function revealCase() {
  const target = jobs.find(card => "#" + card.id === location.hash)
  if (!target) return
  if (target.hidden) {
    const match = caseButtons.find(btn => btn.dataset.cases !== "bench" && matchesCase(btn,target.dataset.job))
    if (match) selectCases(match)
  }
  target.open = true
  target.scrollIntoView({block:"start",behavior:"instant"})
}
for (const btn of caseButtons) btn.addEventListener("click",()=> selectCases(btn))
window.addEventListener("hashchange",revealCase)
revealCase()
const film=byId("engineering-film")
const program=[...document.querySelectorAll(".film-chapters button")]
let activeCue=null
function markChapter(){
  const btn=program.filter(b=>Number(b.dataset.begin)<=film.currentTime+.00001).at(-1)
  if(!btn || activeCue===btn)return
  for(const node of program)node.setAttribute("aria-pressed",String(node===btn))
  byId("cue-title").textContent=btn.querySelector("span").textContent
  byId("cue-note").textContent=btn.dataset.hint
  byId("episode-file").href="../deliveries/modules/"+btn.dataset.show
  byId("episode-file").textContent=btn.dataset.record==="A00"?"打开总片":"打开 "+btn.dataset.record+" 独立分集"
  byId("episode-proof").href="assets/engineering/"+btn.dataset.record+".json"
  activeCue=btn
}
function jumpTo(seconds){
  film.currentTime=Number(seconds)
  markChapter()
  film.play().catch(()=>film.pause())
}
for(const btn of program)btn.addEventListener("click",()=>jumpTo(btn.dataset.begin))
for(const btn of document.querySelectorAll("[data-audio]"))btn.addEventListener("click",()=>jumpTo(btn.dataset.audio))
for(const name of ["loadedmetadata","timeupdate","seeked"])film.addEventListener(name,markChapter)
