import sys
import cv2
from relay_media import plate, ease
import board_relay as plan
import card_cut


def caption(s):
    f = card_cut.at(round(s.clock))
    f.view = s.view
    f.t = s.clock/24
    if not s.faces:
        return f
    if s.name in ("turn", "over"):
        return f
    f.t = {"ribbon":111, "slot":199, "under":262, "soc":357, "dram":403, "seat":452}[s.name]/24
    def cue(en, zh, detail, tip, y, span):
        a,b,c,d = span
        f.cue = en, zh, detail, f.view.project(tip) if tip else None, y, ease(s.j,a,b)-ease(s.j,c,d)
    if s.name == "ribbon":
        cue("IMAGE LINK", "主摄排线", "CMOS  /  ISP", None, 690, (13, 26, 48, 61))
    if s.name == "dram":
        cue("SYSTEM MEMORY", "计算内存", "LPDDR4", (-4.46, -18.56, 82.477), 683, (9, 18, 39, 49))
    if s.name == "under":
        cue("COMPUTE BOARD", "计算板背面", "CPU  /  AI", None, 637, (18, 26, 48, 59))
    return f


if __name__ == "__main__":
    cv2.setNumThreads(1)
    plate(5, sys.argv[1], sys.argv[2], card_cut, plan, caption, __file__)
