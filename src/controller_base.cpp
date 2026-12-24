/*
	Copyright (C) 2003 - 2024
	by Joerg Hinrichs <joerg.hinrichs@alice-dsl.de>
	Copyright (C) 2003 by David White <dave@whitevine.net>
	Part of the Battle for Wesnoth Project https://www.wesnoth.org/

	This program is free software; you can redistribute it and/or modify
	it under the terms of the GNU General Public License as published by
	the Free Software Foundation; either version 2 of the License, or
	(at your option) any later version.
	This program is distributed in the hope that it will be useful,
	but WITHOUT ANY WARRANTY.

	See the COPYING file for more details.
*/

#include "controller_base.hpp"

#include "display.hpp"
#include "events.hpp"
#include "game_config_manager.hpp"
#include "hotkey/command_executor.hpp"
#include "log.hpp"
#include "map/map.hpp"
#include "mouse_handler_base.hpp"
#include "preferences/game.hpp"
#include "scripting/plugins/context.hpp"
#include "show_dialog.hpp" //gui::in_dialog
#include "gui/core/event/handler.hpp" // gui2::is_in_dialog
#include "soundsource.hpp"
#include "gui/core/timer.hpp"
#include "sdl/input.hpp" // get_mouse_state
#include "video.hpp"

#include <cmath>
#include <cstdlib>

static lg::log_domain log_display("display");
#define ERR_DP LOG_STREAM(err, log_display)

static const int long_touch_duration_ms = 800;

// Normalized finger-distance change (SDL_MultiGestureEvent::dDist units)
// that must accumulate before the pinch gesture steps the map zoom once.
static const double pinch_zoom_step_distance = 0.03;

#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
static bool staged_touch_exceeds_drag_threshold(int dx, int dy, int threshold)
{
	const std::int64_t distance_squared = static_cast<std::int64_t>(dx) * dx
		+ static_cast<std::int64_t>(dy) * dy;
	const std::int64_t threshold_squared = static_cast<std::int64_t>(threshold) * threshold;
	return distance_squared > threshold_squared;
}

static Uint32 staged_touch_release_elapsed(const SDL_MouseButtonEvent& down,
		const SDL_MouseButtonEvent& up, Uint32 down_tick)
{
	return down.timestamp != 0 && up.timestamp != 0
		? static_cast<Uint32>(up.timestamp - down.timestamp)
		: static_cast<Uint32>(SDL_GetTicks() - down_tick);
}
#endif

controller_base::controller_base()
	: game_config_(game_config_manager::get()->game_config())
	, key_()
	, scrolling_(false)
	, scroll_up_(false)
	, scroll_down_(false)
	, scroll_left_(false)
	, scroll_right_(false)
	, last_scroll_tick_(0)
	, scroll_carry_x_(0.0)
	, scroll_carry_y_(0.0)
	, key_release_listener_(*this)
	, last_mouse_is_touch_(false)
	, long_touch_timer_(0)
	, pinch_zoom_remainder_(0.0)
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
	, suppress_touch_tail_(false)
	, staged_touch_timer_(0)
#endif
{
}

controller_base::~controller_base()
{
	if(long_touch_timer_ != 0) {
		gui2::remove_timer(long_touch_timer_);
		long_touch_timer_ = 0;
	}
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
	if(staged_touch_timer_ != 0) {
		gui2::remove_timer(staged_touch_timer_);
		staged_touch_timer_ = 0;
	}
#endif
}

void controller_base::long_touch_callback(int x, int y)
{
	if(long_touch_timer_ != 0 && !get_mouse_handler_base().dragging_started()) {
		int x_now;
		int y_now;
		uint32_t mouse_state = sdl::get_mouse_state(&x_now, &y_now);

#ifdef MOUSE_TOUCH_EMULATION
		if(mouse_state & SDL_BUTTON(SDL_BUTTON_RIGHT)) {
			// Monkey-patch touch controls again to make them look like left button.
			mouse_state = SDL_BUTTON(SDL_BUTTON_LEFT);
		}
#endif

		// Workaround for double-menu b/c of slow events processing, or I don't know.
		int dx = x - x_now;
		int dy = y - y_now;
		int threshold = get_mouse_handler_base().drag_threshold();
		bool yes_actually_dragging = dx * dx + dy * dy >= threshold * threshold;

		if(!yes_actually_dragging
		   && (mouse_state & SDL_BUTTON(SDL_BUTTON_LEFT)) != 0
		   && get_display().map_area().contains(x_now, y_now))
		{
			const theme::menu* const m = get_mouse_handler_base().gui().get_theme().context_menu();
			if(m != nullptr) {
				show_menu(get_display().get_theme().context_menu()->items(), x_now, y_now, true, get_display());
			}
		}
	}

	long_touch_timer_ = 0;
}

