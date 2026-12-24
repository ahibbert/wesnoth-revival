// SPDX-License-Identifier: GPL-2.0-or-later
#include "revival_cloud.hpp"

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

namespace fs = std::filesystem;
int failures = 0;
#define CHECK(expr) do { if(!(expr)) { std::cerr << __FILE__ << ':' << __LINE__ << ": " #expr " failed\n"; ++failures; } } while(false)

static void put(const fs::path& path, const std::string& value)
{
	std::ofstream file(path, std::ios::binary);
	file << value;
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
		put(root / "local" / "same", "local"); put(root / "cloud" / "same", "cloud");
		fs::last_write_time(root / "cloud" / "same", fs::last_write_time(root / "local" / "same"));
		const auto result = merge_save_directories((root / "local").string(), (root / "cloud").string());
		CHECK(result.state == status::conflict && result.uploaded == 0 && result.downloaded == 0);
		CHECK(get(root / "local" / "same") == "local" && get(root / "cloud" / "same") == "cloud");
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
	return failures ? 1 : 0;
}
