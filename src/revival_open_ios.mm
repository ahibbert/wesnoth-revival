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
*/

#import <UIKit/UIKit.h>
#import <SDL2/SDL_syswm.h>

#include "filesystem.hpp"
#include "game_config.hpp"
#include "log.hpp"
#include "revival_ios.hpp"
#include "revival_trace.hpp"
#include "video.hpp"

#include <algorithm>
#include <cstdlib>
#include <set>
#include <string>
#include <vector>

namespace
{

bool presentation_in_progress = false;

// BEGIN OPENER POLICY
NSString* string_from_utf8(const std::string& value)
{
	if(value.find('\0') != std::string::npos) return nil;
	return [NSString stringWithUTF8String:value.c_str()];
}

std::string policy_canonical(NSString* path)
{
	if(!path) {
		return {};
	}
	char* resolved = realpath(path.fileSystemRepresentation, nullptr);
	if(!resolved) {
		return {};
	}
	std::string result(resolved);
	std::free(resolved);
	return result;
}

bool policy_within(const std::string& path, const std::string& root)
{
	if(root.empty() || root.front() != '/' || root == "/") return false;
	return path == root || (path.size() > root.size() && path.compare(0, root.size(), root) == 0 && path[root.size()] == '/');
}

bool visible_name(NSString* name)
{
	return name && ![name hasPrefix:@"."] && ![name isEqualToString:@"revival-recovery"] &&
		[name caseInsensitiveCompare:@"credentials-aes"] != NSOrderedSame && ![name hasSuffix:@".revival-tmp"];
}

NSArray<NSString*>* policy_roots()
{
	const std::vector<std::string> paths = {filesystem::get_saves_dir(), filesystem::get_screenshot_dir(), filesystem::get_cache_dir(), filesystem::get_logs_dir(), filesystem::get_user_config_dir(), filesystem::get_addons_dir(), game_config::path};
	std::vector<std::string> requested_roots = paths;
	for(const auto& version : filesystem::find_other_version_saves_dirs()) {
		requested_roots.push_back(version.path);
	}
	NSMutableArray<NSString*>* roots = [NSMutableArray array];
	for(const auto& path : requested_roots) {
		NSString* candidate = string_from_utf8(path);
		if(!candidate || !candidate.isAbsolutePath || ![candidate hasPrefix:@"/"]) continue;
		NSURL* url = [NSURL fileURLWithPath:candidate];
		NSNumber* is_link = nil;
		[url getResourceValue:&is_link forKey:NSURLIsSymbolicLinkKey error:nil];
		NSFileManager* manager = [NSFileManager defaultManager];
		NSDictionary* attrs = [manager attributesOfItemAtPath:candidate error:nil];
		if(is_link.boolValue || !attrs || ![attrs.fileType isEqualToString:NSFileTypeDirectory] || ![manager isReadableFileAtPath:candidate]) continue;
		const std::string canonical = policy_canonical(candidate);
		if(canonical.empty() || canonical.front() != '/' || canonical == "/") continue;
		NSString* canonical_string = string_from_utf8(canonical);
		if(canonical_string) [roots addObject:canonical_string];
	}
	[roots sortUsingComparator:^NSComparisonResult(NSString* a, NSString* b) {
		if(a.length > b.length) return NSOrderedAscending;
		if(a.length < b.length) return NSOrderedDescending;
		return [a compare:b];
	}];
	return roots;
}

NSString* policy_root_for(NSString* path, NSArray<NSString*>* roots)
{
	if(!path) return nil;
	for(NSString* component in path.pathComponents) {
		if([component isEqualToString:@".."] || !visible_name(component)) return nil;
	}
	const std::string resolved = policy_canonical(path);
	if(resolved.empty()) return nil;
	for(NSString* candidate in roots) {
		const std::string root=policy_canonical(candidate);
		const char* original = candidate.UTF8String;
		if(root.empty() || root.front() != '/' || root == "/" || !original || root != original) continue;
		if(policy_within(resolved, root)) return candidate;
	}
	return nil;
}

bool exact_root(NSString* requested)
{
	NSString* root=policy_root_for(requested, policy_roots()); return root && [root isEqualToString:string_from_utf8(policy_canonical(requested))];
}

bool direct_file(NSString* requested, NSString* expected_root = nil)
{
	NSString* root = policy_root_for(requested, policy_roots());
	if(!root || (expected_root && ![root isEqualToString:expected_root])) return false;
	NSString* resolved = string_from_utf8(policy_canonical(requested));
	if(!resolved || ![resolved.stringByDeletingLastPathComponent isEqualToString:root]) return false;
	NSNumber* link = nil;
	[[NSURL fileURLWithPath:requested] getResourceValue:&link forKey:NSURLIsSymbolicLinkKey error:nil];
	NSDictionary* attrs = [[NSFileManager defaultManager] attributesOfItemAtPath:requested error:nil];
	if(link.boolValue || !attrs || ![attrs.fileType isEqualToString:NSFileTypeRegular]) return false;
	NSString* ext = requested.pathExtension.lowercaseString;
	if([root isEqualToString:string_from_utf8(policy_canonical(string_from_utf8(filesystem::get_saves_dir())))]) return true;
	for(const auto& v : filesystem::find_other_version_saves_dirs()) {
		if([root isEqualToString:string_from_utf8(policy_canonical(string_from_utf8(v.path)))]) return true;
	}
	return ([root isEqualToString:string_from_utf8(policy_canonical(string_from_utf8(filesystem::get_screenshot_dir())))] && [@[@"png",@"jpg",@"jpeg",@"webp",@"bmp"] containsObject:ext]) ||
		([root isEqualToString:string_from_utf8(policy_canonical(string_from_utf8(filesystem::get_logs_dir())))] && [ext isEqualToString:@"log"]);
}

bool valid_web(const std::string& url)
{
	NSString* value = string_from_utf8(url);
	if(!value) return false;
	NSURLComponents* parts = [NSURLComponents componentsWithString:value];
	if(!parts) return false;
	NSString* scheme = parts.scheme.lowercaseString;
	NSString* decoded = value.stringByRemovingPercentEncoding ?: value;
	const bool controls = std::any_of(url.begin(), url.end(), [](unsigned char c) { return c < 0x20 || c == 0x7f; }) ||
		[decoded rangeOfCharacterFromSet:NSCharacterSet.controlCharacterSet].location != NSNotFound;
	return !controls && ([scheme isEqualToString:@"http"] || [scheme isEqualToString:@"https"]) &&
		parts.host.length > 0 && parts.percentEncodedUser == nil && parts.percentEncodedPassword == nil && parts.URL != nil;
}
// END OPENER POLICY

std::string canonical_path(NSString* path)
{
	return policy_canonical(path);
}

NSArray<NSString*>* allowed_roots()
{
	return policy_roots();
}

UIViewController* active_controller()
{
	if(!NSThread.isMainThread || UIApplication.sharedApplication.applicationState != UIApplicationStateActive) return nil;
	SDL_Window* window = video::get_window();
	if(!window) return nil;
	SDL_SysWMinfo info;
	SDL_VERSION(&info.version);
	if(!SDL_GetWindowWMInfo(window, &info) || info.subsystem != SDL_SYSWM_UIKIT || !info.info.uikit.window) return nil;
	UIWindow* ui_window = info.info.uikit.window;
	UIViewController* controller = ui_window.rootViewController;
	if(!ui_window.isKeyWindow || !controller || controller.presentedViewController || controller.isBeingPresented || controller.isBeingDismissed) return nil;
	return controller;
}

void show_message(UIViewController* controller, NSString* message)
{
	if(!controller) return;
	UIAlertController* alert = [UIAlertController alertControllerWithTitle:@"Wesnoth" message:message preferredStyle:UIAlertControllerStyleAlert];
	[alert addAction:[UIAlertAction actionWithTitle:@"OK" style:UIAlertActionStyleDefault handler:nil]];
	[controller presentViewController:alert animated:YES completion:nil];
}

bool path_is_allowed(NSString* path, NSString** matched_root);

void show_file_options(UIViewController* controller, NSString* root, NSString* path)
{
	NSDictionary* attrs = [[NSFileManager defaultManager] attributesOfItemAtPath:path error:nil];
	if(!attrs) {
		show_message(controller, @"This item is no longer available or cannot be read.");
		return;
	}
	if(!direct_file(path, root)) {
		show_message(controller, [NSString stringWithFormat:@"%@ is read-only here (%llu bytes). Export is unavailable for this file.", path.lastPathComponent, attrs.fileSize]);
		return;
	}
	UIAlertController* options = [UIAlertController alertControllerWithTitle:path.lastPathComponent message:@"The original stays in Wesnoth. Choose Export a Copy to share it explicitly." preferredStyle:UIAlertControllerStyleActionSheet];
	[options addAction:[UIAlertAction actionWithTitle:@"Export a Copy" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction* action) {
		NSString* current_root = nil;
		NSNumber* is_link = nil;
		[[NSURL fileURLWithPath:path] getResourceValue:&is_link forKey:NSURLIsSymbolicLinkKey error:nil];
		if(is_link.boolValue || !path_is_allowed(path, &current_root) || ![current_root isEqualToString:root] || !direct_file(path, root)) {
			show_message(controller, @"This item is no longer available."); return;
		}
		UIDocumentPickerViewController* picker = [[UIDocumentPickerViewController alloc] initForExportingURLs:@[[NSURL fileURLWithPath:path]] asCopy:YES];
		[controller presentViewController:picker animated:YES completion:nil];
	}]];
	[options addAction:[UIAlertAction actionWithTitle:@"Cancel" style:UIAlertActionStyleCancel handler:nil]];
	options.popoverPresentationController.sourceView = controller.view;
	options.popoverPresentationController.sourceRect = CGRectMake(CGRectGetMidX(controller.view.bounds), CGRectGetMidY(controller.view.bounds), 1, 1);
	[controller presentViewController:options animated:YES completion:nil];
}

