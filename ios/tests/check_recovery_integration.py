"""Compile real port entry points against a tiny deterministic engine fixture.
Run with --tree pointing at either a pristine checkout or a patched checkout.
Only the test's own temporary directory is used for saves. No Apple SDK required.
Includes same-timestamp replacements behind stale negative cache entries.
The deterministic index and parser stubs exercise launcher selection separately from native WML tests.
"""
import argparse, os, pathlib, subprocess, tempfile, textwrap
P = pathlib.Path
parser = argparse.ArgumentParser()
parser.add_argument("--tree", type=P, default=P(__file__).resolve().parents[2])
parser.add_argument("--cxx", default=os.environ.get("CXX","c++"))
args = parser.parse_args()
src = args.tree.resolve() / "src"

def definition(name, file):
    body = (src/file).read_text(encoding="utf8")
    first = body.index(name)
    return body[first:body.index("\n}",first)+2] + "\n"

fixture = r'''
#include <algorithm>
#include <cassert>
#include <chrono>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>
#include <utility>
#define __IPHONEOS__ 1
#define PLAIN_LOG std::cerr
#define ERR_GENERAL std::cerr
#define ERR_NG std::cerr
#define _(msg) msg
struct commandline_options { bool nogui=false; };
namespace filesystem {
std::string get_user_data_dir(){ return std::filesystem::current_path().string(); }
void revival_icloud_sync_saves() {}
}
namespace gui2 {
inline int errors=0, prompts=0, response=1;
namespace retval { constexpr int OK=1, CANCEL=0; }
namespace dialogs {
bool confirm_older_save(){++prompts;return response==retval::OK;}
}
void show_error_message(const std::string&){++errors;}
}
namespace game { struct load_game_failed {}; }
struct value {
    std::string v;
    bool to_bool(bool fallback=false)const{return v.empty()?fallback:v=="yes";}
    bool empty()const{return v.empty();}
    std::string str()const{return v;}
};
struct config {
    std::map<std::string,value> fields;
    std::vector<config> replays;
    bool empty()const{return fields.empty()&&replays.empty();}
    const std::vector<config>& child_range(const std::string& k)const{
        assert(k=="replay");return replays;
    }
    value operator[](const std::string& k)const{auto it=fields.find(k);return it==fields.end()?value{}:it->second;}
    bool has_child(const std::string& k)const{
        if(k=="snapshot"||k=="side")return !fields.count("fixture_no_snapshot");
        return k=="replay"&&!replays.empty();
    }
    bool validate_wml()const{return fields.count("invalid")==0;}
    const config& child_or_empty(const std::string&)const{return *this;}
};
struct version_info {
    std::string s;
    version_info(const std::string& v):s(v){}
    int major_version()const{return 1;}
    int minor_version()const{return s=="1.18.8"?18:10;}
    bool operator==(const version_info& o)const{return s==o.s;}
    bool operator!=(const version_info& o)const{return !(*this==o);}
    bool operator<(const version_info& o)const{return s<o.s;}
};
namespace game_config {
const version_info wesnoth_version(std::string("1.18.8")), min_savegame_version(std::string("1.16.0")), test_version(std::string("test"));
}
namespace preferences { std::string ext; std::string save_compression_format(){return ext;} }
namespace compression { std::string format_extension(std::string ext){return ext;} }
namespace savegame {
inline int recovery_attempts=0, recovery_publishes=0;
inline bool fail_recovery=false;
struct save_info {
    std::string n; std::time_t t; config data;
    const std::string& name()const{return n;}
    std::time_t modified()const{return t;}
    const config& summary()const{return data;}
};
struct save_index_class {
    std::string dir_;
    std::vector<save_info> list;
    explicit save_index_class(std::string d):dir_(d){}
    static std::shared_ptr<save_index_class> default_saves_dir(){static auto index=std::make_shared<save_index_class>("saves");return index;}
    const std::vector<save_info>& get_saves_list(){return list;}
    const std::string& dir()const{return dir_;}
};
struct load_game_metadata {
    std::shared_ptr<save_index_class> manager;
    std::string filename;
    bool check_version_on_load=false;
};
struct loadgame {
    static bool is_replay_save(const config& c){return c["replay"].to_bool()&&!c["snapshot"].to_bool(true);}
    static bool is_version_supported(const version_info&);
};
inline int ordinary_reads=0;
void read_save_file(const std::string& dir,const std::string& name,config& cfg,std::string*){
    if(dir=="saves")++ordinary_reads;
    std::ifstream in(std::filesystem::path(dir)/name,std::ios::binary);
    std::string bytes;std::getline(in,bytes);
    cfg.fields.clear();cfg.replays.clear();
    if(bytes=="valid snapshot"+preferences::ext) {
        cfg.fields["version"]={"1.18.8"};
    } else if(bytes=="replay only"+preferences::ext) {
        cfg.fields["version"]={"1.18.8"};
        cfg.fields["fixture_no_snapshot"]={"yes"};
        cfg.replays.emplace_back().fields["command"]={"yes"};
    } else if(bytes.rfind("boundary:",0)==0||bytes.rfind("midgame:",0)==0) {
        cfg.fields["version"]={"1.18.8"};
        if(bytes.rfind("boundary:",0)==0) {
            cfg.fields["fixture_no_snapshot"]={"yes"};
            cfg.fields["next_scenario"]={"02_The_Chase"};
        }
        for(char block:bytes.substr(bytes.find(':')+1)){
            assert(block=='e'||block=='c');
            auto& replay=cfg.replays.emplace_back();
            if(block=='c')replay.fields["command"]={"yes"};
        }
    } else if(bytes=="unsupported snapshot"+preferences::ext) {
        cfg.fields["version"]={"1.10.0"};
    } else if(bytes=="no version snapshot"+preferences::ext) {
        // Actual snapshot shape, but the required version is absent.
    } else {
        throw game::load_game_failed{};
    }
}
struct ingame_savegame {
    std::string ext;
    ingame_savegame(int,std::string s):ext(s){}
    bool save_game_automatic(bool,const std::string& base){
        std::ofstream("saves/"+base+ext)<<"valid snapshot"<<ext;
        save_index_class::default_saves_dir()->list={{base+ext,std::time(nullptr),{}}};
        return true;
    }
    bool save_recovery(config snapshot);
};
}
struct play_controller{
    int saved_game_=0;
    bool invalid_snapshot=false;
    config to_config(bool quiet=false){
        config c;
        if(invalid_snapshot){
            if(quiet) throw std::runtime_error("invalid replay/team");
            gui2::show_error_message("ordinary corrupt snapshot dialog");
        }
        return c;
    }
    void revival_suspend_save();
};
struct scoped_savegame_snapshot{explicit scoped_savegame_snapshot(play_controller&){}};
struct game_launcher{
    inline static int load_calls=0;
    std::optional<savegame::load_game_metadata> load_data_;
    commandline_options cmdline_opts_;
    bool revival_startup_=true;
    bool load_game(){++load_calls;return bool(load_data_);}
    std::string latest_save_name();
    bool load_latest_save();
    void revival_restore_suspended_session();
};
'''
patched = (src/"revival_saves.hpp").exists()
if patched:
    fixture += '#include "revival_recovery.hpp"\n'
    if 'savegame::has_replay_data(' in (src/"revival_saves.hpp").read_text(encoding="utf8"):
        fixture += 'namespace savegame {\n'+definition('bool has_replay_data(', 'save_index.cpp')+'}\n'
    fixture += (src/"revival_saves.hpp").read_text(encoding="utf8").split("// BEGIN RECOVERY ADAPTER\n",1)[1]
    fixture += 'namespace savegame {\n'+definition('bool loadgame::is_version_supported(', 'savegame.cpp')+'}\n'
    fixture += r'''
bool savegame::ingame_savegame::save_recovery(config snapshot){
    ++recovery_attempts;
    if(fail_recovery) return false;
    if(!snapshot.validate_wml()) return false;
    ++recovery_publishes;
    return revival_saves::storage().publish("valid snapshot"+ext,ext,std::time(nullptr)).committed;
}
'''
for fn in ["std::string game_launcher::latest_save_name()", "bool game_launcher::load_latest_save()", "void game_launcher::revival_restore_suspended_session()"]:
    fixture += definition(fn,"game_launcher.cpp")
