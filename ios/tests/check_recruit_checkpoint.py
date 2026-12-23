"""Compile the actual recruit menu/action methods with a controlled modal pump.

The dialog and game collaborators are controlled. Pump dispatch uses the same
events::pump_monitor registration contract as the engine; the fixture does not
construct a recovery monitor. Use a baseline checkout for the missing-monitor
control and the corrected checkout for the actual monitor and factory.
"""
from pathlib import Path
import argparse
import os
import subprocess
import tempfile


parser = argparse.ArgumentParser()
parser.add_argument("--tree", type=Path, required=True)
args = parser.parse_args()
src = args.tree.resolve() / "src"
menu = (src / "menu_events.cpp").read_text(encoding="utf8")
events = (src / "events.cpp").read_text(encoding="utf8")
team = (src / "team.hpp").read_text(encoding="utf8")
play = (src / "play_controller.cpp").read_text(encoding="utf8")


def method(text, token):
    start = text.index(token)
    return text[start:text.index("\n}", start) + 2] + "\n"


def class_definition(text, token):
    start = text.index(token)
    opening = text.index("{", start)
    depth = 0
    for position in range(opening, len(text)):
        if text[position] == "{":
            depth += 1
        elif text[position] == "}":
            depth -= 1
            if depth == 0:
                return text[start:position + 1] + ";\n"
    raise ValueError("unclosed class definition: " + token)


def function_definition(text, token):
    start = text.index(token)
    opening = text.index("{", start)
    depth = 0
    for position in range(opening, len(text)):
        if text[position] == "{":
            depth += 1
        elif text[position] == "}":
            depth -= 1
            if depth == 0:
                return text[start:position + 1] + "\n"
    raise ValueError("unclosed function definition: " + token)


team_accessors = "\n".join(line for line in team.splitlines() if "last_recruit(" in line)
assert team_accessors.count("last_recruit(") == 2
recruit_body = method(menu, "void menu_handler::recruit(")
can_recruit_body = method(menu, "t_string menu_handler::can_recruit(")
do_recruit_body = method(menu, "bool menu_handler::do_recruit(")
pump_ctor = method(events, "pump_monitor::pump_monitor()")
pump_dtor = method(events, "pump_monitor::~pump_monitor()")
monitor_token = "class scoped_recovery_monitor"
factory_token = "std::unique_ptr<events::pump_monitor> play_controller::revival_checkpoint("
has_recovery_source = monitor_token in play and factory_token in play
recovery_class = class_definition(play, monitor_token) if has_recovery_source else ""
recovery_factory = function_definition(play, factory_token) if has_recovery_source else ""

