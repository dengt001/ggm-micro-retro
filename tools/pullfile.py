"""Pull a file from the device.

Usage:
  python tools/pullfile.py <remote_path> <local_path>
"""
import os
import sys

from devsh import Dev


def main():
    remote, local = sys.argv[1], sys.argv[2]
    d = Dev()
    sf = d.t.open_sftp_client()
    sf.get(remote, local)
    sf.close()
    print("[pull] %s -> %s (%d bytes)" % (remote, local, os.path.getsize(local)), flush=True)


if __name__ == "__main__":
    main()