"""Exercise the actual pinch handler in isolation, with controlled SDL, geometry and display."""
from pathlib import Path
import argparse, os, subprocess, tempfile, re
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--tree", type=Path, required=True)
args = parser.parse_args()
body = (args.tree/"src/controller_base.cpp").read_text(encoding="utf8")
start = body.index("void controller_base::handle_pinch_gesture(")
handler = body[start:body.index("\n}", start)+2]
threshold = re.search(r"static const double pinch_zoom_step_distance = [^;]+;", body).group()
source = r'''
#include <iostream>
#include <cmath>
#include <algorithm>
#include <vector>
struct point {int x, y;};
struct rect {
    int x, y, w, h;
    bool contains(int a, int b)const {return a>=x && a<x+w && b>=y && b<y+h;}
};
struct SDL_MultiGestureEvent {float x, y, dDist; int numFingers;};
namespace video {
    point win, canvas;
    rect input;
    point window_size() {return win;}
    point game_canvas_size() {return canvas;}
    rect input_area() {return input;}
}
struct display {
    rect map;
    int zoom=0;
    rect map_area()const{return map;}
    void set_zoom(bool more){zoom+=more?1:-1;}
};
struct controller_base {
    double pinch_zoom_remainder_=0;
    display view;
    display& get_display() {return view;}
    void handle_pinch_gesture(const SDL_MultiGestureEvent&);
};
''' + threshold + "\n" + handler + r'''
int main() {
    int failures=0;
    auto check=[&](bool ok,const char* label){
        if(!ok) {std::cout<<"FAIL "<<label<<"\n";++failures;}
    };
    controller_base c;
    auto reset=[&](point w,point size,rect area,rect map){
        video::win=w;video::canvas=size;video::input=area;c.view.map=map;
        c.view.zoom=0;c.pinch_zoom_remainder_=0;
    };
    auto pinch=[&](float x,float y,float distance=0.04f,int count=2){
        c.handle_pinch_gesture({x,y,distance,count});
    };
    reset({956,440},{1434,660},{0,0,956,440},{0,65,1296,595});
    pinch(.95f,.5f);check(c.view.zoom==0,"scaled sidebar");
    c.view.zoom=0;c.pinch_zoom_remainder_=0;
    pinch(.5f,.12f);check(c.view.zoom==1,"scaled top edge of map");
    reset({1200,800},{1000,600},{100,100,1000,600},{0,0,900,600});
    pinch(.86f,.5f);check(c.view.zoom==1,"offset right map edge");
    reset({1200,800},{1000,600},{100,100,1000,600},{0,0,900,600});
    pinch(0.f,.5f);pinch(.5f,0.f);check(c.view.zoom==0,"left and upper letterbox");
    reset({1200,800},{1000,600},{100,100,1000,600},{0,0,900,600});
    pinch(.032f,.5f);check(c.view.zoom==1,"watched left map edge");
    reset({1200,800},{1000,600},{100,100,1000,600},{0,0,900,600});
    pinch(.86f,.5f);check(c.view.zoom==1,"watched right map edge");
    reset({1200,800},{1000,600},{100,100,1000,600},{0,0,900,600});
    pinch(1.f,.5f);check(c.view.zoom==0,"right viewport clamp rejected");
    reset({852,393},{1278,589},{0,0,852,392},{0,65,1140,524});
    pinch(.5f,129.8f/1178.f);check(c.view.zoom==0,"unused output row above map excluded");
    reset({852,393},{1278,589},{0,0,852,392},{0,65,1140,524});
    pinch(.5f,130.2f/1178.f);check(c.view.zoom==1,"first mapped row accepted");
    reset({1000,600},{1000,600},{0,0,1000,600},{0,60,900,540});
    pinch(.5f,.5f,.02f);pinch(.99f,.5f,.02f);pinch(.5f,.5f,.02f);
    check(c.view.zoom==0,"no distance carried across sidebar");
    reset({1000,600},{1000,600},{0,0,1000,600},{0,60,900,540});
    pinch(.5f,.5f,.02f);pinch(.5f,.5f,.02f,3);pinch(.5f,.5f,.02f);
    check(c.view.zoom==0,"third finger cancels");
    pinch(.5f,.5f,.02f);check(c.view.zoom==1,"within-gesture accumulation");
    reset({1000,600},{1000,600},{0,0,1000,600},{0,60,900,540});
    pinch(.5f,.5f,.065f);check(c.view.zoom==2,"two positive steps");
    pinch(.5f,.5f,-.071f);check(c.view.zoom==0,"two negative steps");
    reset({1000,600},{1000,600},{0,0,0,0},{0,60,900,540});
    pinch(.5f,.5f);check(c.view.zoom==0,"empty input area");
    std::cout<<"pinch geometry and zoom steps: "<<failures<<" failures\n";
    return failures ? 1 : 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    unit=root/"pinch.cpp"
    exe=root/("pinch.exe" if os.name=="nt" else "pinch")
    unit.write_text(source,encoding="utf8")
    subprocess.run([os.getenv("CXX","c++"),"-std=c++17",str(unit),"-o",str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)],timeout=10).returncode)
