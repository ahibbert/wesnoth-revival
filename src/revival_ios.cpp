/*
   Copyright (C) 2026 by the Wesnoth Revival port contributors
   Part of the Battle for Wesnoth Project https://www.wesnoth.org/

   This program is free software; you can redistribute it and/or modify
   it under the terms of the GNU General Public License as published by
   the Free Software Foundation; either version 2 of the License, or
   (at your option) any later version.
   This program is distributed in the hope that it will be useful,
   but WITHOUT ANY WARRANTY; without even the implied warranty of
   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
   GNU General Public License for more details.

   You should have received a copy of the GNU General Public License
   along with this program; if not, write to the Free Software
   Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301  USA
*/

#include "revival_ios.hpp"

#if defined(__IPHONEOS__)
#define REVIVAL_LEGACY_IPHONEOS 1
#endif
#if defined(__APPLE__)
#include <TargetConditionals.h>
#endif
#if defined(__APPLE__) && TARGET_OS_IPHONE
#include <SDL2/SDL.h>
#include <objc/message.h>
#include <objc/runtime.h>
#endif

namespace revival_ios
{
revival_lifecycle::state lifecycle;
std::atomic<bool> geometry_resync_pending{false};
std::atomic<unsigned> foreground_count{0};
} // namespace revival_ios

#if defined(__APPLE__) && TARGET_OS_IPHONE

namespace revival_ios { namespace {
std::atomic<bool> suspend_watch_registered{false};
int SDLCALL suspend_event_watch(void*, SDL_Event* event)
{
	if(event->type == SDL_APP_WILLENTERBACKGROUND) lifecycle.will_background();
	if(event->type == SDL_APP_WILLENTERFOREGROUND || event->type == SDL_APP_DIDENTERFOREGROUND) lifecycle.foreground();
	return 1;
}
} }

namespace revival_ios {
void install_suspend_watch() {
	bool expected = false;
	if(suspend_watch_registered.compare_exchange_strong(expected, true)) SDL_AddEventWatch(suspend_event_watch, nullptr);
}
void uninstall_suspend_watch() {
	if(suspend_watch_registered.exchange(false)) SDL_DelEventWatch(suspend_event_watch, nullptr);
}
double safe_area_left_points(const void* ui_window) {
	if(!ui_window) return 0.0;
	struct EdgeInsets { double top, left, bottom, right; };
	using InsetsMethod = EdgeInsets (*)(id, SEL);
	return reinterpret_cast<InsetsMethod>(objc_msgSend)(reinterpret_cast<id>(const_cast<void*>(ui_window)), sel_registerName("safeAreaInsets")).left;
}
}
#else
namespace revival_ios {
void install_suspend_watch() {}
void uninstall_suspend_watch() {}
double safe_area_left_points(const void*) { return 0.0; }
}
#endif

#ifdef REVIVAL_LEGACY_IPHONEOS

#include <SDL2/SDL.h>

