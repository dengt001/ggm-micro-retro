import socket,paramiko,subprocess,hashlib,pathlib
ip=subprocess.check_output(['powershell','-NoProfile','-Command','(Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex 49).IPAddress'],text=True).strip();s=socket.socket();s.bind((ip,0));s.settimeout(30);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
def run(cmd):
 c=t.open_session();c.exec_command(cmd);o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status();print('status',rc,'out',o,'err',e,flush=True)
 if rc:raise RuntimeError(cmd)
 return o.strip()
run('set -e; umount /tmp/e; umount /tmp/h; mount -t ext4 /dev/nande /tmp/e; mount -t ext4 /dev/nandh /tmp/h; test -f /tmp/e/system/app; test ! -e /tmp/e/app; test ! -e /tmp/h/system; mkdir /tmp/h/system; mv /tmp/e/system/app /tmp/e/app; mv /tmp/e/system/data /tmp/e/data; mv /tmp/e/system/IMG07 /tmp/e/IMG07; mv /tmp/e/system/ROM07 /tmp/e/ROM07; rm /tmp/e/system/assets.bin; rmdir /tmp/e/system; ln -s /tmp/assets.bin /tmp/e/assets.bin; mkdir -p /tmp/e/save; chmod 755 /tmp/h/system /tmp/e/app /tmp/e/data /tmp/e/save; chmod 644 /tmp/e/data/DATE* /tmp/e/IMG07 /tmp/e/ROM07 /tmp/h/IMG* /tmp/h/ROM*; sync; ls -la /tmp/e /tmp/h')
for name in ['app','DATE01','DATE02','DATE03','DATE04']:
 local=pathlib.Path('prepared/cfw')/name; remote='/tmp/e/app' if name=='app' else '/tmp/e/data/'+name; expected=hashlib.sha256(local.read_bytes()).hexdigest(); got=run('sha256sum '+remote).split()[0]
 if got!=expected:raise RuntimeError('mismatch '+name)
print('verified app and all date files',flush=True)
run('sync; umount /tmp/e; umount /tmp/h');print('LAYOUT FIXED AND UNMOUNTED',flush=True);t.close()