fixture += definition("void play_controller::revival_suspend_save()", "play_controller.cpp")
fixture += r'''
int main(int argc,char** argv){
    namespace fs=std::filesystem;
    preferences::ext=argv[1];
    fs::create_directory("saves");
    play_controller pc;
    game_launcher launcher;
    auto index=savegame::save_index_class::default_saves_dir();
    const std::string manual="saves/RevivalSuspendedSession"+preferences::ext;
    std::ofstream(manual)<<"player file";
    int failed=0;
    auto check=[&](bool ok,const char* test){if(!ok){++failed;std::cerr<<"FAIL "<<test<<"\n";}};
    pc.invalid_snapshot=true;
    pc.revival_suspend_save();
    check(gui2::errors==0,"invalid recovery capture is quiet");
    check(savegame::recovery_attempts==0&&savegame::recovery_publishes==0,"invalid recovery never reaches writer");
    {std::ifstream in(manual);std::string slot;std::getline(in,slot);check(slot=="player file","invalid capture preserves seeded slot");}
    pc.to_config(false);
    check(gui2::errors==1,"ordinary snapshot keeps corrupt-file dialog");
    pc.invalid_snapshot=false;
    savegame::fail_recovery=true;
    pc.revival_suspend_save();
    {std::ifstream in(manual);std::string slot;std::getline(in,slot);check(slot=="player file","failed recovery preserves seeded slot");}
    savegame::fail_recovery=false;
    pc.revival_suspend_save();
    {std::ifstream in(manual);std::string slot;std::getline(in,slot);check(slot=="player file","successful recovery preserves seeded slot");}
    launcher.revival_restore_suspended_session();
    check(bool(launcher.load_data_),"cold restoration");
    if(launcher.load_data_) {
        auto& request=*launcher.load_data_;
        check(fs::exists(fs::path(request.manager->dir())/request.filename),"exact saved path");
        check(request.filename.substr(request.filename.size()-preferences::ext.size())==preferences::ext,"true compression suffix");
    }
    std::string original;std::getline(std::ifstream(manual),original);
    check(original=="player file","same-name player save preserved");
    launcher.load_data_.reset();
    launcher.revival_restore_suspended_session();
    check(!launcher.load_data_,"no automatic replay after claim");
    check(launcher.load_latest_save(),"Continue after claim");
    launcher.load_data_.reset();
    pc.revival_suspend_save();
    config good;good.fields["version"]={"1.18.8"};
    config bad=good;bad.fields["corrupt"]={"yes"};
    config replay=good;replay.fields["replay"]={"yes"};replay.fields["snapshot"]={"no"};
    config old=good;old.fields["version"]={"1.10.0"};
    auto t=std::time(nullptr)+20;
    std::ofstream("saves/newer")<<"valid snapshot"<<preferences::ext;
    index->list={{"partial.revival-tmp",t+4,good},{"bad",t+3,bad},{"replay",t+2,replay},{"old",t+1,old},{"newer",t,good}};
    launcher=game_launcher{};
    launcher.revival_restore_suspended_session();
    check(!launcher.load_data_,"newer manual wins automatic guard");
    check(launcher.latest_save_name()=="newer","skip corrupt, stage, unsupported and replay");
    check(launcher.load_latest_save()&&launcher.load_data_->filename=="newer"&&launcher.load_data_->check_version_on_load,"preserve Load version gate");
    // Keep the same cached summary and timestamp but replace the file with bad bytes.
    const auto mtime=fs::last_write_time("saves/newer");
    std::ofstream("saves/newer",std::ios::trunc)<<"incomplete";
    fs::last_write_time("saves/newer",mtime);
    pc.revival_suspend_save();
    launcher=game_launcher{};
    launcher.revival_restore_suspended_session();
    check(launcher.load_data_&&launcher.load_data_->filename!="newer","stale cached summary must not veto valid recovery");
    launcher.load_data_.reset();
    check(launcher.load_latest_save()&&launcher.load_data_->filename!="newer","stale cached summary must not trap Continue");
    pc.revival_suspend_save();
    launcher.load_data_.reset();
    launcher.revival_restore_suspended_session();
    check(!launcher.load_data_,"returning to title must not relaunch the game");
    launcher=game_launcher{};
    launcher.revival_restore_suspended_session();
    check(!launcher.load_data_,"clean return to title disarms the next cold launch");

    // A damaged newest committed generation must disclose that Continue is older.
    auto store=revival_saves::storage();
    auto seed=store.select();
    const auto base_time=seed ? seed->saved_at-20 : std::int64_t(1700000000);
    const auto first_publish=store.publish("valid snapshot"+preferences::ext,preferences::ext,base_time);
    const auto second_publish=store.publish("valid snapshot"+preferences::ext,preferences::ext,base_time+10);
    check(first_publish.committed&&second_publish.committed,"controlled generations committed");
    auto newest=store.select();
    check(bool(newest),"newest committed generation exists");
    if(newest) {
        const auto damaged_path=store.path(*newest);
        const auto before_size=fs::file_size(damaged_path);
        fs::resize_file(damaged_path,before_size-1); // truncated-current case
        gui2::response=gui2::retval::OK;
        gui2::prompts=0;
        launcher=game_launcher{};
        const auto calls_before_yes=game_launcher::load_calls;
        auto previous=store.select_detailed();
        check(launcher.load_latest_save(),"affirmative fallback opens previous generation");
        check(gui2::prompts==1,"fallback prompt shown exactly once");
        check(launcher.load_data_&&previous.selected&&launcher.load_data_->filename==previous.selected->filename&&launcher.load_data_->check_version_on_load,"affirmative uses exact previous generation with version check");
        check(previous.selected&&previous.used_previous,"truncation selects the committed previous generation");
        check(game_launcher::load_calls==calls_before_yes+1,"affirmative calls load once");
        std::string previous_bytes;
        if(previous.selected) {
            std::ifstream in(store.path(*previous.selected),std::ios::binary);
            previous_bytes.assign(std::istreambuf_iterator<char>(in),{});
        }
        launcher.load_data_=savegame::load_game_metadata{index,"stale",true};
        gui2::response=gui2::retval::CANCEL;
        const auto calls_before_no=game_launcher::load_calls;
        check(!launcher.load_latest_save(),"negative fallback does not queue a load");
        check(!launcher.load_data_&&gui2::prompts==2,"negative clears stale data and leaves title");
        check(game_launcher::load_calls==calls_before_no,"negative does not call load");

        // Same-length byte damage is independently rejected by the stored identity.
        {std::ofstream out(damaged_path,std::ios::binary|std::ios::trunc);out<<std::string(before_size,'x');}
        gui2::response=gui2::retval::OK;
        check(launcher.load_latest_save(),"same-length damage falls back with consent");
        check(gui2::prompts==3&&launcher.load_data_&&previous.selected&&launcher.load_data_->filename==previous.selected->filename&&launcher.load_data_->check_version_on_load,"same-length fallback selects exact previous generation with version check");
        check(fs::exists(damaged_path),"rejected committed bytes are retained");
        if(previous.selected) {
            std::ifstream in(store.path(*previous.selected),std::ios::binary);
            std::string after((std::istreambuf_iterator<char>(in)),{});
            check(after==previous_bytes,"fallback leaves previous committed bytes unchanged");
        }

        index->list={{"between",base_time+5,good}};
        std::ofstream("saves/between")<<"valid snapshot"<<preferences::ext;
        auto ordered=revival_saves::choose_detailed(revival_saves::intent::continue_game);
        check(ordered.load&&ordered.load->filename=="between"&&ordered.load->check_version_on_load&&ordered.warn_older_recovery,"between save beats valid previous but warns against rejected current");
        auto no_previous=store.select_detailed();
        check(no_previous.selected&&no_previous.used_previous,"damaged current still has its prior generation");
        if(!no_previous.selected||!no_previous.used_previous) return 1;
        const auto previous_path=store.path(*no_previous.selected);
        {std::ofstream out(previous_path,std::ios::binary|std::ios::trunc);out<<"broken prior";}
        gui2::response=gui2::retval::CANCEL;
        const auto calls_before_ordinary_no=game_launcher::load_calls;
        check(!launcher.load_latest_save(),"ordinary fallback cancel opens no save");
        check(!launcher.load_data_&&gui2::prompts==4&&game_launcher::load_calls==calls_before_ordinary_no,"older ordinary cancel clears stale data without loading");
        gui2::response=gui2::retval::OK;
        check(launcher.load_latest_save(),"older ordinary candidate opens after consent");
        check(launcher.load_data_&&launcher.load_data_->filename=="between"&&launcher.load_data_->check_version_on_load,"older ordinary exact filename and version check");
        check(gui2::prompts==5&&game_launcher::load_calls==calls_before_ordinary_no+1,"older ordinary affirmative prompts and loads once");

        launcher.load_data_.reset();
        gui2::response=gui2::retval::OK;
        launcher.cmdline_opts_.nogui=true;
        gui2::prompts=0;
        check(launcher.load_latest_save()&&gui2::prompts==0,"headless Continue does not show a prompt");
        launcher.cmdline_opts_.nogui=false;
        launcher.load_data_.reset();
        std::ofstream("saves/later")<<"valid snapshot"<<preferences::ext;
        index->list={{"later",base_time+11,good}};
        gui2::prompts=0;
        check(launcher.load_latest_save()&&launcher.load_data_->filename=="later"&&gui2::prompts==0,"strictly newer ordinary save has no warning");
        launcher.load_data_.reset();
        index->list={{"tie",base_time+10,good}};
        std::ofstream("saves/tie")<<"valid snapshot"<<preferences::ext;
        gui2::response=gui2::retval::CANCEL;
        check(!launcher.load_latest_save()&&gui2::prompts==1&&!launcher.load_data_,"ordinary save tied with rejected current is disclosed");
        index->list.clear();
        gui2::errors=0;
        const auto calls_before_empty=game_launcher::load_calls;
        check(!launcher.load_latest_save()&&gui2::errors==1&&!launcher.load_data_,"empty candidates keep existing error without queueing load");
        check(game_launcher::load_calls==calls_before_empty,"empty candidates do not call load");
    }
    // A usable title hint should not reparse a library of rejected files.
    index->list.clear();
    for(int i=0;i<200;++i) index->list.push_back({"replay-"+std::to_string(i),t+1,replay});
    index->list.push_back({"newer",t,good});
    const auto reads_before_title=savegame::ordinary_reads;
    check(launcher.latest_save_name()=="newer"&&savegame::ordinary_reads==reads_before_title,
          "cached positive title hint skips re-reading 200 rejected candidates");
    index->list.clear();
    // Empty replay containers accompany some serialized scenario starts.
    // A later nonempty block still makes the boundary a replay, regardless
    // of the first block. Midgame snapshots may contain replay commands.
    for(const std::string blocks:{"","e","ee","c","ec","ce"}) {
        for(const bool midgame:{false,true}) {
            const std::string file="transition"+preferences::ext;
            const std::string shape=std::string(midgame?"midgame:":"boundary:")+blocks;
            std::ofstream(fs::path("saves")/file,std::ios::binary|std::ios::trunc)<<shape;
            const bool expected=midgame||blocks.find('c')==std::string::npos;
            check(revival_saves::playable_file("saves",file)==expected,("current save shape "+shape).c_str());
            index->list={{file,t,good}};
            launcher=game_launcher{};
            const bool opened=launcher.load_latest_save();
            check(opened==expected && (opened
                    ? launcher.load_data_&&launcher.load_data_->filename==file&&launcher.load_data_->check_version_on_load
                    : !launcher.load_data_),
                  ("Continue shape "+shape).c_str());
        }
    }
    index->list.clear();
    const int existing_failures43=failed;
    const auto original_root43=fs::current_path();
    std::size_t cases43=0, checks43=0, invalid_checks43=0;
    // The summary is the cached value, not a summary synthesized from the new
    // payload. Preserve BOTH file mtime and index timestamp while replacing
    // bytes. Independent directories prevent recovery claims crossing cases.
    for(bool with_recovery43:{true,false}) {
        for(const std::string cached43:{"corrupt","replay","unsupported","empty","good"}) {
            for(const std::string actual43:{"valid","corrupt","replay","unsupported","empty"}) {
                ++cases43;
                const auto case_root43=original_root43/("cache43-"+std::to_string(cases43));
                fs::create_directories(case_root43/"saves");
                fs::current_path(case_root43);
                index->list.clear();
                gui2::response=gui2::retval::OK;
                gui2::prompts=0;
                const std::string name43="restored"+preferences::ext;
                const auto when43=std::time(nullptr);
                config cached_summary43;
                if(cached43!="empty")cached_summary43.fields["version"]={"1.18.8"};
                if(cached43=="corrupt")cached_summary43.fields["corrupt"]={"yes"};
                if(cached43=="replay") {
                    cached_summary43.fields["replay"]={"yes"};
                    cached_summary43.fields["snapshot"]={"no"};
                }
                if(cached43=="unsupported")cached_summary43.fields["version"]={"1.10.0"};
                const auto payload43=[&](const std::string& kind){
                    if(kind=="valid"||kind=="good")return "valid snapshot"+preferences::ext;
                    if(kind=="replay")return "replay only"+preferences::ext;
                    if(kind=="unsupported")return "unsupported snapshot"+preferences::ext;
                    if(kind=="empty")return "no version snapshot"+preferences::ext;
                    return std::string("damaged bytes");
                };
                const auto write43=[&](const std::string& bytes){
                    std::ofstream out(fs::path("saves")/name43,std::ios::binary|std::ios::trunc);
                    out<<bytes;out.close();
                    if(!out)throw std::runtime_error("cache43 fixture write failed");
                };
                write43(payload43(cached43));
                const auto mtime43=fs::last_write_time(fs::path("saves")/name43);
                index->list={{name43,when43,cached_summary43}};
                write43(payload43(actual43));
                fs::last_write_time(fs::path("saves")/name43,mtime43);
                auto store43=revival_saves::storage();
                std::string recovery_name43;
                if(with_recovery43) {
                    const auto published43=store43.publish("valid snapshot"+preferences::ext,preferences::ext,when43-120);
                    if(!published43.committed||!published43.auto_ready)throw std::runtime_error("cache43 recovery setup failed");
                    const auto selected43=store43.select();
                    if(!selected43)throw std::runtime_error("cache43 no recovery after publication");
                    recovery_name43=selected43->filename;
                }
                const std::string label43=std::string(with_recovery43?"recovery/":"only-save/")+cached43+"->"+actual43;
                const auto expect43=[&](bool ok,const std::string& reason){
                    ++checks43;if(actual43!="valid")++invalid_checks43;
                    check(ok,("CACHE43 "+label43+" "+reason).c_str());
                };
                expect43(fs::last_write_time(fs::path("saves")/name43)==mtime43&&index->list[0].modified()==when43,
                         "replacement preserves file and cached timestamps");
                // Verify actual eligibility independently of cached summary.
                expect43(revival_saves::playable_file("saves",name43)==(actual43=="valid"),"actual payload eligibility");
                launcher=game_launcher{};
                launcher.revival_restore_suspended_session();
                if(with_recovery43&&actual43!="valid") {
                    expect43(launcher.load_data_&&launcher.load_data_->filename==recovery_name43,
                             "invalid actual bytes must not veto healthy automatic recovery");
                } else {
                    expect43(!launcher.load_data_,"valid newer ordinary save suppresses older automatic recovery");
                }
                launcher=game_launcher{};
                const auto calls43=game_launcher::load_calls;
                const bool opened43=launcher.load_latest_save();
                if(actual43=="valid") {
                    expect43(opened43&&launcher.load_data_&&launcher.load_data_->filename==name43&&launcher.load_data_->check_version_on_load,
                             "Continue selects exact valid replacement with version gate");
                    expect43(game_launcher::load_calls==calls43+1,"Continue invokes loader once for valid replacement");
                } else if(with_recovery43) {
                    expect43(opened43&&launcher.load_data_&&launcher.load_data_->filename==recovery_name43,
                             "Continue rejects invalid actual bytes and chooses healthy recovery");
                } else {
                    expect43(!opened43&&!launcher.load_data_&&game_launcher::load_calls==calls43,
                             "invalid only-save must not queue or call loader");
                }
                if(!with_recovery43) {
                    launcher=game_launcher{};
                    if(actual43=="valid") {
                        expect43(launcher.latest_save_name()==name43,"title exposes valid replacement when it is the only save");
                    } else if(cached43!="good") {
                        expect43(launcher.latest_save_name().empty(),"rejected only-save metadata does not advertise a save");
                    }
                    // A cached-good title hint may advertise an invalid file;
                    // activation above MUST still reject its current bytes.
                }
                std::ifstream final43(fs::path("saves")/name43,std::ios::binary);
                const std::string retained43((std::istreambuf_iterator<char>(final43)),{});
                expect43(retained43==payload43(actual43)&&fs::last_write_time(fs::path("saves")/name43)==mtime43,
                         "selection preserves replacement bytes and timestamp");
                fs::current_path(original_root43);
            }
        }
    }
    index->list.clear();
    std::cout<<"CACHE43 "<<(preferences::ext.empty()?"plain":preferences::ext)<<": "<<cases43<<" cases, "<<checks43
             <<" checks ("<<invalid_checks43<<" on invalid payloads); existing failures="<<existing_failures43
             <<", added failures="<<(failed-existing_failures43)<<"\n";
    std::cout<<"fixture "<<(preferences::ext.empty()?"plain":preferences::ext)<<": "<<failed<<" failures\n";
    return failed?1:0;
}
'''
with tempfile.TemporaryDirectory(prefix="wesnoth-recovery-") as td:
    root=P(td)
    unit=root/"integration.cpp"
    unit.write_text(fixture,encoding="utf8")
    exe=root/("fixture.exe" if os.name=="nt" else "fixture")
    subprocess.run([args.cxx,"-std=c++17","-I",str(src),"-o",str(exe),str(unit)],check=True)
    failures=0
    for i,suffix in enumerate((".gz",".bz2","")):
        sub=root/str(i)
        sub.mkdir()
        rc=subprocess.run([str(exe),suffix],cwd=sub).returncode
        if rc not in (0,1):raise RuntimeError(f"fixture exited unexpectedly {rc}")
        failures+=rc
    raise SystemExit(bool(failures))
