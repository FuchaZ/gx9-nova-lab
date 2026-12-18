"""Write an optional fallback index without changing any LUT."""
import sys
from pathlib import Path
folder=Path(sys.argv[1])
rows=[]
for p in sorted(folder.iterdir(),key=lambda p:p.name.casefold()):
    if p.is_file() and not p.name.startswith('.') and p.suffix.lower() in ('.cub','.cube'):
        b=p.name.encode()
        if len(b)<=55 and not any(c<32 or c in b'/\\:' for c in b):
            rows.append(b+b'\n')
Path(sys.argv[2]).write_bytes(b''.join(rows[:24]))
