# -*- coding: utf-8 -*-
"""Kill the stuck dd left by the aborted run, then unit-test the push() helper."""
import hashlib, os, socket, subprocess, sys, time
import paramiko

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from write_new_groups import Dev, MP, BS  # noqa: E402

dev = Dev()
print('stuck procs:', dev.run('ps | grep -v grep | grep dd || echo none')[1])
dev.must('kill -9 $(pidof dd) 2>/dev/null; sleep 1; echo killed')
print('kernel buffer flush:')
print(dev.must('sync; echo synced'))

data = bytes(range(256)) * 800  # 204800 bytes
target = f'{MP}/.pushtest'
dev.must(f': > {target}; dd if=/dev/zero of={target} bs={BS} count=0 seek=2')
t0 = time.time()
dev.push(target, data, bs=BS, seek_blocks=0)
print(f'push finished in {time.time()-t0:.1f}s')
h = dev.must(f'sha256sum {target}').split()[0]
print('size :', dev.must(f'stat -c %s {target}'))
print('sha  :', h, 'OK' if h == hashlib.sha256(data).hexdigest() else 'MISMATCH')
dev.must(f'rm -f {target}; sync; echo cleaned')
dev.close()