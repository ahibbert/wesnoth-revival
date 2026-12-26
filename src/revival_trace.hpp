#pragma once

#include <string>

namespace revival_trace
{
/** Start a new trace session, rotating files larger than 512 KiB. */
void init();
/** Append a timestamped, single-line diagnostic marker. */
void log(const std::string& message);
}
