"""Exercise extracted controller, scoped monitor, lifecycle and real temporary recovery store.
Engine state, serialized payload generation, clock and pump dispatch are controlled collaborators.
No source line is replaced in the exercised methods. No simulator or player saves required.
"""
import argparse, os, pathlib, subprocess, tempfile
p=argparse.ArgumentParser()
p.add_argument("--tree",type=pathlib.Path,required=True)
args=p.parse_args()
src=args.tree.resolve()/"src"
def read(name):return (src/name).read_text(encoding='utf8')
def section(text,token,end="\n}"):
    i=text.index(token)
    return text[i:text.index(end,i)+len(end)]+"\n"
single=read("playsingle_controller.cpp")
play=read("play_controller.cpp")
events=read("events.cpp")
save=read("savegame.cpp")
monitor="class scoped_recovery_monitor" in play
cxx=r'''
#include <algorithm>
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <optional>
#include <string>
#include <stdexcept>
#include <utility>
#include <vector>
#include "revival_lifecycle.hpp"
#include "revival_recovery.hpp"
#define __IPHONEOS__ 1
#define LOG_NG NullLog()
#define DBG_NG NullLog()
#define ERR_NG NullLog()
#define ERR_SAVE NullLog()
struct NullLog { template<class T> NullLog& operator<<(const T&) {return *this;} };
namespace cursor { enum value{WAIT}; struct setter { explicit setter(value){} }; }
namespace replay_helper { int get_auto_shroud(bool){return 0;} }
namespace synced_context {template<class T> void run_and_store(const char*,T){}}
namespace utils {const char* get_unknown_exception_type(){return "fixture";}}
struct return_to_play_side_exception {};
struct fallback_ai_to_human_exception {};
namespace revival_ios { revival_lifecycle::state lifecycle; }
namespace events {
struct pump_info {};
struct pump_monitor {pump_monitor(); virtual ~pump_monitor(); virtual void process(pump_info&)=0;};
std::vector<pump_monitor*> pump_monitors;
'''
cxx+=section(events,"pump_monitor::pump_monitor()")+section(events,"pump_monitor::~pump_monitor()")
cxx+=r'''
}
namespace fs=std::filesystem;
const std::string coherent="side=2 turn=7 count=0 gold=49 hp=32 rng=123 replay=42 undo=0";
struct counters {
    std::string dir, mode, suffix=".gz";
    int captures=0,writes=0,attempts=0,pumps=0,ai=0,count=0;
    bool active=false, cleared=false,sent=false;
} c;
namespace revival_saves {
revival_recovery::store storage(){
    return {c.dir,[](const std::string& file){return std::ifstream(file).good();},
        [](const std::string& step){
            if(step=="snapshot.open") ++c.attempts;
            return !(step=="snapshot.validate" && c.mode=="write_error");
        }};
}
}
namespace preferences { std::string save_compression_format(){return c.suffix;} }
namespace compression { std::string format_extension(std::string s){return s;} }
struct config { std::string data; };
struct saved_game {
    const saved_game& classification()const{return *this;}
    bool is_multiplayer()const{return c.mode=="mp";}
    bool is_test()const{return c.mode=="test";}
};
namespace savegame {
'''
if monitor:
    cxx+=section(read("savegame.hpp"),"struct recovery_payload","\n};")
    cxx+=r'''
struct ingame_savegame{
    std::optional<config> recovery_snapshot_;
    std::string ext;
    ingame_savegame(saved_game&, std::string s):ext(s){}
    void before_save(){}
    std::string compression_format()const{return ext;}
    std::string serialized_game(){
        assert(!c.active && c.cleared && c.sent);
        ++c.writes;
        if(c.mode=="compression_error")throw std::runtime_error("injected compression failure");
        return recovery_snapshot_->data;
    }
    recovery_payload prepare_recovery(config);
    static bool publish_recovery(const recovery_payload&);
    bool save_recovery(config);
};
'''
    for token in ("recovery_payload ingame_savegame::prepare_recovery(", "bool ingame_savegame::publish_recovery(", "bool ingame_savegame::save_recovery("):
        cxx+=section(save,token)
