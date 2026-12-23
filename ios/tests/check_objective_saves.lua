-- SPDX-License-Identifier: GPL-2.0-or-later
-- Usage: lua check_objective_saves.lua /path/to/checkout-or-packaged-app (Lua 5.4)
-- Load the shipped WML, persistent tag and objective scripts without a player save.
local root = assert(arg[1]) .. "/data/lua/"
local function new_game()
    wml = { valid = function() return true end }
    wesnoth = {
        kernel_type = function() return "Game Lua Kernel" end,
        textdomain = function() return function(s) return s end end,
        deprecate_api = function(_, _, _, _, fn) return fn end,
        -- intf_named_tuple copies only the outer array (lua_geti then lua_seti).
        named_tuple = function(t) return {t[1], t[2]} end,
        wml_actions = {}, game_events = {}, sides = {},
    }
    for i = 1, 8 do wesnoth.sides[i] = {side = i} end
    function wesnoth.sides.find(cfg)
        if not cfg.side then return wesnoth.sides end
        local selected = {}
        for side in tostring(cfg.side):gmatch("%d+") do
            selected[#selected+1] = assert(wesnoth.sides[tonumber(side)])
        end
        return selected
    end
    dofile(root .. "core/wml.lua")
    dofile(root .. "core/persistent_tags.lua")
    dofile(root .. "wml/objectives.lua")
end
local failures, checks = 0, 0
local function check(ok, message)
    checks = checks+1
    if not ok then failures = failures+1; print("FAIL " .. message) end
end
local function exercise(label, sides, expected)
    new_game()
    local objective = {side=sides, summary=label, {"objective", {condition="win", description="Save this text"}}}
    wesnoth.wml_actions.objectives(objective)
    local prior = objective.side
    local function capture(live)
        local saved = wesnoth.game_events.on_save()
        local found = {}
        for _, pair in ipairs(saved) do
            assert(pair[1] == "objectives")
            local value = pair[2]
            found[#found+1] = value.side
            check(value.summary == label and value[1][2].description == "Save this text", label .. " lost content")
        end
        table.sort(found)
        local records = table.concat(found, ",")
        check(records == expected, label .. " expected sides " .. expected .. ", got " .. records)
        if live then check(objective.side == prior, label .. " save mutated the live configuration") end
        return saved
    end
    local saved = capture(true)
    capture(true)
    new_game()
    wesnoth.game_events.on_load(saved)
    wesnoth.wml_actions.show_objectives({})
    for i, team in ipairs(wesnoth.sides) do
        local intended = expected == "0" or ("," .. expected .. ","):find("," .. i .. ",",1,true) ~= nil
        check((team.objectives ~= nil) == intended, label .. " reload side " .. i)
        if team.objectives then
            check(team.objectives:find(label,1,true) and team.objectives:find("Save this text",1,true), label .. " wrong content after reload")
        end
    end
    capture(false)
end
exercise("Liberty 06", "1,2", "1,2")
exercise("Northern Rebirth 10a", "1,6,7", "1,6,7")
exercise("Single side", "3", "3")
exercise("Shared default", nil, "0")
-- A common default followed by two overlapping groups. Every occurrence must
-- survive deferred conversion, and replacing one group must leave side 1 alone.
new_game()
for _, entry in ipairs({{nil, "Default"}, {"1,6,7", "Original"}, {"6,7", "Replaced"}}) do
    wesnoth.wml_actions.objectives({side=entry[1], summary=entry[2]})
end
local first = wesnoth.game_events.on_save()
local second = wesnoth.game_events.on_save()
for _, saved in ipairs({first, second}) do
    local seen = {}
    for _, pair in ipairs(saved) do
        local value = pair[2]
        check(seen[value.side] == nil, "duplicate side " .. value.side)
        seen[value.side] = value.summary
    end
    check(#saved == 4 and seen[0] == "Default" and seen[1] == "Original"
        and seen[6] == "Replaced" and seen[7] == "Replaced", "overlapping groups saved incorrectly")
    new_game()
    wesnoth.game_events.on_load(saved)
    wesnoth.wml_actions.show_objectives({})
    for i, team in ipairs(wesnoth.sides) do
        local expected = i == 1 and "Original" or (i == 6 or i == 7) and "Replaced" or "Default"
        check(team.objectives and team.objectives:find(expected, 1, true), "wrong fallback on side " .. i)
    end
end
print(string.format("%d checks, %d failed", checks, failures))
if failures ~= 0 then os.exit(1) end
