"""Compile GUI1 draw_contents against measured-text and draw-call observers.

This exercises the real positioning and state selection, not Pango shaping or
device pixels. Inspect actual rendered labels independently, including overflow.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--tree", type=Path, required=True)
root = parser.parse_args().tree
source = (root / "src/widgets/button.cpp").read_bytes()
print("button.cpp", hashlib.sha256(source).hexdigest(), flush=True)
contents = source.decode("utf8")
start = contents.index("void button::draw_contents()")
helper = contents.index("static bool is_tablet_minimap(")
draw = contents[helper:contents.index("\n}", helper)+2] + "\n" + contents[start:contents.index("\n}", start)+2]
fixture = r'''
#include <algorithm>
#include "revival_replay_layout.hpp"
#include <iostream>
#include <string>
#include <vector>
using color_t=int;
struct SDL_Rect { int x,y,w,h; };
using rect=SDL_Rect;
namespace sdl {constexpr rect empty_rect{};}
struct texture {
    bool live = true;
    operator bool() const {return live;}
    int w() const {return 168;}
    int h() const {return 44;}
};
namespace draw {
SDL_Rect art;
void blit(texture,SDL_Rect r){art=r;}
}
namespace font {
constexpr int BUTTON_COLOR=1, GRAY_COLOR=2;
int tx,ty;
SDL_Rect clip;
struct call {std::string text; int x,y,w,h;};
std::vector<call> painted;
SDL_Rect pango_draw_text(bool paint,SDL_Rect r,int,int,const std::string& text,int x,int y){
    // Natural Pango dimensions recorded by the Mac HUD32 probe at 150%.
    int width=text=="End Scenario"?120:text=="Scenario"?79:text=="End"?36:0;
    if(paint){clip=r;tx=x;ty=y;painted.push_back({text,x,y,width,26});}
    return {x,y,width,26};
}
}
struct button {
    enum TYPE { TYPE_PRESS, TYPE_CHECK, TYPE_TURBO, TYPE_IMAGE, TYPE_RADIO };
    enum STATE { NORMAL, ACTIVE, PRESSED, PRESSED_ACTIVE, TOUCHED_NORMAL, TOUCHED_PRESSED };
    TYPE type_=TYPE_PRESS;
    STATE state_=NORMAL;
    SDL_Rect loc{}, textRect_{};
    bool enabled_=true, tablet_minimap_=false, phone_minimal_icon_only_=false;
    int checkbox_horizontal_padding_=6, font_size_=14;
    texture image_,activeImage_,pressedImage_,pressedActiveImage_,touchedImage_,pressedDisabledImage_,disabledImage_;
    texture overlayImage_{false},overlayDisabledImage_,overlayPressedImage_,overlayActiveImage_,overlayPressedDisabledImage_;
    std::string label_text_,identity;
    SDL_Rect location() const {return loc;}
    const std::string& id() const {return identity;}
    bool enabled() const {return enabled_;}
    void draw_contents();
};
''' + draw + r'''
int main(){
    int failed=0,checks=0;
    for(auto name:{"button-nextunit","button-endturn","unrelated"})
    for(int w:{112,192,260}) for(int tw:{75,99}) for(bool enabled:{true,false})
    for(auto state:{button::NORMAL,button::ACTIVE,button::PRESSED,button::PRESSED_ACTIVE,button::TOUCHED_NORMAL,button::TOUCHED_PRESSED}) {
        button b;
        b.identity=name;b.state_=state;b.enabled_=enabled;
        b.loc={1170-w-6,404,w,62};b.textRect_={0,0,tw,27};
        b.label_text_=(b.identity=="button-endturn"?"End Turn":"Next Unit");
        b.draw_contents();
        const bool phone=TARGET_OS_IPHONE && b.identity!="unrelated";
        const int offset=state==button::PRESSED?1:0;
        const int cx=font::tx+tw/2-offset;
        const int expected=b.loc.x+(phone?w:168)/2;
        ++checks;
        if(cx!=expected||font::ty!=404+31-27/2+offset||draw::art.x!=b.loc.x||
           draw::art.w!=w||draw::art.h!=62||font::clip.w!=w-2*offset||
           (phone&&(font::tx<font::clip.x||font::tx+tw>font::clip.x+font::clip.w))){
            if(failed++<4)std::cout<<"FAIL "<<name<<" width="<<w<<" center error="<<cx-expected<<"\n";
        }
    }
    for(int w:{112,192}) for(bool enabled:{true,false})
    for(auto state:{button::NORMAL,button::PRESSED,button::TOUCHED_NORMAL}) {
        button b;
        b.identity="button-endturn";b.state_=state;b.enabled_=enabled;
        b.loc={1170-w-6,472,w,62};b.textRect_={0,0,120,26};
        b.label_text_="End Scenario";
        auto& calls=font::painted;calls.clear();draw::art={};b.draw_contents();
        const int offset=state==button::PRESSED?1:0;
        const bool wrap=TARGET_OS_IPHONE&&w==112;
        bool ok=wrap?(calls.size()==2&&calls[0].text=="End"&&calls[1].text=="Scenario"
            &&calls[0].y+calls[0].h<=calls[1].y
            &&calls[0].y==b.loc.y+(b.loc.h-52)/2+offset&&calls[1].y==calls[0].y+26)
            :(calls.size()==1&&calls[0].text==b.label_text_);
        ok=ok&&draw::art.x==b.loc.x&&draw::art.y==b.loc.y&&draw::art.w==w&&draw::art.h==b.loc.h;
        if(TARGET_OS_IPHONE)for(const auto& line:calls){
            ok=ok&&line.x+line.w/2==b.loc.x+w/2+offset&&line.x>=b.loc.x&&line.x+line.w<=b.loc.x+w
                &&line.y>=b.loc.y&&line.y+line.h<=b.loc.y+b.loc.h;
        }
        ++checks;
        if(!ok){++failed;std::cout<<"FAIL End Scenario width="<<w<<" draws="<<calls.size()<<"\n";}
    }
    for(bool enabled:{true,false}) {
        button replay;
        replay.type_=button::TYPE_IMAGE; replay.identity="button-playreplay";
        replay.loc={50,40,56,56}; replay.enabled_=enabled;
        for(bool overlay:{false,true}) {
            replay.overlayImage_.live=overlay;
            replay.draw_contents();
            ++checks;
            if(draw::art.w!=(TARGET_OS_IPHONE?56:168)||draw::art.h!=(TARGET_OS_IPHONE?56:44)) ++failed;
        }
        replay.type_=button::TYPE_PRESS; replay.identity="button-continue";
        replay.overlayImage_.live=false; replay.loc={50,40,224,48};
        replay.textRect_={0,0,120,26}; replay.label_text_="Continue Play";
        replay.draw_contents();
        ++checks;
        if(font::tx+60!=50+(TARGET_OS_IPHONE?112:84)) ++failed;
        replay.type_=button::TYPE_CHECK; replay.identity="skip-animation";
        replay.draw_contents();
        ++checks;
        if(draw::art.y!=(TARGET_OS_IPHONE?42:40)||draw::art.w!=168||draw::art.h!=44) ++failed;
    }
    for(auto id:{"minimap-button-1","minimap-button-6","unrelated"})
    for(int side:{25,48}) for(bool overlay:{false,true}) for(bool tablet:{false,true}) {
        button b;
        b.type_=button::TYPE_CHECK; b.identity=id; b.loc={2,2,side,side};
        b.tablet_minimap_=tablet && b.identity!="unrelated";
        b.overlayImage_.live=overlay;
        b.draw_contents();
        bool large=TARGET_OS_IPHONE && side==48 && b.tablet_minimap_;
        ++checks;
        if(draw::art.w!=(large?48:168)||draw::art.h!=(large?48:44)) ++failed;
    }
    std::cout<<"TARGET_OS_IPHONE="<<TARGET_OS_IPHONE<<" checks="<<checks<<" failures="<<failed<<"\n";
    return failed!=0;
}
'''
failed = False
with tempfile.TemporaryDirectory() as t:
    src = Path(t)/"draw.cpp"
    src.write_text(fixture, encoding="utf8")
    for target in (0, 1):
        exe = Path(t)/f"draw{target}.exe"
        subprocess.run([os.environ.get("CXX","c++"), "-std=c++17",
                        "-I", str(root/"src"), "-UTARGET_OS_IPHONE", f"-DTARGET_OS_IPHONE={target}", str(src), "-o", str(exe)], check=True)
        failed |= subprocess.run([str(exe)]).returncode != 0
raise SystemExit(int(failed))