#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
void controller_base::clear_staged_touch_sequence()
{
	staged_touch_ = {};
	suppress_touch_tail_ = false;
}

void controller_base::clear_staged_touch_pair()
{
	previous_touch_tap_ = {};
}

void controller_base::cancel_staged_touch_sequence(bool suppress_tail)
{
	clear_staged_touch_pair();
	if(staged_touch_.token != 0 && !staged_touch_.command_dispatched) {
		get_mouse_handler_base().cancel_staged_touch(staged_touch_.token);
	}
	if(staged_touch_timer_ != 0) {
		gui2::remove_timer(staged_touch_timer_);
		staged_touch_timer_ = 0;
	}
	staged_touch_.active = false;
	staged_touch_.canceled = true;
	staged_touch_.token = 0;
	suppress_touch_tail_ = suppress_tail;
}

void controller_base::complete_staged_touch_tap(std::uint64_t token, const SDL_MouseButtonEvent& release)
{
	auto& mouse = get_mouse_handler_base();
	const SDL_MouseButtonEvent down = staged_touch_.down;
	const Uint32 down_tick = down.timestamp != 0 ? down.timestamp : staged_touch_.down_tick;
	const bool committed = mouse.commit_staged_touch_press(token, down, is_browsing());
	if(staged_touch_.token != token) {
		return;
	}
	if(!committed || !mouse.staged_touch_press_is_owned(token)
		|| !mouse.staged_touch_intent_matches(token, release.x, release.y)) {
		mouse.cancel_staged_touch(token);
		if(staged_touch_.token == token) {
			clear_staged_touch_pair();
			staged_touch_.active = false;
			staged_touch_.token = 0;
		}
		return;
	}

	SDL_Event down_event {};
	down_event.type = SDL_MOUSEBUTTONDOWN;
	down_event.button = down;
	staged_touch_.command_dispatched = true;
	hotkey::mbutton_event(down_event, get_hotkey_command_executor());
	const bool press_still_owned = mouse.staged_touch_press_is_owned(token);
	const bool finished = press_still_owned
		&& mouse.finish_staged_touch(token, release, is_browsing(), false);
	if(press_still_owned && !finished) {
		mouse.cancel_staged_touch(token);
	}
	if(staged_touch_.token != token) {
		return;
	}
	if(!finished) {
		clear_staged_touch_pair();
		staged_touch_.active = false;
		staged_touch_.token = 0;
		return;
	}

	// finish_staged_touch retired the handler token before Lua-up/left-up callbacks.
	staged_touch_.token = 0;
	staged_touch_.active = false;
	const bool move_confirm = mouse.double_click_was_touch_confirm(release.x, release.y);
	if(staged_touch_.token != 0) {
		return;
	}
	if(move_confirm) {
		clear_staged_touch_pair();
		return;
	}

#ifdef __IPHONEOS__
	constexpr int double_click_max_move = 15;
#else
	constexpr int double_click_max_move = 3;
#endif
	const Uint32 elapsed = down_tick - previous_touch_tap_.tick;
	const bool is_double_tap = previous_touch_tap_.valid && elapsed < 500
		&& std::abs(down.x - previous_touch_tap_.x) < double_click_max_move
		&& std::abs(down.y - previous_touch_tap_.y) < double_click_max_move;
	if(!is_double_tap) {
		previous_touch_tap_ = {down_tick, down.x, down.y, true};
		return;
	}

	clear_staged_touch_pair();
	const theme::menu* const context_menu = mouse.gui().get_theme().context_menu();
	if(context_menu != nullptr) {
		show_menu(context_menu->items(), release.x, release.y, true, get_display());
	}
}

