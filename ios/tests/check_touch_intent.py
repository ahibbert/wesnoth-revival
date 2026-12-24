"""Compile production touch dispatch bodies against explicit engine/SDL stubs.

This is a source integration check, not an iOS input test. It
executes the full controller handle_event and touch_action, mouse_press and
Lua-button hook bodies, plus production hotkey matching/queue/drain functions.
Only the selected touch-command switch branch is projected from the larger
command switch; unrelated commands are excluded. Engine/pathfinder, SDL native
synthesis, real timer scheduler, renderer and movement execution are stubs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile


def function(text, signature):
    """Extract a complete definition, ignoring braces in strings/comments."""
    start = text.index(signature)
    opening = text.index("{", start)
    tokens = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]', re.S)
    depth = 0
    for token in tokens.finditer(text, opening):
        if token.group() == "{":
            depth += 1
        elif token.group() == "}":
            depth -= 1
            if depth == 0:
                return text[start:token.end()]
    raise ValueError(f"Unclosed function: {signature}")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--tree", type=Path, required=True)
parser.add_argument("--prepare-only", action="store_true")
args = parser.parse_args()
tree = args.tree.resolve()
paths = ["src/controller_base.cpp", "src/mouse_handler_base.cpp", "src/mouse_events.cpp",
         "src/hotkey/command_executor.cpp", "src/hotkey/hotkey_handler.cpp",
         "src/hotkey/hotkey_item.cpp", "data/core/hotkeys.cfg"]
files = {p: (tree / p).read_text(encoding="utf8") for p in paths}
extracted = []


def take(path, signature):
    result = function(files[path], signature)
    extracted.append((path, signature, result))
    return result


# Refuse to manufacture the binding or the selected-command behavior if the
# supplied source no longer has them. These are explicit integration boundaries.
binding = re.search(r'\[hotkey\]\s*button=1\s*command="touchhex"\s*# Which means "touch"\s*mouse=255\s*\[/hotkey\]', files[paths[-1]])
if not binding:
    raise SystemExit("unsupported source: expected default touchhex binding")
permission = function(files["src/hotkey/hotkey_handler.cpp"], "bool play_controller::hotkey_handler::can_execute_command(")
always_group = permission[permission.index("// Commands we can always do:"):]
always_group = always_group[:always_group.index("return true;")]
if "case hotkey::HOTKEY_TOUCH_HEX:" not in always_group:
    raise SystemExit("unsupported source: touch command permission boundary changed")
executor_text = files["src/hotkey/command_executor.cpp"]
dispatch = function(executor_text, "bool command_executor::do_execute_command(")
press_gate = re.search(r'if\(!press\)\s*\{.*?\n\s*\}', dispatch, re.S).group()
touch_case = re.search(r'case HOTKEY_TOUCH_HEX:\s*touch_hex\(\);\s*break;', dispatch).group()
extracted.append(("src/hotkey/command_executor.cpp", "selected press gate and touch case", press_gate + touch_case))
# The movement observer below is a sink at move_action, not a reimplementation
# of the engine. Check that the supplied normal empty-hex path still calls its
# actual movement executor, so an observer hit has the intended source meaning.
move_body = function(files["src/mouse_events.cpp"], "void mouse_handler::move_action(")
if not re.search(r'else\s*\{\s*// Don.t move if the unit already has actions.*?move_unit_along_current_route\(\);', move_body, re.S):
    raise SystemExit("unsupported source: normal move integration boundary changed")

source = r'''
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <vector>
using Uint32=uint32_t;
constexpr Uint32 SDL_TOUCH_MOUSEID=0xffffffffu;
enum { SDL_TEXTINPUT=1,SDL_TEXTEDITING,SDL_KEYDOWN,SDL_KEYUP,SDL_JOYBUTTONDOWN,
SDL_JOYHATMOTION,SDL_MOUSEMOTION,SDL_FINGERMOTION,SDL_MOUSEBUTTONDOWN,
SDL_FINGERDOWN,SDL_MOUSEBUTTONUP,DOUBLE_CLICK_EVENT,SDL_FINGERUP,
SDL_MOUSEWHEEL,TIMER_EVENT,SDL_MULTIGESTURE,SDL_WINDOWEVENT,
SDL_WINDOWEVENT_FOCUS_LOST,SDL_WINDOWEVENT_FOCUS_GAINED,
SDL_WINDOWEVENT_RESIZED,SDL_WINDOWEVENT_SIZE_CHANGED };
enum {SDL_PRESSED=1,SDL_RELEASED=0,SDL_BUTTON_LEFT=1,SDL_BUTTON_MIDDLE=2,
SDL_BUTTON_RIGHT=3,SDL_BUTTON_X1=4,SDL_BUTTON_X2=5,SDLK_ESCAPE=27,SDL_GETEVENT=1};
#define SDL_BUTTON(b) (1u<<((b)-1))
struct point {int x,y;};
struct rect {int x,y,w,h; bool contains(int a,int b)const{return a>=x&&a<x+w&&b>=y&&b<y+h;}};
struct map_location { int x=-1; map_location()=default; explicit map_location(int a):x(a){} map_location(int a,int):x(a){}
bool valid()const{return x>=0;} static map_location null_location(){return {};}
friend bool operator==(map_location a,map_location b){return a.x==b.x;}
friend bool operator!=(map_location a,map_location b){return !(a==b);}
friend std::ostream& operator<<(std::ostream&o,map_location a){return o<<a.x;} };
struct SDL_MouseButtonEvent {Uint32 which=SDL_TOUCH_MOUSEID; uint8_t button=1,state=1; int x=200,y=200;};
struct SDL_TouchFingerEvent {int64_t touchId=1,fingerId=1; float x=.2f,y=.2f,dx=0,dy=0;};
struct SDL_MouseMotionEvent {Uint32 which=0;int x=0,y=0;};
struct SDL_MultiGestureEvent {float x=.5f,y=.5f,dDist=.04f;int numFingers=2;};
struct SDL_Event {int type=0; SDL_MouseButtonEvent button; SDL_TouchFingerEvent tfinger;
SDL_MouseMotionEvent motion; SDL_MultiGestureEvent mgesture;
struct{int x=0,y=0;}wheel;struct{int event=0;}window;
struct{int code=0;void*data1=nullptr;void*data2=nullptr;}user;
struct{struct{int sym=0;}keysym;}key;struct{char text[32]{};}text;};
struct Counters {int moves=0,commands=0,lua_clicks=0,lua_down=0,lua_up=0,menus=0;} counts;
int px=200,py=200; Uint32 buttons=SDL_BUTTON(SDL_BUTTON_LEFT),ticks=10;
int SDL_PeepEvents(SDL_Event*,int,int,int,int){return 0;}
void SDL_StopTextInput(){} void SDL_StartTextInput(){} Uint32 SDL_GetTicks(){return ticks;}
namespace sdl {Uint32 get_mouse_state(int*x,int*y){*x=px;*y=py;return buttons;}unsigned get_mods(){return 0;}}
namespace cursor {void set_dragging(bool){}}
namespace tooltips {void click(int,int){}}
namespace preferences {bool preview=true;bool get(const char*,bool){return preview;}bool middle_click_scrolls(){return false;}}
namespace video {point window_size(){return {1000,600};}point game_canvas_size(){return {1000,600};}rect input_area(){return {0,0,1000,600};}}
namespace gui {bool dialog=false;bool in_dialog(){return dialog;}}
namespace gui2 {std::map<size_t,std::function<void()>> timers;size_t next=1;
size_t add_timer(int,std::function<void()>f){auto id=next++;timers[id]=f;return id;}
void remove_timer(size_t id){timers.erase(id);}void execute_timer(size_t id){auto it=timers.find(id);if(it!=timers.end()){auto f=it->second;timers.erase(it);f();}}}
namespace theme {struct menu {std::vector<int>items()const{return {};}};}
struct display {theme::menu menu;int zoom=0;rect map_area()const{return {0,0,1000,600};}
enum {WARP};struct Map{bool on_board(map_location l)const{return l.valid();}}map;
Map&get_map(){return map;}map_location minimap_location_on(int,int){return {};}
void scroll_to_tile(map_location,int,bool){}void highlight_hex(map_location){}
map_location hex_clicked_on(int x,int)const{return map_location(x);}
map_location mouseover_hex()const{return map_location(px);}
struct Theme {theme::menu m;const theme::menu*context_menu()const{return &m;}} theme_;
Theme&get_theme(){return theme_;}bool view_locked()const{return false;}void set_zoom(bool b){zoom+=b?1:-1;}};
void show_menu(const std::vector<int>&,int,int,bool,display&){++counts.menus;}
struct Unit {map_location loc{100};bool get_hidden()const{return false;}int side()const{return 1;}
bool incapacitated()const{return false;}std::string id()const{return "unit-A";}};
struct unit_map {struct iterator {Unit*p=nullptr;bool valid()const{return p!=nullptr;}
explicit operator bool()const{return valid();}Unit*operator->()const{return p;}};};
struct game_lua_kernel {void mouse_button_callback_dummy(){}
bool mouse_button_callback(map_location,const std::string&,const std::string&kind){
if(kind=="click")++counts.lua_clicks;else if(kind=="down")++counts.lua_down;else if(kind=="up")++counts.lua_up;return false;}
void select_hex_callback(map_location){} };
namespace wb {struct future_map_if_active {};}
struct Whiteboard {bool is_active()const{return false;}};
namespace events {struct mouse_handler;}
namespace hotkey {struct command_executor;}
struct play_controller {Whiteboard wb;Whiteboard*get_whiteboard(){return &wb;}
struct State{std::shared_ptr<game_lua_kernel>lua_kernel_=std::make_shared<game_lua_kernel>();}state;
State&gamestate(){return state;}struct Map{bool on_board(map_location l)const{return l.valid();}}map;
Map&get_map(){return map;}struct hotkey_handler;};
std::ostringstream quiet;
#define PLAIN_LOG quiet
#define LOG_HK quiet
namespace events {
int commands_disabled=0;
static bool command_active(){return false;}
struct sdl_handler {void handle_window_event(const SDL_Event&) {}};
struct mouse_handler_base {
display*view=nullptr;bool simple_warp_=false,minimap_scrolling_=false,dragging_started_=false,
dragging_touch_=false,dragging_left_=false,dragging_right_=false,show_menu_=false,scroll_started_=false;
int drag_from_x_=0,drag_from_y_=0;map_location drag_from_hex_,last_hex_;
display&gui(){return *view;} virtual ~mouse_handler_base()=default;
void mouse_press(const SDL_MouseButtonEvent&,bool);void init_dragging(bool&);void cancel_dragging();
void clear_dragging(const SDL_MouseButtonEvent&,bool);void clear_drag_from_hex();
bool is_middle_click(const SDL_MouseButtonEvent&)const;bool is_left_click(const SDL_MouseButtonEvent&)const;
bool is_right_click(const SDL_MouseButtonEvent&)const;bool is_touch_click(const SDL_MouseButtonEvent&)const;
virtual void mouse_update(bool,map_location)=0;virtual bool mouse_button_event(const SDL_MouseButtonEvent&,uint8_t,map_location,bool=false)=0;
bool left_click(int,int,bool){return false;}bool right_click(int,int,bool){return false;}
void left_mouse_up(int,int,bool){}void right_mouse_up(int,int,bool){}void right_drag_end(int,int,bool){}
void left_drag_end(int,int,bool);virtual void move_action(bool)=0;
void set_scroll_start(int,int){}bool get_show_menu()const{return show_menu_;}bool dragging_started()const{return dragging_started_;}
int drag_threshold()const{return 10;}
virtual bool double_click_was_touch_confirm(int,int){return false;}
void mouse_motion_event(const SDL_MouseMotionEvent&,bool){}void mouse_wheel(int,int,bool){}
void touch_motion_event(const SDL_TouchFingerEvent&,bool){if(std::abs(px-drag_from_x_)>drag_threshold())dragging_started_=true;}
};
static map_location revival_touch_preview_hex_,revival_touch_preview_unit_,revival_touch_confirm_hex_;
static Uint32 revival_touch_confirm_ticks_=0;
struct mouse_handler:mouse_handler_base {Unit unit;play_controller pc_;map_location selected_hex_{100};int side_num_=1;
struct Route{std::vector<map_location>steps;}current_route_;
mouse_handler(display&d){view=&d;mouse_update(false,map_location(200));}
unit_map::iterator find_unit(map_location l){return {l==unit.loc?&unit:nullptr};}
void mouse_update(bool,map_location l)override{last_hex_=l;current_route_.steps={selected_hex_,l};}
bool mouse_button_event(const SDL_MouseButtonEvent&,uint8_t,map_location,bool=false)override;
void touch_action(map_location,bool);void select_or_action(bool);
void select_hex(map_location l,bool){selected_hex_=l;}void deselect_hex(){selected_hex_={};}
void move_action(bool)override{++counts.moves;unit.loc=last_hex_;}
bool double_click_was_touch_confirm(int,int)override;
};
}
namespace hotkey {
constexpr int TOUCH_MOUSE_INDEX=255;enum{HOTKEY_TOUCH_HEX=1};
struct hotkey_command {int command=HOTKEY_TOUCH_HEX;};
struct ui_command {int hotkey_command;int index;ui_command(const struct hotkey_command&c,int i):hotkey_command(c.command),index(i){}};
struct hotkey_mouse {int button_=255;unsigned mod_=0;bool matches_helper(const SDL_Event&)const;
bool active()const{return true;}bool is_disabled()const{return false;}std::string get_command()const{return "touchhex";}};
using hotkey_ptr=std::shared_ptr<hotkey_mouse>;
hotkey_ptr get_hotkey(const SDL_Event&e){auto h=std::make_shared<hotkey_mouse>();return h->matches_helper(e)?h:nullptr;}
const hotkey_command&get_hotkey_command(const std::string&){static hotkey_command c;return c;}
struct command_executor {
struct queued_command {const hotkey_command*command;int index;bool press,release;
queued_command(const hotkey_command&c,int i,bool p,bool r):command(&c),index(i),press(p),release(r){}};
std::vector<queued_command>command_queue_;bool press_event_sent_=false;
virtual ~command_executor()=default;virtual void touch_hex()=0;
void queue_command(const SDL_Event&,int=-1);void set_button_state(){}
std::vector<queued_command>filter_command_queue();bool run_queued_commands();
// Selected-command boundary: the real queue/drain below calls this observer.
// can_execute is true for HOTKEY_TOUCH_HEX in the supplied gameplay handler.
void execute_command_wrap(const queued_command&c){do_execute_command(ui_command(*c.command,c.index),c.press,c.release);}
bool do_execute_command(const ui_command&cmd,bool press,bool release);
void execute_quit_command(){}
};
void run_events(command_executor*);static void event_queue(const SDL_Event&,command_executor*);
void mbutton_event(const SDL_Event&,command_executor*);
void key_event(const SDL_Event&,command_executor*){}void jbutton_event(const SDL_Event&,command_executor*){}
void jhat_event(const SDL_Event&,command_executor*){}
}
struct play_controller::hotkey_handler:hotkey::command_executor {
events::mouse_handler&mouse_handler_;display*d;
hotkey_handler(events::mouse_handler&m,display&v):mouse_handler_(m),d(&v){}
display*gui(){return d;}void touch_hex()override;
};
struct controller_base:events::sdl_handler {
display view;events::mouse_handler mouse{view};play_controller::hotkey_handler exec{mouse,view};
bool last_mouse_is_touch_=false;size_t long_touch_timer_=0;double pinch_zoom_remainder_=0;
events::mouse_handler_base&get_mouse_handler_base(){return mouse;}display&get_display(){return view;}
hotkey::command_executor*get_hotkey_command_executor(){return &exec;}bool is_browsing(){return false;}
bool have_keyboard_focus(){return true;}void process_keydown_event(const SDL_Event&){}
void process_keyup_event(const SDL_Event&){}void process_focus_keydown_event(const SDL_Event&){}
void handle_event(const SDL_Event&);void handle_window_event(const SDL_Event&);
void handle_pinch_gesture(const SDL_MultiGestureEvent&);void long_touch_callback(int,int);
};
static const int long_touch_duration_ms=800;
static const double pinch_zoom_step_distance=.03;
'''

# Every complete definition below is copied verbatim, never rewritten to make
# the asserted policy pass. Only declarations and external sinks are test code.
source += "\nnamespace events {\n"
for name in ["static void revival_clear_touch_preview(", "void mouse_handler::touch_action(",
             "void mouse_handler::select_or_action(", "bool mouse_handler::mouse_button_event(",
             "bool mouse_handler::double_click_was_touch_confirm("]:
    source += take("src/mouse_events.cpp", name) + "\n"
for name in ["void mouse_handler_base::mouse_press(", "bool mouse_handler_base::is_left_click(",
             "bool mouse_handler_base::is_middle_click(", "bool mouse_handler_base::is_right_click(",
             "bool mouse_handler_base::is_touch_click(", "void mouse_handler_base::init_dragging(",
             "void mouse_handler_base::cancel_dragging(", "void mouse_handler_base::clear_dragging(",
             "void mouse_handler_base::clear_drag_from_hex(", "void mouse_handler_base::left_drag_end("]:
    source += take("src/mouse_handler_base.cpp", name) + "\n"
source += "}\nnamespace hotkey {\n"
source += take("src/hotkey/hotkey_item.cpp", "bool hotkey_mouse::matches_helper(")
for name in ["void mbutton_event(", "void run_events(", "static void event_queue(",
             "void command_executor::queue_command(",
             "std::vector<command_executor::queued_command> command_executor::filter_command_queue(",
             "bool command_executor::run_queued_commands("]:
    # event_queue has a forward declaration before its definition.
    text = files["src/hotkey/command_executor.cpp"]
    if name == "static void event_queue(":
        result = function(text[text.index("static void event_queue(", text.index("void run_events(")):], name)
        extracted.append(("src/hotkey/command_executor.cpp", name, result))
        source += result
    else:
        source += take("src/hotkey/command_executor.cpp", name)
source += "\nbool command_executor::do_execute_command(const ui_command&cmd,bool press,bool release){\n"
source += "(void)release;\n" + press_gate + "\nswitch(cmd.hotkey_command){\n" + touch_case + "\n}return true;\n}\n}\n"
# Count at the selected command observer, without changing the extracted body.
source += take("src/hotkey/hotkey_handler.cpp", "void play_controller::hotkey_handler::touch_hex(").replace(
    "{", "{\n    ++counts.commands; // test observer; extracted body below unchanged", 1)
for name in ["void controller_base::handle_event(", "void controller_base::handle_window_event(",
             "void controller_base::handle_pinch_gesture(", "void controller_base::long_touch_callback("]:
    source += take("src/controller_base.cpp", name)

source += r'''
int failures=0,checks=0;
void check(bool ok,const std::string&name){++checks;std::cout<<(ok?"PASS ":"FAIL ")<<name<<"\n";if(!ok)++failures;}
void reset(){counts={};px=200;py=200;buttons=SDL_BUTTON(SDL_BUTTON_LEFT);ticks=10;
preferences::preview=true;gui::dialog=false;gui2::timers.clear();events::revival_clear_touch_preview();
events::revival_touch_confirm_hex_={};events::revival_touch_confirm_ticks_=0;}
void send(controller_base&c,int type,int finger=1){SDL_Event e;e.type=type;e.tfinger.fingerId=finger;
e.button.x=px;e.button.y=py;e.button.state=type==SDL_MOUSEBUTTONUP?SDL_RELEASED:SDL_PRESSED;
if(type==SDL_MOUSEBUTTONUP)buttons=0;c.handle_event(e);}
void down(controller_base&c){send(c,SDL_MOUSEBUTTONDOWN);send(c,SDL_FINGERDOWN);}
void up(controller_base&c){send(c,SDL_MOUSEBUTTONUP);send(c,SDL_FINGERUP);}
void pending(controller_base&c){down(c);up(c);counts={};buttons=SDL_BUTTON(SDL_BUTTON_LEFT);ticks+=600;}
void untouched(const std::string&label){
std::cout<<"OBS "<<label<<" moves="<<counts.moves<<" commands="<<counts.commands<<" lua_clicks="<<counts.lua_clicks<<" menus="<<counts.menus<<"\n";
check(counts.moves==0,label+" zero move sink calls");check(counts.commands==0,label+" zero touch command dispatches");
check(counts.lua_clicks==0,label+" zero Lua click hooks");}
int main(){
std::cout<<"Production source integration; SDL/engine sinks are explicit stubs, not native gameplay.\n";
{reset();controller_base c;pending(c);send(c,SDL_MOUSEBUTTONDOWN);untouched("pending preview primary DOWN before release");}
{reset();controller_base c;pending(c);down(c);send(c,SDL_FINGERDOWN,2);untouched("second contact without motion");up(c);send(c,SDL_FINGERUP,2);untouched("multitouch release tail");}
{reset();controller_base c;pending(c);down(c);send(c,SDL_FINGERDOWN,2);send(c,SDL_MULTIGESTURE);untouched("pinch after second contact");check(c.view.zoom==1,"production pinch handler still zooms");}
{reset();controller_base c;pending(c);down(c);px+=80;send(c,SDL_FINGERMOTION);untouched("significant finger motion");
std::cout<<"LIMIT motion sink only marks drag threshold; production pan/pathfinder not exercised\n";}
{reset();controller_base c;pending(c);down(c);ticks+=900;gui2::execute_timer(c.long_touch_timer_);untouched("800ms long hold");check(counts.menus==1,"hold menu sink reached exactly once");}
{reset();controller_base c;pending(c);down(c);SDL_Event e;e.type=SDL_WINDOWEVENT;e.window.event=SDL_WINDOWEVENT_FOCUS_LOST;c.handle_window_event(e);untouched("focus loss after down");}
{reset();controller_base c;down(c);up(c);check(counts.moves==0,"accepted first short tap previews without move");
check(events::revival_touch_preview_hex_==map_location(200),"accepted first short tap leaves correct preview");
counts={};buttons=SDL_BUTTON(SDL_BUTTON_LEFT);ticks+=600;down(c);up(c);
check(counts.moves==1,"completed confirming short tap total move calls exactly one");
check(counts.commands==1,"accepted confirming short tap dispatches exactly once");
check(counts.lua_clicks==1,"accepted confirming short tap Lua click exactly once");}
{reset();preferences::preview=false;controller_base c;send(c,SDL_MOUSEBUTTONDOWN);untouched("instant mode before release");
send(c,SDL_FINGERDOWN);up(c);check(counts.moves==1,"completed instant short tap total move calls exactly one");}
std::cout<<"touch intent checks: "<<checks<<" checks, "<<failures<<" failures\n";
return failures?1:0;
}
'''


baseline_main = source[source.index("int main(){"):]
if baseline_main.count("untouched(") != 8 or baseline_main.count("check(") != 8:
    raise SystemExit("baseline assertion inventory changed; expected 8*3 + 8 = 32")
source = source.replace("int main(){", "int baseline_main(){", 1)
# Add SDL event timestamp fields at the integration edge for queued-event tests.
# Original 32 cases retain their original events and assertions.
source = source.replace("struct SDL_MouseButtonEvent {Uint32 which", "struct SDL_MouseButtonEvent {Uint32 timestamp=0;Uint32 which")
source = source.replace("struct SDL_TouchFingerEvent {int64_t", "struct SDL_TouchFingerEvent {Uint32 timestamp=0;int64_t")

# Add declarations/state from the verified staged headers; method bodies below
# remain verbatim production extraction. These changes affect harness edges only.
manifest_present = (args.tree / "origin.json").exists()
if manifest_present:
    origin = json.loads((args.tree / "origin.json").read_text(encoding="utf8"))
    for path, expected in origin["modified"].items():
        actual = hashlib.sha256((args.tree / path).read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f"snapshot hash mismatch: {path}")
controller_header = (args.tree / "src/controller_base.hpp").read_text(encoding="utf8")
mouse_header = (args.tree / "src/mouse_handler_base.hpp").read_text(encoding="utf8")
staged = "struct staged_touch_sequence" in controller_header and "struct staged_touch_intent_state" in mouse_header
if staged:
    extract = function
    controller_state = extract(controller_header, "struct staged_touch_sequence") + ";\n"
    mouse_state = extract(mouse_header, "struct staged_touch_intent_state") + ";\n"
    source = source.replace("using Uint32=uint32_t;", "using Uint32=uint32_t;using SDL_TouchID=int64_t;using SDL_FingerID=int64_t;")
    source = source.replace("SDL_WINDOWEVENT_RESIZED,SDL_WINDOWEVENT_SIZE_CHANGED };", "SDL_WINDOWEVENT_RESIZED,SDL_WINDOWEVENT_SIZE_CHANGED,SDL_APP_WILLENTERBACKGROUND,SDL_PEEKEVENT };")
    source = source.replace("namespace gui2 {std::map", "namespace gui2 {bool is_in_dialog(){return gui::dialog;}std::map")
    source = source.replace("Map&get_map(){return map;}", "Map&get_map(){return map;}const Map&get_map()const{return map;}")
    source = source.replace("display&gui(){return *view;}", "display&gui(){return *view;}const display&gui()const{return *view;}")
    source = source.replace("std::string id()const{return \"unit-A\";}", "std::string id()const{return \"unit-A\";}uint64_t underlying_id()const{return 1;}")
    source = source.replace("struct unit_map {struct iterator", "struct unit_map {struct iterator")
    source = source.replace("Unit*operator->()const{return p;}};};", "Unit*operator->()const{return p;}};using const_iterator=iterator;};")
    source = source.replace("unit_map::iterator find_unit(map_location l){return {l==unit.loc?&unit:nullptr};}",
                            "unit_map::iterator find_unit(map_location l){return {l==unit.loc?&unit:nullptr};}\nunit_map::const_iterator find_unit(map_location l)const{return {l==unit.loc?const_cast<Unit*>(&unit):nullptr};}")
    base_declarations = r'''
virtual bool supports_staged_touch_intent()const{return false;}
std::uint64_t begin_staged_touch_intent(int,int);
bool staged_touch_intent_matches(std::uint64_t,int,int)const;
bool staged_touch_intent_can_drag(std::uint64_t,int,int)const;
bool commit_staged_touch_press(std::uint64_t,const SDL_MouseButtonEvent&,bool);
bool finish_staged_touch(std::uint64_t,const SDL_MouseButtonEvent&,bool,bool);
void cancel_staged_touch(std::uint64_t);
virtual void cancel_staged_touch_preview(){}
bool staged_touch_press_is_owned(std::uint64_t)const;
virtual map_location staged_touch_selected_hex()const{return {};}
virtual std::uint64_t staged_touch_selected_unit_id()const{return 0;}
virtual bool staged_touch_origin_is_own_selected_unit(map_location)const{return false;}
'''
    source = source.replace("display*view=nullptr;", base_declarations + mouse_state + "staged_touch_intent_state staged_touch_intent_;uint64_t staged_touch_generation_=0;\ndisplay*view=nullptr;", 1)
    source = source.replace("struct mouse_handler:mouse_handler_base {", r'''struct mouse_handler:mouse_handler_base {
bool supports_staged_touch_intent()const override{return true;}
map_location staged_touch_selected_hex()const override{return selected_hex_;}
std::uint64_t staged_touch_selected_unit_id()const override;
bool staged_touch_origin_is_own_selected_unit(map_location)const override;
''', 1)
    if "void cancel_staged_touch_preview() override;" in (args.tree / "src/mouse_events.hpp").read_text(encoding="utf8"):
        source = source.replace("bool supports_staged_touch_intent()const override{return true;}",
                                "bool supports_staged_touch_intent()const override{return true;}\nvoid cancel_staged_touch_preview()override;")
    controller_declarations = controller_state + r'''
staged_touch_sequence staged_touch_;bool suppress_touch_tail_=false;size_t staged_touch_timer_=0;
void clear_staged_touch_sequence();void cancel_staged_touch_sequence(bool);
void clear_staged_touch_pair();void complete_staged_touch_tap(std::uint64_t,const SDL_MouseButtonEvent&);
'''
    long_press_release = "bool validated_release" in controller_header
    controller_declarations += "void staged_touch_long_press(std::uint64_t,int,int" + (",bool" if long_press_release else "") + ");\n"
    if "struct accepted_touch_tap" in controller_header:
        controller_declarations += extract(controller_header, "struct accepted_touch_tap") + ";accepted_touch_tap previous_touch_tap_;\n"
    source = source.replace("struct controller_base:events::sdl_handler {", "struct controller_base:events::sdl_handler {\n" + controller_declarations, 1)
    for signature in ["static bool staged_touch_exceeds_drag_threshold(", "static Uint32 staged_touch_release_elapsed("]:
        if signature in files["src/controller_base.cpp"]:
            source = source.replace("void controller_base::handle_event(", take("src/controller_base.cpp", signature) + "\nvoid controller_base::handle_event(", 1)
    source += "\nnamespace events {\n"
    for signature in ["std::uint64_t mouse_handler_base::begin_staged_touch_intent(",
                      "bool mouse_handler_base::staged_touch_intent_matches(",
                      "bool mouse_handler_base::staged_touch_intent_can_drag(",
                      "bool mouse_handler_base::commit_staged_touch_press(",
                      "bool mouse_handler_base::finish_staged_touch(",
                      "void mouse_handler_base::cancel_staged_touch("]:
        source += take("src/mouse_handler_base.cpp", signature)
    if "bool mouse_handler_base::staged_touch_press_is_owned(" in files["src/mouse_handler_base.cpp"]:
        source += take("src/mouse_handler_base.cpp", "bool mouse_handler_base::staged_touch_press_is_owned(")
    for signature in ["std::uint64_t mouse_handler::staged_touch_selected_unit_id(",
                      "bool mouse_handler::staged_touch_origin_is_own_selected_unit("]:
        source += take("src/mouse_events.cpp", signature)
    if "void mouse_handler::cancel_staged_touch_preview(" in files["src/mouse_events.cpp"]:
        source += take("src/mouse_events.cpp", "void mouse_handler::cancel_staged_touch_preview(")
    source += "}\n"
    for signature in ["void controller_base::clear_staged_touch_sequence(",
                      "void controller_base::cancel_staged_touch_sequence(",
                      "void controller_base::staged_touch_long_press("]:
        source += take("src/controller_base.cpp", signature)
    for signature in ["void controller_base::clear_staged_touch_pair(", "void controller_base::complete_staged_touch_tap("]:
        if signature in files["src/controller_base.cpp"]:
            source += take("src/controller_base.cpp", signature)
    # The original assertion targets the scheduled hold, whose actual handle is
    # now staged_touch_timer_. Assertions and event order are otherwise unchanged.
    source = source.replace("gui2::execute_timer(c.long_touch_timer_)", "gui2::execute_timer(c.staged_touch_timer_)")
    # Transparent integration observers: actual mouse_update's geometry/route
    # generation remains a stub, but its supplied target must set mouseover too.
    source = source.replace("struct display {theme::menu menu;", "struct display {map_location hover{200};theme::menu menu;")
    source = source.replace("map_location mouseover_hex()const{return map_location(px);}", "map_location mouseover_hex()const{return hover;}")
    source = source.replace("last_hex_=l;current_route_", "last_hex_=l;view->hover=l;current_route_")
    source = source.replace("struct Counters {", "bool select_changes_on_move=false;\nstruct Counters {")
    source = source.replace("bool select_changes_on_move=false;", "bool coarse_hex=false;bool select_changes_on_move=false;", 1)
    source = source.replace("return map_location(x);", "return map_location(coarse_hex?(x/100)*100:x);")
    source = source.replace("++counts.moves;unit.loc=last_hex_;", "++counts.moves;unit.loc=last_hex_;if(select_changes_on_move)selected_hex_={};")
    source = source.replace("void reset(){counts={};", "void reset(){coarse_hex=false;select_changes_on_move=false;events::commands_disabled=0;counts={};")
    # Lua callback re-entry is a test-controlled external edge. The retiring,
    # callback and controller cleanup bodies remain actual extracted methods.
    source = source.replace("struct Counters {", "std::function<void()>lua_up_reentry,move_reentry;\nstruct Counters {", 1)
    source = source.replace("++counts.moves;unit.loc=last_hex_;", "++counts.moves;unit.loc=last_hex_;if(move_reentry){auto callback=move_reentry;move_reentry=nullptr;callback();}")
    source = source.replace('else if(kind=="up")++counts.lua_up;return false;',
                            'else if(kind=="up"){++counts.lua_up;if(lua_up_reentry){auto callback=lua_up_reentry;lua_up_reentry=nullptr;callback();}}return false;')
    source = source.replace("void reset(){coarse_hex=false;", "void reset(){lua_up_reentry=nullptr;move_reentry=nullptr;coarse_hex=false;")
    # 31f's direct normalized-sample integration edge. Keep the legacy event
    # handler intact; real pan behavior is tested separately by touch_samples.
    source = source.replace("void touch_motion_event(const SDL_TouchFingerEvent&,bool)", r'''
void touch_motion(int x,int y,bool){
    if(std::abs(x-drag_from_x_)>drag_threshold()||std::abs(y-drag_from_y_)>drag_threshold())
        dragging_started_=true;
}
void touch_motion_event(const SDL_TouchFingerEvent&,bool)''', 1)

EXTRA_CASES = r'''
// These inputs call actual controller handlers. SDL contact synthesis, polled
// pointer and timer delivery are fixture edges, not claims of native ordering.
void full_up(controller_base&c,int finger=1){send(c,SDL_MOUSEBUTTONUP,finger);send(c,SDL_FINGERUP,finger);}
void motion(controller_base&c,int x,int y){
    px=x;py=y;SDL_Event e;e.type=SDL_FINGERMOTION;e.tfinger.x=static_cast<float>(x)/1000;
    e.tfinger.y=static_cast<float>(y)/600;c.handle_event(e);
}
void fresh_preview(controller_base&c,const std::string&label){
    counts={};buttons=SDL_BUTTON(SDL_BUTTON_LEFT);ticks+=600;px=200;py=200;
    down(c);up(c);
    check(counts.moves==0,label+" next fresh tap previews without movement");
    check(counts.commands==1,label+" next fresh tap dispatches once");
}
void double_event(controller_base&c){
    SDL_Event e;e.type=DOUBLE_CLICK_EVENT;e.user.code=static_cast<int>(SDL_TOUCH_MOUSEID);
    e.user.data1=reinterpret_cast<void*>(static_cast<std::intptr_t>(px));
    e.user.data2=reinterpret_cast<void*>(static_cast<std::intptr_t>(py));c.handle_event(e);
}
void focus_lost(controller_base&c){SDL_Event e;e.type=SDL_WINDOWEVENT;e.window.event=SDL_WINDOWEVENT_FOCUS_LOST;c.handle_window_event(e);}
int main(){
    baseline_main(); // Preserve and execute all 32 original assertions.
    std::cout<<"BEGIN adversarial extension (original checks preserved)\n";
    {reset();controller_base c;pending(c);send(c,SDL_MOUSEBUTTONDOWN);
     untouched("synthetic DOWN before primary FINGERDOWN");
     send(c,SDL_FINGERDOWN);untouched("primary contact bookkeeping after synthetic DOWN");
     send(c,SDL_MOUSEBUTTONUP);
     check(counts.moves<=1,"synthetic UP before primary FINGERUP at most one move");
     send(c,SDL_FINGERUP);check(counts.moves==1,"ordered completed confirmation exactly one move");}
    for(bool primary_first:{true,false}){
        reset();controller_base c;pending(c);down(c);send(c,SDL_FINGERDOWN,2);
        const std::string label=primary_first?"stationary second contact primary-first":"stationary second contact secondary-first";
        untouched(label+" before releases");
        auto timer=gui2::timers.find(c.staged_touch_timer_);
        std::function<void()> queued_timer=timer==gui2::timers.end()?std::function<void()>{}:timer->second;
        if(primary_first){full_up(c);send(c,SDL_FINGERUP,2);}
        else{send(c,SDL_FINGERUP,2);full_up(c);}
        untouched(label+" after releases");
        double_event(c);check(counts.menus==0,label+" delayed double-click opens no menu");
        const int menus_before_timer=counts.menus;
        if(queued_timer)queued_timer();check(counts.menus==menus_before_timer,label+" queued stale timer opens no extra menu");
        fresh_preview(c,label);
    }
    {reset();controller_base c;pending(c);down(c);send(c,SDL_FINGERDOWN,2);
     send(c,SDL_FINGERDOWN,3);send(c,SDL_MULTIGESTURE);send(c,SDL_FINGERUP,2);
     full_up(c);send(c,SDL_FINGERUP,3);untouched("three-contact release tail");
     fresh_preview(c,"three-contact release tail");}
    {reset();controller_base c;pending(c);down(c);motion(c,280,200);
     motion(c,200,200);untouched("moved away and returned before UP");
     up(c);check(counts.commands==0,"moved away and returned is not a tap command");
     check(counts.moves<=1,"intentional drag at most one release move sink");
     std::cout<<"LIMIT drag movement sink/threshold edge, not pathfinding or pan acceptance\n";}
    {reset();controller_base c;pending(c);down(c);ticks+=900;
     gui2::execute_timer(c.staged_touch_timer_);untouched("long hold before release");
     check(counts.menus==1,"accepted one-finger hold opens one menu");
     up(c);check(counts.commands==0&&counts.moves==0,"hold release does not confirm pending move");
     check(counts.menus==1,"hold release creates no second menu");}
    {reset();controller_base c;pending(c);down(c);events::commands_disabled=1;
     up(c);check(counts.moves==0,"commands disabled before UP prevents movement");
     events::commands_disabled=0;}
    {reset();controller_base c;pending(c);down(c);c.mouse.selected_hex_=map_location(300);
     up(c);check(counts.moves==0,"selection changed before UP cancels former target");}
    {reset();controller_base c;pending(c);down(c);select_changes_on_move=true;up(c);
     std::cout<<"OBS successful command changes selection lua_down="<<counts.lua_down<<" lua_clicks="<<counts.lua_clicks<<" lua_up="<<counts.lua_up<<"\n";
     check(counts.moves==1&&counts.commands==1,"successful command changing selection still commits once");
     check(counts.lua_down==1&&counts.lua_clicks==1,"successful command has accepted Lua down and click");
     check(counts.lua_up==1,"successful command changing selection balances Lua up");}
    {reset();controller_base c;pending(c);down(c);px=300;
     SDL_Event e;e.type=SDL_MOUSEBUTTONUP;e.button.state=SDL_RELEASED;e.button.x=300;e.button.y=200;
     c.handle_event(e);send(c,SDL_FINGERUP);untouched("wrong release target rejected");}
    {reset();controller_base c;pending(c);down(c);px=300;
     SDL_Event e;e.type=SDL_MOUSEBUTTONUP;e.button.state=SDL_RELEASED;e.button.x=200;e.button.y=200;
     c.handle_event(e);send(c,SDL_FINGERUP);
     check(counts.moves==1&&c.mouse.unit.loc==map_location(200),"accepted event target survives changed polled pointer");
     std::cout<<"LIMIT explicit-target mouse_update/mouseover edge; not native pointer conversion\n";}
    {reset();controller_base c;pending(c);down(c);
     const auto newer=c.mouse.begin_staged_touch_intent(300,200);up(c);
     untouched("release cannot commit replaced handler ownership");
     check(c.mouse.staged_touch_intent_.active&&c.mouse.staged_touch_intent_.token==newer,
           "old release cleanup preserves newer handler token");}
    {reset();controller_base c;c.mouse.deselect_hex();down(c);motion(c,280,200);
     up(c);check(counts.moves==0,"unselected pan emits no unit movement");
     check(counts.commands==0,"unselected pan emits no tap command");
     std::cout<<"LIMIT pan eligibility only; production map scrolling not yet integrated\n";}
    for(bool before_up:{true,false}){
        reset();controller_base c;pending(c);ticks+=200;down(c);
        if(before_up)double_event(c);up(c);if(!before_up)double_event(c);
        check(counts.moves==1,"quick confirm total move once with double-click "+std::string(before_up?"before UP":"after UP"));
        check(counts.commands==1,"quick confirm total command once");
        check(counts.menus==0,"quick confirm double-click creates no menu");
    }
    for(bool before_up:{true,false}){
        reset();controller_base c;c.mouse.deselect_hex();down(c);up(c);
        counts={};buttons=SDL_BUTTON(SDL_BUTTON_LEFT);ticks+=200;down(c);
        if(before_up)double_event(c);
        check(counts.menus==0,"empty-tile double tap has no menu before second valid release "+std::string(before_up?"early raw double":"late raw double"));
        up(c);if(!before_up)double_event(c);
        check(counts.menus==1,"empty-tile double tap opens exactly one menu after completed release");
        check(counts.moves==0,"empty-tile double tap emits no move");
    }
    {reset();controller_base c;pending(c);ticks=2000;
     SDL_Event d;d.type=SDL_MOUSEBUTTONDOWN;d.button.timestamp=100;d.button.x=200;d.button.y=200;c.handle_event(d);
     SDL_Event f;f.type=SDL_FINGERDOWN;f.tfinger.timestamp=100;c.handle_event(f);
     SDL_Event u;u.type=SDL_MOUSEBUTTONUP;u.button.timestamp=1000;u.button.state=SDL_RELEASED;u.button.x=200;u.button.y=200;
     ticks=2010;buttons=0;c.handle_event(u);send(c,SDL_FINGERUP);
     check(counts.moves==0,"queued 900ms hold is not a 10ms dispatch-time tap");
     check(counts.menus==1,"queued 900ms hold opens its single hold menu");}
    {reset();controller_base c;pending(c);ticks=2000;
     SDL_Event d;d.type=SDL_MOUSEBUTTONDOWN;d.button.timestamp=100;d.button.x=200;d.button.y=200;c.handle_event(d);
     SDL_Event f;f.type=SDL_FINGERDOWN;f.tfinger.timestamp=100;c.handle_event(f);
     SDL_Event u;u.type=SDL_MOUSEBUTTONUP;u.button.timestamp=200;u.button.state=SDL_RELEASED;u.button.x=200;u.button.y=200;
     ticks=2900;buttons=0;c.handle_event(u);send(c,SDL_FINGERUP);
     check(counts.moves==1,"queued 100ms tap is not a 900ms dispatch-time hold");
     check(counts.menus==0,"queued short tap opens no hold menu");}
    for(bool with_motion:{true,false}){
        reset();coarse_hex=true;controller_base c;pending(c);px=210;down(c);
        if(with_motion)motion(c,280,200);else px=280;
        check(c.view.hex_clicked_on(210,200)==c.view.hex_clicked_on(280,200),"large displacement remains within same stub hex");
        up(c);check(counts.commands==0,"same-cell 70px displacement cancels tap "+std::string(with_motion?"with motion sample":"release endpoint only"));
        check(counts.moves==0,"same-cell displacement does not confirm pending move");
    }
    {reset();controller_base c;pending(c);down(c);focus_lost(c);up(c);
     double_event(c);untouched("focus-loss release and double-click tail");
     check(counts.menus==0,"focus-loss tail opens no menu");fresh_preview(c,"focus-loss recovery");}
    {reset();controller_base c;pending(c);down(c);send(c,SDL_APP_WILLENTERBACKGROUND);up(c);
     untouched("background release tail");double_event(c);
     check(counts.menus==0,"background delayed double-click opens no menu");}
    {reset();controller_base c;pending(c);down(c);gui::dialog=true;
     full_up(c);gui::dialog=false;send(c,SDL_MOUSEBUTTONUP);send(c,SDL_FINGERUP);
     untouched("modal swallowed UP then stale release");
     std::cout<<"LIMIT modal-global contact observer needs staged production extraction\n";}
    {reset();controller_base c;std::uint64_t replacement=0;
     lua_up_reentry=[&](){send(c,SDL_FINGERUP,1); // old synthesized UP's raw tail arrives first
         px=300;buttons=SDL_BUTTON(SDL_BUTTON_LEFT);send(c,SDL_MOUSEBUTTONDOWN,2);
         send(c,SDL_FINGERDOWN,2);replacement=c.staged_touch_.token;};
     down(c);send(c,SDL_MOUSEBUTTONUP);
     check(replacement!=0,"Lua-up callback creates a new contact token");
     check(c.mouse.staged_touch_intent_.active&&c.mouse.staged_touch_intent_.token==replacement,
           "Lua-up replacement handler token survives old completion");
     check(c.staged_touch_.active&&c.staged_touch_.token==replacement,
           "Lua-up replacement controller token survives old completion");
     counts={};full_up(c,2);
     check(counts.commands==1,"Lua-up replacement contact can complete its own command");
     check(events::revival_touch_preview_hex_==map_location(300),"Lua-up replacement completes at its own target");}
    {reset();controller_base c;pending(c);down(c);bool reentered=false;
     move_reentry=[&](){reentered=true;send(c,SDL_FINGERUP,1);};
     send(c,SDL_MOUSEBUTTONUP);
     check(reentered&&counts.moves==1&&counts.commands==1,"synchronous move pumps its own raw finger-up");
     check(counts.lua_down==1&&counts.lua_clicks==1&&counts.lua_up==1,"nested raw finger-up balances accepted Lua release");
     check(!c.mouse.staged_touch_intent_.active&&!c.staged_touch_.active,"nested raw finger-up retires both tokens");}
    {reset();controller_base c;pending(c);down(c);bool reentered=false;
     move_reentry=[&](){reentered=true;gui::dialog=true;send(c,SDL_FINGERUP,1);gui::dialog=false;};
     send(c,SDL_MOUSEBUTTONUP);
     check(reentered&&counts.commands==1&&counts.moves==1,"accepted command pumps a modal event");
     check(counts.lua_down==1&&counts.lua_clicks==1&&counts.lua_up==1,"modal inside committed command preserves Lua up");
     check(!c.mouse.staged_touch_intent_.active&&!c.staged_touch_.active,"modal inside committed command retires both tokens");
     check(counts.menus==0,"modal command creates no additional menu");}
    std::cout<<"extended touch intent checks: "<<checks<<" checks, "<<failures<<" failures\n";
    return failures?1:0;
}
'''
source += EXTRA_CASES

print(f"tree={args.tree.resolve()}")
print(f"fixture_sha256={hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}")
print("original_assertions=32 (unchanged source-generation section and baseline main)")
print(f"manifest={'validated' if manifest_present else 'absent; staged implementation detected from headers'}")
print("cases=stationary second contact; both release orders; synthetic-before-raw order; three contacts; moved-away-returned; hold; stale timer; disabled commands; changed selection; pan/drag; double before/after UP; focus/modal tails")
print("gap=global-observer native delivery absent; background event tested directly through staged handler")
print("boundaries=original explicit engine/SDL sinks; selected command projection; gesture motion edge remains stubbed")
if args.prepare_only:
    print("prepare=PASS; no compiler, binary or temporary build files created")
    raise SystemExit(0)
if not staged:
    raise SystemExit("execution requires staged touch-intent declarations in the supplied headers")
compiler = os.environ.get("CXX") or shutil.which("g++") or shutil.which("clang++")
if not compiler:
    raise SystemExit("C++ compiler missing; set CXX to a compiler executable path")
compiler = shutil.which(compiler) or compiler
compiler_env = os.environ.copy()
compiler_env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + compiler_env.get("PATH", "")
print(f"compiler={compiler}")
for path in paths:
    print(f"SOURCE sha256={hashlib.sha256((args.tree/path).read_bytes()).hexdigest()} {path}")
for path, signature, body in extracted:
    print(f"EXTRACT sha256={hashlib.sha256(body.encode()).hexdigest()} {path} {signature}")
with tempfile.TemporaryDirectory(prefix="wesnoth-touch-after-") as tmp:
    unit = Path(tmp)/"touch_after.cpp"
    binary = Path(tmp)/("touch_after.exe" if os.name == "nt" else "touch_after")
    unit.write_text(source, encoding="utf8")
    result = subprocess.run([compiler,"-std=c++17","-UTARGET_OS_IPHONE","-DTARGET_OS_IPHONE=1","-D__IPHONEOS__=1",str(unit),"-o",str(binary)],
                            env=compiler_env,capture_output=True,text=True,timeout=90)
    print(result.stdout,end="");print(result.stderr,end="")
    if result.returncode:
        raise SystemExit(result.returncode)
    print("compile=PASS; temporary build removed on exit",flush=True)
    result = subprocess.run([str(binary)],capture_output=True,text=True,timeout=10)
    print(result.stdout,end="");print(result.stderr,end="")
    raise SystemExit(result.returncode)
