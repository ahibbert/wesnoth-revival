// SPDX-License-Identifier: GPL-2.0-or-later
// Link with the game libraries. Optional arguments are isolated gzip save fixtures.
#include "mp_game_settings.hpp"
#include "serialization/parser.hpp"

#include <fstream>
#include <iostream>
#include <tuple>
#include <vector>

using descriptor = std::tuple<std::string, std::string, std::string>;
using contents = std::vector<descriptor>;
static int failures = 0;

static void expect(bool condition, const char* description)
{
	if(!condition) {
		std::cerr << "FAIL " << description << '\n';
		++failures;
	}
}

static contents read_content(const config& addon)
{
	contents result;
	for(const auto& c : addon.child_range("content")) {
		result.emplace_back(c["id"].str(), c["name"].str(), c["type"].str());
	}
	return result;
}

static config requirement(const contents& items)
{
	config addon;
	addon["id"] = "mainline";
	addon["name"] = "mainline";
	addon["version"] = "1.18.8";
	addon["required"] = false;
	for(const auto& [id, name, type] : items) {
		auto& child = addon.add_child("content");
		child["id"] = id;
		child["name"] = name;
		child["type"] = type;
	}
	return addon;
}

static const contents campaign{
	{"02_The_Chase", "The Chase", "scenario"},
	{"era_default", "Default", "era"},
	{"Two_Brothers", "A Tale of Two Brothers", "campaign"}
};

static void check_expansion(config saved)
{
	for(int n = 0; n < 4; ++n) {
		mp_game_settings settings(saved);
		expect(settings.addons.at("mainline").content.size() == campaign.size(), "normalized content on read");
		for(const auto& item : campaign) {
			settings.update_addon_requirements(requirement({item}));
		}
		saved = settings.to_config();
		const auto items = read_content(saved.child_or_empty("addon"));
		std::cout << "expansion " << n+1 << " count " << items.size() << '\n';
		expect(items == campaign, "expansion must retain three descriptors in order");
	}
}

int main(int argc, char** argv)
{
	config initial;
	initial.add_child("addon", requirement(campaign));
	check_expansion(initial);

	for(int i = 1; i < argc; ++i) {
		std::ifstream input(argv[i], std::ios::binary);
		if(!input) return 2;
		config save;
		read_gz(save, input);
		const auto& settings = save.child_or_empty("multiplayer");
		std::cout << "fixture " << i << " input count "
		          << read_content(settings.child_or_empty("addon")).size() << '\n';
		check_expansion(settings);
	}

	contents expected = campaign;
	expected.emplace_back("02_The_Chase", "The Chase", "resource");
	expected.emplace_back("02_The_Chase", "Different name", "scenario");
	expected.emplace_back("other", "The Chase", "scenario");
	config legacy;
	legacy.add_child("addon", requirement({campaign[0], campaign[0], campaign[1], campaign[2]}));
	mp_game_settings settings(legacy);
	auto update = requirement(expected);
	update["required"] = true;
	update["min_version"] = "1.16.0";
	settings.update_addon_requirements(update);
	update["min_version"] = "1.18.0";
	settings.update_addon_requirements(update);
	const config serialized = settings.to_config();
	const auto& addon = serialized.child_or_empty("addon");
	expect(read_content(addon) == expected, "keep distinct ids, names and types");
	expect(addon["required"].to_bool() && addon["min_version"].str() == "1.18.0", "required version escalation");
	expect(addon["version"].str() == "1.18.8", "installed version");
	expect(mp_game_settings(serialized).addons.at("mainline").content.size() == expected.size(), "stable reload");
	std::cout << failures << " failures\n";
	return failures ? 1 : 0;
}
