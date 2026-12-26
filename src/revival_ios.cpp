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

#if defined(__APPLE__)
#include <TargetConditionals.h>
#endif
#if defined(__APPLE__) && TARGET_OS_IPHONE
#define REVIVAL_LEGACY_IPHONEOS 1
#endif
#if defined(__APPLE__) && TARGET_OS_IPHONE
#include <SDL2/SDL.h>
#include <CoreFoundation/CoreFoundation.h>
#include <chrono>
#include <mutex>
#include <string>
#include <unordered_map>
#include "log.hpp"
#include "revival_trace.hpp"
#include "video.hpp"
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
std::atomic<bool> trace_watch_registered{false};
std::mutex motion_mutex;
std::unordered_map<SDL_FingerID, std::chrono::steady_clock::time_point> last_motion;
int SDLCALL suspend_event_watch(void*, SDL_Event* event)
{
	if(event->type == SDL_APP_WILLENTERBACKGROUND) lifecycle.will_background();
	if(event->type == SDL_APP_WILLENTERFOREGROUND || event->type == SDL_APP_DIDENTERFOREGROUND) lifecycle.foreground();
	return 1;
}
int SDLCALL trace_event_watch(void*, SDL_Event* event)
{
	if(event->type == SDL_FINGERDOWN || event->type == SDL_FINGERUP) {
		revival_trace::log(std::string("touch ") + (event->type == SDL_FINGERDOWN ? "down" : "up") + " finger=" + std::to_string(event->tfinger.fingerId) + " x=" + std::to_string(event->tfinger.x) + " y=" + std::to_string(event->tfinger.y));
	} else if(event->type == SDL_FINGERMOTION) {
		const auto now = std::chrono::steady_clock::now();
		std::lock_guard<std::mutex> lock(motion_mutex);
		auto& then = last_motion[event->tfinger.fingerId];
		if(then.time_since_epoch().count() == 0 || now - then >= std::chrono::milliseconds(150)) {
			then = now;
			revival_trace::log("touch motion finger=" + std::to_string(event->tfinger.fingerId) + " x=" + std::to_string(event->tfinger.x) + " y=" + std::to_string(event->tfinger.y));
		}
	} else if(event->type == SDL_MOUSEBUTTONDOWN || event->type == SDL_MOUSEBUTTONUP) {
		revival_trace::log(std::string("mouse ") + (event->type == SDL_MOUSEBUTTONDOWN ? "down" : "up") + " button=" + std::to_string(event->button.button) + " x=" + std::to_string(event->button.x) + " y=" + std::to_string(event->button.y) + " clicks=" + std::to_string(event->button.clicks));
	} else if(event->type == SDL_WINDOWEVENT && (event->window.event == SDL_WINDOWEVENT_RESIZED || event->window.event == SDL_WINDOWEVENT_SIZE_CHANGED)) {
		revival_trace::log("window resized " + std::to_string(event->window.data1) + "x" + std::to_string(event->window.data2));
	} else if(event->type == SDL_APP_DIDENTERFOREGROUND) {
		revival_trace::log("lifecycle foreground");
	} else if(event->type == SDL_APP_WILLENTERBACKGROUND) {
		revival_trace::log("lifecycle background");
	}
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
void install_trace_watch() {
	bool expected = false;
	if(trace_watch_registered.compare_exchange_strong(expected, true)) SDL_AddEventWatch(trace_event_watch, nullptr);
}
bool is_tablet_device() {
	Class device_class = objc_getClass("UIDevice");
	if(!device_class) return false;
	using ObjectMethod = id (*)(id, SEL);
	id device = reinterpret_cast<ObjectMethod>(objc_msgSend)(reinterpret_cast<id>(device_class), sel_registerName("currentDevice"));
	if(!device) return false;
	using IntegerMethod = long (*)(id, SEL);
	return reinterpret_cast<IntegerMethod>(objc_msgSend)(device, sel_registerName("userInterfaceIdiom")) == 1;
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
void install_trace_watch() {}
bool share_diagnostics() { return false; }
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
		PLAIN_LOG << "revival: iCloud path resolve failed: NSFileManager unavailable";
		return "";
	}

	// No iCloud account / no ubiquity identity: behave as local-only.
	id token = reinterpret_cast<IdSel>(objc_msgSend)(fm, sel_registerName("ubiquityIdentityToken"));
	if(!token) {
		PLAIN_LOG << "revival: iCloud path resolve: ubiquity identity unavailable";
		return "";
	}

	id container_id = ns_string("iCloud.com.pebblerocket.wesnothrevival");
	if(!container_id) {
		return "";
	}

	id url = reinterpret_cast<IdSelId>(objc_msgSend)(fm, sel_registerName("URLForUbiquityContainerIdentifier:"), container_id);
	if(!url) {
		PLAIN_LOG << "revival: iCloud path resolve failed for explicit container iCloud.com.pebblerocket.wesnothrevival";
		return "";
	}

	id docs = reinterpret_cast<IdSelId>(objc_msgSend)(url, sel_registerName("URLByAppendingPathComponent:"), ns_string("Documents"));
	if(!docs) {
		return "";
	}

	const std::string path = ns_to_std_string(reinterpret_cast<IdSel>(objc_msgSend)(docs, sel_registerName("path")));
	PLAIN_LOG << "revival: iCloud container=iCloud.com.pebblerocket.wesnothrevival Documents=" << path;
	return path;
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
	const bool started = reinterpret_cast<StartDownload>(objc_msgSend)(fm, sel_registerName("startDownloadingUbiquitousItemAtURL:error:"), url, &error);
	PLAIN_LOG << "revival: iCloud start download path=" << path << " started=" << (started ? "yes" : "no")
		<< " error=" << (error ? "present" : "none");
}

