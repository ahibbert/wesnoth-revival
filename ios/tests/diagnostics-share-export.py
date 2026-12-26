#!/usr/bin/env python3
"""Source-contract checks for the Wesnoth diagnostics trace/export path."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def read(path):
    return (ROOT / path).read_text(encoding="utf-8")

trace_h = read("src/revival_trace.hpp")
trace_cpp = read("src/revival_trace.cpp")
ios = read("src/revival_ios.cpp")
theme = read("src/theme.cpp")
window = read("src/gui/widgets/window.cpp")
dispatcher = read("src/gui/core/event/dispatcher.cpp")
native = read("src/revival_open_ios.mm")
header = read("src/revival_ios.hpp")
about = read("data/gui/window/game_version.cfg")
callback = read("src/gui/dialogs/game_version_dialog.cpp")
assert trace_h and "wesnoth-revival-trace.log" in trace_cpp
assert "filesystem::get_logs_dir()" in trace_cpp and "512 * 1024" in trace_cpp
assert "TRACE SESSION START" in trace_cpp and "game_config::wesnoth_version.str()" in trace_cpp and "game_config::revision" in trace_cpp
for marker in ("SDL_FINGERDOWN", "SDL_FINGERUP", "SDL_FINGERMOTION", "milliseconds(150)", "SDL_MOUSEBUTTONDOWN", "SDL_MOUSEBUTTONUP", "SDL_WINDOWEVENT_RESIZED", "SDL_WINDOWEVENT_SIZE_CHANGED", "SDL_APP_DIDENTERFOREGROUND", "SDL_APP_WILLENTERBACKGROUND"):
    assert marker in ios, marker
assert "install_trace_watch" in ios and "SDL_AddEventWatch(trace_event_watch" in ios
assert 'revival_trace::log(theme_diagnostic.str())' in theme and 'revival_trace::log(rect_diagnostic.str())' in theme
assert 'resolved_rect("top-panel")' in theme and 'resolved_rect("sidebar-panel")' in theme
assert 'revival_trace::log("dialog open " + id())' in window and 'dialog close " + id()' in window
assert 'event == LEFT_BUTTON_DOWN' in dispatcher and 'widget activate " + target.id()' in dispatcher
assert "bool share_diagnostics();" in header and "UIActivityViewController" in native
assert "wesnoth-revival-trace.old.log" in native and 'TRACE SHARE EXPORT' in native
assert 'id = "share_diagnostics"' in about and 'label = _ "Share diagnostics"' in about
assert 'find_widget<button>(&window, "share_diagnostics"' in callback and 'revival_ios::share_diagnostics()' in callback
assert "revival_trace.cpp" in read("source_lists/wesnoth")
print("PASS diagnostics trace and share source contract")
