// SPDX-License-Identifier: GPL-2.0-or-later

#include "../../src/revival_lifecycle.hpp"
#include <cassert>

int main()
{
	revival_lifecycle::state s;
	revival_lifecycle::session_cursor c;
	assert(!c.observe(s.get(), true)); // arm; stale background is not served
	s.will_background();
	assert(c.observe(s.get(), true));
	s.will_background();
	assert(!c.observe(s.get(), true)); // coalesced/double
	s.foreground();
	assert(!c.observe(s.get(), true)); // invalidated
	s.will_background();
	assert(c.observe(s.get(), true)); // new cycle, without a foreground poll
	s.foreground();
	s.will_background();
	assert(c.observe(s.get(), true));
	assert(!c.observe(s.get(), true)); // once per generation
	s.foreground();
	s.will_background();
	assert(!c.observe(s.get(), false)); // ineligible generation is discarded
	assert(!c.observe(s.get(), true));
	s.foreground();
	assert(!c.observe(s.get(), true));
	s.will_background();
	assert(c.observe(s.get(), true));
	c.reset(); s.foreground(); assert(!c.observe(s.get(), true)); // reset + new session arms
	s.will_background();
	assert(c.observe(s.get(), true));
	revival_lifecycle::session_cursor fresh;
	assert(!fresh.observe(s.get(), true)); // stale event on new session
	s.foreground();
	assert(!fresh.observe(s.get(), true));
	s.will_background();
	assert(fresh.observe(s.get(), true));
}
