import socket,paramiko,pathlib,hashlib
p=pathlib.Path('tools/GGMCFW-archive/bin/install/systemfs.fs'); expect=hashlib.sha256(p.read_bytes()).hexdigest(); assert p.stat().st_size%4096==0
import subprocess; ip=subprocess.check_output(['powershell','-NoProfile','-Command','(Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex 49).IPAddress'],text=True).strip(); s=socket.socket();s.bind((ip,0));s.settimeout(30);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
def run(cmd):
 c=t.open_session();c.exec_command(cmd);o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status()
 if rc:raise RuntimeError(f'{cmd}: {rc}: {o} {e}')
 return o.strip()
f=paramiko.SFTPClient.from_transport(t); f.put(str(p),'/tmp/new-systemfs.img'); f.close(); actual=run('sha256sum /tmp/new-systemfs.img').split()[0]
if actual!=expect:raise RuntimeError('staged system image checksum mismatch')
print('system image verified in memory',expect,flush=True)
run('rm -f /tmp/target-h/.2 /tmp/target-h/.3 /tmp/target-h/.4 /tmp/target-h/.5 /tmp/target-h/.6 /tmp/target-h/.7; touch /tmp/target-h/.1; sync')
print('writing boot filesystem',flush=True)
run('dd if=/tmp/new-systemfs.img of=/dev/nandd bs=4096 && sync')
got=run(f'dd if=/dev/nandd bs=4096 count={p.stat().st_size//4096} 2>/dev/null | sha256sum').split()[0]
if got!=expect:raise RuntimeError('BOOT IMAGE READBACK MISMATCH: '+got)
print('BOOT FILESYSTEM VERIFIED',got,flush=True)
print(run('df -k /tmp/target-h /tmp/target-e'),flush=True)
run('sync && umount /tmp/target-e && umount /tmp/target-h')
print('DONE',flush=True);t.close()
