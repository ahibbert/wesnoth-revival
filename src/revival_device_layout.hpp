/*
   Copyright (C) 2026 by the Wesnoth Revival port contributors
   Part of the Battle for Wesnoth Project https://www.wesnoth.org/

   This program is free software; you can redistribute it and/or modify
   it under the terms of the GNU General Public License as published by
   the Free Software Foundation; either version 2 of the License, or
   (at your option) any later version.
*/

#pragma once

namespace revival_device_layout
{

// Current iPhone drawable short sides are at most 1320 pixels; the
// smallest iPad short side is 1488 pixels. UIKit's idiom takes precedence
// so Split View and Stage Manager cannot turn an iPad into a phone.
constexpr int phone_short_side_max = 1400;

constexpr bool is_phone_layout(bool ipad_device, int drawable_short_side)
{
	return !ipad_device && drawable_short_side > 0 && drawable_short_side <= phone_short_side_max;
}

} // namespace revival_device_layout