bool path_is_allowed_in_roots(NSString* path, NSArray<NSString*>* roots, NSString** matched_root)
{
	NSString* root=policy_root_for(path, roots);
	if(!root) return false;
	for(NSString* candidate in roots) if([candidate isEqualToString:root]) {
		if(matched_root) *matched_root=root;
		return true;
	}
	return false;
}

bool path_is_allowed(NSString* path, NSString** matched_root)
{
	return path_is_allowed_in_roots(path, allowed_roots(), matched_root);
}

void show_directory(UIViewController* controller, NSString* root, NSString* directory)
{
	NSArray<NSString*>* roots = allowed_roots();
	NSString* checked_root = nil;
	if(!path_is_allowed_in_roots(directory, roots, &checked_root) || ![checked_root isEqualToString:root]) {
		show_message(controller, @"This location is unavailable.");
		return;
	}
	NSError* list_error = nil;
	NSArray<NSString*>* names = [[NSFileManager defaultManager] contentsOfDirectoryAtPath:directory error:&list_error];
	if(!names) { show_message(controller, @"This folder is unavailable or cannot be read."); return; }
	NSMutableArray<NSString*>* safe_names = [NSMutableArray array];
	for(NSString* name in names) {
		if(!visible_name(name)) continue;
		NSString* child = [directory stringByAppendingPathComponent:name];
		NSNumber* is_link = nil;
		[[NSURL fileURLWithPath:child] getResourceValue:&is_link forKey:NSURLIsSymbolicLinkKey error:nil];
		if(is_link.boolValue) continue;
		NSString* child_root = nil;
		if(path_is_allowed_in_roots(child, roots, &child_root) && [child_root isEqualToString:root]) [safe_names addObject:name];
	}
	[safe_names sortUsingSelector:@selector(localizedStandardCompare:)];
	UIAlertController* list = [UIAlertController alertControllerWithTitle:directory.lastPathComponent.length ? directory.lastPathComponent : @"Files" message:safe_names.count ? nil : @"This folder is empty." preferredStyle:UIAlertControllerStyleActionSheet];
	for(NSString* name in safe_names) {
		NSString* child = [directory stringByAppendingPathComponent:name];
		BOOL is_dir = NO;
		const BOOL exists = [[NSFileManager defaultManager] fileExistsAtPath:child isDirectory:&is_dir];
		if(!exists) continue;
		NSDictionary* attrs = [[NSFileManager defaultManager] attributesOfItemAtPath:child error:nil];
		if(!attrs || (is_dir && ![attrs.fileType isEqualToString:NSFileTypeDirectory]) || (!is_dir && ![attrs.fileType isEqualToString:NSFileTypeRegular])) continue;
		unsigned long long size = [attrs fileSize];
		NSString* title = is_dir ? [NSString stringWithFormat:@"📁 %@", name] : [NSString stringWithFormat:@"%@ (%llu bytes)", name, size];
		[list addAction:[UIAlertAction actionWithTitle:title style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction* action) {
			NSString* current_root = nil;
			NSNumber* current_link = nil;
			[[NSURL fileURLWithPath:child] getResourceValue:&current_link forKey:NSURLIsSymbolicLinkKey error:nil];
			BOOL current_is_dir = NO;
			const BOOL current_exists = [[NSFileManager defaultManager] fileExistsAtPath:child isDirectory:&current_is_dir];
			NSDictionary* current_attrs = [[NSFileManager defaultManager] attributesOfItemAtPath:child error:nil];
			const std::string expected_parent = canonical_path(directory);
			const std::string actual_parent = canonical_path(child.stringByDeletingLastPathComponent);
			if(current_link.boolValue || !current_exists || current_is_dir != is_dir || expected_parent.empty() || actual_parent != expected_parent ||
			   !current_attrs || (is_dir && ![current_attrs.fileType isEqualToString:NSFileTypeDirectory]) || (!is_dir && ![current_attrs.fileType isEqualToString:NSFileTypeRegular]) ||
			   !path_is_allowed(child, &current_root) || ![current_root isEqualToString:root]) {
				show_message(controller, @"This item changed or is no longer available."); return;
			}
			if(is_dir) { show_directory(controller, root, child); return; }
			show_file_options(controller, root, child);
		}]];
	}
	[list addAction:[UIAlertAction actionWithTitle:@"Done" style:UIAlertActionStyleCancel handler:nil]];
	list.popoverPresentationController.sourceView = controller.view;
	list.popoverPresentationController.sourceRect = CGRectMake(CGRectGetMidX(controller.view.bounds), CGRectGetMidY(controller.view.bounds), 1, 1);
	[controller presentViewController:list animated:YES completion:nil];
}

} // namespace

