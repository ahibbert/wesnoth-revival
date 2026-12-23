"""Exercise builder defaults, production button handling, title actions and locale display."""
import argparse, os, subprocess, tempfile
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--tree',type=Path,required=True)
args=p.parse_args()
src=args.tree.resolve()/'src/gui'
def read(path):return (src/path).read_text(encoding='utf8')
def definition(path,token):
    s=read(path);i=s.index(token)
    return s[i:s.index('\n}',i)+2]+'\n'
title=read("dialogs/title_screen.cpp")
q=title[title.index('\t// Quit\n'):title.index('\t// Debug clock\n')]
loc=title[title.index('\t// Language menu label\n'):]
loc=loc[:loc.index('\n}')]
cfg=(args.tree/'data/gui/window/title_screen.cfg').read_text(encoding='utf8')
assert '{_GUI_BUTTON "quit"' in cfg and 'return_value' not in cfg[cfg.index('#define _GUI_BUTTON '):cfg.index('#enddef',cfg.index('#define _GUI_BUTTON '))]
code=r'''
#include <algorithm>
#include <cassert>
#include <functional>
#include <iostream>
#include <string>
#include <vector>
#include "widgets/retval.hpp"
#define _(s) std::string(s)
#define ERR_GUI_E std::cerr
#define DBG_GUI_E null_out()
#define LOG_HEADER ""
struct null_out{template<typename T> null_out& operator<<(const T&){return *this;}};
namespace gui2{
int messages=0;
void show_transient_message(std::string,std::string){++messages;}
namespace event{using ui_event=int;}
namespace sound{void play_UI_sound(int){}}
namespace settings{int sound_button_click=0;}
struct window{
 int result=0;
 void set_retval(int n){result=n;}
 static retval get_retval_by_id(const std::string&);
};
''' + definition('widgets/window.cpp','retval window::get_retval_by_id(')+definition('core/window_builder/helper.cpp','int get_retval(')+r'''
struct button {
 window* parent=nullptr;
 int retval_=0;
 std::string label,tooltip;
 void set_label(std::string v){label=v;}
 void set_tooltip(std::string v){tooltip=v;}
 void set_retval(int v){retval_=v;}
 window* get_window(){return parent;}
 void signal_handler_left_button_click(event::ui_event,bool&);
};
''' + definition('widgets/button.cpp','void button::signal_handler_left_button_click(')+r'''
namespace hotkey{enum {HOTKEY_QUIT_TO_DESKTOP};}
std::function<void()> callback;
template<typename W,typename F>void register_button(W&,const char*,int,F cb){callback=cb;}
struct language_def{std::string localename;struct text{std::string str()const{return "French";}} language;};
std::vector<language_def> get_languages(bool){return {{"fr_FR",{}}};}
namespace translation{
struct info{std::string name()const{return "fr_FR.UTF-8";}};
info get_effective_locale_info(){return {};}
}
namespace boost{namespace algorithm{
std::string erase_first_copy(std::string v,const std::string& s){return v.substr(0,v.find(s));}
}}
struct title_screen:window{
 enum {QUIT_GAME=7};button quit,language;
 template<class W>W* find_widget(title_screen*,std::string id,bool,bool){
    return id=="quit"? &quit:&language;
 }
 void init(){
''' + q + r'''
 }
 void update(){
''' + loc + r'''
 }
};
}
int main(){
 using namespace gui2;
 title_screen title;
 title.quit.parent=&title;
 title.quit.set_retval(get_retval("",0,"quit"));
 assert(title.quit.retval_==retval::CANCEL);
 title.init();
 title.update();
 bool handled=false;
 title.quit.signal_handler_left_button_click(0,handled);
 int click_result=title.result;
 callback();
#ifdef __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__
 int failed=0;
 if(click_result!=retval::NONE || title.result!=retval::NONE || messages!=1 || !handled){
   std::cerr<<"FAIL informational click default="<<click_result<<" final="<<title.result<<" messages="<<messages<<"\n";++failed;
 }
 if(title.language.label!="Language" || title.language.tooltip.find("English")==std::string::npos){
   std::cerr<<"FAIL locale shown as installed language: "<<title.language.label<<"\n";++failed;
 }
 if(failed)return 1;
#else
 assert(click_result==retval::CANCEL && title.result==title_screen::QUIT_GAME && !messages);
 assert(title.language.label=="French");
#endif
 std::cout<<"PASS builder, default click, title callback and locale display\n";
}
'''
with tempfile.TemporaryDirectory(prefix='title-default-') as tmp:
    d=Path(tmp);f=d/'test.cpp';f.write_text(code,encoding='utf8')
    for target,extra in [('desktop',[]),('ios',['-D__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__=170000'])]:
        exe=d/(target+'.exe')
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-I',str(src),*extra,str(f),'-o',str(exe)],check=True)
        result=subprocess.run([str(exe)],cwd=d)
        if result.returncode:raise SystemExit(result.returncode)
