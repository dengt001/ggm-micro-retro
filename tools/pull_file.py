# -*- ascii -*-
"""Pull one remote file to local and verify size/sha256.

Usage:
  python tools/pull_file.py <remote> <local>
"""
import hashlib
import sys

from devsh import Dev


def main():
    remote, local = sys.argv[1], sys.argv[2]
    d = Dev()
    rc, out = d.run("ls -l %s; sha256sum %s" % (remote, remote))
    print(out, flush=True)
    want = next(ln.split()[0] for ln in out.splitlines()
                 if len(ln.split()) >= 2 and ln.split()[1] == remote)
    sf = d.t.open_sftp_client()
    sf.get(remote, local)
    sf.close()
    data = open(local, "rb").read()
    got = hashlib.sha256(data).hexdigest()
    print("local  sha %s  %d B" % (got, len(data)), flush=True)
    if got != want:
        print("[fail] mismatch", flush=True)
        sys.exit(1)
    print("[ok] hash match", flush=True)


if __name__ == "__main__":
    main()
