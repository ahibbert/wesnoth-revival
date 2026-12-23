"""Audit each arm64 Mach-O member of the target's static archives against the advertised floor."""
from pathlib import Path
from collections import Counter
import sys,struct,mmap,json,re,hashlib
libdir=Path(sys.argv[1])
log=Path(sys.argv[2])
output=Path(sys.argv[3])
assert not output.exists()
def version(v):return f'{v>>16}.{(v>>8)&255}.{v&255}'
def decode(m,offset,end):
    if end-offset<32 or m[offset:offset+4]!=b'\xcf\xfa\xed\xfe':return 'unclassified'
    cpu,sub,kind,cmds=struct.unpack_from('<4I',m,offset+4)
    if cpu!=0x0100000c: return 'other architecture'
    pos=offset+32
    for _ in range(cmds):
        cmd,size=struct.unpack_from('<II',m,pos)
        assert size>=8 and pos+size<=end
        if cmd==0x32:
            plat,n=struct.unpack_from('<II',m,pos+8)
            return {2:'iOS',7:'iOSSimulator',1:'macOS'}.get(plat,'platform-'+str(plat))+' '+version(n)
        if cmd==0x25:return 'iOS '+version(struct.unpack_from('<I',m,pos+8)[0])
        pos+=size
    return 'no minimum load command'
def check(path):
    count=Counter()
    with path.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
        assert m[:8]==b'!<arch>\n',path
        i=8
        while i<len(m):
            hdr=m[i:i+60]
            assert hdr[58:]==b'\x60\n',path
            name=hdr[:16].strip()
            size=int(hdr[48:58])
            start=i+60;end=start+size
            assert end<=len(m)
            if name.startswith(b'#1/'):
                n=int(name[3:])
                name=m[start:start+n].rstrip(b'\0')
                start+=n
            if not name.startswith(b'__.SYMDEF') and name not in (b'/',b'//'):
                count[decode(m,start,end)]+=1
            i=end+(size%2)
        return {'sha256':hashlib.sha256(m).hexdigest(),'objects':dict(count)}
data=log.read_text(errors='replace')
matches=re.findall(r"/([^/\n]+\.a)\[[0-9]+\].*?was built for newer 'iOS' version \(([^)]+)\) than being linked \(([^)]+)\)",data)
bad=Counter(x[0] for x in matches)
archives={p.name:check(p) for p in sorted(libdir.glob('*.a'))}
assert archives
all_counts=Counter()
for row in archives.values():all_counts.update(row['objects'])
above={k:v for k,v in all_counts.items() if k.startswith('iOS ') and tuple(map(int,k[4:].split('.')))>(17,0,0)}
report={'archives':archives,'all_objects':dict(all_counts),'above_floor':above,
        'warning_count':len(matches),'warnings_by_library':dict(bad),'warning_versions':dict(Counter(f'{b} vs {c}' for _,b,c in matches))}
output.write_text(json.dumps(report,indent=2)+'\n')
print('Release libraries',len(archives),'member distribution',dict(all_counts))
print('Newer-object warnings',len(matches),'affected libraries',len(bad),'largest contributors',bad.most_common(5))
if matches or above or any(not k.startswith('iOS ') for k in all_counts):sys.exit(1)
