#include "revival_trace.hpp"

#include "filesystem.hpp"
#include "game_config.hpp"
#include "game_version.hpp"

#include <chrono>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <iomanip>
#include <mutex>
#include <sstream>

namespace revival_trace
{
namespace
{
std::mutex trace_mutex;
const std::string trace_path = filesystem::get_logs_dir() + "/wesnoth-revival-trace.log";

std::string timestamp(bool session)
{
	const auto now = std::chrono::system_clock::now();
	const auto millis = std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()) % 1000;
	const std::time_t raw = std::chrono::system_clock::to_time_t(now);
	std::tm utc{};
#if defined(_WIN32)
	gmtime_s(&utc, &raw);
#else
	gmtime_r(&raw, &utc);
#endif
	std::ostringstream out;
	out << std::put_time(&utc, session ? "%Y-%m-%dT%H:%M:%SZ" : "%H:%M:%S") ;
	if(!session) out << '.' << std::setw(3) << std::setfill('0') << millis.count();
	return out.str();
}

void append_line(const std::string& line)
{
	FILE* file = std::fopen(trace_path.c_str(), "ab");
	if(!file) return;
	std::fwrite(line.data(), 1, line.size(), file);
	std::fwrite("\n", 1, 1, file);
	std::fclose(file);
}
}

void init()
{
	std::lock_guard<std::mutex> lock(trace_mutex);
	std::error_code ec;
	std::filesystem::create_directories(filesystem::get_logs_dir(), ec);
	if(std::filesystem::exists(trace_path, ec) && std::filesystem::file_size(trace_path, ec) > 512 * 1024) {
		const std::string old = filesystem::get_logs_dir() + "/wesnoth-revival-trace.old.log";
		std::filesystem::remove(old, ec);
		ec.clear();
		std::filesystem::rename(trace_path, old, ec);
	}
	std::ostringstream header;
	header << timestamp(true) << " TRACE SESSION START version=" << game_config::wesnoth_version.str()
		<< " revision=" << game_config::revision;
	append_line(header.str());
}

void log(const std::string& message)
{
	std::lock_guard<std::mutex> lock(trace_mutex);
	append_line(timestamp(false) + " " + message);
}
}