code = r'''
#include <algorithm>
#include <cassert>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
#include "revival_lifecycle.hpp"
#define _(s) std::string(s)
#define ERR_NG std::cerr
#define VNGETTEXT(...) std::string("unknown")
#define VGETTEXT(...) std::string("not recruited")
using t_string=std::string;
struct map_location { int x=1; static map_location null_location(){return {};} };
struct unit_type {
    std::string name;
    int cost() const { return 10; }
    const std::string& id() const { return name; }
};
struct types {
    std::map<std::string,unit_type> values{{"Archer",{"Archer"}}};
    const unit_type* find(const std::string& id) { auto i=values.find(id); return i==values.end()?nullptr:&i->second; }
} unit_types;
struct team {
    std::string last_recruit_;
    std::string previous;
    int gold() const { return 100; }
    int action_bonus_count() const { return 0; }
    void set_action_bonus_count(int) {}
''' + team_accessors + r'''
} side;
struct Board { team& get_team(int n) { assert(n==1); return side; } } board_state;
struct Trace {
    std::string mode="background", selected="Archer";
    std::string live="side=1 turn=8 gold=100 hp=31 rng=901 replay=73";
    std::string coherent="side=1 turn=8 gold=100 hp=31 rng=901 replay=73";
    std::vector<std::string> published, actions;
    std::vector<int> monitors_during_pumps;
    int dialogs=0, pumps=0, snapshots=0, snapshots_at_show_entry=-1, snapshots_after_pumps=-1;
    int published_before_dismissal=-1, monitors_at_dismissal=-1;
} trace;
std::function<void()> nested_recruit;
namespace revival_ios { revival_lifecycle::state lifecycle; }
namespace events {
struct pump_info {};
struct pump_monitor { pump_monitor(); virtual ~pump_monitor(); virtual void process(pump_info&)=0; };
std::vector<pump_monitor*> pump_monitors;
bool commands_disabled=false;
''' + pump_ctor + pump_dtor + r'''
struct command_disabler {};
}
void pump_once() {
    ++trace.pumps;
    trace.monitors_during_pumps.push_back(static_cast<int>(events::pump_monitors.size()));
    events::pump_info info;
    const auto monitors=events::pump_monitors;
    for(auto* monitor:monitors) monitor->process(info);
}
namespace actions {
std::set<std::string> get_recruits(int,map_location) { return {"Archer"}; }
std::string find_recruit_location(int,map_location&,map_location&,const std::string&) { return {}; }
}
namespace utils {
bool contains(const std::set<std::string>& values,const std::string& value) { return values.count(value)!=0; }
std::string format_conjunct_list(const std::string&,const std::vector<t_string>&) { return "unknown"; }
}
namespace gui2 {
void show_transient_message(const std::string&,const std::string&) {}
namespace dialogs {
struct unit_recruit {
    unit_recruit(std::map<const unit_type*,t_string>&,team&) {}
    bool show() {
        ++trace.dialogs;
        trace.snapshots_at_show_entry=trace.snapshots;
        // A pump-time capture would persist this partial dialog state.
        trace.live="side=1 turn=8 gold=100 hp=31 rng=902 replay=74 dialog=partial";
        // This is the modal event-pump boundary controlled by the fixture.
        if(trace.mode=="background") {
            revival_ios::lifecycle.will_background();
            pump_once(); pump_once();
        } else if(trace.mode=="background_accept" || trace.mode=="action_exception") {
            revival_ios::lifecycle.will_background();
            pump_once(); pump_once();
        } else if(trace.mode=="nested") {
            if(trace.dialogs==1) {
                assert(nested_recruit);
                nested_recruit();
            } else {
                revival_ios::lifecycle.will_background();
            }
            pump_once(); pump_once();
        } else if(trace.mode=="foreground") {
            pump_once(); pump_once();
        } else if(trace.mode=="unwind") {
            revival_ios::lifecycle.will_background();
            pump_once(); pump_once();
            trace.snapshots_after_pumps=trace.snapshots;
            trace.published_before_dismissal=static_cast<int>(trace.published.size());
            trace.monitors_at_dismissal=static_cast<int>(events::pump_monitors.size());
            throw std::runtime_error("modal unwind");
        }
        trace.snapshots_after_pumps=trace.snapshots;
        trace.published_before_dismissal=static_cast<int>(trace.published.size());
        trace.monitors_at_dismissal=static_cast<int>(events::pump_monitors.size());
        return trace.mode=="accept" || trace.mode=="background_accept" || trace.mode=="action_exception";
    }
    const unit_type* get_selected_unit_type() { return unit_types.find(trace.selected); }
};
}}
namespace wb {
struct future_map {}; struct future_map_if_active {};
struct manager {
    bool active=false, executing=false, planned_map=false, planned_actions=false;
    bool is_active() const { return active; }
    bool is_executing_actions() const { return executing; }
    bool has_planned_unit_map() const { return planned_map; }
    bool has_actions() const { return planned_actions; }
    int get_spent_gold_for(int) { return 0; }
    bool save_recruit(std::string,int,map_location) { return false; }
};
}
namespace replay_helper { std::string get_recruit(std::string name,map_location,map_location) { return name; } }
namespace synced_context {
bool unsynced=true;
bool is_unsynced() { return unsynced; }
bool run_and_throw(const std::string& command,const std::string& unit) {
    assert(command=="recruit");
    assert(events::pump_monitors.empty());
    trace.actions.push_back(unit);
    if(trace.mode=="action_exception") throw std::runtime_error("recruit action unwind");
    return true;
}
}
struct config { std::string data; };
struct saved_game {
    struct classification_type { bool is_multiplayer() const { return trace.mode=="multiplayer"; } bool is_test() const { return trace.mode=="test"; } } classification_value;
    classification_type& classification() { return classification_value; }
    const classification_type& classification() const { return classification_value; }
};
struct recruit_team {
    bool local_human=true, droid=false, local_ai=false;
    bool is_local_human() const { return local_human; }
    bool is_droid() const { return droid; }
    bool is_local_ai() const { return local_ai; }
};
struct event_manager { bool running=false; bool is_event_running() const { return running; } };
struct game_state { event_manager event_state; event_manager* events_manager_=&event_state; };
struct play_controller {
    wb::manager whiteboard;
    recruit_team team;
    saved_game saved_game_;
    game_state state;
    bool during_turn=true, browsing=false, networked=false, replay=false, observer=false, linger=false;
    bool whiteboard_available=true;
    int side_num=1;
    int current_side() const { return side_num; }
    bool is_during_turn() const { return during_turn; }
    bool is_browsing() const { return browsing; }
    bool is_networked_mp() const { return networked; }
    bool is_replay() const { return replay; }
    bool is_observer() const { return observer; }
    bool is_linger_mode() const { return linger; }
    recruit_team& current_team() { return team; }
    const recruit_team& current_team() const { return team; }
    saved_game& get_saved_game() { return saved_game_; }
    game_state& gamestate() { return state; }
    std::shared_ptr<wb::manager> get_whiteboard() { return whiteboard_available ? std::shared_ptr<wb::manager>(&whiteboard,[](wb::manager*){}) : std::shared_ptr<wb::manager>{}; }
    config to_config(bool quiet=false) { assert(quiet); ++trace.snapshots; return {trace.live}; }
    std::unique_ptr<events::pump_monitor> revival_checkpoint();
};
namespace preferences { std::string save_compression_format() { return ".gz"; } }
namespace savegame {
struct recovery_payload { std::string data; };
struct ingame_savegame {
    ingame_savegame(saved_game&,const std::string&) {}
    recovery_payload prepare_recovery(config snapshot) { return {snapshot.data}; }
    static bool publish_recovery(const recovery_payload& payload) { trace.published.push_back(payload.data); return true; }
};
}
''' + recovery_class + recovery_factory + ("" if has_recovery_source else r'''
std::unique_ptr<events::pump_monitor> play_controller::revival_checkpoint() { return {}; }
''') + r'''
using Controller = play_controller;
struct menu_handler {
    Controller pc_;
    Board& board() { return board_state; }
    void recruit(int,const map_location&);
    t_string can_recruit(const std::string&,int,map_location&,map_location&);
    bool do_recruit(const std::string&,int,map_location&);
};
''' + recruit_body + can_recruit_body + do_recruit_body + r'''
int main() {
    menu_handler handler; map_location location; int failures=0;
    auto check=[&](bool ok,const std::string& name) {
        if(!ok) { ++failures; std::cout<<"FAIL "<<name<<"\n"; }
    };
    trace.mode="background"; handler.recruit(1,location);
    check(trace.snapshots==1,"coherent pre-dialog snapshot was captured");
    check(trace.published==std::vector<std::string>{trace.coherent},"one coherent recovery published before dismiss");
    check(trace.snapshots_at_show_entry==1 && trace.snapshots_after_pumps==1,"no capture occurred during dialog or pumps");
    check(trace.published_before_dismissal==1,"publication completed before dialog dismiss");
    check(trace.monitors_at_dismissal==1,"monitor remained active through dialog pump, then unwound");
    check(trace.monitors_during_pumps==std::vector<int>({1,1}),"one monitor covered both background pumps");
    check(trace.pumps==2,"dialog dispatched two background pumps");
    check(trace.actions.empty(),"background dialog did not recruit without acceptance");
    check(events::pump_monitors.empty(),"monitor removed before dialog unwind/action");
    revival_ios::lifecycle.foreground();

    trace=Trace{}; trace.mode="foreground"; handler.recruit(1,location);
    revival_ios::lifecycle.foreground();
    check(trace.snapshots==1,"eligible foreground-only dialog prepared one recovery snapshot");
    check(trace.snapshots_at_show_entry==1 && trace.snapshots_after_pumps==1,"foreground pumps did not recapture live state");
    check(trace.monitors_during_pumps==std::vector<int>({1,1}),"one monitor covered foreground pumps without publishing");
    check(trace.published.empty(),"foreground-only dialog did not publish recovery");
    check(trace.actions.empty(),"foreground-only dialog did not recruit");
    check(events::pump_monitors.empty(),"foreground monitor removed after dialog");

    trace=Trace{}; trace.mode="cancel"; handler.recruit(1,location);
    revival_ios::lifecycle.foreground();
    check(trace.snapshots==1,"eligible cancelled dialog prepared one recovery snapshot");
    check(trace.published.empty(),"cancel without background did not publish recovery");
    check(trace.actions.empty(),"cancel did not recruit");
    check(events::pump_monitors.empty(),"cancel left no monitor registered");

    trace=Trace{}; trace.mode="accept"; handler.recruit(1,location);
    revival_ios::lifecycle.foreground();
    check(trace.snapshots==1,"eligible accepted dialog prepared one recovery snapshot");
    check(trace.published.empty(),"accept without background did not publish recovery");
    check(trace.actions==std::vector<std::string>{"Archer"},"accept performed exactly one recruit after monitor removal");
    check(events::pump_monitors.empty(),"accept left no monitor registered");

    trace=Trace{}; trace.mode="background_accept"; handler.recruit(1,location);
    revival_ios::lifecycle.foreground();
    check(trace.snapshots==1,"background acceptance prepared once before dialog");
    check(trace.published==std::vector<std::string>{trace.coherent},"accepted background dialog published one pre-dialog state");
    check(trace.monitors_during_pumps==std::vector<int>({1,1}),"one monitor covered accepted background pumps");
    check(trace.published_before_dismissal==1,"accepted background publication preceded dismiss");
    check(trace.actions==std::vector<std::string>{"Archer"},"background acceptance recruited exactly once after monitor removal");
    check(events::pump_monitors.empty(),"background acceptance left no monitor registered");

    trace=Trace{}; trace.mode="nested";
    nested_recruit=[&] { handler.recruit(1,location); };
    handler.recruit(1,location);
    nested_recruit={}; revival_ios::lifecycle.foreground();
    check(trace.dialogs==2,"nested recruitment opened controlled inner and outer dialogs");
    check(trace.snapshots==1,"nested dialog did not take a second snapshot");
    check(trace.published==std::vector<std::string>{trace.coherent},"nested pumps published the owned pre-dialog state once");
    check(trace.monitors_during_pumps==std::vector<int>({1,1,1,1}),"nested pumps kept exactly one scoped monitor");
    check(trace.actions.empty(),"nested cancelled dialogs performed no recruit");
    check(events::pump_monitors.empty(),"nested dialogs left no monitor registered");

    trace=Trace{}; trace.mode="action_exception";
    try { handler.recruit(1,location); assert(false); }
    catch(const std::runtime_error& error) { check(std::string(error.what())=="recruit action unwind","action exception propagated from recruit"); }
    revival_ios::lifecycle.foreground();
    check(trace.published==std::vector<std::string>{trace.coherent},"action exception retained background checkpoint");
    check(trace.actions==std::vector<std::string>{"Archer"},"action exception occurred after one recruit attempt");
    check(events::pump_monitors.empty(),"action exception occurred after monitor removal");

    trace=Trace{}; trace.mode="unwind";
    try { handler.recruit(1,location); assert(false); }
    catch(const std::runtime_error&) {}
    revival_ios::lifecycle.foreground();
    check(trace.published==std::vector<std::string>{trace.coherent},"unwind path published its captured coherent state");
    check(trace.monitors_during_pumps==std::vector<int>({1,1}),"one monitor covered pumps before exception unwind");
    check(trace.published_before_dismissal==1,"unwind published before dialog threw");
    check(trace.snapshots_at_show_entry==1 && trace.snapshots_after_pumps==1,"unwind did not capture during dialog pumps");
    check(trace.actions.empty(),"unwind did not recruit");
    check(events::pump_monitors.empty(),"exception unwind removed monitor");

    const std::vector<std::string> guards={"wrong_side","browsing","not_local_human","droid","not_turn",
        "networked","replay","observer","linger","multiplayer","test","commands_disabled",
        "synced","event_running","missing_whiteboard","active_whiteboard","executing_whiteboard",
        "planned_map","planned_actions"};
    for(const auto& guard:guards) {
        trace=Trace{}; revival_ios::lifecycle.foreground();
        handler.pc_=play_controller{};
        handler.pc_.state.events_manager_=&handler.pc_.state.event_state;
        events::commands_disabled=false; synced_context::unsynced=true;
        if(guard=="wrong_side") handler.pc_.side_num=2;
        else if(guard=="browsing") handler.pc_.browsing=true;
        else if(guard=="not_local_human") handler.pc_.team.local_human=false;
        else if(guard=="droid") handler.pc_.team.droid=true;
        else if(guard=="not_turn") handler.pc_.during_turn=false;
        else if(guard=="networked") handler.pc_.networked=true;
        else if(guard=="replay") handler.pc_.replay=true;
        else if(guard=="observer") handler.pc_.observer=true;
        else if(guard=="linger") handler.pc_.linger=true;
        else if(guard=="multiplayer") trace.mode="multiplayer";
        else if(guard=="test") trace.mode="test";
        else if(guard=="commands_disabled") events::commands_disabled=true;
        else if(guard=="synced") synced_context::unsynced=false;
        else if(guard=="event_running") handler.pc_.state.event_state.running=true;
        else if(guard=="missing_whiteboard") handler.pc_.whiteboard_available=false;
        else if(guard=="active_whiteboard") handler.pc_.whiteboard.active=true;
        else if(guard=="executing_whiteboard") handler.pc_.whiteboard.executing=true;
        else if(guard=="planned_map") handler.pc_.whiteboard.planned_map=true;
        else if(guard=="planned_actions") handler.pc_.whiteboard.planned_actions=true;
        handler.recruit(1,location);
        check(trace.snapshots==0 && trace.published.empty() && events::pump_monitors.empty(),"guard blocks preparation and publication: "+guard);
    }
    std::cout<<"guard matrix: "<<guards.size()<<" ineligible paths checked\n";
    std::cout<<"recruit checkpoint: "<<(failures?"FAIL":"PASS")<<" ("<<failures<<" failed assertions)\n";
    return failures?1:0;
}
'''

