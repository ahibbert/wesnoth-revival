"""Check the real language dialog constructor with host collaborators, plus its WML binding."""
from pathlib import Path
import argparse, os, subprocess, tempfile
p=argparse.ArgumentParser()
p.add_argument('--tree',type=Path,required=True)
p.add_argument('--app',type=Path)
args=p.parse_args()
root=args.tree.resolve()
src=(root/"src/gui/dialogs/language_selection.cpp").read_text(encoding='utf8')
start=src.index("language_selection::language_selection()")
ctor=src[start:src.index("\n}",start)+2]
wml=(root/"data/gui/window/language_selection.cfg").read_bytes()
if args.app:
    assert (args.app/"data/gui/window/language_selection.cfg").read_bytes()==wml
    catalogs=[p for p in args.app.rglob("*") if p.is_file() and p.suffix.lower() in {".po",".gmo",".mo"}]
    assert not catalogs, f"Catalogs now present, review English-only notice for this build: {catalogs[:2]}"
    print("No compiled or source localization catalogs in the staged app.")
code=r'''
#include <cassert>
#include <iostream>
#include <map>
#include <string>
#include <vector>
#define _(s) std::string(s)
const char *translations_stats_url="stats", *translations_wiki_url="wiki";
int threshold=50;
struct language_def {int id, percent; bool operator==(const language_def& b)const{return id==b.id;}};
language_def selected{1,20};
const language_def& get_language(){return selected;}
std::vector<language_def> get_languages(bool all){assert(all);return {{0,100},{1,20},{2,5}};}
int get_min_translation_percent(){return threshold;}
struct modal_dialog{explicit modal_dialog(int){}};
struct language_selection:modal_dialog {
  language_selection();
  std::vector<language_def> langs_;
  std::vector<bool> complete_langs_;
  std::map<std::string,std::string> labels;
  bool show_all=false;
  int window_id()const{return 7;}
  void register_bool(const char* key,bool mandatory,bool value){
    assert(std::string(key)=="show_all" && mandatory);show_all=value;
  }
  void register_label(const std::string& key,bool mandatory,const std::string& value,bool markup=false){
    assert(mandatory);assert(labels.emplace(key,value).second);
  }
};
''' + ctor + r'''
int main(){
  for(int locale:{0,1})for(int t:{0,50}){
    threshold=t;selected={locale,locale?20:100};
    language_selection d;
    assert(d.labels.at("contrib_url")=="wiki" && d.labels.at("stats_url")=="stats");
    assert(d.show_all==(t==0||locale==1));
    assert(d.complete_langs_==std::vector<bool>({true,locale==1||t==0,t==0}));
    assert(selected.id==locale);
#ifdef __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__
    const auto& msg=d.labels["translation_notice"];
    for(auto needle:{"English","percent","translation","add-on"}){
      if(msg.find(needle)==std::string::npos){std::cerr<<"FAIL iOS language qualification missing: "<<needle<<"\n";return 1;}
    }
#else
    assert(!d.labels.count("translation_notice"));
#endif
  }
  std::cout<<"PASS 4 locale and threshold combinations\n";
}
'''
with tempfile.TemporaryDirectory(prefix="revival-language-") as tmp:
    d=Path(tmp);src=d/"test.cpp";src.write_text(code,encoding='utf8')
    for mode,extra in [('desktop',[]),('ios',['-D__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__=170000'])]:
        exe=d/(mode+'.exe')
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++17',str(src),'-o',str(exe),*extra],check=True)
        result=subprocess.run([str(exe)],cwd=d)
        if result.returncode:raise SystemExit(result.returncode)
text=wml.decode()
assert text.count('id = "translation_notice"')==1
i=text.index('id = "translation_notice"')
label=text[text.rindex('[label]',0,i):text.index('[/label]',i)]
assert 'wrap = true' in label and 'volunteers' in label
assert text.count('{_GUI_LANGUI_SIDE_PANEL}')==text.count('[resolution]')
print('PASS wrapped notice binding in each resolution, stock desktop note preserved.')