cxx+=r'''
}
struct game_data {enum phase{TURN_PLAYING};};
struct team{
    bool auto_shroud_updates()const{return true;}
    void make_human(){}
    bool is_local_ai()const{return c.mode!="droid" && c.mode!="remote";}
    bool is_droid()const{return c.mode=="droid";}
    bool is_local_human()const{return is_droid();}
    bool is_proxy_human()const{return false;}
};
struct game_state{bool in_phase(game_data::phase)const{return c.mode!="wrong_phase";}};
struct play_controller {
    saved_game saved_game_;
    saved_game& get_saved_game(){return saved_game_;}
    game_state gamestate()const{return {};}
    bool is_during_turn() const;
    team& current_team(){static team t;return t;}
    std::unique_ptr<events::pump_monitor> revival_checkpoint();
    bool is_observer()const{return c.mode=="observer";}
    bool is_networked_mp()const{return c.mode=="network";}
    bool is_replay()const{return c.mode=="replay";}
    bool is_linger_mode()const{return c.mode=="linger";}
    config to_config(bool quiet=false)const{
        assert(!c.active && c.cleared && c.sent && quiet);
        ++c.captures;
        if(c.mode=="capture_error")throw std::runtime_error("injected capture failure");
        if(c.mode=="during_capture")revival_ios::lifecycle.will_background();
        return {c.count ? "mid-action" : coherent};
    }
};
struct FakeGui {
    void recalculate_minimap(){} void invalidate_unit(){}
    void invalidate_game_status(){} void invalidate_all(){}
};
struct FakeTurnData {void send_data(){c.sent=true;} void sync_network(){}};
struct FakeUndo {void clear(){c.cleared=true;}};
namespace ai {struct manager{
    static manager& get_singleton(){static manager m;return m;}
    void play_turn(int);
};}
struct playsingle_controller:play_controller{
    FakeGui gui; FakeGui* gui_=&gui;
    FakeTurnData turn_data_;
    bool player_type_changed_=false,ai_fallback_=false;
    void end_turn_enable(bool){} FakeUndo& undo_stack(){static FakeUndo u;return u;}
    bool should_return_to_play_side()const{return false;}
    int current_side()const{return 2;} void require_end_turn(){}
    void play_slice(bool){++c.pumps;events::pump_info info;for(auto* m:events::pump_monitors)m->process(info);}
    void play_ai_turn();
    void handle_generic_event(const std::string&);
} controller;
void ai::manager::play_turn(int side){
    assert(side==2 && !c.active && !fs::exists(fs::path(c.dir)/"pending"));
    ++c.ai;
    c.active=true;
    ++c.count;
    if(c.mode!="foreground")revival_ios::lifecycle.will_background();
    if(c.mode=="cancelled")revival_ios::lifecycle.foreground();
    controller.handle_generic_event("ai_user_interact");
    controller.handle_generic_event("ai_user_interact");
    if(c.mode=="twice"){
        revival_ios::lifecycle.foreground();
        revival_ios::lifecycle.will_background();
        controller.handle_generic_event("ai_user_interact");
    }
    c.active=false;
    if(c.mode=="exception")throw std::runtime_error("unwind");
}
'''
cxx+=section(play,"bool play_controller::is_during_turn() const")
if monitor:cxx+=section(play,"class scoped_recovery_monitor","\n};")
cxx+=section(play,"std::unique_ptr<events::pump_monitor> play_controller::revival_checkpoint(")
cxx+=section(single,"void playsingle_controller::play_ai_turn()")
cxx+=section(single,"void playsingle_controller::handle_generic_event(")
cxx+=r'''
int main(){
    int n=0;
    for(std::string mode:{"interrupt","foreground","cancelled","already_background","capture_error",
        "compression_error","write_error","exception","twice","during_capture","observer","network",
        "mp","test","replay","linger","droid","remote","wrong_phase","plain","bzip2"}){
        c={};c.mode=mode;c.dir="case-"+std::to_string(++n);
        if(mode=="plain")c.suffix="";
        if(mode=="bzip2")c.suffix=".bz2";
        revival_ios::lifecycle.foreground();
        if(mode=="already_background")revival_ios::lifecycle.will_background();
        auto store=revival_saves::storage();
        c.mode="seed";
        assert(store.publish("prior",".gz",1).auto_ready);
        auto prior=store.claim_auto();assert(prior);
        c.mode=mode;c.attempts=0;
        try{controller.play_ai_turn();assert(mode!="exception");}
        catch(const std::runtime_error& e){assert(mode=="exception" && std::string(e.what())=="unwind");}
        assert(c.ai==1 && c.count==1 && c.pumps==(mode=="twice"?3:2));
        assert(events::pump_monitors.empty());
        const bool expected=mode=="interrupt"||mode=="exception"||mode=="twice"||mode=="during_capture"||mode=="plain"||mode=="bzip2";
        const bool capture=expected||mode=="capture_error"||mode=="compression_error"||mode=="write_error"||mode=="cancelled"||mode=="foreground";
        auto claimed=store.claim_auto();
        if(bool(claimed)!=expected){
            std::cerr<<"FAIL "<<mode<<" pumps="<<c.pumps<<" captures="<<c.captures<<" committed="<<bool(claimed)<<"\n";return 1;
        }
        assert(c.captures==int(capture) && c.writes==int(capture && mode!="capture_error"));
        assert(c.attempts==(mode=="twice"?2:int(expected || mode=="write_error")));
        assert(!store.claim_auto());
        if(claimed){
            assert(claimed->saved_at>1 && fs::path(claimed->filename).extension()==c.suffix);
            std::ifstream in(store.path(*claimed));std::string bytes;std::getline(in,bytes);assert(bytes==coherent);
        } else {auto unchanged=store.select();assert(unchanged && unchanged->generation==prior->generation);}
    }
    std::cout<<"PASS "<<n<<" AI entry, pump, eligibility, rollback, failure and teardown cases\n";
}
'''
with tempfile.TemporaryDirectory(prefix="revival-ai-") as path:
    d=pathlib.Path(path)
    (d/"test.cpp").write_text(cxx,encoding='utf8')
    exe=d/"test.exe"
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-I',str(src),str(d/'test.cpp'),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)],cwd=d).returncode)
