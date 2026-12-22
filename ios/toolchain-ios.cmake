# Revival for Wesnoth — iOS chainload toolchain (used with the vcpkg toolchain).
# Device target: arm64, iOS 17.0+ (owner test floor: iPhone 16 Pro Max, iPad Air M3).
# System name and sysroot are set explicitly here: with a user chainload file,
# vcpkg does not substitute its own iOS toolchain, and without these the
# configure falls back to macOS semantics (-mmacosx-version-min).
set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR arm64)
set(CMAKE_OSX_SYSROOT iphoneos)
set(CMAKE_OSX_ARCHITECTURES arm64)
set(CMAKE_OSX_DEPLOYMENT_TARGET 17.0 CACHE STRING "iOS deployment target")
set(CMAKE_XCODE_ATTRIBUTE_ONLY_ACTIVE_ARCH NO)
# Compilation must not try to sign; signing happens once, at packaging/install.
set(CMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED NO)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