void controller_base::staged_touch_long_press(
		std::uint64_t token, int x, int y, bool validated_release)
{
	if(!staged_touch_.active || staged_touch_.token != token || staged_touch_.canceled) {
		return;
	}
	staged_touch_timer_ = 0;
	if(staged_touch_.multiple_contacts || staged_touch_.drag_excursion || !staged_touch_.finger_seen
		|| gui::in_dialog() || gui2::is_in_dialog()) {
		return;
	}
	if(!validated_release) {
		SDL_Event queued_release {};
		if(SDL_PeepEvents(&queued_release, 1, SDL_PEEKEVENT, SDL_MOUSEBUTTONUP, SDL_MOUSEBUTTONUP) > 0
			&& queued_release.button.which == SDL_TOUCH_MOUSEID
			&& queued_release.button.button == SDL_BUTTON_LEFT) {
			const Uint32 elapsed = staged_touch_release_elapsed(staged_touch_.down,
				queued_release.button, staged_touch_.down_tick);
			const int dx = queued_release.button.x - staged_touch_.down.x;
			const int dy = queued_release.button.y - staged_touch_.down.y;
			if(elapsed < long_touch_duration_ms
				|| staged_touch_exceeds_drag_threshold(dx, dy, get_mouse_handler_base().drag_threshold())) {
				return;
			}
		} else if(static_cast<Uint32>(SDL_GetTicks() - staged_touch_.down_tick) < long_touch_duration_ms) {
			return;
		}
	}
	auto& mouse = get_mouse_handler_base();
	if(!mouse.staged_touch_intent_matches(token, x, y)) {
		cancel_staged_touch_sequence(true);
		return;
	}
	const theme::menu* const context_menu = mouse.gui().get_theme().context_menu();
	if(context_menu == nullptr) {
		cancel_staged_touch_sequence(true);
		return;
	}
	// Retire before opening a modal: nested event pumping must not show it twice.
	cancel_staged_touch_sequence(true);
	show_menu(context_menu->items(), x, y, true, get_display());
}
#endif

void controller_base::handle_pinch_gesture(const SDL_MultiGestureEvent& gesture)
{
	if(gesture.numFingers != 2) {
		pinch_zoom_remainder_ = 0.0;
		return;
	}

	// SDL's renderer event watch already normalizes finger coordinates to the
	// viewport. Reject its clamped endpoints, then scale once into the canvas.
	const point win = video::window_size();
	const point canvas = video::game_canvas_size();
	const rect input = video::input_area();
	const rect map = get_display().map_area();
	if(win.x <= 0 || win.y <= 0 || canvas.x <= 0 || canvas.y <= 0 || input.w <= 0 || input.h <= 0 || map.w <= 0 || map.h <= 0
		|| !std::isfinite(gesture.x) || !std::isfinite(gesture.y) || !std::isfinite(gesture.dDist)
		|| gesture.x <= 0.0f || gesture.x >= 1.0f || gesture.y <= 0.0f || gesture.y >= 1.0f) {
		pinch_zoom_remainder_ = 0.0;
		return;
	}
	const double logical_x = static_cast<double>(gesture.x) * canvas.x;
	const double logical_y = static_cast<double>(gesture.y) * canvas.y;
	if(logical_x < map.x || logical_x >= static_cast<double>(map.x) + map.w
		|| logical_y < map.y || logical_y >= static_cast<double>(map.y) + map.h) {
		pinch_zoom_remainder_ = 0.0;
		return;
	}

	pinch_zoom_remainder_ += gesture.dDist;
	while(pinch_zoom_remainder_ >= pinch_zoom_step_distance) {
		pinch_zoom_remainder_ -= pinch_zoom_step_distance;
		get_display().set_zoom(true);
	}
	while(pinch_zoom_remainder_ <= -pinch_zoom_step_distance) {
		pinch_zoom_remainder_ += pinch_zoom_step_distance;
		get_display().set_zoom(false);
	}
}

void controller_base::handle_window_event(const SDL_Event& event)
{
	if(event.type == SDL_WINDOWEVENT) {
		switch(event.window.event) {
		case SDL_WINDOWEVENT_FOCUS_LOST:
		case SDL_WINDOWEVENT_FOCUS_GAINED:
		case SDL_WINDOWEVENT_RESIZED:
		case SDL_WINDOWEVENT_SIZE_CHANGED:
			pinch_zoom_remainder_ = 0.0;
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
			cancel_staged_touch_sequence(true);
#endif
			break;
		default:
			break;
		}
	}
	events::sdl_handler::handle_window_event(event);
}

