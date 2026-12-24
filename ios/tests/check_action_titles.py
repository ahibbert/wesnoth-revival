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
draw = contents[start:contents.index("\n}", start)+2]
fixture = r'''
#include <algorithm>
#include <iostream>
#include <string>
using color_t=int;
struct SDL_Rect { int x,y,w,h; };
using rect=SDL_Rect;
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
SDL_Rect pango_draw_text(bool paint,SDL_Rect r,int,int,const std::string&,int x,int y){
    if(paint){clip=r;tx=x;ty=y;}return r;
}
}
struct button {
    enum TYPE { TYPE_PRESS, TYPE_CHECK, TYPE_TURBO, TYPE_IMAGE, TYPE_RADIO };
    enum STATE { NORMAL, ACTIVE, PRESSED, PRESSED_ACTIVE, TOUCHED_NORMAL, TOUCHED_PRESSED };
    TYPE type_=TYPE_PRESS;
    STATE state_=NORMAL;
    SDL_Rect loc{}, textRect_{};
    bool enabled_=true;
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
    for(int w:{112,192}) for(int tw:{75,99}) for(bool enabled:{true,false})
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
                        "-UTARGET_OS_IPHONE", f"-DTARGET_OS_IPHONE={target}", str(src), "-o", str(exe)], check=True)
        failed |= subprocess.run([str(exe)]).returncode != 0
raise SystemExit(int(failed))
