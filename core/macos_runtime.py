"""macOS runtime helpers for preserving Flet FilePicker entitlements and writable CWD."""

from __future__ import annotations

import functools
import os
import plistlib
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_MACOS_ENTITLEMENTS: dict[str, Any] = {
    "com.apple.security.app-sandbox": False,
    "com.apple.security.cs.allow-jit": True,
    "com.apple.security.cs.allow-unsigned-executable-memory": True,
    "com.apple.security.cs.disable-library-validation": True,
    "com.apple.security.network.client": True,
    "com.apple.security.network.server": True,
    "com.apple.security.device.audio-input": True,
    "com.apple.security.personal-information.location": True,
    "com.apple.security.files.user-selected.read-only": True,
    "com.apple.security.files.user-selected.read-write": True,
}

_REQUIRED_ENTITLEMENT_OVERRIDES: dict[str, Any] = {
    "com.apple.security.app-sandbox": False,
    "com.apple.security.cs.allow-jit": True,
    "com.apple.security.cs.allow-unsigned-executable-memory": True,
    "com.apple.security.cs.disable-library-validation": True,
    "com.apple.security.network.client": True,
    "com.apple.security.network.server": True,
    "com.apple.security.files.user-selected.read-only": True,
    "com.apple.security.files.user-selected.read-write": True,
}

MACOS_PRIVACY_USAGE_DESCRIPTIONS: dict[str, str] = {
    "NSDesktopFolderUsageDescription": (
        "This app needs access to your Desktop folder to read and save research files."
    ),
    "NSDocumentsFolderUsageDescription": (
        "This app needs access to your Documents folder to read and save research files."
    ),
    "NSDownloadsFolderUsageDescription": (
        "This app needs access to your Downloads folder to read downloaded archival PDFs and CSVs."
    ),
    "NSRemovableVolumesUsageDescription": (
        "This app needs access to removable drives to read and save research files."
    ),
    "NSNetworkVolumesUsageDescription": (
        "This app needs access to network volumes to read and save research files."
    ),
}


def ensure_macos_privacy_plist_keys(app_path: str) -> None:
    """Ensure TCC folder-access usage descriptions exist in <app>/Contents/Info.plist."""
    if not app_path:
        return
    plist_path = Path(app_path) / "Contents" / "Info.plist"
    if not plist_path.is_file():
        return
    try:
        with open(plist_path, "rb") as fp:
            pl = plistlib.load(fp)
        if not isinstance(pl, dict):
            return
        changed = False
        for key, desc in MACOS_PRIVACY_USAGE_DESCRIPTIONS.items():
            if not pl.get(key):
                pl[key] = desc
                changed = True
        if changed:
            with open(plist_path, "wb") as fp:
                plistlib.dump(pl, fp)
    except Exception:
        pass


def read_bundle_entitlements(app_path: str) -> dict[str, Any]:
    """Read embedded entitlements plist from a macOS .app bundle using codesign."""
    if not app_path:
        return {}
    for cmd in (
        ["codesign", "-d", "--entitlements", "-", "--xml", str(app_path)],
        ["codesign", "-d", "--entitlements", "-", str(app_path)],
    ):
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            stdout = proc.stdout or b""
            idx = stdout.find(b"<?xml")
            if idx == -1:
                continue
            parsed = plistlib.loads(stdout[idx:])
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return {}


def has_file_picker_entitlement(app_path: str) -> bool:
    """Return True when the macOS bundle carries user-selected read-write entitlement."""
    entitlements = read_bundle_entitlements(app_path)
    return entitlements.get("com.apple.security.files.user-selected.read-write") is True


