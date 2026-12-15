import socket,paramiko, pathlib, hashlib, json
base=pathlib.Path('backups/current-20261117'); base.mkdir(parents=True,exist_ok=True)
s=socket.socket(); s.bind(('169.254.87.130',0)); s.settimeout(20); s.connect(('169.254.215.100',22)); t=paramiko.Transport(s); t.start_client(timeout=20); t.auth_none('root')
parts={'nanda':1024,'nandb':256,'nandc':6144,'nandd':51200,'nande':25600,'nandf':256,'nandg':256,'nandh':19712}
for name,kb in parts.items():
    c=t.open_session(); c.exec_command('cat /dev/'+name); h=hashlib.sha256(); size=0
    with open(base/(name+'.img'),'wb') as f:
        while True:
            data=c.recv(262144)
            if not data: break
            f.write(data); h.update(data); size+=len(data)
    status=c.recv_exit_status(); print(name,size,'expected',kb*1024,'status',status,'sha256',h.hexdigest(),flush=True)
    if status!=0 or size!=kb*1024: raise RuntimeError('Incomplete '+name)
t.close()
