from pathlib import Path
p=Path(r'C:\Users\dengt\AppData\Local\Temp\ggmicro-offline-build\bin')
out=p/'install'
groups={ 'DATE01': [f'_file{i:02}' for i in range(0,2)], 'DATE02': [f'_file{i:02}' for i in range(10,30)], 'DATE03': ['e10.png','_file31','_file32','_file33','e12.png','_file35','_file36','e13.png','_file38'], 'DATE04': [f'_file{i:02}' for i in range(39,53)]+['_file33'] }
for name,files in groups.items():
 missing=[x for x in files if not (p/x).exists()]
 if missing: raise RuntimeError((name,missing))
 d=b''.join((p/x).read_bytes() for x in files); (out/name).write_bytes(d); print(name,len(d))
