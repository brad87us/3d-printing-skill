"""Resolve actual installed Bambu vendor preset inheritance into explicit CLI configs."""
from pathlib import Path
import argparse,json
def resolve(directory,name,seen=()):
    if name in seen: raise ValueError(f'Circular inheritance: {seen+(name,)}')
    if Path(name).name!=name or '/' in name or chr(92) in name: raise ValueError('Invalid preset name')
    f=directory/(name+'.json')
    if not f.is_file(): raise ValueError(f'Preset not available: {name}')
    cfg=json.loads(f.read_text());parent=cfg.pop('inherits',None)
    if cfg.get('name')!=name: raise ValueError(f'Name mismatch: {f.name}')
    result=resolve(directory,parent,seen+(name,)) if parent else {}
    result.update(cfg);return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('vendor_root',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--machine',required=True);p.add_argument('--process',required=True)
    p.add_argument('--filament',required=True,action='append')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    selected=[('machine',a.machine,'printer_settings_id','machine.json'),('process',a.process,'print_settings_id','process.json')]
    selected.extend(('filament',n,'filament_settings_id',f'filament_{i}.json') for i,n in enumerate(a.filament,1))
    resolved=[]
    for kind,name,key,filename in selected:
        data=resolve(a.vendor_root/kind,name);data[key]=[name] if kind=='filament' else name
        resolved.append((filename,data))
    for filename,data in resolved:
        (a.output/filename).write_text(json.dumps(data,indent=2))
        print(filename,data['name'])
if __name__=='__main__':main()
