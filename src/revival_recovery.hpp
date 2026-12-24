#ifndef REVIVAL_RECOVERY_HPP
#define REVIVAL_RECOVERY_HPP

// Device-local recovery storage. Callers serialize and finish compression first.
// One writer per directory; no game, UI, cloud, or version-policy dependencies.
#include <atomic>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <functional>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
#include <limits>
#include <stdexcept>
#include <sys/stat.h>
#include <fcntl.h>
#ifdef _WIN32
#include <io.h>
#include <process.h>
#include <windows.h>
#else
#include <unistd.h>
#include <sys/stat.h>
#endif

namespace revival_recovery {
struct snapshot {
    std::string filename, generation;
    std::uint64_t size = 0, identity = 0;
    std::int64_t saved_at = 0;
};
struct result {
    bool committed = false, auto_ready = false;
    std::string error;
};
// Returning false injects a failure immediately before the named operation.
using fault_hook = std::function<bool(const std::string&)>;
using validator = std::function<bool(const std::string&)>;

class store {
    std::filesystem::path dir_;
    validator validate_;
    fault_hook hook_;
    struct manifest { snapshot current, previous; bool has_previous = false; };
    static constexpr std::uint64_t max_size = 256ULL * 1024 * 1024;
    bool permit(const std::string& op) const { return !hook_ || hook_(op); }
    static bool suffix_ok(const std::string& s) { return s.empty() || s == ".gz" || s == ".bz2"; }
    static bool id_ok(const std::string& s) {
        if(s.empty() || s.size() > 96) return false;
        for(char c : s) if((c < '0' || c > '9') && c != '-') return false;
        return true;
    }
    static bool record_ok(const snapshot& s) {
        if(!id_ok(s.generation) || !s.size || s.size > max_size) return false;
        const std::string base = "rg-" + s.generation;
        return s.filename == base || s.filename == base + ".gz" || s.filename == base + ".bz2";
    }
    static std::uint64_t identity(const std::string& bytes) {
        // Accidental-damage identity, not an authenticity/security primitive.
        std::uint64_t value = 14695981039346656037ULL;
        for(unsigned char c : bytes) { value ^= c; value *= 1099511628211ULL; }
        return value;
    }
    static std::string unique_id() {
        static std::atomic<unsigned long long> serial{0};
        auto ticks = std::chrono::system_clock::now().time_since_epoch().count();
#ifdef _WIN32
        const int pid = _getpid();
#else
        const int pid = getpid();
#endif
        return std::to_string(static_cast<unsigned long long>(ticks)) + "-" + std::to_string(pid) + "-" + std::to_string(++serial);
    }
    bool read(const std::filesystem::path& p, std::string& out, std::uint64_t limit) const {
        std::error_code ec;
        const auto size = std::filesystem::file_size(p, ec);
        if(ec || size > limit) return false;
        std::ifstream in(p, std::ios::binary);
        if(!in) return false;
        out.resize(static_cast<std::size_t>(size));
        if(size) in.read(&out[0], static_cast<std::streamsize>(size));
        return bool(in) && in.peek() == std::char_traits<char>::eof();
    }
    bool write_new(const std::filesystem::path& p, const std::string& data, const std::string& kind) const {
        if(!permit(kind + ".open")) return false;
#ifdef _WIN32
        const int fd = _wopen(p.c_str(), _O_WRONLY | _O_CREAT | _O_EXCL | _O_BINARY, _S_IREAD | _S_IWRITE);
#else
        const int fd = ::open(p.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
#endif
        if(fd < 0) return false;
        bool ok = permit(kind + ".write");
        std::size_t offset = 0;
        while(ok && offset < data.size()) {
            const auto amount = (std::min)(data.size() - offset, std::size_t(1024 * 1024));
#ifdef _WIN32
            const int n = _write(fd, data.data() + offset, static_cast<unsigned>(amount));
#else
            const auto n = ::write(fd, data.data() + offset, amount);
#endif
            if(n <= 0) ok = false; else offset += static_cast<std::size_t>(n);
            if(ok && !permit(kind + ".write_chunk")) ok = false;
        }
        if(ok) {
            ok = permit(kind + ".flush");
#ifdef _WIN32
            if(ok) ok = _commit(fd) == 0;
#else
            if(ok) ok = ::fsync(fd) == 0;
#endif
        }
        const bool close_allowed = permit(kind + ".close");
#ifdef _WIN32
        const bool closed = _close(fd) == 0;
#else
        const bool closed = ::close(fd) == 0;
#endif
        ok = ok && closed && close_allowed;
        if(!ok) { std::error_code ec; std::filesystem::remove(p, ec); }
        return ok;
    }
    bool replace(const std::filesystem::path& from, const std::filesystem::path& to, const std::string& op) const {
        if(!permit(op)) return false;
#ifdef _WIN32
        return MoveFileExW(from.c_str(), to.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
#else
        return ::rename(from.c_str(), to.c_str()) == 0;
#endif
    }
    bool sync_dir(const std::string& op) const {
        if(!permit(op)) return false;
#ifdef _WIN32
        // Windows test adapter: MoveFileEx WRITE_THROUGH above. iOS uses fsync.
        return true;
#else
        const int fd = ::open(dir_.c_str(), O_RDONLY);
        if(fd < 0) return false;
        const bool ok = ::fsync(fd) == 0;
        const bool closed = ::close(fd) == 0;
        return ok && closed;
#endif
    }
    static void emit_record(std::ostream& out, const snapshot& s) {
        out << s.filename << ' ' << s.generation << ' ' << s.size << ' ' << s.identity << ' ' << s.saved_at << '\n';
    }
    static bool parse_record(std::istream& in, snapshot& s) {
        return bool(in >> s.filename >> s.generation >> s.size >> s.identity >> s.saved_at) && record_ok(s);
    }
    bool read_manifest(manifest& m) const {
        std::string data, magic; int previous = 0;
        if(!read(dir_ / "current", data, 2048)) return false;
        std::istringstream in(data);
        if(!(in >> magic) || magic != "REVIVAL1" || !parse_record(in, m.current) || !(in >> previous) || (previous != 0 && previous != 1)) return false;
        m.has_previous = previous == 1;
        if(m.has_previous && (!parse_record(in, m.previous) || m.previous.generation == m.current.generation)) return false;
        in >> std::ws;
        return in.eof();
    }
    bool valid(const snapshot& s, bool parse) const {
        if(!record_ok(s)) return false;
        std::string bytes;
        if(!read(dir_ / s.filename, bytes, max_size) || bytes.size() != s.size || identity(bytes) != s.identity) return false;
        if(!parse) return true;
        try { return validate_ && validate_((dir_ / s.filename).string()); }
        catch(...) { return false; }
    }
    void remove_owned(const std::filesystem::path& p) const { std::error_code ec; std::filesystem::remove(p, ec); }
public:
    struct selection_result {
        std::optional<snapshot> selected;
        std::optional<std::int64_t> rejected_current_saved_at;
        bool used_previous = false;
    };
    store(std::string directory, validator validate, fault_hook hook = {})
        : dir_(std::move(directory)), validate_(std::move(validate)), hook_(std::move(hook)) {}
    std::string path(const snapshot& s) const { return record_ok(s) ? (dir_ / s.filename).string() : std::string(); }
    // Metadata-only title hint; activation MUST call select() again.
    std::optional<snapshot> peek() const noexcept {
        try {
            manifest m; if(!read_manifest(m)) return {};
            std::error_code ec;
            if(std::filesystem::file_size(dir_ / m.current.filename, ec) == m.current.size && !ec) return m.current;
            ec.clear();
            if(m.has_previous && std::filesystem::file_size(dir_ / m.previous.filename, ec) == m.previous.size && !ec) return m.previous;
        } catch(...) {}
        return {};
    }
    selection_result select_detailed() const noexcept {
        selection_result answer;
        try {
            manifest m; if(!read_manifest(m)) return answer;
            if(valid(m.current, true)) { answer.selected = m.current; return answer; }
            answer.rejected_current_saved_at = m.current.saved_at;
            if(m.has_previous && valid(m.previous, true)) {
                answer.selected = m.previous;
                answer.used_previous = true;
            }
        } catch(...) {}
        return answer;
    }
    std::optional<snapshot> select() const noexcept {
        return select_detailed().selected;
    }
    result publish(const std::string& bytes, const std::string& suffix, std::int64_t saved_at) noexcept {
        result answer;
        std::filesystem::path generation_path, manifest_stage, pending_stage;
        bool generation_owned = false, manifest_owned = false, pending_owned = false;
        try {
            if(bytes.empty() || bytes.size() > max_size || !suffix_ok(suffix)) { answer.error = "invalid snapshot input"; return answer; }
            std::error_code ec;
            std::filesystem::create_directories(dir_, ec);
            if(ec) { answer.error = "recovery directory"; return answer; }
            manifest old, next; const bool had_old = read_manifest(old);
            next.current.generation = unique_id();
            next.current.filename = "rg-" + next.current.generation + suffix;
            next.current.size = bytes.size(); next.current.identity = identity(bytes); next.current.saved_at = saved_at;
            generation_path = dir_ / next.current.filename;
            // Exclusive-created final generation is invisible until manifest publication.
            if(!write_new(generation_path, bytes, "snapshot")) { answer.error = "snapshot write/flush/close"; return answer; }
            generation_owned = true;
            if(!permit("snapshot.validate") || !valid(next.current, true)) throw std::runtime_error("snapshot validation");
            if(had_old) {
                if(valid(old.current, true)) { next.previous = old.current; next.has_previous = true; }
                else if(old.has_previous && valid(old.previous, true)) { next.previous = old.previous; next.has_previous = true; }
            }
            if(!sync_dir("snapshot.directory")) throw std::runtime_error("snapshot directory sync");
            std::ostringstream text; text << "REVIVAL1\n"; emit_record(text, next.current); text << (next.has_previous ? 1 : 0) << '\n';
            if(next.has_previous) emit_record(text, next.previous);
            manifest_stage = dir_ / ("manifest-stage-" + next.current.generation);
            manifest_owned = write_new(manifest_stage, text.str(), "manifest");
            if(!manifest_owned || !replace(manifest_stage, dir_ / "current", "manifest.rename")) throw std::runtime_error("manifest publication");
            answer.committed = true; // Namespace commit happened even if subsequent durability/indication fails.
            if(!sync_dir("manifest.directory")) throw std::runtime_error("manifest directory sync");
            pending_stage = dir_ / ("pending-stage-" + next.current.generation);
            pending_owned = write_new(pending_stage, next.current.generation + "\n", "pending");
            if(!pending_owned || !replace(pending_stage, dir_ / "pending", "pending.rename") || !sync_dir("pending.directory")) throw std::runtime_error("pending publication");
            answer.auto_ready = true;
            // Retire only a verified generation explicitly owned by the prior manifest.
            if(had_old && old.has_previous && old.previous.generation != next.previous.generation && valid(old.previous, false)) remove_owned(dir_ / old.previous.filename);
        } catch(const std::exception& e) { answer.error = e.what(); }
          catch(...) { answer.error = "recovery operation failed"; }
        if(!answer.committed && generation_owned) remove_owned(generation_path);
        if(manifest_owned) remove_owned(manifest_stage);
        if(pending_owned) remove_owned(pending_stage);
        return answer;
    }
    // Consumes pending without parsing or touching committed generations.
    bool disarm_auto() noexcept {
        std::filesystem::path claimed;
        try {
            claimed = dir_ / ("disarmed-" + unique_id());
            std::error_code ec;
            if(!std::filesystem::exists(dir_ / "pending", ec)) return !ec;
            if(!replace(dir_ / "pending", claimed, "disarm.rename")) return false;
            const bool synced = sync_dir("disarm.directory");
            remove_owned(claimed);
            return synced;
        } catch(...) { if(!claimed.empty()) remove_owned(claimed); return false; }
    }
    std::optional<snapshot> claim_auto() noexcept {
        std::filesystem::path claimed;
        try {
            claimed = dir_ / ("claimed-" + unique_id());
            // rename consumes the source atomically; concurrent claimers cannot replay it.
            if(!replace(dir_ / "pending", claimed, "claim.rename")) return {};
            if(!sync_dir("claim.directory")) { remove_owned(claimed); return {}; }
            std::string token; manifest m;
            const bool matches = read(claimed, token, 128) && read_manifest(m) && token == m.current.generation + "\n";
            remove_owned(claimed);
            if(matches && valid(m.current, true)) return m.current;
        } catch(...) { if(!claimed.empty()) remove_owned(claimed); }
        return {};
    }
};
} // namespace revival_recovery
#endif
