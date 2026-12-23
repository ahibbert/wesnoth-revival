"""Check production finger and dialog interruption resets for pinch distance."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--tree", type=Path, required=True)
args = parser.parse_args()
body = (args.tree / "src/controller_base.cpp").read_text(encoding="utf8")
def case(name):
    return re.search(rf"case {name}:.*?\bbreak;", body, re.S).group()
down = case("SDL_FINGERDOWN")
up = case("SDL_FINGERUP")
dialog = re.search(r"if\(gui2::is_in_dialog\(\)\)\s*\{.*?\n\s*\}", body, re.S).group()
start = body.index("void controller_base::handle_pinch_gesture(")
pinch = body[start:body.index("\n}", start) + 2]
threshold = re.search(r"static const double pinch_zoom_step_distance = [^;]+;", body).group()
source = r'''
#include <cmath>
#include <iostream>
struct point { int x,y; };
struct rect { int x,y,w,h; };
struct SDL_MultiGestureEvent { float x,y,dDist; int numFingers; };
enum { SDL_FINGERDOWN=1, SDL_FINGERUP=2 };
struct SDL_Event { int type; };
namespace video {
point window_size(){return {1000,600};}
point game_canvas_size(){return {1000,600};}
rect input_area(){return {0,0,1000,600};}
}
namespace gui2 { bool dialog=false; bool is_in_dialog(){return dialog;} }
struct display {
    rect map_area() const {return {0,0,1000,600};}
    int zoom=0;
    void set_zoom(bool more){zoom+=more?1:-1;}
};
struct controller_base {
    double pinch_zoom_remainder_=0;
    display view;
    display& get_display(){return view;}
    void handle_pinch_gesture(const SDL_MultiGestureEvent&);
    void handle_event(const SDL_Event& event){switch(event.type){
''' + down + "\n" + up + r'''
        default: break;
    }}
    bool continued=false;
    void process(){
''' + dialog + r'''
        continued=true;
    }
};
''' + threshold + "\n" + pinch + r'''
int main(){
    int failures=0;
    auto check=[&](bool ok,const char* s){if(!ok){std::cout<<"FAIL "<<s<<"\n";++failures;}};
    controller_base c;
    auto pinch=[&](){c.handle_pinch_gesture({.5f,.5f,.02f,2});};
    pinch(); c.handle_event({SDL_FINGERUP}); pinch();
    check(c.view.zoom==0,"finger up clears partial pinch");
    c.pinch_zoom_remainder_=0; pinch(); c.handle_event({SDL_FINGERDOWN}); pinch();
    check(c.view.zoom==0,"finger down clears partial pinch");
    c.pinch_zoom_remainder_=0; pinch(); gui2::dialog=true; c.process(); check(!c.continued,"dialog guard returns");
    gui2::dialog=false; pinch();
    check(c.view.zoom==0,"dialog guard clears partial pinch");
    std::cout<<"pinch interruption checks: "<<failures<<" failures\n";
    return failures?1:0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    unit = Path(tmp) / "pinch_boundaries.cpp"
    exe = Path(tmp) / "pinch_boundaries"
    unit.write_text(source, encoding="utf8")
    subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", str(unit), "-o", str(exe)], check=True)
    raise SystemExit(subprocess.run([str(exe)], timeout=10).returncode)
