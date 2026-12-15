import socket,paramiko,subprocess,pathlib,hashlib,json,datetime,time
ps="""$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match 'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; if (@($a).Count -ne 1) { exit 1 }; (Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)"""
for _ in range(20):
 try:
  ip=subprocess.check_output(['powershell','-NoProfile','-Command',ps],text=True,stderr=subprocess.DEVNULL).strip()
  if ip: break
 except: pass
 time.sleep(2)
else: raise RuntimeError('USB RNDIS address not ready')
print('adapter',ip,flush=True)
s=socket.socket();s.bind((ip,0));s.settimeout(45);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
def cmd(command):
 c=t.open_session();c.exec_command(command); data=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status()
 if rc:raise RuntimeError(command+': '+e)
 return data.strip()
mounts=cmd('cat /proc/mounts'); parts={'nandd':51200,'nande':25600,'nandh':19712}
if any('/dev/'+n+' ' in mounts for n in parts):raise RuntimeError('Device partition mounted')
base=pathlib.Path('backups')/('one-group-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));base.mkdir(parents=True,exist_ok=False); print('backup',base,flush=True)
manifest={}
for name,kb in parts.items():
 c=t.open_session();c.exec_command('cat /dev/'+name); h=hashlib.sha256();n=0; p=base/(name+'.img')
 with p.open('wb') as f:
  while True:
   chunk=c.recv(262144)
   if not chunk:break
   f.write(chunk);h.update(chunk);n+=len(chunk)
   if n%(10*1048576)<262144 and n>0: print(name,'MiB',n//1048576,flush=True)
 rc=c.recv_exit_status()
 if rc or n!=kb*1024:raise RuntimeError('incomplete backup '+name)
 remote=cmd('sha256sum /dev/'+name).split()[0]
 if h.hexdigest()!=remote:raise RuntimeError('verification failed '+name)
 manifest[name]={'bytes':n,'sha256':remote};print(name,'VERIFIED',remote,flush=True)
(base/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');pathlib.Path('prepared/backup-for-extra.txt').write_text(str(base),encoding='utf-8');print('BACKUP COMPLETE',flush=True);t.close()
