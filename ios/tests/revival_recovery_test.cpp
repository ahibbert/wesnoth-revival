#include "../../src/revival_recovery.hpp"
#include <cstdlib>
#include <iostream>
#include <vector>
namespace fs = std::filesystem;
using namespace revival_recovery;
static unsigned assertions = 0;
static void check(bool condition, const char* message) {
    ++assertions;
    if(!condition) { std::cerr << "FAIL: " << message << '\n'; std::exit(1); }
}
static std::string contents(const fs::path& p) {
    std::ifstream in(p, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), {});
}
static void put(const fs::path& p, const std::string& text) {
    std::ofstream out(p, std::ios::binary); out << text; out.close();
    check(bool(out), "fixture write");
}
static bool validate(const std::string& p) { return contents(p).find("snapshot:") == 0; }
int main(int argc, char** argv) {
    // Explicit scratch root, never a real save directory; cleanup only this owned subtree.
    if(argc != 2) return 2;
    const fs::path root = fs::absolute(argv[1]);
    check(root.filename() == "cycle1-test", "scratch directory boundary");
    fs::create_directories(root);
    const fs::path base = root / "recovery-core-fixture";
    check(!fs::exists(base), "fixture must be fresh");
    fs::create_directories(base);
    for(const std::string suffix : {"", ".gz", ".bz2"}) {
        const fs::path dir = base / ("suffix" + std::to_string(suffix.size()));
        store s(dir.string(), [suffix](const std::string& p) {
            check(suffix.empty() || p.substr(p.size() - suffix.size()) == suffix, "true validation suffix");
            return validate(p);
        });
        auto r = s.publish("snapshot:turn=7;gold=31", suffix, 700);
        check(r.committed && r.auto_ready && r.error.empty(), "publish suffix");
        auto selected = s.select(); check(bool(selected), "select suffix");
        check(selected->filename == "rg-" + selected->generation + suffix, "exact filename");
        check(contents(s.path(*selected)) == "snapshot:turn=7;gold=31", "exact bytes");
        check(bool(s.claim_auto()), "first auto claim");
        check(!s.claim_auto(), "no replay");
        check(bool(s.select()), "claim retains Continue");
    }
    const std::vector<std::string> failures = {
        "snapshot.open", "snapshot.write", "snapshot.write_chunk", "snapshot.flush", "snapshot.close", "snapshot.validate", "snapshot.directory",
        "manifest.open", "manifest.write", "manifest.write_chunk", "manifest.flush", "manifest.close", "manifest.rename", "manifest.directory",
        "pending.open", "pending.write", "pending.write_chunk", "pending.flush", "pending.close", "pending.rename", "pending.directory"
    };
    for(std::size_t i = 0; i < failures.size(); ++i) {
        const fs::path dir = base / ("fault" + std::to_string(i));
        store clean(dir.string(), validate);
        check(clean.publish("snapshot:old", ".gz", 1).auto_ready, "fault baseline");
        check(clean.publish("snapshot:current", ".bz2", 2).auto_ready, "fault current");
        const auto old = clean.select(); const auto manifest_before = contents(dir / "current");
        put(dir / "RevivalSuspendedSession.gz", "player-save");
        put(dir / "unknown-file", "unknown");
        bool hit = false;
        store failing(dir.string(), validate, [&](const std::string& op) {
            if(op == failures[i]) { hit = true; return false; } return true;
        });
        const result r = failing.publish("snapshot:new", ".gz", 3);
        check(hit && !r.auto_ready && !r.error.empty(), "injected failure reported");
        store reopened(dir.string(), validate);
        const auto selected = reopened.select();
        check(bool(selected), "reopen after failure");
        if(!r.committed) {
            check(contents(dir / "current") == manifest_before, "old pointer unchanged");
            check(selected->generation == old->generation, "old snapshot selected");
        } else check(contents(reopened.path(*selected)) == "snapshot:new", "committed snapshot usable");
        check(contents(dir / "RevivalSuspendedSession.gz") == "player-save", "player unchanged");
        check(contents(dir / "unknown-file") == "unknown", "unknown unchanged");
        if(r.committed && failures[i] != "pending.directory") check(!reopened.claim_auto(), "stale old pending rejected");
    }
    {
        const fs::path dir = base / "fallback"; store s(dir.string(), validate);
        s.publish("snapshot:previous", ".gz", 1); const auto previous = s.select();
        s.publish("snapshot:current", ".bz2", 2); const auto current = s.select();
        put(s.path(*current), "snapshot:tampered");
        check(s.select()->generation == previous->generation, "identity failure uses previous");
        check(!s.claim_auto(), "auto cannot load unrelated previous");
        check(!s.claim_auto(), "failed auto consumed");
        check(bool(s.select()), "failed auto retains Continue");
        store throwing(dir.string(), [current](const std::string& p) {
            if(p.find(current->filename) != std::string::npos) throw std::runtime_error("parse failure");
            return validate(p);
        });
        // Restore original bytes so the callback, rather than checksum, rejects current.
        put(s.path(*current), "snapshot:current");
        check(throwing.select()->generation == previous->generation, "validator exception falls back");
        put(dir / "rg-999-999-999.gz", "snapshot:orphan");
        check(s.select()->generation == current->generation, "interrupted unpublished generation ignored");
    }
    {
        const fs::path dir = base / "invalid"; store s(dir.string(), validate);
        check(!s.publish("bad payload", ".gz", 1).committed, "validation rejects payload");
        check(!s.publish("snapshot:x", "../bad", 1).committed, "suffix traversal rejected");
        check(!s.select(), "invalid empty store");
        put(dir / "current", "REVIVAL1\n../player 1 1 1 1\n0\n");
        check(!s.select() && !s.peek(), "manifest traversal rejected");
    }
    {
        const fs::path dir = base / "retention"; store s(dir.string(), validate);
        fs::create_directories(dir); put(dir / "rg-unknown.gz", "owned-looking unknown");
        for(int i=0; i<12; ++i) check(s.publish("snapshot:" + std::to_string(i), ".gz", i).auto_ready, "retention commit");
        unsigned generations=0;
        for(const auto& entry : fs::directory_iterator(dir)) if(entry.path().filename().string().find("rg-") == 0) ++generations;
        check(generations == 3, "two retained generations plus unknown");
        check(contents(dir / "rg-unknown.gz") == "owned-looking unknown", "unknown generation preserved");
    }
    {
        const fs::path dir = base / "claim"; store s(dir.string(), validate);
        s.publish("snapshot:claim", "", 1);
        store denied(dir.string(), validate, [](const std::string& op) { return op != "claim.rename"; });
        check(!denied.claim_auto(), "claim denial quiet"); check(bool(s.claim_auto()), "claim denial preserves pending");
        s.publish("snapshot:claim2", "", 2);
        store unsynced(dir.string(), validate, [](const std::string& op) { return op != "claim.directory"; });
        check(!unsynced.claim_auto() && !s.claim_auto(), "claim sync failure consumed without replay");
        check(s.publish("snapshot:disarm", "", 3).auto_ready, "disarm baseline");
        check(s.disarm_auto() && !s.claim_auto() && bool(s.select()), "disarm consumes only indication");
        check(s.disarm_auto(), "disarm absent idempotent");
    }
    fs::remove_all(base);
    std::cout << "PASS recovery core: " << assertions << " assertions; " << failures.size() << " publish boundaries\n";
}
