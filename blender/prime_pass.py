from pathlib import Path
import sys
import os
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
import optic_pass as films
import head_pass
from relay_render import options, capture


def cinema(a, seq, sc, draw, paths):
    if os.environ.get("BENI_OPTICS_CPU")=="1":
        sc.cycles.device = "CPU"
    def trace(s,layer):
        state = draw(s,layer)
        state["cycles"] = sc.cycles.device
        return state
    capture(a,seq,sc,trace,[*paths,Path(__file__)])


if __name__=="__main__":
    head_pass.voice.coat = lambda o,r,alt: None
    films.capture = cinema
    head_pass.capture = films.patches
    head_pass.render(options())
