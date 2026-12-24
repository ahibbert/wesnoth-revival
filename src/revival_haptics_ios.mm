// SPDX-License-Identifier: GPL-2.0-or-later
#import "revival_ios.hpp"

#import <UIKit/UIKit.h>

namespace revival_ios
{
void trigger_impact_haptic()
{
	auto fire = [] {
		UIApplication* application = [UIApplication sharedApplication];
		if(application.applicationState != UIApplicationStateActive) {
			return;
		}

		static UIImpactFeedbackGenerator* generator = nil;
		if(generator == nil) {
			generator = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleLight];
			[generator prepare];
		}
		[generator impactOccurred];
	};

	if([NSThread isMainThread]) {
		fire();
	} else {
		dispatch_async(dispatch_get_main_queue(), ^{ fire(); });
	}
}
} // namespace revival_ios
