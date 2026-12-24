// SPDX-License-Identifier: GPL-2.0-or-later
// Host stand-in for the three UIKit operations used by the iOS feedback bridge.
// Compile this file and the real bridge together using check_haptics.py.
#import <UIKit/UIKit.h>
#include "revival_ios.hpp"

static int impacts = 0;
static int generators = 0;
static bool invalid = false;

@implementation UIApplication
+ (instancetype)sharedApplication
{
	static UIApplication* app = [[UIApplication alloc] init];
	if(!NSThread.isMainThread) invalid = true;
	return app;
}
@end

@implementation UIImpactFeedbackGenerator
- (instancetype)initWithStyle:(UIImpactFeedbackStyle)style
{
	if(!NSThread.isMainThread || style != UIImpactFeedbackStyleLight) invalid = true;
	++generators;
	return [super init];
}
- (void)prepare
{
	if(!NSThread.isMainThread) invalid = true;
}
- (void)impactOccurred
{
	if(!NSThread.isMainThread || UIApplication.sharedApplication.applicationState != UIApplicationStateActive) invalid = true;
	++impacts;
}
@end

static bool request(UIApplicationState state, bool worker, int expected)
{
	UIApplication.sharedApplication.applicationState = state;
	__block bool finished = false;
	void (^trigger)(void) = ^{
		revival_ios::trigger_impact_haptic();
		dispatch_async(dispatch_get_main_queue(), ^{ finished = true; });
	};
	if(worker) dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), trigger);
	else trigger();
	NSDate* deadline = [NSDate dateWithTimeIntervalSinceNow:2];
	while(!finished && deadline.timeIntervalSinceNow > 0) {
		[NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.01]];
	}
	return finished && !invalid && impacts == expected;
}

int main()
{
	@autoreleasepool {
		if(!request(UIApplicationStateInactive, false, 0) || generators != 0) return 1;
		if(!request(UIApplicationStateActive, false, 1)) return 2;
		if(!request(UIApplicationStateBackground, true, 1)) return 3;
		if(!request(UIApplicationStateActive, true, 2)) return 4;
		if(!request(UIApplicationStateInactive, true, 2)) return 5;
		if(!request(UIApplicationStateActive, false, 3)) return 6;
	}
	return 0;
}
