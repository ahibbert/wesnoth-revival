"""Check the production iOS field-to-window mapping and its call sites."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

SRC = Path(__file__).resolve().parents[2] / "src"


def ordered(source, *markers):
    pos = 0
    for text in markers:
        pos = source.index(text, pos) + len(text)


def check_routes():
    text = (SRC / "gui/widgets/text_box.cpp").read_text()
    tap = text.split("void text_box::signal_handler_left_button_down(", 1)[1].split(
        "void text_box::signal_handler_left_button_up(", 1)[0]
    ordered(tap, "keyboard_capture(this)", "set_text_input_rect(get_rectangle())",
            "SDL_StartTextInput()", "revival_keyboard_shown_ = true")
    for method in ("place", "set_origin"):
        code = text.split("void text_box::" + method + "(", 1)[1].split("\n}", 1)[0]
        ordered(code, "styled_widget::" + method, "if(revival_keyboard_shown_)",
                "set_text_input_rect(get_rectangle())")
    base = (SRC / "gui/widgets/text_box_base.cpp").read_text()
    ordered(base, "void text_box_base::handle_editing(", "set_text_input_rect(get_rectangle())",
            "#else", "SDL_SetTextInputRect(&rect)")
    chat = (SRC / "floating_textbox.cpp").read_text()
    ordered(chat, "void floating_textbox::update_location(", "box_->set_location(rect)",
            "set_text_input_rect(box_->location())")
    controller = (SRC / "play_controller.cpp").read_text()
    ordered(controller, "menu_handler_.set_gui(gui_.get())", "gui_->add_redraw_observer(",
            "field.active() && !gui::in_dialog()", "field.update_location(*gui_)")
    show = chat.split("void floating_textbox::show(", 1)[1].split("\n\t}", 1)[0]
    if show.count("SDL_StartTextInput()") != 1:
        raise ValueError("chat must start text input once")
    ordered(show, "update_location(gui)", "SDL_StartTextInput()")


# Record exactly what SDL receives. SDL's UIKit backend compares y+h in points
# with the keyboard top and moves the view up if the field would be obscured.
PROBE = r"""
#include <climits>
#include <iostream>
#include <vector>
struct point { int x, y; };
struct SDL_Rect { int x, y, w, h; };
using rect = SDL_Rect;
namespace video {
    point size{1024,540};
    rect area{6,3,768,405};
    point game_canvas_size() { return size; }
    rect input_area() { return area; }
}
std::vector<rect> sent;
void SDL_SetTextInputRect(const rect* value) { sent.push_back(*value); }
#include "revival_keyboard.hpp"

int main() {
    int failures = 0;
    auto test = [&](rect field, rect expected) {
        sent.clear();
        revival_keyboard::set_text_input_rect(field);
        if(expected.w == 0) { failures += !sent.empty(); return; }
        if(sent.size() != 1) { ++failures; return; }
        const auto r = sent.front();
        if(r.x != expected.x || r.y != expected.y || r.w != expected.w || r.h != expected.h)
            ++failures;
    };
    test({100,480,400,44}, {81,363,300,33});
    test({66,350,400,44}, {55,265,301,34});
    test({100,510,690,28}, {81,385,518,22});
    test({-10,-5,30,11}, {6,3,15,5});
    test({1023,539,INT_MAX,INT_MAX}, {773,407,1,1});
    test({1040,0,5,10}, {});
    test({12,12,0,20}, {});
    video::size = {100,100};
    video::area = {9,7,125,160};
    test({1,1,2,2}, {10,8,3,4});
    video::size.y = 0;
    test({0,0,1,1}, {});
    video::size = {INT_MAX,INT_MAX};
    video::area = {0,0,INT_MAX,INT_MAX};
    test({INT_MAX-5,INT_MAX-10,10,20}, {INT_MAX-5,INT_MAX-10,5,10});
    if(failures) std::cerr << failures << " keyboard geometry failures\n";
    return failures != 0;
}
"""


def main():
    check_routes()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        # Use the original header with test-only video and SDL declarations.
        shutil.copyfile(SRC / "revival_keyboard.hpp", work / "revival_keyboard.hpp")
        (work / "video.hpp").touch()
        (work / "SDL2").mkdir()
        (work / "SDL2/SDL.h").touch()
        (work / "TargetConditionals.h").write_text("#undef TARGET_OS_IPHONE\n#define TARGET_OS_IPHONE 1\n")
        (work / "probe.cpp").write_text(PROBE)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O2",
                        "-UTARGET_OS_IPHONE", "-DTARGET_OS_IPHONE=1", "-I.",
                        "probe.cpp", "-o", "probe"], cwd=work, check=True)
        subprocess.run([work / "probe"], cwd=work, check=True)
    print("PASS field, chat and composition routes and 10 keyboard geometry cases")


if __name__ == "__main__":
    main()
