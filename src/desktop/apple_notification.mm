/*
	Copyright (C) 2014 - 2024
	by Google Inc.
	Part of the Battle for Wesnoth Project https://www.wesnoth.org/

	This program is free software; you can redistribute it and/or modify
	it under the terms of the GNU General Public License as published by
	the Free Software Foundation; either version 2 of the License, or
	(at your option) any later version.
	This program is distributed in the hope that it will be useful,
	but WITHOUT ANY WARRANTY.

	See the COPYING file for more details.
*/

#ifdef __APPLE__

#include "desktop/apple_notification.hpp"

#import <Foundation/Foundation.h>

namespace apple_notifications {

bool available() {
	Class notificationClass = NSClassFromString(@"NSUserNotificationCenter");
	if(notificationClass) {
		return true;
	}
	return false;
}

void send_cocoa_notification(const std::string& owner, const std::string& message);

#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunused-parameter"
void send_notification(const std::string& owner, const std::string& message, const desktop::notifications::type note_type) {
    @autoreleasepool {
        Class appleNotificationClass = NSClassFromString(@"NSUserNotificationCenter");
        if (appleNotificationClass) {
#ifndef __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__
            send_cocoa_notification(owner, message);
#endif
        }
    }
}
#pragma clang diagnostic pop

#ifndef __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__
// Revival (iOS): NSUserNotification does not exist on iOS. The
// NSClassFromString checks in available()/send_notification already
// make notifications a no-op there; this body is macOS-only. (A real
// iOS implementation would use UNUserNotificationCenter.)
void send_cocoa_notification(const std::string& owner, const std::string& message) {
    NSString *title = [NSString stringWithCString:owner.c_str() encoding:NSUTF8StringEncoding];
    NSString *description = [NSString stringWithCString:message.c_str() encoding:NSUTF8StringEncoding];
    NSUserNotification *notification = [[NSUserNotification alloc] init];
    notification.title = title;
    notification.informativeText = description;
    notification.deliveryDate = [NSDate date];

    [[NSUserNotificationCenter defaultUserNotificationCenter] scheduleNotification:notification];
}
#endif

}
#endif //end __APPLE__
