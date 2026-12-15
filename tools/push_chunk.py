"""Chunked SFTP upload for the finicky embedded sshd.

Usage:
  python tools/push_chunk.py <local_path> <remote_path> [chunk_kb]
Writes in small blocks, then verifies remote size and sha256 on the device.
"""
import hashlib
import os
import sys

from devsh import Dev


def main():
    local, remote = sys.argv[1], sys.argv[2]
    chunk = int(sys.argv[3]) * 1024 if len(sys.argv) > 3 else 8192

    data = open(local, "rb").read()
    want_sha = hashlib.sha256(data).hexdigest()
    print("[local] %d bytes sha=%s" % (len(data), want_sha[:16]), flush=True)

    d = Dev()
    d.run("rm -f %s" % remote)
    sf = d.t.open_sftp_client()
    with sf.open(remote, "wb") as f:
        off = 0
        while off < len(data):
            f.write(data[off:off + chunk])
            off += chunk
    sf.close()

    rc, out = d.run("ls -l %s; sha256sum %s" % (remote, remote))
    print(out, flush=True)
    if want_sha in out.replace(":", ""):
        print("[ok] hash match")
        d.run("chmod +x %s" % remote)
    else:
        print("[fail] hash/size mismatch", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
