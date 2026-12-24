from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import feature_entry as entry

class Overhead(entry.Product):
    def start(self,records,sources,draw):
        def expose(frame,dt):
            draw(frame,dt)
            unit=self.extra["unit"]
            if unit not in (5,6):raise ValueError(unit)
            if frame["mode"]!="body":self.floor.hide_render=True
            self.extra["background_floor"]=not self.floor.hide_render
        super().start(records,[Path(__file__)]+sources,expose)

if __name__=="__main__":
    entry.Product=Overhead
    entry.record(entry.options())
