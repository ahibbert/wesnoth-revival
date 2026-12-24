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
	int rows;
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
	const int rows = available >= icons + gap + labels ? 1 : available >= labels ? 2 : 3;
	result out{panel, {}, {}, left, 0, rows};
	// Do not reflow custom panels too narrow even for the icon row.
	if(available < icons || panel.h <= 0) {
		return out;
	}

	out.panel.h = padding * 2 + icon + (rows - 1) * (gap + label_height);
	out.map_top_delta = out.panel.h - panel.h;
	int x = rows > 1 ? left + (available - icons) / 2 : left;
	for(auto& button : out.icons) {
		button = {x, panel.y + padding, icon, icon};
		x += icon + gap;
	}

	const int y = panel.y + padding + (rows > 1 ? icon + gap : (icon - label_height) / 2);
	if(rows > 1) {
		x = left;
	}
	// The narrowest phone can fit all six icons but only two labels
	// together. Give Skip animation the third line in that case.
	if(rows == 3) {
		const int first = label_minimums[0] + (available - gap - label_minimums[0] - label_minimums[1]) / 2;
		out.labels[0] = {left, y, first, label_height};
		out.labels[1] = {left + first + gap, y, available - first - gap, label_height};
		out.labels[2] = {left, y + label_height + gap, available, label_height};
		return out;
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
