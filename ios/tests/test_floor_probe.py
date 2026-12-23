"""Check that the release-floor test fails closed, including under Python optimization."""
from pathlib import Path
import argparse, struct, tempfile, subprocess, sys
p=argparse.ArgumentParser()
p.add_argument('--tree', type=Path,required=True)
args=p.parse_args()
checker=(args.tree/'ios/tests/check_ios_floor.py').resolve()
def member(platform=2, major=17, kind=1):
    data=struct.pack('<8I',0xfeedfacf,0x100000c,0,kind,1,24,0,0)+struct.pack('<6I',0x32,24,platform,major<<16,0,0)
    return b'test.o/         '+b'0           0     0     100644  '+str(len(data)).encode().ljust(10)+b'\x60\n'+data
magic=b'!<arch>\n'
failures=[]
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);log=root/'build.log';log.write_text('')
    cases=[('valid',[magic+member()],True), ('empty', [magic],False),
           ('empty-and-valid',[magic,magic+member()],False),('no-archive',[],False),
           ('newer',[magic+member(2,27)],False),('simulator',[magic+member(7)],False),
           ('desktop',[magic+member(1)],False),('not-object',[magic+member(kind=2)],False)]
    for case,files,expected in cases:
        directory=root/case;directory.mkdir()
        for n,data in enumerate(files):(directory/f'{n}.a').write_bytes(data)
        for optimize in (False,True):
            out=directory/('report-opt.json' if optimize else 'report.json')
            proc=subprocess.run([sys.executable,*(['-O'] if optimize else []),str(checker),str(directory),str(log),str(out)],capture_output=True)
            if (proc.returncode==0)!=expected:
                failures.append((case,'optimized' if optimize else 'normal'))
print('Floor checker: 16 cases;',len(failures),'failures',failures)
sys.exit(bool(failures))
