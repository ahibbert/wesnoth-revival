// SPDX-License-Identifier: GPL-2.0-or-later
// iOS adapter for device-local recovery and the title screen's Continue action.
#pragma once
#include "revival_recovery.hpp"
#include "game_version.hpp"
#include "game_errors.hpp"
#include "savegame.hpp"
#include <ctime>
#include <memory>
#include <optional>
#include <string>
#include <vector>

// BEGIN RECOVERY ADAPTER
namespace revival_saves
{
inline std::string directory()
{
	return filesystem::get_user_data_dir() + "/revival-recovery";
}

inline revival_recovery::store storage()
{
	return revival_recovery::store(directory(), [](const std::string& path) {
		// The engine selects the decompressor by extension. Open the exact
		// committed basename, never a synthetic suffix or the global index.
		const std::filesystem::path file(path);
		config saved;
		std::string errors;
		savegame::read_save_file(file.parent_path().string(), file.filename().string(), saved, &errors);
		return errors.empty() && saved.child_or_empty("snapshot").has_child("side")
			&& !saved["version"].empty()
			&& savegame::loadgame::is_version_supported(saved["version"].str());
	});
}

enum class intent { title, continue_game, automatic };

inline bool playable_file(const std::string& dir, const std::string& name)
{
	// A cached summary can survive a same-second replacement. Check the
	// actual candidate before it can veto recovery or trap Continue.
	try {
		config saved;
		std::string errors;
		savegame::read_save_file(dir, name, saved, &errors);
		if(!errors.empty() || saved["version"].empty()
			|| !savegame::loadgame::is_version_supported(saved["version"].str())) {
			return false;
		}
		// Mid-scenario saves contain a side in their snapshot. A scenario
		// boundary instead has carryover data naming the next scenario.
		return saved.child_or_empty("snapshot").has_child("side")
			|| (!saved.child_or_empty("carryover_sides_start")["next_scenario"].empty()
				&& !savegame::has_replay_data(saved));
	} catch(const game::load_game_failed&) {
		return false;
	}
}

struct continue_choice {
	std::optional<savegame::load_game_metadata> load;
	bool warn_older_recovery = false;
};

inline continue_choice choose_detailed(intent mode)
{
	auto local = storage();
	auto recovery = mode == intent::automatic ? revival_recovery::store::selection_result{local.claim_auto(), {}, false}
		: mode == intent::title ? revival_recovery::store::selection_result{local.peek(), {}, false} : local.select_detailed();
	if(mode == intent::automatic && !recovery.selected) {
		return {};
	}

	// The index already sorts newest first, with deterministic tie breaks.
	// Player files win ties because their timestamps have second precision.
	auto index = savegame::save_index_class::default_saves_dir();
	std::vector<std::string> rejected_hints;
	for(const auto& entry : index->get_saves_list()) {
		if(recovery.selected && entry.modified() < recovery.selected->saved_at) {
			break;
		}
		const auto& name = entry.name();
		static const std::string stage = ".revival-tmp";
		if(name.size() >= stage.size() && name.compare(name.size() - stage.size(), stage.size(), stage) == 0) {
			continue;
		}
		// The title only needs a visibility hint. A cached rejection can be
		// stale after a replacement that preserved the file's timestamp.
		if(mode == intent::title) {
			const auto& summary = entry.summary();
			if(summary["corrupt"].to_bool() || savegame::loadgame::is_replay_save(summary)
				|| summary["version"].empty()
				|| !savegame::loadgame::is_version_supported(summary["version"].str())) {
				if(!recovery.selected) {
					rejected_hints.push_back(name);
				}
				continue;
			}
		} else if(!playable_file(index->dir(), name)) {
			continue;
		}
		if(mode == intent::automatic) {
			return {};
		}
		savegame::load_game_metadata choice{index, name};
		choice.check_version_on_load = true;
		const bool warn = mode == intent::continue_game
			&& recovery.rejected_current_saved_at
			&& entry.modified() <= *recovery.rejected_current_saved_at;
		return {std::move(choice), warn};
	}

	// Only recheck negative title hints when no other save would expose
	// Continue. Activation always checks the file contents in time order.
	for(const auto& name : rejected_hints) {
		if(playable_file(index->dir(), name)) {
			savegame::load_game_metadata choice{index, name};
			choice.check_version_on_load = true;
			return {std::move(choice), false};
		}
	}

	if(!recovery.selected) {
		return {};
	}
	savegame::load_game_metadata choice{
		std::make_shared<savegame::save_index_class>(directory()), recovery.selected->filename};
	choice.check_version_on_load = true;
	return {std::move(choice), mode == intent::continue_game && recovery.used_previous};
}

inline std::optional<savegame::load_game_metadata> choose(intent mode)
{
	return choose_detailed(mode).load;
}
} // namespace revival_saves