void controller_base::handle_event(const SDL_Event& event)
{
	if(gui::in_dialog()) {
		pinch_zoom_remainder_ = 0.0;
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		cancel_staged_touch_sequence(true);
#endif
		return;
	}

	events::mouse_handler_base& mh_base = get_mouse_handler_base();

	SDL_Event new_event = {};

	switch(event.type) {
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
	case SDL_APP_WILLENTERBACKGROUND:
		cancel_staged_touch_sequence(true);
		break;
#endif
	case SDL_TEXTINPUT:
		if(have_keyboard_focus()) {
			hotkey::key_event(event, get_hotkey_command_executor());
		}
		break;

	case SDL_TEXTEDITING:
		if(have_keyboard_focus()) {
			SDL_Event evt = event;
			evt.type = SDL_TEXTINPUT;
			hotkey::key_event(evt, get_hotkey_command_executor());
			SDL_StopTextInput();
			SDL_StartTextInput();
		}
		break;

	case SDL_KEYDOWN:
		// Detect key press events, unless there something that has keyboard focus
		// in which case the key press events should go only to it.
		if(have_keyboard_focus()) {
			if(event.key.keysym.sym == SDLK_ESCAPE) {
				get_hotkey_command_executor()->execute_quit_command();
				break;
			}

			process_keydown_event(event);
			hotkey::key_event(event, get_hotkey_command_executor());
			process_keyup_event(event);
		} else {
			process_focus_keydown_event(event);
		}
		break;

	case SDL_KEYUP:
		process_keyup_event(event);
		hotkey::key_event(event, get_hotkey_command_executor());
		break;

	case SDL_JOYBUTTONDOWN:
		hotkey::jbutton_event(event, get_hotkey_command_executor());
		break;

	case SDL_JOYHATMOTION:
		hotkey::jhat_event(event, get_hotkey_command_executor());
		break;

	case SDL_MOUSEMOTION:
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(event.motion.which == SDL_TOUCH_MOUSEID && mh_base.supports_staged_touch_intent()
			&& (staged_touch_.active || suppress_touch_tail_)) {
			break;
		}
#endif
		// Ignore old mouse motion events in the event queue
		if(SDL_PeepEvents(&new_event, 1, SDL_GETEVENT, SDL_MOUSEMOTION, SDL_MOUSEMOTION) > 0) {
			while(SDL_PeepEvents(&new_event, 1, SDL_GETEVENT, SDL_MOUSEMOTION, SDL_MOUSEMOTION) > 0) {
			};
			if(new_event.motion.which != SDL_TOUCH_MOUSEID) {
				mh_base.mouse_motion_event(new_event.motion, is_browsing());
			}
		} else {
			if(new_event.motion.which != SDL_TOUCH_MOUSEID) {
				mh_base.mouse_motion_event(event.motion, is_browsing());
			}
		}
		break;

	case SDL_FINGERMOTION:
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(staged_touch_.active) {
			if(!staged_touch_.finger_seen || event.tfinger.touchId != staged_touch_.touch_id
				|| event.tfinger.fingerId != staged_touch_.finger_id) {
				cancel_staged_touch_sequence(true);
				break;
			}
			const point canvas = video::game_canvas_size();
			if(canvas.x <= 0 || canvas.y <= 0 || !std::isfinite(event.tfinger.x) || !std::isfinite(event.tfinger.y)
				|| event.tfinger.x < 0.0f || event.tfinger.x > 1.0f
				|| event.tfinger.y < 0.0f || event.tfinger.y > 1.0f) {
				cancel_staged_touch_sequence(true);
				break;
			}
			const int x = static_cast<int>(std::lround(static_cast<double>(event.tfinger.x) * canvas.x));
			const int y = static_cast<int>(std::lround(static_cast<double>(event.tfinger.y) * canvas.y));
			const int dx = x - staged_touch_.down.x;
			const int dy = y - staged_touch_.down.y;
			const int threshold = mh_base.drag_threshold();
			if(staged_touch_exceeds_drag_threshold(dx, dy, threshold)) {
				staged_touch_.drag_excursion = true;
			}
			// Do not coalesce staged finger motion: the handler needs each sample
			// to retain pan behavior, while drag_excursion remains latched here.
			mh_base.touch_motion(x, y, is_browsing());
			break;
		}
		if(suppress_touch_tail_) {
			break;
		}
#endif
		if(SDL_PeepEvents(&new_event, 1, SDL_GETEVENT, SDL_FINGERMOTION, SDL_FINGERMOTION) > 0) {
			while(SDL_PeepEvents(&new_event, 1, SDL_GETEVENT, SDL_FINGERMOTION, SDL_FINGERMOTION) > 0) {
			};
			mh_base.touch_motion_event(new_event.tfinger, is_browsing());
		} else {
			mh_base.touch_motion_event(event.tfinger, is_browsing());
		}
		break;

	case SDL_MOUSEBUTTONDOWN:
		last_mouse_is_touch_ = event.button.which == SDL_TOUCH_MOUSEID;
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(last_mouse_is_touch_ && event.button.button == SDL_BUTTON_LEFT
			&& mh_base.supports_staged_touch_intent()
			&& !gui::in_dialog() && !gui2::is_in_dialog()) {
			if(staged_touch_.active || suppress_touch_tail_) {
				cancel_staged_touch_sequence(false);
			}
			clear_staged_touch_sequence();
			const std::uint64_t token = mh_base.begin_staged_touch_intent(event.button.x, event.button.y);
			if(token != 0) {
				staged_touch_.down = event.button;
				staged_touch_.token = token;
				staged_touch_.down_tick = SDL_GetTicks();
				staged_touch_.active = true;
				staged_touch_timer_ = gui2::add_timer(long_touch_duration_ms,
					std::bind(&controller_base::staged_touch_long_press, this, token,
						event.button.x, event.button.y, false));
				break;
			}
		}
		if(mh_base.supports_staged_touch_intent()) {
			clear_staged_touch_pair();
		}
#endif

		if(last_mouse_is_touch_ && long_touch_timer_ == 0) {
			long_touch_timer_ = gui2::add_timer(
					long_touch_duration_ms,
					std::bind(&controller_base::long_touch_callback, this, event.button.x, event.button.y));
		}

		mh_base.mouse_press(event.button, is_browsing());
		hotkey::mbutton_event(event, get_hotkey_command_executor());
		break;

	case SDL_FINGERDOWN:
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(staged_touch_.active) {
			if(!staged_touch_.finger_seen) {
				staged_touch_.touch_id = event.tfinger.touchId;
				staged_touch_.finger_id = event.tfinger.fingerId;
				staged_touch_.finger_seen = true;
			} else {
				staged_touch_.multiple_contacts = true;
				cancel_staged_touch_sequence(true);
			}
			pinch_zoom_remainder_ = 0.0;
			break;
		}
		if(suppress_touch_tail_) {
			pinch_zoom_remainder_ = 0.0;
			break;
		}
#endif
		// handled by mouse case
		pinch_zoom_remainder_ = 0.0;
		break;

	case SDL_MOUSEBUTTONUP:
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(event.button.which == SDL_TOUCH_MOUSEID && event.button.button == SDL_BUTTON_LEFT
			&& (staged_touch_.active || suppress_touch_tail_)) {
			if(staged_touch_.active) {
				const std::uint64_t token = staged_touch_.token;
				const Uint32 elapsed = staged_touch_release_elapsed(staged_touch_.down,
					event.button, staged_touch_.down_tick);
				const int release_dx = event.button.x - staged_touch_.down.x;
				const int release_dy = event.button.y - staged_touch_.down.y;
				if(staged_touch_exceeds_drag_threshold(release_dx, release_dy, mh_base.drag_threshold())) {
					staged_touch_.drag_excursion = true;
				}
				if(staged_touch_timer_ != 0) {
					gui2::remove_timer(staged_touch_timer_);
					staged_touch_timer_ = 0;
				}
				const bool same_tap = staged_touch_.finger_seen && !staged_touch_.multiple_contacts
					&& !staged_touch_.drag_excursion && elapsed < long_touch_duration_ms
					&& !gui::in_dialog() && !gui2::is_in_dialog()
					&& mh_base.staged_touch_intent_matches(token, event.button.x, event.button.y);
				const bool intentional_drag = staged_touch_.finger_seen && !staged_touch_.multiple_contacts
					&& staged_touch_.drag_excursion && !gui::in_dialog() && !gui2::is_in_dialog()
					&& mh_base.staged_touch_intent_can_drag(token, event.button.x, event.button.y);
				if(elapsed >= long_touch_duration_ms && staged_touch_.finger_seen
					&& !staged_touch_.multiple_contacts && !staged_touch_.drag_excursion) {
					staged_touch_long_press(token, staged_touch_.down.x, staged_touch_.down.y, true);
				} else if(same_tap) {
					staged_touch_.active = false;
					suppress_touch_tail_ = true;
					complete_staged_touch_tap(token, event.button);
				} else if(intentional_drag) {
					clear_staged_touch_pair();
					staged_touch_.active = false;
					suppress_touch_tail_ = true;
					const bool finished = mh_base.finish_staged_touch(token, event.button, is_browsing(), true);
					if(staged_touch_.token != token) {
						break;
					}
					if(finished) {
						staged_touch_.token = 0;
					} else {
						mh_base.cancel_staged_touch(token);
						staged_touch_.token = 0;
					}
				} else {
					clear_staged_touch_pair();
					mh_base.cancel_staged_touch(token);
					staged_touch_.active = false;
					staged_touch_.token = 0;
					suppress_touch_tail_ = true;
				}
			}
			break;
		}
#endif
		if(long_touch_timer_ != 0) {
			gui2::remove_timer(long_touch_timer_);
			long_touch_timer_ = 0;
		}

		last_mouse_is_touch_ = event.button.which == SDL_TOUCH_MOUSEID;

		mh_base.mouse_press(event.button, is_browsing());
		if(mh_base.get_show_menu()) {
			show_menu(get_display().get_theme().context_menu()->items(), event.button.x, event.button.y, true,
					get_display());
		}
		break;
	case DOUBLE_CLICK_EVENT:
		{
			int x = static_cast<int>(reinterpret_cast<std::intptr_t>(event.user.data1));
			int y = static_cast<int>(reinterpret_cast<std::intptr_t>(event.user.data2));
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
			if(event.user.code == static_cast<int>(SDL_TOUCH_MOUSEID)
				&& mh_base.supports_staged_touch_intent() && get_display().map_area().contains(x, y)) {
				break;
			}
#endif
			if(event.user.code == static_cast<int>(SDL_TOUCH_MOUSEID)
			   && !get_mouse_handler_base().double_click_was_touch_confirm(x, y)
			   // TODO: Move to right_click_show_menu?
			   && get_display().map_area().contains(x, y)
			   // TODO: This chain repeats in several places, move to a method.
			   && get_display().get_theme().context_menu() != nullptr) {
				show_menu(get_display().get_theme().context_menu()->items(),
						  x,
						  y,
						  true,
						  get_display());
			}
		}
		break;

	case SDL_FINGERUP:
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(staged_touch_.active) {
			// SDL emits the synthesized mouse-up before the primary FINGERUP.
			// Seeing it first means the sequence was interrupted or stale.
			cancel_staged_touch_sequence(true);
			pinch_zoom_remainder_ = 0.0;
			break;
		}
		if(suppress_touch_tail_) {
			if(staged_touch_.command_dispatched && staged_touch_.token != 0) {
				pinch_zoom_remainder_ = 0.0;
				break;
			}
			clear_staged_touch_sequence();
			pinch_zoom_remainder_ = 0.0;
			break;
		}
#endif
		// handled by mouse case
		pinch_zoom_remainder_ = 0.0;
		break;

	case SDL_MOUSEWHEEL:
		// Right and down are positive in Wesnoth's map.
		// Right and up are positive in SDL_MouseWheelEvent on all platforms:
		//     https://wiki.libsdl.org/SDL2/SDL_MouseWheelEvent
#if defined(_WIN32) || defined(__APPLE__)
		mh_base.mouse_wheel(event.wheel.x, -event.wheel.y, is_browsing());
#else
		// Except right is wrongly negative on X11 in SDL < 2.0.18:
		//     https://github.com/libsdl-org/SDL/pull/4700
		//     https://github.com/libsdl-org/SDL/commit/515b7e9
		// and on Wayland in SDL < 2.0.20:
		//     https://github.com/libsdl-org/SDL/commit/3e1b3bc
		// Fixes issues #3362 and #7404, which are a regression caused by pull #2481 that fixed issue #2218.
		{
			static int xmul = 0;
			if(xmul == 0) {
				xmul = 1;
				const char* video_driver = SDL_GetCurrentVideoDriver();
				SDL_version ver;
				SDL_GetVersion(&ver);
				if(video_driver != nullptr && ver.major <= 2 && ver.minor <= 0) {
					if(std::strcmp(video_driver, "x11") == 0 && ver.patch < 18) {
						xmul = -1;
					} else if(std::strcmp(video_driver, "wayland") == 0 && ver.patch < 20) {
						xmul = -1;
					}
				}
			}
			mh_base.mouse_wheel(xmul * event.wheel.x, -event.wheel.y, is_browsing());
		}
#endif
		break;

	case TIMER_EVENT:
		gui2::execute_timer(reinterpret_cast<size_t>(event.user.data1));
		break;

	case SDL_MULTIGESTURE:
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		if(staged_touch_.active) {
			cancel_staged_touch_sequence(true);
		}
#endif
		handle_pinch_gesture(event.mgesture);
		break;

	default:
		break;
	}
}

