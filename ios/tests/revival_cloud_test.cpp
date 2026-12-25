// SPDX-License-Identifier: GPL-2.0-or-later
#include "revival_cloud.hpp"

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <zlib.h>

namespace fs = std::filesystem;
int failures = 0;
#define CHECK(expr) do { if(!(expr)) { std::cerr << __FILE__ << ':' << __LINE__ << ": " #expr " failed\n"; ++failures; } } while(false)

static void put(const fs::path& path, const std::string& value)
{
	std::ofstream file(path, std::ios::binary);
	file << value;
}

static void put_save(const fs::path& path, const std::string& body)
{
	z_stream stream{};
	if(deflateInit2(&stream, Z_DEFAULT_COMPRESSION, Z_DEFLATED, MAX_WBITS + 16, 8, Z_DEFAULT_STRATEGY) != Z_OK) {
		throw std::runtime_error("could not initialize synthetic gzip save fixture");
	}
	stream.next_in = reinterpret_cast<Bytef*>(const_cast<char*>(body.data()));
	stream.avail_in = static_cast<uInt>(body.size());
	std::string compressed;
	char buffer[4096];
	int rc = Z_OK;
	do {
		stream.next_out = reinterpret_cast<Bytef*>(buffer);
		stream.avail_out = sizeof(buffer);
		rc = deflate(&stream, Z_FINISH);
		if(rc != Z_OK && rc != Z_STREAM_END) { deflateEnd(&stream); throw std::runtime_error("could not compress synthetic save"); }
		compressed.append(buffer, sizeof(buffer) - stream.avail_out);
	} while(rc != Z_STREAM_END);
	deflateEnd(&stream);
	std::ofstream file(path, std::ios::binary);
	file.write(compressed.data(), static_cast<std::streamsize>(compressed.size()));
}

static std::string synthetic_save(int turn, int gold)
{
	return "[scenario]\nname=\"iCloud qualification fixture\"\nturn=" + std::to_string(turn)
		+ "\n[side]\nside=1\ngold=" + std::to_string(gold) + "\n[unit]\nid=Fixture Leader\n[/unit]\n[/side]\n[/scenario]\n";
}

static std::string get(const fs::path& path)
{
	std::ifstream file(path, std::ios::binary);
	return {std::istreambuf_iterator<char>(file), {}};
}

static fs::path make_case()
{
	const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
	const fs::path root = fs::temp_directory_path() / ("wesnoth-cloud-test-" + std::to_string(stamp));
	if(!fs::create_directory(root)) throw std::runtime_error("test root already exists");
	fs::create_directory(root / "local");
	fs::create_directories(root / "cloud");
	return root;
}