namespace revival_ios
{

namespace
{

int SDLCALL geometry_event_watch(void*, SDL_Event* event)
{
	if(event->type == SDL_APP_DIDENTERFOREGROUND) {
		foreground_count.fetch_add(1);
	}
	if(event->type == SDL_APP_DIDENTERFOREGROUND ||
		(event->type == SDL_WINDOWEVENT &&
		 (event->window.event == SDL_WINDOWEVENT_RESIZED || event->window.event == SDL_WINDOWEVENT_SIZE_CHANGED))) {
		geometry_resync_pending.store(true);
	}
	return 1;
}

// Minimal Objective-C runtime bridges, so this file can stay plain C++
// in a cross-platform build: no .mm file, no build-system changes.
using IdSel = id (*)(id, SEL);
using IdSelId = id (*)(id, SEL, id);
using IdSelCStr = id (*)(id, SEL, const char*);
using CStrSel = const char* (*)(id, SEL);

id ns_string(const char* utf8)
{
	Class cls = objc_getClass("NSString");
	if(!cls) {
		return nullptr;
	}
	return reinterpret_cast<IdSelCStr>(objc_msgSend)(reinterpret_cast<id>(cls), sel_registerName("stringWithUTF8String:"), utf8);
}

std::string ns_to_std_string(id str)
{
	if(!str) {
		return "";
	}
	const char* utf8 = reinterpret_cast<CStrSel>(objc_msgSend)(str, sel_registerName("UTF8String"));
	return utf8 ? utf8 : "";
}

id file_manager()
{
	Class cls = objc_getClass("NSFileManager");
	if(!cls) {
		return nullptr;
	}
	return reinterpret_cast<IdSel>(objc_msgSend)(reinterpret_cast<id>(cls), sel_registerName("defaultManager"));
}

} // namespace

void install_geometry_watch()
{
	SDL_AddEventWatch(geometry_event_watch, nullptr);
}

std::string icloud_documents_dir()
{
	id fm = file_manager();
	if(!fm) {
		return "";
	}

	// No iCloud account / no ubiquity identity: behave as local-only.
	id token = reinterpret_cast<IdSel>(objc_msgSend)(fm, sel_registerName("ubiquityIdentityToken"));
	if(!token) {
		return "";
	}

	id container_id = ns_string("iCloud.com.pebblerocket.wesnothrevival");
	if(!container_id) {
		return "";
	}

	id url = reinterpret_cast<IdSelId>(objc_msgSend)(fm, sel_registerName("URLForUbiquityContainerIdentifier:"), container_id);
	if(!url) {
		return "";
	}

	id docs = reinterpret_cast<IdSelId>(objc_msgSend)(url, sel_registerName("URLByAppendingPathComponent:"), ns_string("Documents"));
	if(!docs) {
		return "";
	}

	return ns_to_std_string(reinterpret_cast<IdSel>(objc_msgSend)(docs, sel_registerName("path")));
}

void icloud_start_download(const std::string& path)
{
	id fm = file_manager();
	Class nsurl = objc_getClass("NSURL");
	if(!fm || !nsurl) {
		return;
	}

	id url = reinterpret_cast<IdSelId>(objc_msgSend)(reinterpret_cast<id>(nsurl), sel_registerName("fileURLWithPath:"), ns_string(path.c_str()));
	if(!url) {
		return;
	}

	using StartDownload = bool (*)(id, SEL, id, void**);
	void* error = nullptr;
	reinterpret_cast<StartDownload>(objc_msgSend)(fm, sel_registerName("startDownloadingUbiquitousItemAtURL:error:"), url, &error);
}

void trigger_impact_haptic()
{
	Class gen_class = objc_getClass("UIImpactFeedbackGenerator");
	if(!gen_class) {
		return;
	}

	// One generator kept for the process lifetime (alloc/init returns a
	// retained object under manual reference counting).
	static id generator = nullptr;
	if(!generator) {
		id allocd = reinterpret_cast<IdSel>(objc_msgSend)(reinterpret_cast<id>(gen_class), sel_registerName("alloc"));
		if(!allocd) {
			return;
		}
		using InitStyle = id (*)(id, SEL, long);
		generator = reinterpret_cast<InitStyle>(objc_msgSend)(allocd, sel_registerName("initWithStyle:"), 1L /* UIImpactFeedbackStyleMedium */);
		if(!generator) {
			return;
		}
		reinterpret_cast<IdSel>(objc_msgSend)(generator, sel_registerName("prepare"));
	}

	reinterpret_cast<IdSel>(objc_msgSend)(generator, sel_registerName("impactOccurred"));
}

} // namespace revival_ios

#else // __IPHONEOS__

namespace revival_ios
{

void install_geometry_watch()
{
}

std::string icloud_documents_dir()
{
	return "";
}

void icloud_start_download(const std::string&)
{
}

void trigger_impact_haptic()
{
}

} // namespace revival_ios

#endif // __IPHONEOS__
