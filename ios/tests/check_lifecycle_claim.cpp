// SPDX-License-Identifier: GPL-2.0-or-later
// Simulate the watch changing the lifecycle after the controller polls, before capture.
#include "revival_lifecycle.hpp"
#include <iostream>
using namespace revival_lifecycle;
int main()
{
    state lifecycle;
    session_cursor cursor;
    unsigned failures = 0;
    auto check = [&](bool ok, const char* label) {
        if(!ok) {
            std::cout << "FAIL " << label << "\n";
            ++failures;
        }
    };
    auto consume = [&](snapshot candidate) {
        return cursor.observe(candidate, true) && lifecycle.is_current_background(candidate);
    };
    check(!consume(lifecycle.get()), "initial arm");
    lifecycle.will_background();
    const auto first = lifecycle.get();
    lifecycle.foreground();
    check(!consume(first), "foreground cancels copied request before capture");
    lifecycle.will_background();
    const auto superseded = lifecycle.get();
    lifecycle.foreground();
    lifecycle.will_background();
    check(!consume(superseded), "newer interruption supersedes copied request");
    check(consume(lifecycle.get()), "fresh interruption serviceable");
    check(!consume(lifecycle.get()), "claimed only once");
    std::cout << "copied request checks: " << failures << " failures\n";
    return failures ? 1 : 0;
}
