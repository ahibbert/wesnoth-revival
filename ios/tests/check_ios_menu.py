#!/usr/bin/env python3
"""Compile portable fixtures extracted from Wesnoth menu source fragments."""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read(src: pathlib.Path, rel: str) -> str:
    return (src / rel).read_text(encoding="utf-8")


def block(source: str, opening: int) -> str:
    depth = 0
    quote = ""
    escaped = False
    line_comment = block_comment = False
    for i in range(opening, len(source)):
        c = source[i]
        n = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if c == "\n":
                line_comment = False
        elif block_comment:
            if c == "*" and n == "/":
                block_comment = False
        elif quote:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == quote:
                quote = ""
        elif c == "/" and n == "/":
            line_comment = True
        elif c == "/" and n == "*":
            block_comment = True
        elif c in "\"'":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return source[opening : i + 1]
    raise ValueError("unclosed C++ block")


def function(source: str, signature: str) -> str:
    start = source.find(signature)
    if start < 0:
        raise ValueError(f"source signature missing: {signature}")
    opening = source.find("{", start + len(signature))
    return source[start:opening] + block(source, opening)


def fixture(src: pathlib.Path) -> str:
    title_src = read(src, "gui/dialogs/title_screen.cpp")
    title = function(title_src, "void title_screen::button_callback_multiplayer()")
    quit_start = title_src.find("\t// Quit\n", title_src.find("title_screen::title_screen"))
    quit_end = title_src.find("\t// Debug clock\n", quit_start)
    if quit_start < 0 or quit_end < 0:
        raise ValueError("source Quit section markers missing")
    quit_section = title_src[quit_start:quit_end]

    launcher = function(read(src, "game_launcher.cpp"),
                        "bool game_launcher::play_multiplayer(mp_mode mode)")
    body = launcher[launcher.find("{") + 1 : -1]
    try_at = body.find("try {")
    host_at = body.find("if(mode == mp_mode::HOST)", try_at)
    if try_at < 0 or host_at < 0:
        raise ValueError("launcher HOST startup block missing")
    entry_guard = body[:try_at]
    host_open = body.find("{", host_at)
    host_block = body[host_at:host_open] + block(body, host_open)
    local_at = body.find("if(mode == mp_mode::LOCAL)")
    local_open = body.find("{", local_at)
    local_block = body[local_at:local_open] + block(body, local_open)

    executor = read(src, "hotkey/command_executor.cpp")
    qstart = executor.find("case HOTKEY_QUIT_TO_DESKTOP:")
    qend = executor.find("case HOTKEY_SURRENDER:", qstart)
    if qstart < 0 or qend < 0:
        raise ValueError("quit command cases missing")
    quit_cases = executor[qstart:qend]

    return r'''#include <deque>
#include <functional>
#include <iostream>
#include <string>
#include <vector>
using std::string;
static int checks=0, failures=0;
static int desktop_quit_calls=0, menu_quit_calls=0;
static int start_calls=0, start_process_calls=0, connect_calls=0, local_calls=0;
[[maybe_unused]] static int config_calls=0;
static void check(bool ok, const char* name) {
 ++checks; std::cout << (ok ? "PASS " : "FAIL ") << name << "\n"; if(!ok) ++failures;
}
struct Server { string address; };
namespace gui2 {
static std::vector<string> info;
inline void show_transient_message(const string& title, const string& message) { info.push_back(title+" "+message); }
enum class retval { NONE, OK, CANCEL };
namespace dialogs {
struct mp_method_selection {
 enum class choice { JOIN=0, CONNECT, HOST, LOCAL };
 static std::deque<std::pair<retval,choice>> answers;
 retval result=retval::CANCEL; choice selected=choice::JOIN;
 void show() { if(!answers.empty()) { result=answers.front().first; selected=answers.front().second; answers.pop_front(); } }
 retval get_retval() const { return result; } choice get_choice() const { return selected; }
};
std::deque<std::pair<retval,mp_method_selection::choice>> mp_method_selection::answers;
struct mp_host_game_prompt { static int calls; static bool execute() { ++calls; return true; } };
int mp_host_game_prompt::calls=0;
}
}
namespace preferences {
static int server_search_calls=0;
inline int mp_server_warning_disabled() { return 0; }
inline void show_wesnothd_server_search() { ++server_search_calls; }
inline string network_host() { return "remote.example"; }
inline std::vector<::Server> builtin_servers_list() { return {{"official.example"}}; }
inline void set_network_host(const string&) {}
}
struct FakeWindow { int result=0; void set_retval(int r) { result=r; } };
struct FakeGame { string server; void select_mp_server(const string& s) { server=s; } };
struct button { string label, tooltip; gui2::retval result=gui2::retval::CANCEL; void set_label(const string& s) { label=s; } void set_tooltip(const string& s) { tooltip=s; } void set_retval(gui2::retval r) { result=r; } };
static button quit_widget;
template<class W, class T> static W* find_widget(T*, const char*, bool, bool) { return &quit_widget; }
inline string _(const char* s) { return s; }
struct title_screen {
 enum { MP_CONNECT=10, MP_HOST=11, MP_LOCAL=12, QUIT_GAME=13 };
 FakeWindow window; FakeGame game_;
 FakeWindow* get_window() { return &window; }
 void set_retval(int) { ++desktop_quit_calls; }
 void button_callback_multiplayer(); void bind_quit();
};
namespace game { struct mp_server_error {}; }
namespace mp { inline void start_local_game() { ++local_calls; } inline void start_client(const string&) { ++connect_calls; } }
struct game_launcher {
 enum class mp_mode { CONNECT, HOST, LOCAL };
 string multiplayer_server_;
 void start_wesnothd() { ++start_calls; ++start_process_calls; throw game::mp_server_error{}; }
 bool play_multiplayer(mp_mode mode);
 void launch_mode(mp_mode mode);
};
namespace hotkey { enum command { HOTKEY_NULL, HOTKEY_QUIT_TO_DESKTOP, HOTKEY_QUIT_GAME }; }
namespace quit_confirmation { inline void quit_to_desktop() { ++desktop_quit_calls; } inline void quit_to_title() { ++menu_quit_calls; } }
static void execute_command(hotkey::command command) {
 using namespace hotkey;
 switch(command) {
''' + quit_cases + r'''
 default: break;
 }
}
static std::function<void()> quit_callback;
template<class T, class F> static void register_button(T&, const char*, hotkey::command, F cb) { quit_callback=cb; }
void title_screen::bind_quit() {
''' + quit_section + r'''
}
''' + title + r'''
void game_launcher::launch_mode(mp_mode mode) {
''' + local_block + r'''
}
bool game_launcher::play_multiplayer(mp_mode mode) {
''' + entry_guard + r'''
 try { ''' + host_block + r''' } catch(const game::mp_server_error&) { return false; }
 return true;
}
int main() {
#ifdef __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__
 using C=gui2::dialogs::mp_method_selection::choice; using R=gui2::retval;
 gui2::dialogs::mp_method_selection::answers={{R::OK,C::HOST},{R::CANCEL,C::JOIN}};
 title_screen screen; auto info_before_host=gui2::info.size(); screen.button_callback_multiplayer();
 check(screen.window.result==0,"Host explanation returns to selector without title result");
 check(gui2::info.size()==info_before_host+1 && gui2::info.back().find("cannot start a dedicated network server")!=string::npos,
       "Host displays capability explanation");
 check(screen.game_.server.empty(),"Host does not select localhost");
 check(gui2::dialogs::mp_host_game_prompt::calls==0,"Host skips desktop host warning");
 gui2::dialogs::mp_method_selection::answers={{R::OK,C::JOIN}};
 screen.button_callback_multiplayer();
 check(screen.window.result==title_screen::MP_CONNECT && screen.game_.server=="official.example",
       "Join retains built-in server route");
 gui2::dialogs::mp_method_selection::answers={{R::OK,C::CONNECT}};
 screen.button_callback_multiplayer();
 check(screen.window.result==title_screen::MP_CONNECT && screen.game_.server.empty(),
       "Connect retains manual server route");
 gui2::dialogs::mp_method_selection::answers={{R::OK,C::HOST},{R::OK,C::LOCAL}};
 screen.button_callback_multiplayer();
 check(screen.window.result==title_screen::MP_LOCAL,"Local selectable after Host explanation");
 screen.game_.server.clear(); game_launcher launcher;
 auto info_before_direct_host=gui2::info.size();
 bool host_result=launcher.play_multiplayer(game_launcher::mp_mode::HOST);
 check(!host_result,"direct Host returns without multiplayer launch");
 check(start_calls==0 && start_process_calls==0,"direct Host starts no server or process");
 check(preferences::server_search_calls==0,"direct Host opens no desktop server search");
 check(gui2::info.size()==info_before_direct_host+1 && gui2::info.back().find("cannot start a dedicated network server")!=string::npos,
       "direct Host displays the capability explanation");
 check(config_calls==0 && connect_calls==0,"direct Host performs no config or network entry");
 launcher.launch_mode(game_launcher::mp_mode::LOCAL);
 check(local_calls==1 && connect_calls==0,"actual Local branch starts local game once");
 screen.bind_quit(); auto info_before_title_quit=gui2::info.size(); quit_callback();
 check(desktop_quit_calls==0,"title Quit does not exit application");
 check(gui2::info.size()==info_before_title_quit+1 && gui2::info.back().find("How to Exit")!=string::npos,
       "title Quit explains how to exit");
 check(quit_widget.label=="How to Exit","iOS title Quit has information label");
 auto info_before_explicit_quit=gui2::info.size();
 execute_command(hotkey::HOTKEY_QUIT_TO_DESKTOP);
 check(desktop_quit_calls==0,"explicit desktop-exit command is informational on iOS");
 check(gui2::info.size()==info_before_explicit_quit+1 && gui2::info.back().find("How to Exit")!=string::npos,
       "explicit desktop-exit command shows information");
 execute_command(hotkey::HOTKEY_QUIT_GAME);
 check(menu_quit_calls==1,"Quit to Menu behavior remains intact");
#else
 title_screen screen;
 screen.bind_quit(); quit_callback();
 check(desktop_quit_calls==1,"desktop title Quit still exits application");
 check(gui2::info.empty(),"desktop title Quit does not show iOS guidance");
 check(quit_widget.label.empty(),"desktop Quit label remains unchanged");
 game_launcher launcher;
 check(!launcher.play_multiplayer(game_launcher::mp_mode::HOST),"desktop Host failure follows original fallback");
 check(start_calls==2 && start_process_calls==2 && preferences::server_search_calls==1,
       "desktop Host retries after server picker");
 execute_command(hotkey::HOTKEY_QUIT_TO_DESKTOP);
 check(desktop_quit_calls==2,"desktop explicit quit command still exits");
 execute_command(hotkey::HOTKEY_QUIT_GAME);
 check(menu_quit_calls==1,"desktop Quit to Menu remains separate");
#endif
 std::cout << "CHECKS " << checks << " FAILURES " << failures << "\n";
 return failures ? 1 : 0;
}
'''


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tree", type=pathlib.Path, default=ROOT / "candidate",
                        help="checkout root or src directory containing the source files")
    parser.add_argument("--baseline", action="store_true",
                        help="record pre-fix failures but return success")
    args = parser.parse_args()
    src = args.tree.resolve()
    if (src / "src").is_dir():
        src /= "src"
    compiler = os.environ.get("CXX", "c++")
    try:
        code = fixture(src)
    except (OSError, ValueError) as exc:
        print(f"SOURCE_EXTRACTION_FAILED {exc}")
        return 2
    with tempfile.TemporaryDirectory(prefix="ios-menu-") as tmp:
        source = pathlib.Path(tmp)/"fixture.cpp"
        source.write_text(code, encoding="utf-8")
        results = []
        for target, flags in (("iOS",["-D__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__=170000"]),
                              ("desktop",[])):
            binary = pathlib.Path(tmp)/(target+".exe")
            compiled = subprocess.run([compiler,"-std=c++17","-Werror=unused-variable",*flags,str(source),"-o",str(binary)],
                                      text=True,capture_output=True)
            if compiled.stdout: print(compiled.stdout,end="")
            if compiled.stderr: print(compiled.stderr,end="",file=sys.stderr)
            if compiled.returncode:
                print(f"{target.upper()}_COMPILE_FAILED exit={compiled.returncode}")
                return compiled.returncode
            print(f"{target.upper()}_COMPILE_OK extracted title callback, Host block, Local branch, Quit section and command cases")
            run = subprocess.run([str(binary)],text=True,capture_output=True)
            print(run.stdout,end="")
            if run.stderr: print(run.stderr,end="",file=sys.stderr)
            results.append(run.returncode)
        failed = any(results)
        if args.baseline:
            print(f"BASELINE_FAILURES_CAPTURED exits={results}")
            return 0 if failed else 1
        return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
