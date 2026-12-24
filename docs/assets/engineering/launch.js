const suiteButtons = document.querySelectorAll("#selectSuite [data-suite]")
const launch = document.getElementById("launchCode")
const suiteNote = document.getElementById("suiteScope")
const copyResult = document.getElementById("copyResult")
const defaultCmd = launch.textContent.trim()
const brief = {
    bench: suiteNote.textContent,
    core: "装配、轮廓、传动、跌落、时序、光声、起跳与草地对照。仅需 Python，使用冻结输入，无需装配大文件。",
    head: "从 Sensor、ISP、CPU 原理图与布局，追到 Sensor 布线、局部阻抗和三板试装。需要 BeniStudy.FCStd 实体。",
    eda: "KiCad 和 LibrePCB 独立建立 JF27 试板并核断线、错针与间隙。只覆盖该接口，换工具不会补齐未知的处理器引脚。",
    full: "8 项基础复算，加销轴、FreeCAD、Blender 和原片及规格书读回。需下载整机、棚拍工程和影片，头部三板另选 head。",
    build: "从设计数据重新生成三份 KiCad 工程，编译布线程序并用 FreeCAD 试装。看新目录的 comparison.json。两块计算板仍留有未布通的连接。",
    film: "单独安装影片依赖，核对 A00 至 A13 的文件、章节与声画。终端分开列出全部文件和 A00 总片的帧数。"
}
const modes = {build: "-Mode Build -Suite head", film: "-Mode Film -Suite full"}
function openTarget() {
    const target = document.getElementById(location.hash.slice(1))
    if (!target) return
    for (let node = target; node; node = node.parentElement) {
        if (node.tagName === "DETAILS") node.open = true
    }
}
window.addEventListener("hashchange", openTarget)
openTarget()
for (const button of suiteButtons) {
    button.addEventListener("click", () => {
        const key = button.dataset.suite
        for (const other of suiteButtons) other.setAttribute("aria-pressed", String(button === other))
        launch.textContent = defaultCmd.replace(/-Suite bench$/, modes[key] ?? "-Suite " + key)
        suiteNote.textContent = brief[key]
        copyResult.textContent = ""
    })
}
document.getElementById("copyLaunch").addEventListener("click", async () => {
    const command = launch.textContent
    try {
        await navigator.clipboard.writeText(command)
        if (launch.textContent === command) copyResult.textContent = "命令已复制"
    } catch {
        if (launch.textContent !== command) return
        const range = document.createRange()
        range.selectNodeContents(launch)
        const selection = window.getSelection()
        selection.removeAllRanges()
        selection.addRange(range)
        copyResult.textContent = "已选中命令，按 Ctrl+C 复制"
    }
})