def sign_macos_bundle_with_entitlements(app_path: str, strict: bool = True) -> bool:
    """Ad-hoc sign a macOS .app bundle while preserving/applying required entitlements."""
    app_str = str(app_path)
    ensure_macos_privacy_plist_keys(app_str)
    merged: dict[str, Any] = dict(DEFAULT_MACOS_ENTITLEMENTS)
    existing = read_bundle_entitlements(app_str)
    if existing:
        merged.update(existing)
    merged.update(_REQUIRED_ENTITLEMENT_OVERRIDES)

    try:
        subprocess.run(
            ["xattr", "-cr", app_str],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        pass

    tmp_plist: str | None = None
    try:
        # 1. Sign nested frameworks/dylibs cleanly without entitlements.
        deep_cmd = [
            "codesign",
            "-s",
            "-",
            "--force",
            "--all-architectures",
            "--deep",
            app_str,
        ]
        p_deep = subprocess.run(
            deep_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        if p_deep.returncode != 0:
            msg = f"codesign (--deep) failed ({p_deep.returncode}): {p_deep.stdout}"
            if strict:
                raise SystemError(msg)
            return False

        # 2. Apply entitlements strictly to the top-level .app bundle without --deep.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            delete=False,
            suffix=".entitlements",
        ) as fp:
            plistlib.dump(merged, fp)
            tmp_plist = fp.name

        top_cmd = [
            "codesign",
            "-s",
            "-",
            "--force",
            "--all-architectures",
            "--entitlements",
            tmp_plist,
            app_str,
        ]
        p_top = subprocess.run(
            top_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        if p_top.returncode != 0:
            msg = f"codesign (--entitlements) failed ({p_top.returncode}): {p_top.stdout}"
            if strict:
                raise SystemError(msg)
            return False

        if not has_file_picker_entitlement(app_str):
            msg = f"Verified entitlements missing user-selected.read-write on {app_str}"
            if strict:
                raise SystemError(msg)
            return False

        return True
    except SystemError:
        raise
    except Exception as exc:
        if strict:
            raise SystemError(f"Failed to sign macOS bundle {app_str}: {exc}") from exc
        return False
    finally:
        if tmp_plist and os.path.exists(tmp_plist):
            try:
                os.unlink(tmp_plist)
            except OSError:
                pass


def ensure_macos_bundle_entitlements(app_path: str) -> None:
    """Best-effort self-healing of missing FilePicker entitlements on macOS."""
    if sys.platform != "darwin" or not app_path or not os.path.isdir(app_path):
        return
    try:
        if not has_file_picker_entitlement(app_path):
            sign_macos_bundle_with_entitlements(app_path, strict=False)
    except Exception:
        pass


def ensure_writable_macos_cwd() -> None:
    """Switch away from read-only Finder launch CWD ('/') to ~ or ~/Documents on macOS."""
    if sys.platform != "darwin":
        return
    try:
        cwd = os.getcwd()
    except OSError:
        cwd = "/"

    if cwd == "/" or not os.access(cwd, os.W_OK):
        home = Path.home()
        docs = home / "Documents"
        for candidate in (home, docs):
            try:
                if candidate.is_dir() and os.access(candidate, os.W_OK):
                    os.chdir(candidate)
                    return
            except OSError:
                continue


def prepare_macos_runtime() -> None:
    """Prepare macOS CWD and patch flet_desktop to ensure FilePicker entitlements."""
    if sys.platform != "darwin":
        return
    ensure_writable_macos_cwd()
    try:
        import flet_desktop
    except Exception:
        return

    orig_finder = getattr(flet_desktop, "find_macos_app_bundle", None)
    if orig_finder is None or getattr(orig_finder, "_mmiwg_patched", False):
        return

    @functools.wraps(orig_finder)
    def _patched_find_macos_app_bundle(*args: Any, **kwargs: Any):
        app_path = orig_finder(*args, **kwargs)
        if app_path:
            ensure_macos_bundle_entitlements(str(app_path))
        return app_path

    _patched_find_macos_app_bundle._mmiwg_patched = True  # type: ignore[attr-defined]
    flet_desktop.find_macos_app_bundle = _patched_find_macos_app_bundle
