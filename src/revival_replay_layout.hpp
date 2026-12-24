/*
 * Copyright (C) 2026
 * Part of the Battle for Wesnoth Project https://www.wesnoth.org/
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#pragma once

#include <algorithm>
#include <array>
#include <string_view>

namespace revival_replay_layout
{
inline constexpr std::array<const char*, 9> control_ids{
	"button-playreplay", "button-stopreplay", "button-resetreplay",
	"button-nextturn", "button-nextside", "button-nextmove",
	"show-what", "button-continue", "skip-animation"
};

inline bool is_control(std::string_view id)
{
	return std::find(control_ids.begin(), control_ids.end(), id) != control_ids.end();
}

struct rect { int x, y, w, h; };

struct result
{
	rect panel;
	std::array<rect, 6> icons;
	std::array<rect, 3> labels;
	int safe_left;
	int map_top_delta;
	bool two_rows;
};

// Natural widths of the English controls with 150% text, including
// padding and the Skip animation checkbox. Give longer labels room to grow.
inline constexpr std::array<int, 3> label_minimums{135, 144, 162};

inline result calculate(rect panel, int safe_area_left)
{
	constexpr int icon = 56;
	constexpr int gap = 6;
	constexpr int padding = 4;
	constexpr int label_height = 48;
	constexpr int icons = icon * 6 + gap * 5;
	constexpr int labels = label_minimums[0] + label_minimums[1] + label_minimums[2] + gap * 2;
	const int left = std::max(panel.x + gap, safe_area_left);
	const int available = panel.x + panel.w - gap - left;
	const bool two_rows = available < icons + gap + labels;
	result out{panel, {}, {}, left, 0, two_rows};
	// Keep a nonstandard theme unchanged if even the two rows cannot fit.
	if(available < labels || panel.h <= 0) {
		return out;
	}

	out.panel.h = padding * 2 + icon + (two_rows ? gap + label_height : 0);
	out.map_top_delta = out.panel.h - panel.h;
	int x = two_rows ? left + (available - icons) / 2 : left;
	for(auto& button : out.icons) {
		button = {x, panel.y + padding, icon, icon};
		x += icon + gap;
	}

	const int y = panel.y + padding + (two_rows ? icon + gap : (icon - label_height) / 2);
	if(two_rows) {
		x = left;
	}
	const int extra = panel.x + panel.w - gap - x - labels;
	for(std::size_t i = 0; i < out.labels.size(); ++i) {
		const int width = label_minimums[i] + extra / 3 + (i == 2 ? extra % 3 : 0);
		out.labels[i] = {x, y, width, label_height};
		x += width + gap;
	}
	return out;
}
}
