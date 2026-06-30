#!/usr/bin/env python3
"""Generate or patch sshd_config for chrooted SFTP users."""
from __future__ import annotations

import argparse
import os
import sys


MATCH_TEMPLATE = """
# Begin readonly-sftp config
Match Group {group}
    ForceCommand internal-sftp
    ChrootDirectory {root}/%u
    AllowTcpForwarding no
    X11Forwarding no
    PermitTunnel no
    PasswordAuthentication yes
    AuthenticationMethods password
# End readonly-sftp config
"""


def patch_sshd_config(path: str, group: str, root: str) -> None:
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    start = content.find("# Begin readonly-sftp config")
    end = content.find("# End readonly-sftp config")
    if start != -1 and end != -1:
        content = content[:start] + content[end + len("# End readonly-sftp config") :]

    content = content.rstrip() + MATCH_TEMPLATE.format(group=group, root=root) + "\n"

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def validate_config(path: str) -> bool:
    rc = os.system(f"sshd -t -f {path}")
    return rc == 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", default="sftponly")
    parser.add_argument("--root", default="/srv/readonly")
    parser.add_argument("--sshd-config", default="/etc/ssh/sshd_config")
    args = parser.parse_args()

    if not os.path.exists(args.sshd_config):
        print(f"sshd config not found: {args.sshd_config}", file=sys.stderr)
        return 1

    patch_sshd_config(args.sshd_config, args.group, args.root)
    if validate_config(args.sshd_config):
        print("sshd_config patched and validated")
        return 0
    print("sshd_config validation failed", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
