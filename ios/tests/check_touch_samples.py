"""Exercise real controller delivery and the threshold/pan prefix with a stale SDL pointer."""
import argparse,os,re,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--tree",type=Path,required=True)
src=p.parse_args().tree/"src"
def read(name):return (src/(name+".cpp")).read_text(encoding="utf8")
game,base,ctl=map(read,["mouse_events","mouse_handler_base","controller_base"])
a=game.index("void mouse_handler::touch_motion(")
pan=game[a:game.index("// now copy-pasting mouse_handler::mouse_motion()",a)]+"\n}"
a=base.index("void mouse_handler_base::touch_motion_event(")
motion=base[a:base.index("\n}",a)+2]
delivery=re.search(r"mh_base\.touch_motion(?:_event)?\([^;]+;",ctl[ctl.index("case SDL_FINGERMOTION:"):]).group()
print("delivery",delivery,flush=True)
code=r'''
#include <cmath>
#include <iostream>
struct map_location{bool valid()const{return false;}bool operator!=(map_location)const{return false;}};
struct SDL_TouchFingerEvent{float x,y;};
namespace sdl{int px=100,py=80;void get_mouse_state(int*x,int*y){*x=px;*y=py;}}
namespace tooltips{void process(int,int){}}
struct display{
    enum{WARP};
    int moves=0,dx=0,dy=0;
    map_location minimap_location_on(int,int){return {};}
    void scroll_to_tile(map_location,int,bool){}
    display& map_area(){return *this;}
    bool contains(int x,int y){return x>0&&x<1000&&y>0&&y<500;}
    void scroll(int x,int y){++moves;dx+=x;dy+=y;}
};
struct unit{bool valid()const{return false;}unit* get_shared_ptr()const{return nullptr;}int side(){return 1;}};
struct mouse_handler_base{
    struct intent{bool active=true;} staged_touch_intent_;
    void touch_motion_event(const SDL_TouchFingerEvent&,bool);
    virtual void touch_motion(int,int,bool,bool=false,map_location={})=0;
};
struct mouse_handler:mouse_handler_base{
    display view;
    display& gui(){return view;}
    int drag_from_x_=100,drag_from_y_=80,side_num_=1;
    bool dragging_touch_=true,dragging_started_=false,simple_warp_=false,minimap_scrolling_=false;
    bool is_dragging(){return dragging_touch_;}
    int drag_threshold(){return 12;}
    map_location last_hex_,selected_hex_;
    unit find_unit(map_location){return {};}
    void touch_motion(int,int,bool,bool=false,map_location={})override;
};
''' + motion + "\n" + pan + r'''
bool is_browsing(){return false;}
void sample(mouse_handler_base& mh_base,int x,int y){
    struct {SDL_TouchFingerEvent tfinger;} event{{x/1000.f,y/500.f}};
    '''+delivery+r'''
}
int main(){
    mouse_handler m;
    int fails=0;
    auto check=[&](bool ok,const char* label){if(!ok){++fails;std::cout<<"FAIL "<<label<<"\n";}};
    sample(m,103,82);
    check(m.view.moves==0,"small jitter stays still");
    sample(m,150,110);
    check(m.dragging_started_,"outward sample starts drag despite stale poll");
    check(m.view.moves==1&&m.view.dx==-50&&m.view.dy==-30,"pan consumes exact first sample");
    sample(m,100,80);
    check(m.view.moves==2&&m.view.dx==0&&m.view.dy==0,"return sample reverses pan");
    mouse_handler legacy;
    legacy.staged_touch_intent_.active=false;
    sdl::px=140;sdl::py=90;
    legacy.touch_motion_event({0.5f,0.5f},false);
    check(legacy.view.moves==1&&legacy.view.dx==-40&&legacy.view.dy==-10,"legacy motion still polls");
    std::cout<<"pan sample checks=5 failures="<<fails<<"\n";
    return fails!=0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/"sample.cpp"
    exe=Path(tmp)/"sample.exe"
    unit.write_text(code,encoding="utf8")
    subprocess.run([os.getenv("CXX","c++"),"-std=c++17","-D__IPHONEOS__=1","-UTARGET_OS_IPHONE","-DTARGET_OS_IPHONE=1",str(unit),"-o",str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)],timeout=10).returncode)
