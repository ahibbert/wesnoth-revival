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

#pragma once

#include <atomic>
#include <string>
#include "revival_lifecycle.hpp"

// Platform shims for the Revival iOS port: iCloud ubiquity container
// access, the suspend/resume event flag, and impact haptics. On every
// non-iOS platform each function here is an inert stub, so callers need
// no platform guards of their own.
namespace revival_ios
{

/** Open a web URL through the native iOS application handler. */
bool open_web_url(const std::string& url);
/** Open a local file or directory through the native iOS application handler. */
bool open_local_object(const std::string& path);

/** Set by the SDL event watch when iOS is about to background the app;
 *  consumed by play_controller, which writes the suspend save. */
extern revival_lifecycle::state lifecycle;
extern std::atomic<bool> geometry_resync_pending;
extern std::atomic<unsigned> foreground_count;

/** Register an SDL event watch that flags suspend_save_pending on
 *  SDL_APP_WILLENTERBACKGROUND. No-op off iOS. Call once at startup. */
void install_suspend_watch();
void uninstall_suspend_watch();
/** Register a low-volume SDL UI diagnostic event trace. */
void install_trace_watch();
/** Present the current and rotated trace files for sharing; false if unavailable. */
bool share_diagnostics();
/** Register an SDL event watch that flags iOS window geometry changes. */
void install_geometry_watch();

/** Absolute path of the app's iCloud ubiquity container "Documents"
 *  directory, or "" when iCloud is unavailable (not signed in, no
 *  container entitlement, non-iOS platform). */
std::string icloud_documents_dir();

/** Ask iCloud to download the ubiquitous item that belongs at the
 *  given (real, non-placeholder) path. No-op for local files / off iOS. */
void icloud_start_download(const std::string& path);

/** Discover save files in an explicit ubiquity Documents subdirectory and
 * request materialization of every metadata result. This is a bounded
 * synchronous gather; callers rescan the local mirror afterwards and retry
 * on the next save-list refresh if downloads are still pending. */
void icloud_discover_and_download_saves(const std::string& directory);

/** Fire one light impact haptic. No-op off iOS. Callers gate this
 *  behind the revival_combat_haptics preference (default off). */
void trigger_impact_haptic();

/** True when UIKit reports an iPad idiom, independent of the current
 *  window width or orientation. False off iOS. */
bool is_tablet_device();

/** Left safe-area inset, in points, of the given UIKit window (pass
 *  the SDL_SysWMinfo uikit window pointer). Zero when the window is
 *  null, the inset cannot be read, or off iOS. In landscape on a
 *  phone with a Dynamic Island / sensor housing, this is the width
 *  of the strip at the left edge that content should avoid. */
double safe_area_left_points(const void* ui_window);

} // namespace revival_ios
