"""Exercise native URL and local preflight decisions on disposable files using Foundation.
No UIKit presentation, network access or real app data. Run on macOS using Apple clang.
"""
from pathlib import Path
import argparse, subprocess, tempfile
p=argparse.ArgumentParser()
p.add_argument("--tree",type=Path,required=True)
args=p.parse_args()
source=(args.tree/'src/revival_open_ios.mm').read_text()
prefix=r'''
#import <Foundation/Foundation.h>
#include <vector>
#include <string>
#include <algorithm>
#include <set>
#include <iostream>
#include <cstdlib>
#include <filesystem>
namespace fs=std::filesystem;
namespace game_config { std::string path; }
namespace filesystem {
struct other_version_dir {std::string version, path;};
std::string base;
std::string get_user_data_dir(){return base+"/Game";}
std::string get_user_config_dir(){return get_user_data_dir();}
std::string get_cache_dir(){return get_user_data_dir()+"/cache";}
std::string get_saves_dir(){return get_user_data_dir()+"/saves";}
std::string get_logs_dir(){return get_user_data_dir()+"/logs";}
std::string get_addons_dir(){return get_user_data_dir()+"/data/add-ons";}
std::string get_screenshot_dir(){return get_user_data_dir()+"/screenshots";}
std::vector<other_version_dir> find_other_version_saves_dirs(){return {{"1.16",base+"/Old/saves"}};}
}
'''
if "// BEGIN OPENER POLICY" in source:
    policy=source.split("// BEGIN OPENER POLICY",1)[1].split("// END OPENER POLICY",1)[0]
else:
    # Stage 13b baseline. Isolate exactly the pure decisions from UIKit presentation.
    policy=source[source.index("NSString* string_from_utf8"):source.index("UIViewController* active_controller")]
    policy+=source[source.index("bool is_save_root"):source.index("void show_file_options")]
    policy+=source[source.rindex("bool path_is_allowed"):source.index("void show_directory")]
    policy+=r'''
bool direct_file(NSString* requested) {
    NSString* root=nil;
    return path_is_allowed(requested, &root) && is_exportable_file(root,requested);
}
bool exact_root(NSString* requested) {
    NSString* root=nil;
    return path_is_allowed(requested,&root) && [root isEqualToString:requested];
}
'''
    parts=source.split("bool open_web_url(",1)[1]
    policy+='\nbool valid_web(const std::string& url){'+parts[parts.index('NSString* value ='):parts.index('if(!controller')]+ 'return !('+parts.split('if(!parts || ',1)[1].split(') {',1)[0]+') && parts.URL != nil;}\n'
    policy+='\nbool visible_name(NSString* name){return !forbidden_component(name);}\n'
tests=r'''
int main(int argc,char** argv) { @autoreleasepool {
  filesystem::base=argv[1]; game_config::path=filesystem::base+"/App";
  int failures=0,checks=0;
  auto check=[&](bool ok,const char* name){++checks;if(!ok){std::cout<<"FAIL "<<name<<std::endl;++failures;}};
  auto direct=[&](const std::string& suffix) {return direct_file([NSString stringWithUTF8String:(filesystem::base+suffix).c_str()]);};
  check(direct("/Game/screenshots/map.png"),"direct saved screenshot");
  check(direct("/Game/logs/wesnoth.log"),"direct log");
  check(!direct("/Game/preferences"),"private preferences");
  check(!direct("/Game/screenshots/alias.png"),"symlink exclusion");
  check(!direct("/Game/screenshots/gone.png"),"missing file");
  check(!direct("/Game/screenshots/folder.png"),"directory is not a file");
  check(!direct("/Game/screenshots/../preferences"),"parent traversal");
  check(!policy_within("/Game/screenshots/map.png",""),"missing root must never match an absolute path");
  NSString* gone=[NSString stringWithUTF8String:(filesystem::base+"/Game/gone").c_str()];
  NSString* existing=[NSString stringWithUTF8String:(filesystem::base+"/Game/preferences").c_str()];
  check(policy_root_for(existing,@[gone])==nil,"disappeared root is ineligible");
  check(!valid_web(std::string("https://example.invalid/")+char(0xff)),"invalid UTF-8");
  check(!valid_web("https://@example.invalid/"),"no empty credentials");
  check(!visible_name(@"credentials-aes"),"private credentials");
  check(direct("/Game/saves/Turn 1"),"uncompressed player save");
  check(direct("/Old/saves/Scenario.gz"),"older version gzip save");
  check(!direct("/Game/saves/Autosave.gz.revival-tmp"),"unfinished staging not exportable");
  check(exact_root([NSString stringWithUTF8String:(filesystem::base+"/Game/data/add-ons").c_str()]),"nested add-ons root");
  check(!exact_root([NSString stringWithUTF8String:(filesystem::base+"/Game/revival-recovery").c_str()]),"private recovery directory");
  check(visible_name(@"Stage 1 - Victory.gz"),"legitimate save containing Stage");
  check(!visible_name(@"save.gz.revival-tmp"),"ignore unfinished cloud copies");
  check(!visible_name(@"revival-recovery")&&!visible_name(@".hidden"),"no private recovery or dotfile");
  check(valid_web("https://web.libera.chat/#wesnoth"),"legitimate anchor");
  check(valid_web("https://forums.wesnoth.org:443/"),"explicit HTTPS port");
  check(!valid_web("file:///private/not-a-url"),"no file URLs");
  check(!valid_web("https://name:password@example.invalid/"),"no credentials");
  check(!valid_web("https://example.invalid/a\nb"),"no embedded control");
  check(!valid_web(std::string("https://example.invalid/")+char(0)+"trailing"),"no embedded NUL");
  std::cout<<checks<<" checks, "<<failures<<" failures"<<std::endl;return failures?1:0;
}}
'''
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    for name in ['Game/screenshots/folder.png','Game/logs','Game/saves','Game/cache','Game/data/add-ons','Game/revival-recovery','Old/saves','App']:
        (root/name).mkdir(parents=True,exist_ok=True)
    for name in ['Game/screenshots/map.png','Game/logs/wesnoth.log','Game/preferences','Game/saves/Turn 1','Old/saves/Scenario.gz','Game/saves/Autosave.gz.revival-tmp']:
        (root/name).write_bytes(b'disposable')
    (root/'Game/screenshots/alias.png').symlink_to(root/'Game/preferences')
    (root/'probe.mm').write_text(prefix+policy+tests)
    subprocess.run(['xcrun','clang++','-std=c++17','-fobjc-arc','-framework','Foundation',str(root/'probe.mm'),'-o',str(root/'probe')],check=True)
    raise SystemExit(subprocess.run([str(root/'probe'),str(root)],timeout=12).returncode)
