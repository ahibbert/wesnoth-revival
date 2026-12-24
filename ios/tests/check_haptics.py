"""Exercise the real feedback bridge on macOS using a stand-in for UIKit.

Run with python3 -B ios/tests/check_haptics.py on the build Mac.
This checks dispatch, style and app state. Physical vibration requires a phone.
"""
from pathlib import Path
import subprocess
import tempfile


TESTS = Path(__file__).resolve().parent
SRC = TESTS.parents[1] / "src"
UIKIT = """#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
typedef NS_ENUM(NSInteger, UIApplicationState) {
	UIApplicationStateActive, UIApplicationStateInactive, UIApplicationStateBackground
};
typedef NS_ENUM(NSInteger, UIImpactFeedbackStyle) {
	UIImpactFeedbackStyleLight, UIImpactFeedbackStyleMedium
};
@interface UIApplication : NSObject
+ (instancetype)sharedApplication;
@property(nonatomic) UIApplicationState applicationState;
@end
@interface UIImpactFeedbackGenerator : NSObject
- (instancetype)initWithStyle:(UIImpactFeedbackStyle)style;
- (void)prepare;
- (void)impactOccurred;
@end
"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        (temp / "UIKit").mkdir()
        (temp / "UIKit/UIKit.h").write_text(UIKIT)
        binary = temp / "feedback-test"
        subprocess.run([
            "xcrun", "--sdk", "macosx", "clang++", "-std=c++17", "-fobjc-arc",
            "-fblocks", "-Wall", "-Wextra", "-Werror", "-framework", "Foundation",
            "-I", str(temp), "-I", str(SRC), str(TESTS / "revival_haptics_test.mm"),
            str(SRC / "revival_haptics_ios.mm"), "-o", str(binary)
        ], check=True)
        subprocess.run([binary], check=True, timeout=15)
    print("PASS six feedback requests across main and worker threads")


if __name__ == "__main__":
    main()