int main()
{
	using revival_cloud::merge_save_directories;
	using revival_cloud::status;
	{
		const auto root = make_case();
		put(root / "local" / "up.gz", "local"); put(root / "cloud" / "down.gz", "cloud");
		put(root / "local" / "unrelated", "stay"); put(root / "cloud" / "unrelated", "stay");
		const auto source_time = fs::last_write_time(root / "local" / "up.gz");
		auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::merged && result.uploaded == 1 && result.downloaded == 1);
		CHECK(get(root / "cloud" / "up.gz") == "local" && get(root / "local" / "down.gz") == "cloud");
		CHECK(fs::last_write_time(root / "cloud" / "up.gz") == source_time && get(root / "local" / "unrelated") == "stay");
		result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::merged && result.uploaded == 0 && result.downloaded == 0);
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put_save(root / "local" / "same.gz", synthetic_save(2, 41)); put_save(root / "cloud" / "same.gz", synthetic_save(5, 73));
		const std::string local_original = get(root / "local" / "same.gz");
		const std::string cloud_original = get(root / "cloud" / "same.gz");
		fs::last_write_time(root / "cloud" / "same.gz", fs::last_write_time(root / "local" / "same.gz"));
		auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::conflict && result.uploaded == 1 && result.downloaded == 1);
		CHECK(get(root / "local" / "same.gz") == local_original);
		CHECK(get(root / "cloud" / "same.gz") == cloud_original);
		CHECK(result.detail.find("iCloud conflict") != std::string::npos);
		std::cout << "divergent-profile receipt: " << result.detail << "\n";
		bool local_has_cloud = false, cloud_has_local = false;
		for(const auto& item : fs::directory_iterator(root / "local")) if(item.path().filename() != "same.gz" && get(item.path()) == get(root / "cloud" / "same.gz")) local_has_cloud = true;
		for(const auto& item : fs::directory_iterator(root / "cloud")) if(item.path().filename() != "same.gz" && get(item.path()) == get(root / "local" / "same.gz")) cloud_has_local = true;
		CHECK(local_has_cloud && cloud_has_local);
		result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::conflict && result.uploaded == 1 && result.downloaded == 1);
		result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::conflict && result.uploaded == 0 && result.downloaded == 0);
		CHECK(local_has_cloud && cloud_has_local);
		fs::remove_all(root);
	}
	{
		// Pre-container local-only save fixture: first sync copies it into the
		// cloud container without deleting or modifying the legacy local file.
		const auto root = make_case();
		put_save(root / "local" / "Legacy-Campaign-Auto-Save1.gz", synthetic_save(4, 120));
		const std::string legacy = get(root / "local" / "Legacy-Campaign-Auto-Save1.gz");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::merged && result.uploaded == 1 && result.downloaded == 0);
		CHECK(get(root / "local" / "Legacy-Campaign-Auto-Save1.gz") == legacy);
		CHECK(get(root / "cloud" / "Legacy-Campaign-Auto-Save1.gz") == legacy);
		fs::remove_all(root);
	}
	{
		// Offline/no-container pass, then reconnect and Load Game refresh retry.
		const auto root = make_case();
		put_save(root / "local" / "Offline-Checkpoint.gz", synthetic_save(7, 89));
		const std::string offline = get(root / "local" / "Offline-Checkpoint.gz");
		const auto unavailable = merge_save_directories((root / "local").string(), (root / "not-yet-mounted").string());
		CHECK(unavailable.state == status::scan_failed);
		CHECK(get(root / "local" / "Offline-Checkpoint.gz") == offline);
		fs::create_directory(root / "not-yet-mounted");
		const auto reconnected = merge_save_directories((root / "local").string(), (root / "not-yet-mounted").string());
		CHECK(reconnected.state == status::merged && reconnected.uploaded == 1);
		CHECK(get(root / "local" / "Offline-Checkpoint.gz") == offline);
		CHECK(get(root / "not-yet-mounted" / "Offline-Checkpoint.gz") == offline);
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "Battle.gz", "local"); put(root / "cloud" / "battle.gz", "cloud");
		const bool aliases = fs::exists(root / "cloud" / "Battle.gz");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == (aliases ? status::conflict : status::merged));
		CHECK(get(root / "local" / "Battle.gz") == "local" && get(root / "cloud" / "battle.gz") == "cloud");
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "Battle.gz", "local"); put(root / "local" / "other", "defer batch");
		put(root / "cloud" / ".Battle.gz.icloud", "pending");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::pending_download && result.pending_downloads.size() == 1);
		CHECK(result.pending_downloads == std::vector<std::string>{"Battle.gz"});
		CHECK(!fs::exists(root / "cloud" / "Battle.gz"));
		CHECK(!fs::exists(root / "cloud" / "other"));
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "cloud" / "...icloud", "invalid pending name");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::unsafe_entry && result.pending_downloads.empty());
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "safe", "local"); fs::create_symlink("safe", root / "local" / "link");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::unsafe_entry && !fs::exists(root / "cloud" / "safe"));
		CHECK(get(root / "local" / "safe") == "local");
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "x.revival-tmp", "keep"); put(root / "local" / "safe", "local");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::unsafe_entry && !fs::exists(root / "cloud" / "safe"));
		CHECK(get(root / "local" / "x.revival-tmp") == "keep");
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "same", "identical"); put(root / "cloud" / "same", "identical");
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::merged && result.uploaded == 0 && result.downloaded == 0);
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "source", "data"); put(root / "cloud" / "target", "keep");
		struct stat source {};
		CHECK(::lstat((root / "local" / "source").c_str(), &source) == 0);
		std::string detail;
		CHECK(revival_cloud::copy_new((root / "local/source").string(), (root / "cloud/target").string(), source, detail) == revival_cloud::copy_status::conflict);
		CHECK(get(root / "cloud/target") == "keep");
		for(const auto& item : fs::directory_iterator(root / "cloud")) CHECK(item.path().filename() == "target");
		CHECK(revival_cloud::copy_new((root / "local/missing").string(), (root / "cloud/new").string(), source, detail) == revival_cloud::copy_status::failed);
		CHECK(!detail.empty() && !fs::exists(root / "cloud/new"));
		fs::remove_all(root);
	}
	{
		const auto root = make_case();
		put(root / "local" / "source", "before");
		struct stat stale {};
		CHECK(::lstat((root / "local/source").c_str(), &stale) == 0);
		put(root / "local" / "source", "changed after scan");
		std::string detail;
		CHECK(revival_cloud::copy_new((root / "local/source").string(), (root / "cloud/dest").string(), stale, detail) == revival_cloud::copy_status::failed);
		CHECK(detail == "source changed before copy" && !fs::exists(root / "cloud/dest"));
		fs::remove_all(root);
	}
	// Force changes at the flush boundary without relying on thread timing.
	for(const std::string scenario : {"source", "destination", "stage", "stage-failure", "in-place"}) {
		const auto root = make_case();
		const auto source = root / "local" / "Game.gz";
		const auto target = root / "cloud" / "Game.gz";
		put(source, "original");
		struct stat snapshot {};
		CHECK(::lstat(source.c_str(), &snapshot) == 0);
		fs::path other;
		auto flush = [&](int fd) {
			if(::fsync(fd) != 0) return -1;
			if(scenario == "source") {
				put(root / "local" / "new", "updated");
				fs::rename(root / "local" / "new", source);
			} else if(scenario == "destination") {
				put(target, "existing");
			} else {
				other = fs::directory_iterator(root / "cloud")->path();
				if(scenario == "in-place") {
					put(other, "modified");
					return 0;
				}
				fs::rename(other, root / "moved");
				put(other, "unrelated");
				if(scenario == "stage-failure") {
					errno = ENOSPC;
					return -1;
				}
			}
			return 0;
		};
		std::string detail;
		const auto outcome = revival_cloud::copy_new(source.string(), target.string(), snapshot, detail, flush);
		if(scenario == "destination") {
			CHECK(outcome == revival_cloud::copy_status::conflict && get(target) == "existing");
		} else {
			CHECK(outcome == revival_cloud::copy_status::failed && !fs::exists(target));
			if(scenario == "source") {
				CHECK(get(source) == "updated" && fs::is_empty(root / "cloud"));
			} else {
				CHECK(!other.empty() && get(other) == (scenario == "in-place" ? "modified" : "unrelated"));
			}
		}
		fs::remove_all(root);
	}
	if(failures) {
		std::cerr << "revival_cloud_test FAIL: " << failures << " assertion(s)\n";
		return 1;
	}
	std::cout << "revival_cloud_test PASS: migration, divergent-profile preservation, reconnect retry, placeholders, and copy-safety cases\n";
	return 0;
}
