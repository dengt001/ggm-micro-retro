import socket,paramiko,subprocess,pathlib,hashlib,json
backup=pathlib.Path(pathlib.Path('prepared/backup-for-extra.txt').read_text(encoding='utf-8')); m=json.loads((backup/'manifest.json').read_text());
for n in ['nandd','nande','nandh']:
 p=backup/(n+'.img');assert p.stat().st_size==m[n]['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==m[n]['sha256'],n
ps="""$a=Get-NetAdapter | Where-Object {$_.InterfaceDescription -match 'Remote NDIS based Internet Sharing Device' -and $_.Status -eq 'Up'}; if (@($a).Count -ne 1) { exit 1 }; (Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 | Where-Object IPAddress -like '169.254.*' | Select-Object -First 1 -ExpandProperty IPAddress)"""
ip=subprocess.check_output(['powershell','-NoProfile','-Command',ps],text=True).strip();s=socket.socket();s.bind((ip,0));s.settimeout(45);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
def run(command):
 c=t.open_session();c.exec_command(command);o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status()
 if rc:raise RuntimeError(command+': '+e+' '+o)
 return o.strip()
mounts=run('cat /proc/mounts');assert '/dev/nandh ' not in mounts
run('mkdir -p /tmp/h; mount -t ext4 /dev/nandh /tmp/h; test -d /tmp/h/system')
first={}
for name in ['ROM01','IMG01']:
 expected=hashlib.sha256((pathlib.Path('prepared/banks')/name).read_bytes()).hexdigest();got=run('sha256sum /tmp/h/'+name).split()[0]
 if got!=expected: raise RuntimeError('group1 mismatch '+name)
 first[name]=got
zero=hashlib.sha256(bytes(3145728)).hexdigest()
for i in (2,3):
 if run(f'sha256sum /tmp/h/ROM0{i}').split()[0]!=zero:raise RuntimeError('slot not blank '+str(i))
print('Backup verified, current group 1 matches, destination slots empty',flush=True)
f=paramiko.SFTPClient.from_transport(t)
for i in (2,3):
 for kind in ('ROM','IMG'):
  name=f'{kind}0{i}';p=pathlib.Path('prepared/extra-banks')/name; dest='/tmp/h/'+name;tmp=dest+'.new';f.put(str(p),tmp);expect=hashlib.sha256(p.read_bytes()).hexdigest();got=run('sha256sum '+tmp).split()[0]
  if got!=expect:raise RuntimeError('upload mismatch '+name)
  run('chmod 644 '+tmp+'; mv -f '+tmp+' '+dest+'; sync')
  if run('sha256sum '+dest).split()[0]!=expect:raise RuntimeError('readback mismatch '+name)
  print(name,'VERIFIED',flush=True)
f.close()
for name,h in first.items():
 if run('sha256sum /tmp/h/'+name).split()[0]!=h:raise RuntimeError('group1 changed')
run('rm -f /tmp/h/.1 /tmp/h/.3 /tmp/h/.4 /tmp/h/.5 /tmp/h/.6 /tmp/h/.7; touch /tmp/h/.2; sync')
print('Selected group 2 for first boot; group1 preserved',flush=True);print(run('df -k /tmp/h'),flush=True);run('umount /tmp/h');print('SUCCESS',flush=True);t.close()
