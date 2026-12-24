// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#if defined(__APPLE__)
#include <TargetConditionals.h>
#endif

#if defined(TARGET_OS_IPHONE) && TARGET_OS_IPHONE

#include "video.hpp"

#include <SDL2/SDL.h>
#include <algorithm>
#include <cstdint>
#include <limits>

namespace revival_keyboard
{
inline int clipped_int(const int64_t value)
{
	return static_cast<int>(std::clamp(value,
		static_cast<int64_t>(std::numeric_limits<int>::min()),
		static_cast<int64_t>(std::numeric_limits<int>::max())));
}

inline void set_text_input_rect(const SDL_Rect& canvas_rect)
{
	const point canvas = video::game_canvas_size();
	const rect area = video::input_area();
	if(canvas.x <= 0 || canvas.y <= 0 || area.w <= 0 || area.h <= 0) {
		return;
	}

	const int64_t left = std::clamp<int64_t>(canvas_rect.x, 0, canvas.x);
	const int64_t top = std::clamp<int64_t>(canvas_rect.y, 0, canvas.y);
	const int64_t right = std::clamp<int64_t>(static_cast<int64_t>(canvas_rect.x) + std::max(canvas_rect.w, 0), 0, canvas.x);
	const int64_t bottom = std::clamp<int64_t>(static_cast<int64_t>(canvas_rect.y) + std::max(canvas_rect.h, 0), 0, canvas.y);
	if(right <= left || bottom <= top) {
		return;
	}

	// input_area is the on-screen canvas in window points. Round outward so
	// the final text row stays above the keyboard at fractional scales.
	const int64_t out_left = area.x + left * area.w / canvas.x;
	const int64_t out_top = area.y + top * area.h / canvas.y;
	const int64_t out_right = area.x + (right * area.w + canvas.x - 1) / canvas.x;
	const int64_t out_bottom = area.y + (bottom * area.h + canvas.y - 1) / canvas.y;
	const SDL_Rect window_rect {
		clipped_int(out_left), clipped_int(out_top),
		clipped_int(out_right - out_left), clipped_int(out_bottom - out_top)
	};
	SDL_SetTextInputRect(&window_rect);
}
} // namespace revival_keyboard

#endif