void controller_base::process(events::pump_info&)
{
	if(gui2::is_in_dialog()) {
		pinch_zoom_remainder_ = 0.0;
#if defined(__IPHONEOS__) || defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
		cancel_staged_touch_sequence(true);
#endif
		return;
	}

	hotkey::run_events(get_hotkey_command_executor());
}

void controller_base::keyup_listener::handle_event(const SDL_Event& event)
{
	if(event.type == SDL_KEYUP) {
		hotkey::keyup_event(event, controller_.get_hotkey_command_executor());
	}
}

bool controller_base::have_keyboard_focus()
{
	return true;
}

bool controller_base::handle_scroll(int mousex, int mousey, int mouse_flags)
{
	const bool mouse_in_window =
		video::window_has_mouse_focus()
		|| preferences::get("scroll_when_mouse_outside", true);

	int scroll_speed = preferences::scroll_speed();
	double dx = 0.0, dy = 0.0;

	int scroll_threshold = preferences::mouse_scroll_enabled()
		? preferences::mouse_scroll_threshold()
		: 0;

	for(const theme::menu& m : get_display().get_theme().menus()) {
		if(m.get_location().contains(mousex, mousey)) {
			scroll_threshold = 0;
		}
	}

	// Scale scroll distance according to time passed
	uint32_t tick_now = SDL_GetTicks();
	// If we weren't previously scrolling, start small.
	int dt = 1;
	if (scrolling_) {
		dt = tick_now - last_scroll_tick_;
	}
	// scroll_speed is in percent. Ticks are in milliseconds.
	// Let's assume the maximum speed (100) moves 50 hexes per second,
	// i.e. 3600 pixels per 1000 ticks.
	double scroll_amount = double(dt) * 0.036 * double(scroll_speed);
	last_scroll_tick_ = tick_now;

	// Apply keyboard scrolling
	dy -= scroll_up_    * scroll_amount;
	dy += scroll_down_  * scroll_amount;
	dx -= scroll_left_  * scroll_amount;
	dx += scroll_right_ * scroll_amount;

	// Scroll if mouse is placed near the edge of the screen
	if(mouse_in_window) {
		if(mousey < scroll_threshold) {
			dy -= scroll_amount;
		}

		if(mousey > video::game_canvas_size().y - scroll_threshold) {
			dy += scroll_amount;
		}

		if(mousex < scroll_threshold) {
			dx -= scroll_amount;
		}

		if(mousex > video::game_canvas_size().x - scroll_threshold) {
			dx += scroll_amount;
		}
	}

	events::mouse_handler_base& mh_base = get_mouse_handler_base();

	// Scroll with middle-mouse if enabled
	if((mouse_flags & SDL_BUTTON_MMASK) != 0 && preferences::middle_click_scrolls()) {
		const SDL_Point original_loc = mh_base.get_scroll_start();

		if(mh_base.scroll_started()) {
			if(get_display().map_outside_area().contains(mousex, mousey)
				&& mh_base.scroll_started())
			{
				// Scroll speed is proportional from the distance from the first
				// middle click and scrolling speed preference.
				const double speed = 0.01 * scroll_amount;
				const double snap_dist = 16; // Snap to horizontal/vertical scrolling
				const double x_diff = (mousex - original_loc.x);
				const double y_diff = (mousey - original_loc.y);

				if(std::fabs(x_diff) > snap_dist || std::fabs(y_diff) <= snap_dist) {
					dx += speed * x_diff;
				}

				if(std::fabs(y_diff) > snap_dist || std::fabs(x_diff) <= snap_dist) {
					dy += speed * y_diff;
				}
			}
		} else { // Event may fire mouse down out of order with respect to initial click
			mh_base.set_scroll_start(mousex, mousey);
		}
	}

	// If nothing is scrolling, just return.
	if (!dx && !dy) {
		return false;
	}

	// If we are continuing a scroll, carry over any subpixel movement.
	if (scrolling_) {
		dx += scroll_carry_x_;
		dy += scroll_carry_y_;
	}
	int dx_int = int(dx);
	int dy_int = int(dy);
	scroll_carry_x_ = dx - double(dx_int);
	scroll_carry_y_ = dy - double(dy_int);

	// Scroll the display
	get_display().scroll(dx_int, dy_int);

	// Even if the integer parts are both zero, we are still scrolling.
	// The subpixel amounts will add up.
	return true;
}

