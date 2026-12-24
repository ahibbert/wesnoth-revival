#include "revival_replay_layout.hpp"

#include <array>
#include <cstdlib>
#include <iostream>

namespace {
void require(bool condition, const char* message)
{
	if(!condition) {
		std::cerr << message << '\n';
		std::exit(1);
	}
}
}

int main()
{
	using revival_replay_layout::calculate;
	using revival_replay_layout::rect;
	const std::array<int, 3> labels{135, 144, 162};

	const auto phone_540 = calculate(rect{0, 78, 782, 41}, 90);
	require(phone_540.rows == 2, "1024x540 inset layout must use two rows");
	require(phone_540.safe_left == 90, "phone layout must honor safe-area inset");
	require(phone_540.map_top_delta == phone_540.panel.h - 41,
		"map shift must exactly match panel height growth");

	const auto phone_800 = calculate(rect{0, 112, 558, 41}, 150);
	require(phone_800.rows == 3, "800x540 inset layout must use three rows");
	require(phone_800.labels[0].w >= labels[0] && phone_800.labels[1].w >= labels[1]
		&& phone_800.labels[2].w >= labels[2], "narrow labels must remain readable");

	const auto phone_600 = calculate(rect{0, 78, 782, 41}, 150);
	require(phone_600.rows == 2,
		"1024x600 phone layout must preserve two rows");

	const auto ipad = calculate(rect{0, 27, 1184, 41}, 0);
	require(ipad.rows == 1, "wide iPad layout must use one row");

	for(const auto* layout : {&phone_540, &phone_800, &phone_600, &ipad}) {
		for(const auto& icon : layout->icons) {
			require(icon.w >= 44 && icon.h >= 44, "icon hit targets must be finger sized");
			require(icon.x >= layout->safe_left, "icon must not enter left safe area");
		}
		for(const auto& label : layout->labels) {
			require(label.w >= 44 && label.h >= 44, "label hit targets must be finger sized");
			require(label.x >= layout->safe_left, "label must not enter left safe area");
		}
	}

	// Sweep the transition between one, two and three rows, including narrow
	// fallbacks, a left inset, and an already inset panel.
	for(int width = 558; width <= 1200; ++width) {
		for(int inset = 0; inset <= 150; ++inset) {
			const int origin = width % 2 ? 0 : 10;
			const auto layout = calculate(rect{origin, 27, width, 41}, inset);
			const int room = origin + width - 6 - std::max(inset, origin + 6);
			const int rows = room >= 825 ? 1 : room >= 453 ? 2 : 3;
			require(layout.rows == rows && layout.panel.h == 64 + (rows - 1) * 54,
				"unexpected panel height");
			std::array<rect, 9> buttons{};
			std::copy(layout.icons.begin(), layout.icons.end(), buttons.begin());
			std::copy(layout.labels.begin(), layout.labels.end(), buttons.begin() + 6);
			for(std::size_t i = 0; i < buttons.size(); ++i) {
				const auto& a = buttons[i];
				require(a.x >= std::max(inset, origin) && a.x + a.w <= origin + width,
					"button crosses inset or sidebar");
				require(a.y >= 27 && a.y + a.h <= 27 + layout.panel.h,
					"button crosses HUD or map");
				require(a.w >= (i < 6 ? 56 : labels[i - 6]) && a.h >= 44, "target too small");
				for(std::size_t j = 0; j < i; ++j) {
					const auto& b = buttons[j];
					require(a.x + a.w <= b.x || b.x + b.w <= a.x ||
						a.y + a.h <= b.y || b.y + b.h <= a.y, "replay targets overlap");
				}
			}
		}
	}

	const auto tiny = calculate(rect{0, 0, 12, 12}, 50);
	require(tiny.panel.w == 12 && tiny.panel.h == 12 && tiny.icons[0].w == 0,
		"pathological dimensions must clamp without negative geometry");
	std::cout << "PASS replay toolbar geometry\n";
}
