from __future__ import annotations

import fnmatch
import os
import stat
from pathlib import Path

from .config import Config, PermissionConfig


class PolicyError(Exception):
    pass


class PathPolicy:
    def __init__(self, config: Config):
        self.root = os.path.abspath(config.paths.root)
        self.allowed = config.paths.allowed
        self.denied = config.paths.denied
        self.forbidden_keywords = [kw.lower() for kw in config.forbidden_filename_keywords]
        self.permissions = config.permissions

    def resolve(self, path: str | None) -> str:
        if path is None:
            path = "/"
        # Reject explicit parent references before normalization
        components = [c for c in path.replace("\\", "/").split("/") if c]
        if ".." in components:
            raise PolicyError("path escapes root directory")
        # Normalize and treat as relative to root; a leading / just means root
        path = os.path.normpath(path).lstrip("/")
        abs_path = os.path.realpath(os.path.join(self.root, path))
        if not self._is_under_root(abs_path):
            raise PolicyError("path escapes root directory")
        return abs_path

    def _is_under_root(self, abs_path: str) -> bool:
        return os.path.commonpath([abs_path, self.root]) == self.root

    def check_path_allowed(self, abs_path: str, action: str) -> None:
        rel = os.path.relpath(abs_path, self.root)
        if rel == ".":
            rel = "/"
        else:
            rel = "/" + rel

        for denied in self.denied:
            if fnmatch.fnmatch(rel, denied) or fnmatch.fnmatch(abs_path, denied):
                raise PolicyError("path is denied")

        if self._is_forbidden_system_path(rel, abs_path):
            raise PolicyError("forbidden system path")

        if self._contains_dot_folder(rel):
            raise PolicyError("dot folders are forbidden")

        if self._has_forbidden_filename(abs_path):
            raise PolicyError("filename contains forbidden keyword")

        if not self.allowed:
            return

        for allowed in self.allowed:
            if fnmatch.fnmatch(rel, allowed):
                break
        else:
            raise PolicyError("path not in whitelist")

        self._check_permission(rel, action)

    def _is_forbidden_system_path(self, rel: str, abs_path: str) -> bool:
        forbidden = ["/etc/shadow", "/etc/sudoers", "/proc", "/sys", "/dev"]
        for f in forbidden:
            if rel.startswith(f):
                return True
        return False

    def _contains_dot_folder(self, rel: str) -> bool:
        parts = Path(rel).parts
        for part in parts:
            if part.startswith(".") and part not in (".", ".."):
                return True
        return False

    def _has_forbidden_filename(self, abs_path: str) -> bool:
        name = os.path.basename(abs_path).lower()
        for kw in self.forbidden_keywords:
            if kw in name:
                return True
        return False

    def _check_permission(self, rel: str, action: str) -> None:
        if action == "stat":
            return
        for perm in self.permissions:
            if fnmatch.fnmatch(rel, perm.path):
                if action == "list" and not perm.list:
                    raise PolicyError("list not permitted")
                if action == "read" and not perm.read:
                    raise PolicyError("read not permitted")
                if action == "search" and not perm.search:
                    raise PolicyError("search not permitted")
                return

    def check_file_type(self, abs_path: str) -> None:
        try:
            st = os.lstat(abs_path)
        except OSError as exc:
            raise PolicyError(f"cannot stat path: {exc}") from exc
        if stat.S_ISLNK(st.st_mode):
            raise PolicyError("symlinks are forbidden")
        if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
            raise PolicyError("only regular files and directories are accessible")

    def stat_to_dict(self, abs_path: str) -> dict:
        st = os.stat(abs_path)
        return {
            "name": os.path.basename(abs_path),
            "path": os.path.relpath(abs_path, self.root),
            "size": st.st_size,
            "mtime": st.st_mtime,
            "atime": st.st_atime,
            "ctime": st.st_ctime,
            "mode": st.st_mode,
            "is_dir": stat.S_ISDIR(st.st_mode),
            "is_file": stat.S_ISREG(st.st_mode),
        }
