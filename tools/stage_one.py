import socket,paramiko,pathlib,hashlib,sys
root=pathlib.Path('.'); import subprocess; ip=subprocess.check_output(['powershell','-NoProfile','-Command','(Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex 49).IPAddress'],text=True).strip(); s=socket.socket();s.bind((ip,0));s.settimeout(30);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
def run(cmd):
 c=t.open_session();c.exec_command(cmd);o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status();
 if rc: raise RuntimeError(f'command failed ({rc}): {cmd}\n{o}\n{e}')
 return o.strip()
print(run('mkdir -p /tmp/target-h /tmp/target-e && (mountpoint -q /tmp/target-h || mount -t ext4 /dev/nandh /tmp/target-h) && (mountpoint -q /tmp/target-e || mount -t ext4 /dev/nande /tmp/target-e) && mkdir -p /tmp/target-e/system/data && df -k /tmp/target-h /tmp/target-e'),flush=True)
f=paramiko.SFTPClient.from_transport(t); files=[]
for i in range(1,2):
 for kind in ('ROM','IMG'): files.append((root/f'prepared/banks/{kind}0{i}',f'/tmp/target-h/{kind}0{i}'))
for name in ['app','DATE01','DATE02','DATE03','DATE04']:
 files.append((root/f'prepared/cfw/{name}',f'/tmp/target-e/system/{name}' if name=='app' else f'/tmp/target-e/system/data/{name}'))
for local,dst in files:
 tmp=dst+'.new'; f.put(str(local),tmp); expected=hashlib.sha256(local.read_bytes()).hexdigest(); got=run('sha256sum '+tmp).split()[0]
 if expected!=got: raise RuntimeError('verification mismatch: '+dst)
 f.rename(tmp,dst); print('verified',dst,local.stat().st_size,flush=True)
for i in range(2,8):
 path='/tmp/target-h' if i<7 else '/tmp/target-e/system'; dest=f'{path}/IMG0{i}'; src=root/'tools/GGMCFW-archive/bin/install/pngset.bin'; f.put(str(src),dest+'.new'); expect=hashlib.sha256(src.read_bytes()).hexdigest()
 if run('sha256sum '+dest+'.new').split()[0]!=expect: raise RuntimeError('placeholder mismatch')
 f.rename(dest+'.new',dest); run(f'dd if=/dev/zero of={path}/ROM0{i} bs=1 count=1 seek=3145727 2>/dev/null'); print('placeholder',i,flush=True)
run('ln -sf /tmp/assets.bin /tmp/target-e/system/assets.bin && chmod 755 /tmp/target-e/system/app && sync')
print('STAGED; boot partition not yet written',flush=True); f.close();t.close()

