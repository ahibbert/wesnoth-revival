# Revival overlay triplet: community arm64-ios plus an autotools cross fix.
# vcpkg_make otherwise passes --host=aarch64-apple-darwin (== --build), so
# configure scripts refuse to run test programs built for the iOS sysroot.
# aarch64-apple-darwin21 canonicalises distinctly in config.sub, which switches
# autoconf into cross mode; ICU additionally uses --with-cross-build.
set(VCPKG_TARGET_ARCHITECTURE arm64)
set(VCPKG_CRT_LINKAGE dynamic)
set(VCPKG_LIBRARY_LINKAGE static)
set(VCPKG_CMAKE_SYSTEM_NAME iOS)
set(VCPKG_OSX_DEPLOYMENT_TARGET 17.0)
set(VCPKG_C_FLAGS "-miphoneos-version-min=17.0")
set(VCPKG_CXX_FLAGS "-miphoneos-version-min=17.0")
set(VCPKG_MAKE_BUILD_TRIPLET "--host=aarch64-apple-darwin21")
# Gettext libintl (built for this triplet) references CoreFoundation
# symbols; darwin host builds get the framework transitively, iOS links
# must name it (and CoreServices, its usual pair) explicitly.
set(VCPKG_LINKER_FLAGS "-framework CoreFoundation -framework CoreServices")
