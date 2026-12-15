"""Push a local file to the device, then chmod +x.

Usage:
  python tools/pushfile.py <local_path> <remote_path>
"""
import os
import sys

from devsh import Dev


def main():
    local, remote = sys.argv[1], sys.argv[2]
    d = Dev()
    sf = d.t.open_sftp_client()
    sf.put(local, remote)
    sf.close()
    d.run("chmod +x %s; ls -l %s" % (remote, remote))
    print("[push] %s -> %s (%d bytes)" % (local, remote, os.path.getsize(local)), flush=True)


if __name__ == "__main__":
    main()