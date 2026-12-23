"""Drive the real recruitment menu methods with a controlled team, GUI and action log."""
from pathlib import Path
import argparse, os, subprocess, tempfile
p=argparse.ArgumentParser()
p.add_argument('--tree',type=Path,required=True)
args=p.parse_args()
src=args.tree.resolve()/'src'
menu=(src/'menu_events.cpp').read_text(encoding='utf8')
def method(token):
    i=menu.index(token)
    return menu[i:menu.index('\n}',i)+2]+'\n'
team=(src/'team.hpp').read_text(encoding='utf8')
accessors='\n'.join(x for x in team.splitlines() if 'last_recruit(' in x)
assert accessors.count('last_recruit(')==2
code=r'''
#include <algorithm>
#include <cassert>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>
#include <stdexcept>
#define _(s) std::string(s)
#define ERR_NG std::cerr
#define VNGETTEXT(...) std::string("unknown")
#define VGETTEXT(...) std::string("not recruited")
using t_string=std::string;
struct map_location {int x=1;static map_location null_location(){return {};}};
struct unit_type{
 std::string name;
 int cost()const{return name=="Wizard"?20:10;}
 const std::string& id()const{return name;}
};
struct types{
 std::map<std::string,unit_type> units{{"Archer",{"Archer"}},{"Wizard",{"Wizard"}}};
 const unit_type* find(const std::string& name){auto i=units.find(name);return i==units.end()?nullptr:&i->second;}
}unit_types;
struct team{
 std::string last_recruit_;
 int balance=80, bonus=0;
 int gold()const{return balance;}
 int action_bonus_count()const{return bonus;}
 void set_action_bonus_count(int v){bonus=v;}
''' + accessors + r'''
}side;
struct Board {team& get_team(int n){assert(n==1);return side;}} b;
struct Flags {
 std::string choose;
 bool accept=false, invalid=false, plan=false, fail=false, reject=false;
 int shown=0, dialogs=0;
 std::vector<std::string> planned, actual;
} f;
namespace actions {
std::set<std::string> get_recruits(int,map_location){return {"Archer","Wizard"};}
std::string find_recruit_location(int,map_location&,map_location&,const std::string&){
 return f.invalid?"not a castle":"";
}
}
namespace utils {bool contains(const std::set<std::string>& s,const std::string& k){return s.count(k)!=0;}}
namespace utils {std::string format_conjunct_list(const std::string&,const std::vector<t_string>&){return "unknown";}}
namespace gui2 {
void show_transient_message(const std::string&,const std::string&){++f.shown;}
namespace dialogs {
struct unit_recruit {
 unit_recruit(std::map<const unit_type*,t_string>& m,team&){assert(m.size()==2);}
 bool show(){++f.dialogs;return f.accept;}
 const unit_type* get_selected_unit_type(){return unit_types.find(f.choose);}
};
}}
namespace wb {
struct future_map{};
struct future_map_if_active{};
struct manager {
 int get_spent_gold_for(int){return 0;}
 bool save_recruit(std::string name,int,map_location){if(f.plan)f.planned.push_back(name);return f.plan;}
};
}
namespace events{struct command_disabler{};}
namespace replay_helper{std::string get_recruit(std::string name,map_location,map_location){return name;}}
namespace synced_context{
bool run_and_throw(const std::string& cmd,const std::string& unit){
 assert(cmd=="recruit");
 if(f.fail)throw std::runtime_error("injected rejection");
 if(f.reject)return false;
 f.actual.push_back(unit);
 return true;
}
}
struct Controller{wb::manager* get_whiteboard(){static wb::manager w;return &w;}};
struct menu_handler{
 Controller pc_;
 Board& board(){return b;}
 void recruit(int,const map_location&);
 void repeat_recruit(int,const map_location&);
 t_string can_recruit(const std::string&,int,map_location&,map_location&);
 bool do_recruit(const std::string&,int,map_location&);
};
'''
for name in ('void menu_handler::recruit(', 'void menu_handler::repeat_recruit(', 't_string menu_handler::can_recruit(', 'bool menu_handler::do_recruit('):
    code+=method(name)
code+=r'''
int main(){
 int checks=0,failures=0;
 auto check=[&](bool ok,const std::string& label){++checks;if(!ok){++failures;std::cerr<<"FAIL "<<label<<"\n";}};
 menu_handler h;map_location loc;
 h.recruit(1,loc);
 check(f.dialogs==1 && f.actual.empty() && side.last_recruit().empty(),"cancel must not invent a previous recruit");
 h.repeat_recruit(1,loc);
 check(f.actual.empty(),"Repeat after initial cancellation must not recruit");
 f={};side.last_recruit("Archer");
 h.recruit(1,loc);
 check(f.actual.empty() && side.last_recruit()=="Archer","browsing must not change Archer to Wizard");
 h.repeat_recruit(1,loc);
 check(f.actual==std::vector<std::string>{"Archer"},"Repeat must use last confirmed type");
 f={};side.last_recruit("Archer");f.invalid=true;
 check(!h.do_recruit("Wizard",1,loc) && f.actual.empty() && side.last_recruit()=="Archer","unusable castle must leave prior type");
 f={};side.last_recruit("Archer");side.balance=10;
 check(!h.do_recruit("Wizard",1,loc) && side.last_recruit()=="Archer","unaffordable order must leave prior type");
 f={};side.last_recruit("Archer");side.balance=80;f.fail=true;
 try{h.do_recruit("Wizard",1,loc);assert(false);}catch(const std::runtime_error&){}
 check(f.actual.empty() && side.last_recruit()=="Archer","failed synchronized order must leave prior type");
 f={};side.last_recruit("Archer");f.reject=true;
 check(!h.do_recruit("Wizard",1,loc) && f.actual.empty() && side.last_recruit()=="Archer","rejected synchronized order must leave prior type");
 f={};side.last_recruit("Archer");f.plan=true;f.accept=true;f.choose="Wizard";
 h.recruit(1,loc);
 check(f.planned==std::vector<std::string>{"Wizard"} && f.actual.empty() && side.last_recruit()=="Wizard","accepted planned order remains repeatable");
 f={};f.accept=true;f.choose="Archer";
 h.recruit(1,loc);
 check(f.actual==std::vector<std::string>{"Archer"} && side.last_recruit()=="Archer","confirmed recruit is repeatable");
 f={};f.accept=true;
 h.recruit(1,loc);
 check(f.actual.empty() && side.last_recruit()=="Archer","empty selection must leave prior type");
 std::cout<<checks<<" checks, "<<failures<<" failures\n";
 return failures?1:0;
}
'''
with tempfile.TemporaryDirectory(prefix='wesnoth-repeat-') as t:
    d=Path(t);file=d/'repeat.cpp';exe=d/'repeat.exe'
    file.write_text(code,encoding='utf8')
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++17',str(file),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)],cwd=d).returncode)