namespace revival_ios
{

bool open_web_url(const std::string& url)
{
	UIViewController* controller = active_controller();
	if(!controller || presentation_in_progress) { show_message(controller, @"The link cannot be opened right now."); return false; }
	if(!valid_web(url)) {
		show_message(controller, @"This link is invalid or uses an unsupported address.");
		return false;
	}
	NSURL* target = [NSURL URLWithString:string_from_utf8(url)];
	if(!target) { show_message(controller, @"This link is invalid."); return false; }
	presentation_in_progress = true;
	[UIApplication.sharedApplication openURL:target options:@{} completionHandler:^(BOOL success) {
		presentation_in_progress = false;
		if(!success) show_message(controller, @"The link could not be opened.");
	}];
	return true;
}

bool open_local_object(const std::string& path)
{
	UIViewController* controller = active_controller();
	if(!controller || presentation_in_progress) { show_message(controller, @"Files are unavailable right now."); return false; }
	NSString* requested = string_from_utf8(path);
	if(!requested) { show_message(controller, @"This file or folder is unavailable."); return false; }
	BOOL directory = NO;
	if(![[NSFileManager defaultManager] fileExistsAtPath:requested isDirectory:&directory]) { show_message(controller, @"This file or folder is unavailable."); return false; }
	NSString* root = nil;
	if(!path_is_allowed(requested, &root)) {
		show_message(controller, @"This folder is outside the permitted game data locations.");
		return false;
	}
	if(!directory) {
		NSNumber* is_link = nil;
		[[NSURL fileURLWithPath:requested] getResourceValue:&is_link forKey:NSURLIsSymbolicLinkKey error:nil];
		if(is_link.boolValue) { show_message(controller, @"Symbolic links cannot be opened here."); return false; }
		show_file_options(controller, root, requested);
		return true;
	}
	if(!exact_root(requested)) { show_message(controller, @"This folder is outside the permitted game data locations."); return false; }
	presentation_in_progress = true;
	show_directory(controller, root, requested);
	presentation_in_progress = false;
	return true;
}

bool share_diagnostics()
{
	UIViewController* controller = active_controller();
	if(!controller || presentation_in_progress) return false;
	const std::string current_path = filesystem::get_logs_dir() + "/wesnoth-revival-trace.log";
	const std::string old_path = filesystem::get_logs_dir() + "/wesnoth-revival-trace.old.log";
	NSMutableArray<NSURL*>* files = [NSMutableArray array];
	for(const std::string& path : {current_path, old_path}) {
		NSString* native_path = [NSString stringWithUTF8String:path.c_str()];
		if([[NSFileManager defaultManager] fileExistsAtPath:native_path]) [files addObject:[NSURL fileURLWithPath:native_path]];
	}
	if(files.count == 0) return false;
	revival_trace::log("Share diagnostics requested");
	revival_trace::log("TRACE SHARE EXPORT");
	UIActivityViewController* share = [[UIActivityViewController alloc] initWithActivityItems:files applicationActivities:nil];
	UIPopoverPresentationController* popover = share.popoverPresentationController;
	popover.sourceView = controller.view;
	popover.sourceRect = CGRectMake(CGRectGetMidX(controller.view.bounds), CGRectGetMidY(controller.view.bounds), 1, 1);
	presentation_in_progress = true;
	share.completionWithItemsHandler = ^(__unused UIActivityType type, __unused BOOL completed, __unused NSArray* items, __unused NSError* error) { presentation_in_progress = false; };
	[controller presentViewController:share animated:YES completion:nil];
	return true;
}

} // namespace revival_ios