with tempfile.TemporaryDirectory(prefix="wesnoth-recruit-checkpoint-") as temp:
    work = Path(temp)
    source = work / "recruit.cpp"
    exe = work / "recruit.exe"
    source.write_text(code, encoding="utf8")
    command = [os.environ.get("CXX", "c++"), "-std=c++17",
               "-D__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__=170000", "-D__IPHONEOS__",
               str(source), "-o", str(exe)]
    print("source menu: " + str(src / "menu_events.cpp"), flush=True)
    print("source event registration: " + str(src / "events.cpp"), flush=True)
    print("source controller recovery path: " + str(src / "play_controller.cpp"), flush=True)
    print("compiled actual bodies: menu_handler::recruit, can_recruit, do_recruit; pump_monitor ctor/dtor", flush=True)
    print("controlled modal show dispatches two pumps; actual revival_lifecycle.hpp; no monitor is manually constructed", flush=True)
    print("fixture requires one eligible pre-dialog to_config capture in foreground or background, no capture during pumps, and publication only after background", flush=True)
    print("extracted production recovery monitor/factory present: " + str(has_recovery_source), flush=True)
    print("compile: " + " ".join(command), flush=True)
    compiler_env = os.environ.copy()
    compiler_dir = str(Path(command[0]).resolve().parent)
    compiler_env["PATH"] = compiler_dir + os.pathsep + compiler_env.get("PATH", "")
    command.insert(-2, "-I" + str(src))
    subprocess.run(command, check=True, env=compiler_env)
    raise SystemExit(subprocess.run([str(exe)], cwd=work).returncode)
