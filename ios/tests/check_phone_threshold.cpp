#include "revival_device_layout.hpp"

#include <cstdlib>
#include <iostream>

namespace
{
void require(bool value, const char* message)
{
	if(!value) {
		std::cerr << "FAIL: " << message << '\n';
		std::exit(1);
	}
}
}

int main()
{
	using revival_device_layout::is_phone_layout;
	require(is_phone_layout(false, 1320), "largest current iPhone drawable uses phone layout");
	require(is_phone_layout(false, 1400), "phone threshold is inclusive");
	require(!is_phone_layout(false, 1401), "drawable above phone threshold uses full layout");
	require(!is_phone_layout(false, 0), "invalid drawable does not use phone layout");
	require(!is_phone_layout(true, 1488), "full-size iPad uses full layout");
	require(!is_phone_layout(true, 800), "iPad Split View keeps full layout");
	require(!is_phone_layout(true, 500), "narrow iPad Stage Manager keeps full layout");
	require(!is_phone_layout(true, 320), "minimum iPad window never becomes phone layout");
	std::cout << "PASS phone threshold and iPad window-family guard (8 cases)\n";
}
