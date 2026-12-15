import socket,paramiko,subprocess,hashlib,pathlib
ip=subprocess.check_output(['powershell','-NoProfile','-Command','(Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex 49).IPAddress'],text=True).strip();s=socket.socket();s.bind((ip,0));s.settimeout(30);s.connect(('169.254.215.100',22));t=paramiko.Transport(s);t.start_client();t.auth_none('root')
def run(cmd):
 c=t.open_session();c.exec_command(cmd);o=c.makefile().read().decode(errors='replace');e=c.makefile_stderr().read().decode(errors='replace');rc=c.recv_exit_status();print('CMD',cmd,'EXIT',rc,'OUT',o,'ERR',e,flush=True);return rc,o
run('mkdir -p /tmp/ggtest/save');f=paramiko.SFTPClient.from_transport(t)
for p,n in [(pathlib.Path('prepared/cfw/app'),'app'),(pathlib.Path('prepared/assets-ram-test.bin'),'assets.bin')]:
 f.put(str(p),'/tmp/ggtest/'+n); print('UPLOADED',n,p.stat().st_size,flush=True)
f.close();run('chmod 755 /tmp/ggtest/app; cd /tmp/ggtest; ulimit -s 1024; (LD_LIBRARY_PATH=/tmp/ggtest ./app > /tmp/ggtest.log 2>&1 </dev/null & echo $! > /tmp/ggtest.pid)');run('cat /tmp/ggtest.pid; cat /tmp/ggtest.log; ps | grep "[a]pp"');t.close()
