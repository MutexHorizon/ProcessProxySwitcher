from pathlib import Path
import sys, shutil, importlib.metadata as md
dest = Path('payload/进程代理切换器/Licenses')
dest.mkdir(exist_ok=True)
shutil.copy2(Path(sys.base_prefix)/'LICENSE.txt', dest/'Python.txt')
for name in ['psutil','pywin32','Pillow','six','pystray']:
    dist = md.distribution(name)
    for f in dist.files:
        if f.name.lower().startswith('license') or (name=='pystray' and f.suffix=='.py' and f.parts[0]=='pystray'):
            if '..' in f.parts or f.is_absolute():
                continue
            target = dest/name/f
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dist.locate_file(f),target)
for f in Path('.').glob('pystray-*.txt'):
    shutil.copy2(f,dest/f.name)
