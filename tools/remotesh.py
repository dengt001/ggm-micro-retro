"""Upload a local shell script to the device and run it.

Usage:
  python tools/remotesh.py <local_script.sh> [remote_name]
"""
import os
import sys

from devsh import Dev


def main():
    local = sys.argv[1]
    remote = "/tmp/" + (sys.argv[2] if len(sys.argv) > 2 else os.path.basename(local))
    d = Dev()
    sf = d.t.open_sftp_client()
    sf.put(local, remote)
    sf.close()
    rc, out = d.run("sh " + remote, timeout=600)
    print("=== rc=%d" % rc, flush=True)
    print(out, flush=True)


if __name__ == "__main__":
    main()