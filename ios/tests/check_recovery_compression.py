"""Portable recovery/compression contract fixture, not a full-engine test.

Extracts unchanged production definitions; only config payload emission is stubbed.
Requires Boost IOstreams, zlib and bzip2. All runtime files live in a tempdir.
Baseline intentionally fails the new-API availability check, not a runtime check.
"""
import argparse
import bz2
import gzip
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--tree', type=Path, default=Path(__file__).resolve().parents[2])
p.add_argument('--cxx', default=os.environ.get('CXX', 'c++'))
a = p.parse_args()
src = a.tree.resolve() / 'src'
save = (src / 'savegame.cpp').read_text(encoding='utf8')
required = 'std::string savegame::serialized_game()'
print('Source:', src, flush=True)
if required not in save or not (src / 'revival_recovery.hpp').exists():
    print('FAIL: required recovery serialization API/header unavailable.', flush=True)
    print('Baseline check only: no runtime compression/publication claim; legacy '
          'write_game_to_disk has its own scoped compressor.', flush=True)
    raise SystemExit(1)


def definition(text, name):
    start = text.index(name)
    # Production functions here end with an unindented closing brace.
    end = text.index('\n}', start) + 2
    return text[start:end] + '\n'


writer = (src / 'serialization/binary_or_text.cpp').read_text(encoding='utf8')
header = (src / 'serialization/binary_or_text.hpp').read_text(encoding='utf8')
writer_class = header[header.index('class config_writer'):]
parts = [
    definition(writer, 'config_writer::config_writer(std::ostream& out, compression::format compress)'),
    definition(writer, 'config_writer::~config_writer()'),
    definition(writer, 'void config_writer::write(const config& cfg)'),
    definition(writer, 'bool config_writer::good() const'),
    definition(save, required),
    definition(save, 'void savegame::finish_save_game(const config_writer& out)'),
]
fixture = r'''
#include <boost/iostreams/filtering_stream.hpp>
#include <boost/iostreams/filter/gzip.hpp>
#include <boost/iostreams/filter/bzip2.hpp>
#include <boost/iostreams/copy.hpp>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include "serialization/compression.hpp"
#include "revival_recovery.hpp"
#define PACKAGE "fixture"
#define _(s) s
namespace game { struct save_game_failed : std::runtime_error { using std::runtime_error::runtime_error; }; }
namespace filesystem { struct io_exception : std::runtime_error { using std::runtime_error::runtime_error; }; }
struct config { using attribute_value = std::string; std::string bytes; };
void write(std::ostream& out, const config& c, unsigned) { out << c.bytes; }
void write_key_val(std::ostream&, const std::string&, const std::string&, unsigned, std::string&) {}
'''
fixture += writer_class + r'''
class savegame {
    compression::format compress_saves_;
    config payload_;
public:
    savegame(compression::format f, std::string s): compress_saves_(f), payload_{std::move(s)} {}
    std::string serialized_game();
    void write_game(config_writer& out) { out.write(payload_); }
    void finish_save_game(const config_writer& out);
};
'''
fixture += '\n'.join(parts)
fixture += r'''
void require(bool ok, const char* message) { if(!ok) throw std::runtime_error(message); }
std::string read(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}
std::string decode(const std::string& path, compression::format format) {
    std::ifstream in(path, std::ios::binary);
    boost::iostreams::filtering_istream filter;
    if(format == compression::format::gzip) filter.push(boost::iostreams::gzip_decompressor());
    if(format == compression::format::bzip2) filter.push(boost::iostreams::bzip2_decompressor());
    filter.push(in);
    std::ostringstream out;
    boost::iostreams::copy(filter, out);
    return out.str();
}
int main() {
  try {
    int index = 0;
    for(auto format : {compression::format::none, compression::format::gzip, compression::format::bzip2}) {
      const auto suffix = compression::format_extension(format);
      for(const auto& payload : {std::string("[snapshot]\nturn=7\n[/snapshot]\n"),
                                std::string("[snapshot]\n") + std::string(180000, 'x') + "\n[/snapshot]\n"}) {
        const auto name = "case-" + std::to_string(index++);
        const auto expected = payload + (format == compression::format::none ? "" : "\n");
        const auto bytes = savegame(format, payload).serialized_game();
        std::ofstream(name + ".expected", std::ios::binary) << expected;
        auto validator = [&](const std::string& path) { return decode(path, format) == expected; };
        revival_recovery::store store(name, validator);
        auto result = store.publish(bytes, suffix, 123456);
        require(result.committed && result.auto_ready, "publish failed");
        auto selected = store.select();
        require(bool(selected), "selection failed");
        require(selected->filename == "rg-" + selected->generation + suffix, "filename mismatch");
        require(selected->size == bytes.size(), "metadata size mismatch");
        require(read(store.path(*selected)) == bytes, "serialized bytes mismatch");
        require(decode(store.path(*selected), format) == expected, "decompression mismatch");
        auto claimed = store.claim_auto();
        require(claimed && claimed->generation == selected->generation, "claim mismatch");
        require(!store.claim_auto(), "claim replayed");
        // Real store fault hook: failed generation write preserves the prior generation.
        revival_recovery::store failing(name, validator, [](const std::string& op) { return op != "snapshot.write"; });
        auto failure = failing.publish(bytes, suffix, 123457);
        require(!failure.committed && !failure.auto_ready, "write failure published");
        require(store.select() && store.select()->generation == selected->generation, "write failure lost prior generation");
        // Truncated compressed publication is rejected by the real decompressor validator.
        if(format != compression::format::none) {
          revival_recovery::store truncated(name + "-truncated", validator);
          auto bad = truncated.publish(bytes.substr(0, bytes.size()/2), suffix, 123458);
          require(!bad.committed && !bad.auto_ready && !truncated.select() && !truncated.claim_auto(), "truncated compressed snapshot accepted");
        }
        // Publish again then damage the committed file: byte identity blocks claiming.
        require(store.publish(bytes, suffix, 123459).auto_ready, "second publish failed");
        auto damaged = store.select();
        std::filesystem::resize_file(store.path(*damaged), bytes.size()/2);
        require(!store.claim_auto(), "truncated current generation claimed");
        require(store.select() && store.select()->generation == selected->generation, "valid prior generation not selected");
        std::ofstream(name + ".serialized" + suffix, std::ios::binary) << bytes;
        std::cout << "PASS " << name << " suffix=" << (suffix.empty() ? "none" : suffix)
                  << " bytes=" << bytes.size() << " publish/claim/exact-bytes/write-fault/truncation/fallback\n";
      }
    }
  } catch(const std::exception& e) { std::cerr << "FAIL " << e.what() << '\n'; return 1; }
}
'''
for file in ['savegame.cpp', 'serialization/binary_or_text.cpp',
             'serialization/binary_or_text.hpp', 'serialization/compression.hpp', 'revival_recovery.hpp']:
    print('SHA256', file, hashlib.sha256((src / file).read_bytes()).hexdigest(), flush=True)
