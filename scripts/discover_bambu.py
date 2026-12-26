"""List candidate Bambu Studio installations; does not execute binaries or establish provenance."""
import argparse, json, os, shutil, sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--root',action='append',type=Path,default=[],help='Explicit trusted search directory, not recursive')
a=p.parse_args()
roots=[Path('/opt/BambuStudio'),Path('/opt/bambustudio'),Path('/usr/local/bin'),Path('/usr/bin'),Path.home()/'.local/bin',Path.home()/'.local/opt/BambuStudio',Path('/Applications/BambuStudio.app/Contents/MacOS'),*a.root]
if sys.platform=='win32':
    roots.extend(Path(os.environ.get(k,''))/'Bambu Studio' for k in ('ProgramFiles','LocalAppData') if os.environ.get(k))
names=['bambu-studio','BambuStudio','bambustudio','bambu-studio.exe','BambuStudio.exe','AppRun','BambuStudio.AppImage']
paths=[]
for n in names[:-2]:
    q=shutil.which(n)
    if q: paths.append(Path(q))
for r in roots:
    for d in (r,r/'bin',r/'squashfs-root'):
        if d.is_dir():
            paths.extend(d/n for n in names if (d/n).is_file())
            paths.extend(d.glob('BambuStudio*.AppImage'))
out={}
for path in paths:
    if not path.is_file(): continue
    q=path.resolve()
    if str(q) in out: continue
    candidates=[path.parent/'resources/profiles/BBL',path.parent/'usr/share/BambuStudio/resources/profiles/BBL',path.parent/'usr/share/bambu-studio/resources/profiles/BBL',path.parent/'../Resources/profiles/BBL',Path('/usr/share/BambuStudio/resources/profiles/BBL'),q.parent/'resources/profiles/BBL']
    out[str(q)]={'entrypoint':str(path.absolute()),'resolved_path':str(q),'executable':os.access(path,os.X_OK),'profile_root_candidates':sorted({str(x.resolve()) for x in candidates if all((x/k).is_dir() for k in ('machine','process','filament'))}),'provenance_verified':False}
print(json.dumps({'status':'CANDIDATES_REQUIRE_PROVENANCE_CHECK' if out else 'NO_CANDIDATES_FOUND','candidates':list(out.values()),'next':'Verify release/provenance and exact version before executing; inspect official resources; use explicit --root for known prior installed locations. No download or execution performed.'},indent=2))
