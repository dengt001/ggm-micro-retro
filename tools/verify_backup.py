import socket,paramiko,pathlib,hashlib
s=socket.socket();s.bind(('169.254.87.130',0));s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
for f in sorted(pathlib.Path('backups/current-20261117').glob('*.img')):
 c=t.open_session(); c.exec_command('sha256sum /dev/'+f.stem); result=c.makefile().read().decode().strip(); rc=c.recv_exit_status(); local=hashlib.sha256(f.read_bytes()).hexdigest(); match=(rc==0 and result.split()[0]==local); print(f.stem,'verified',match,flush=True)
 if not match: raise RuntimeError(result)
t.close()
