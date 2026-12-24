import sys
import cv2
from relay_media import plate, ease, Timing
import body_relay as plan
import body_cut
from pack_profile import LATCH_TRAVEL


def caption(s):
    f = body_cut.at(round(s.clock))
    f.view = s.view
    f.t = s.clock/24
    if not s.faces:
        return f
    def cue(en, zh, detail, tip, y, span):
        a,b,c,d = span
        f.cue = en, zh, detail, f.view.project(tip) if tip else None, y, ease(s.j,a,b)-ease(s.j,c,d)
    if s.name == "rear":
        if s.j < 82:
            f.t = min(2.125,50./24+s.j/175.)
        elif s.j < 145:
            q = plan.service(s.lift)
            grip = (-76.6-q.out, -31.49+q.stroke, -2.05)
            cue("SIDE LATCHES", "按下双侧卡扣", f"{LATCH_TRAVEL:.2f} mm", grip, 674, (83,101,135,144))
        elif s.j <= 186:
            cue("BATTERY PACK", "沿导轨抽出", "14.4 V   /   31.83 Wh", None, 694, (146,154,175,185))
        elif s.j < 233:
            cue("REAR COVER", "松开后盖", "M2", None, 702, (187,197,221,232))
    elif s.name == "reverse":
        f.t = 8.58
        cue("REVERSE SIDE", "配电板背面", "BC-2", None, 605, (22,36,68,82))
    elif s.name == "belly":
        f.t = 10.03
        cue("STEREO CABLE", "双目排线", "CSI-2", None, 614, (47,62,84,95))
    elif s.name == "casing":
        f.t = 12.0
    return f


class Sound(Timing):
    def beat(self, start):
        if 14.4 < start < 14.5:
            start = 14.78+start-14.413
        return super().beat(start)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    plate(4, sys.argv[1], sys.argv[2], body_cut, plan, caption, __file__, Sound)