with tempfile.TemporaryDirectory(prefix='recovery-compression-') as directory:
    temp = Path(directory)
    cpp = temp / 'fixture.cpp'
    exe = temp / ('fixture.exe' if os.name == 'nt' else 'fixture')
    cpp.write_text(fixture, encoding='utf8')
    command = [a.cxx, '-std=c++17', '-O0', '-I', str(src), str(cpp), '-o', str(exe),
               '-lboost_iostreams-mt-x64' if os.name == 'nt' else '-lboost_iostreams', '-lz', '-lbz2']
    print('Compile:', subprocess.list2cmdline(command), flush=True)
    # An absolute MinGW compiler path still needs its sibling assembler on PATH.
    environment = os.environ.copy()
    if Path(a.cxx).is_file():
        environment['PATH'] = str(Path(a.cxx).resolve().parent) + os.pathsep + environment.get('PATH', '')
    subprocess.run(command, check=True, timeout=90, env=environment)
    subprocess.run([str(exe)], cwd=temp, check=True, timeout=45, env=environment)
    for path in sorted(temp.glob('*.serialized*')):
        raw = path.read_bytes()
        decoded = gzip.decompress(raw) if path.suffix == '.gz' else bz2.decompress(raw) if path.suffix == '.bz2' else raw
        expected = (temp / (path.name.split('.')[0] + '.expected')).read_bytes()
        assert decoded == expected, path
        print('PASS independent Python decompression:', path.name, flush=True)
print('PASS: six fixed-payload cases; actual serializer, compressor and recovery store. '
      'Config emission is a fixture; no engine parser, iOS lifecycle or device acceptance coverage.', flush=True)