void controller_base::play_slice(bool is_delay_enabled)
{
	CKey key;

	if(plugins_context* l = get_plugins_context()) {
		l->play_slice();
	}

	events::pump();
	events::raise_process_event();
	events::draw();

	// Update sound sources before scrolling
	if(soundsource::manager* l = get_soundsource_man()) {
		l->update();
	}

	const theme::menu* const m = get_display().menu_pressed();
	if(m != nullptr) {
		const rect& menu_loc = m->location(video::game_canvas());
		show_menu(m->items(), menu_loc.x + 1, menu_loc.y + menu_loc.h + 1, false, get_display());

		return;
	}

	const theme::action* const a = get_display().action_pressed();
	if(a != nullptr) {
		const rect& action_loc = a->location(video::game_canvas());
		execute_action(a->items(), action_loc.x + 1, action_loc.y + action_loc.h + 1, false);

		return;
	}

	auto str_vec = additional_actions_pressed();
	if(!str_vec.empty()) {
		execute_action(str_vec, 0, 0, false);
		return;
	}

	bool was_scrolling = scrolling_;

	int mousex, mousey;
	uint8_t mouse_flags = sdl::get_mouse_state(&mousex, &mousey);

	scrolling_ = handle_scroll(mousex, mousey, mouse_flags);

	map_location highlighted_hex = get_display().mouseover_hex();

	// be nice when window is not visible	// NOTE should be handled by display instead, to only disable drawing
	if(is_delay_enabled && !video::window_is_visible()) {
		SDL_Delay(200);
	}

	// Scrolling ended, update the cursor and the brightened hex
	if(!scrolling_ && was_scrolling) {
		get_mouse_handler_base().mouse_update(is_browsing(), highlighted_hex);
	}
}

