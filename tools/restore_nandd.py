import socket,paramiko,pathlib,hashlib,json
p=pathlib.Path('backups/current-20261117/nandd.img'); manifest=json.loads(pathlib.Path('backups/current-20261117/SHA256.json').read_text(encoding='utf-8-sig')); item=next(x for x in manifest if x['Path'].lower().endswith('nandd.img')); expected=item['Hash'].lower(); actual=hashlib.sha256(p.read_bytes()).hexdigest(); assert expected==actual and p.stat().st_size==52428800
s=socket.socket();s.bind(('169.254.87.130',0));s.settimeout(30);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
c=t.open_session(); c.exec_command('dd of=/dev/nandd bs=65536 && sync'); sent=0
with p.open('rb') as f:
 while True:
  data=f.read(65536)
  if not data:break
  c.sendall(data);sent+=len(data)
  if sent%(5*1048576)==0: print('restored bytes',sent,flush=True)
c.shutdown_write();o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status();print('write status',rc,e,flush=True)
if rc:raise RuntimeError('restore failed')
c=t.open_session();c.exec_command('sha256sum /dev/nandd');out=c.makefile().read().decode().strip();rc=c.recv_exit_status();print('readback',out,flush=True)
if rc or out.split()[0]!=expected:raise RuntimeError('restore checksum mismatch')
print('RESTORE VERIFIED',flush=True);t.close()