void icloud_discover_and_download_saves(const std::string& directory)
{
	Class query_class = objc_getClass("NSMetadataQuery");
	Class nsurl_class = objc_getClass("NSURL");
	Class array_class = objc_getClass("NSArray");
	Class predicate_class = objc_getClass("NSPredicate");
	if(!query_class || !nsurl_class || !array_class || !predicate_class || directory.empty()) return;

	// NSMetadataQuery accepts the named ubiquitous-documents scope, not a
	// file URL. Restrict the returned metadata items to Documents/saves below.
	id scope = ns_string("NSMetadataQueryUbiquitousDocumentsScope");
	id scopes = reinterpret_cast<IdSelId>(objc_msgSend)(reinterpret_cast<id>(array_class),
		sel_registerName("arrayWithObject:"), scope);
	using IdSelBool = id (*)(id, SEL, bool);
	id predicate = reinterpret_cast<IdSelBool>(objc_msgSend)(reinterpret_cast<id>(predicate_class),
		sel_registerName("predicateWithValue:"), true);
	if(!scope || !scopes || !predicate) {
		PLAIN_LOG << "revival: iCloud metadata query setup failed scope=" << (scope ? "ok" : "missing")
			<< " directory=" << directory;
		return;
	}
	id query = reinterpret_cast<IdSel>(objc_msgSend)(reinterpret_cast<id>(query_class), sel_registerName("alloc"));
	query = reinterpret_cast<IdSel>(objc_msgSend)(query, sel_registerName("init"));
	if(!query) return;

	using VoidSelId = void (*)(id, SEL, id);
	reinterpret_cast<VoidSelId>(objc_msgSend)(query, sel_registerName("setSearchScopes:"), scopes);
	reinterpret_cast<VoidSelId>(objc_msgSend)(query, sel_registerName("setPredicate:"), predicate);
	using BoolSel = bool (*)(id, SEL);
	PLAIN_LOG << "revival: iCloud metadata query scope=NSMetadataQueryUbiquitousDocumentsScope predicate=TRUE container=iCloud.com.pebblerocket.wesnothrevival saves_dir=" << directory;
	if(!reinterpret_cast<BoolSel>(objc_msgSend)(query, sel_registerName("startQuery"))) {
		PLAIN_LOG << "revival: iCloud metadata query startQuery failed";
		reinterpret_cast<IdSel>(objc_msgSend)(query, sel_registerName("release"));
		return;
	}

	// Initial gathering is asynchronous. Pump only this run loop for a bounded
	// interval so Load Game never waits indefinitely on account/network state.
	const CFAbsoluteTime deadline = CFAbsoluteTimeGetCurrent() + 3.0;
	while(reinterpret_cast<BoolSel>(objc_msgSend)(query, sel_registerName("isGathering"))
		&& CFAbsoluteTimeGetCurrent() < deadline) {
		CFRunLoopRunInMode(kCFRunLoopDefaultMode, 0.1, true);
	}

	using CountSel = unsigned long (*)(id, SEL);
	using IdSelIndex = id (*)(id, SEL, unsigned long);
	using IdSelId = id (*)(id, SEL, id);
	const unsigned long count = reinterpret_cast<CountSel>(objc_msgSend)(query, sel_registerName("resultCount"));
	unsigned requested = 0;
	unsigned in_saves = 0;
	for(unsigned long i = 0; i < count; ++i) {
		id item = reinterpret_cast<IdSelIndex>(objc_msgSend)(query, sel_registerName("resultAtIndex:"), i);
		id url = reinterpret_cast<IdSelId>(objc_msgSend)(item, sel_registerName("valueForAttribute:"), ns_string("kMDItemURL"));
		if(!url) continue;
		const std::string path = ns_to_std_string(reinterpret_cast<IdSel>(objc_msgSend)(url, sel_registerName("path")));
		if(path.size() <= directory.size() || path.compare(0, directory.size(), directory) != 0 || path[directory.size()] != '/') continue;
		++in_saves;
		icloud_start_download(path);
		++requested;
	}
	reinterpret_cast<IdSel>(objc_msgSend)(query, sel_registerName("stopQuery"));
	reinterpret_cast<IdSel>(objc_msgSend)(query, sel_registerName("release"));
	PLAIN_LOG << "revival: iCloud metadata result_count=" << count << " saves_count=" << in_saves
		<< " requested_downloads=" << requested << " directory=" << directory << " error=none";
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

void icloud_discover_and_download_saves(const std::string&)
{
}

} // namespace revival_ios

#endif // __IPHONEOS__

#if !defined(__APPLE__) || !TARGET_OS_IPHONE
namespace revival_ios
{
void trigger_impact_haptic() {}
bool is_tablet_device() { return false; }
}
#endif