void controller_base::show_menu(
		const std::vector<config>& items_arg, int xloc, int yloc, bool context_menu, display& disp)
{
	hotkey::command_executor* cmd_exec = get_hotkey_command_executor();
	if(!cmd_exec) {
		return;
	}

	std::vector<config> items;
	for(const config& c : items_arg) {
		const std::string& id = c["id"];
		const hotkey::ui_command cmd = hotkey::ui_command(id);

		if(cmd_exec->can_execute_command(cmd) && (!context_menu || in_context_menu(cmd))) {
			items.emplace_back(c);
		}
	}

	if(items.empty()) {
		return;
	}

	cmd_exec->show_menu(items, xloc, yloc, context_menu, disp);
}

void controller_base::execute_action(const std::vector<std::string>& items_arg, int xloc, int yloc, bool context_menu)
{
	hotkey::command_executor* cmd_exec = get_hotkey_command_executor();
	if(!cmd_exec) {
		return;
	}

	std::vector<std::string> items;
	for(const std::string& item : items_arg) {
		hotkey::ui_command cmd = hotkey::ui_command(item);
		if(cmd_exec->can_execute_command(cmd)) {
			items.push_back(item);
		}
	}

	if(items.empty()) {
		return;
	}

	cmd_exec->execute_action(items, xloc, yloc, context_menu, get_display());
}

bool controller_base::in_context_menu(const hotkey::ui_command& /*command*/) const
{
	return true;
}
