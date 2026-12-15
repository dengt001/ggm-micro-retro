import socket,paramiko,pathlib,hashlib,json,subprocess
base=pathlib.Path('backups/current-20261117'); manifest=json.loads((base/'SHA256.json').read_text(encoding='utf-8-sig')); parts=['nande','nandh','nandd']; checks={}
for name in parts:
 p=base/(name+'.img'); expected=next(x['Hash'].lower() for x in manifest if x['Path'].lower().endswith(name+'.img')); actual=hashlib.sha256(p.read_bytes()).hexdigest()
 if actual!=expected: raise RuntimeError('backup changed: '+name)
 checks[name]=expected
ip=subprocess.check_output(['powershell','-NoProfile','-Command',"(Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex 49 | Select-Object -First 1 -ExpandProperty IPAddress)"],text=True).strip();print('network',ip,flush=True)
s=socket.socket();s.bind((ip,0));s.settimeout(45);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
c=t.open_session();c.exec_command('cat /proc/mounts');mounts=c.makefile().read().decode();c.recv_exit_status()
if any('/dev/'+n+' ' in mounts for n in parts): raise RuntimeError('partition mounted, stopping')
for name in parts:
 p=base/(name+'.img'); print('restoring',name,p.stat().st_size,flush=True);c=t.open_session();c.exec_command('dd of=/dev/'+name+' bs=65536 && sync');sent=0
 with p.open('rb') as f:
  while True:
   data=f.read(65536)
   if not data:break
   c.sendall(data);sent+=len(data)
   if sent%(10*1048576)==0: print(name,'sent MiB',sent//1048576,flush=True)
 c.shutdown_write();o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status()
 if rc or sent!=p.stat().st_size: raise RuntimeError('write failed '+name+': '+e)
 c=t.open_session();c.exec_command('sha256sum /dev/'+name);out=c.makefile().read().decode().strip();rc=c.recv_exit_status()
 if rc or out.split()[0]!=checks[name]:raise RuntimeError('verification mismatch '+name+' '+out)
 print(name,'READBACK VERIFIED',flush=True)
print('ALL THREE RESTORED AND VERIFIED',flush=True);t.close()
