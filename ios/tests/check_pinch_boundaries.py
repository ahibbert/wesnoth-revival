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
    # Include nested iOS branches and their own breaks through the next case.
    return re.search(rf"case {name}:.*?(?=\n\tcase )", body, re.S).group()
down = case("SDL_FINGERDOWN")
up = case("SDL_FINGERUP")
process = body[body.index("void controller_base::process("):]
dialog = re.search(r"if\(gui2::is_in_dialog\(\)\)\s*\{.*?\n\t\}", process, re.S).group()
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
struct SDL_Event { int type; struct {int touchId=1,fingerId=1;} tfinger; };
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
    struct {
        bool active=false, finger_seen=false, multiple_contacts=false, command_dispatched=false;
        unsigned long long token=0;
        int touch_id=0, finger_id=0;
    } staged_touch_;
    bool suppress_touch_tail_=false;
    void clear_staged_touch_sequence(){staged_touch_={};suppress_touch_tail_=false;}
    void cancel_staged_touch_sequence(bool tail){staged_touch_.active=false;suppress_touch_tail_=tail;}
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
#ifdef __IPHONEOS__
    c.pinch_zoom_remainder_=0; c.staged_touch_.active=true;
    pinch(); c.handle_event({SDL_FINGERDOWN}); pinch();
    check(c.view.zoom==0,"staged finger down clears partial pinch");
    c.pinch_zoom_remainder_=0; pinch(); c.handle_event({SDL_FINGERUP}); pinch();
    check(c.view.zoom==0,"interrupted staged finger up clears partial pinch");
    c.pinch_zoom_remainder_=0; pinch(); c.handle_event({SDL_FINGERUP}); pinch();
    check(c.view.zoom==0,"suppressed tail clears partial pinch");
    c.pinch_zoom_remainder_=0; c.suppress_touch_tail_=true;
    c.staged_touch_.command_dispatched=true; c.staged_touch_.token=3;
    pinch(); c.handle_event({SDL_FINGERUP}); pinch();
    check(c.view.zoom==0&&c.staged_touch_.token==3,"nested finger up preserves the dispatch owner");
#endif
    std::cout<<"pinch interruption checks: "<<failures<<" failures\n";
    return failures?1:0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    unit = Path(tmp) / "pinch_boundaries.cpp"
    exe = Path(tmp) / "pinch_boundaries"
    unit.write_text(source, encoding="utf8")
    for flags in ([], ["-D__IPHONEOS__=1"]):
        subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", *flags, str(unit), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], timeout=10, check=True)
