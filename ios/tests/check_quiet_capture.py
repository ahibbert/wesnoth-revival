"""Compile actual controller capture and guard functions against observable engine collaborators."""
import argparse,os,subprocess,tempfile
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument('--tree',type=Path,required=True)
args=ap.parse_args()
src=(args.tree/'src/play_controller.cpp').read_text(encoding='utf8')
def method(prefix):
    i=src.index(prefix)
    return src[i:src.index('\n}',i)+2]+'\n'
actual=method('config play_controller::to_config(')
has_quiet='bool quiet' in actual
code=r'''
#include <iostream>
#include <map>
#include <string>
#include <stdexcept>
#include <utility>
#define __IPHONEOS__ 1
#define ERR_NG std::cerr
#define _(msg) msg
int dialogs=0, attempts=0, writes=0;
bool broken=false, fail=false;
struct field {
    int n=-1;
    field& operator=(int v){n=v;return *this;}
    bool empty() const{return n<0;}
    int to_int(int fallback)const{return empty()?fallback:n;}
};
struct config {
    std::map<std::string,field> a;
    field& operator[](const char* k){return a[k];}
    config& add_child(const char*){return *this;}
};
struct aux {
    void write(config&)const{}
    const aux& labels()const{return *this;}
    void write_sourcespecs(config&)const{}
};
struct game {
    void write(config& c)const{ if(!broken)c["playing_team"]=0; c["distinct"]=79; }
};
struct data {
    int slot=42;
    data& get_replay(){return *this;}
    int get_pos()const{return 7;}
    void set_snapshot(config c){++writes;slot=c["distinct"].n;}
    void remove_snapshot(){++writes;slot=-1;}
};
namespace gui2 { void show_error_message(const char*){++dialogs;} }
namespace preferences {int save_compression_format(){return 0;}}
namespace sound {void write_music_play_list(config&){}}
namespace savegame {
struct ingame_savegame {
    data& d;
    ingame_savegame(data& in,int):d(in){}
    bool publish(int seen){++attempts;if(seen!=79)throw std::logic_error("wrong snapshot");
        if(fail)throw std::runtime_error("injected write failure");return true;}
    bool save_recovery(config c){return publish(c["distinct"].n);}
    bool save_recovery(){return publish(d.slot);}
};
}
struct play_controller {
    config level_;
    mutable data saved_game_;
    aux dummy;
    aux *gui_=&dummy,*soundsources_manager_=&dummy;
    game gamestate()const{return {};}
    config to_config(PARAM)const;
    void revival_suspend_save();
    void update_savegame_snapshot()const;
    struct scoped_savegame_snapshot {
        const play_controller& controller_;
        explicit scoped_savegame_snapshot(const play_controller&);
        ~scoped_savegame_snapshot();
    };
};
'''.replace('PARAM','bool quiet=false' if has_quiet else '')
code+=actual
for name in ('void play_controller::revival_suspend_save(', 'void play_controller::update_savegame_snapshot(',
             'play_controller::scoped_savegame_snapshot::scoped_savegame_snapshot(',
             'play_controller::scoped_savegame_snapshot::~scoped_savegame_snapshot('):
    code+=method(name)
code+=r'''
int main(){
    int errors=0;
    auto require=[&](bool ok,const char* message){if(!ok){++errors;std::cout<<"FAIL "<<message<<"\n";}};
    for(int mode=0;mode<3;mode++){
        play_controller pc;
        dialogs=attempts=writes=0;
        broken=(mode==0);fail=(mode==1);
        pc.revival_suspend_save();
        require(dialogs==0,"suspend must never open a dialog");
        require(attempts==(broken?0:1),"only valid snapshot reaches writer");
        require(writes==0 && pc.saved_game_.slot==42,"live starting slot stays untouched");
    }
    broken=true;dialogs=0;
    play_controller pc;pc.to_config();
    require(dialogs==1,"ordinary caller retains its warning");
    std::cout<<"actual controller capture: "<<errors<<" failures\n";return errors?1:0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    source=d/'fixture.cpp'
    source.write_text(code,encoding='utf8')
    binary=d/('check.exe' if os.name=='nt' else 'check')
    subprocess.run([os.getenv('CXX','c++'),'-std=c++17',str(source),'-o',str(binary)],check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
