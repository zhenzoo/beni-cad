from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"blender"))
import feature_layout as layout

class Table(layout.Survey):
    def start(self,shots,sources,draw):
        self.sc.camera.data.clip_start=1.
        super().start(shots,[*sources,Path(__file__)],draw)
    def feedback(self,row):
        data=super().feedback(row)
        camera=self.sc.camera.data
        data["clip"]=[camera.clip_start,camera.clip_end]
        return data

if __name__=="__main__":
    layout.Survey=Table
    layout.render_scene(layout.options())
