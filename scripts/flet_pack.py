"""Wrapper around `flet pack` that preserves macOS FilePicker entitlements."""

from __future__ import annotations

import glob
import gzip
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from core.macos_runtime import sign_macos_bundle_with_entitlements  # noqa: E402


def _extract_distpath(argv: list[str]) -> str:
    distpath = "dist"
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            break
        if arg == "--distpath" and i + 1 < len(argv):
            distpath = argv[i + 1]
            i += 2
            continue
        if arg.startswith("--distpath="):
            distpath = arg.split("=", 1)[1]
        i += 1
    return distpath


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] != "pack":
        sys.argv = [sys.argv[0], "pack", *sys.argv[1:]]

    from flet.utils.pip import (
        ensure_flet_cli_package_installed,
        ensure_flet_desktop_package_installed,
    )

    ensure_flet_cli_package_installed()
    ensure_flet_desktop_package_installed()

    if sys.platform == "darwin":
        import flet_cli.__pyinstaller.config as hook_config
        import flet_cli.__pyinstaller.macos_utils as macos_utils

        def _patched_sign_app_bundle(app_path: str) -> None:
            hook_config.log_progress(f"Signing file with entitlements {app_path}")
            sign_macos_bundle_with_entitlements(app_path, strict=True)

        macos_utils.sign_app_bundle = _patched_sign_app_bundle
        if hasattr(macos_utils, "assemble_app_bundle"):
            from flet_cli.__pyinstaller.utils import normalize_tar_entry

            def _patched_assemble_app_bundle(app_path: str, tar_path: str) -> None:
                _patched_sign_app_bundle(app_path)
                with (
                    open(tar_path, "wb") as raw,
                    gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz,
                    tarfile.open(fileobj=gz, mode="w") as tar,
                ):
                    tar.add(
                        app_path,
                        arcname=os.path.basename(app_path),
                        filter=normalize_tar_entry,
                    )
                shutil.rmtree(app_path, ignore_errors=True)

            macos_utils.assemble_app_bundle = _patched_assemble_app_bundle
        try:
            import flet_cli.commands.pack as pack_cmd

            if hasattr(pack_cmd, "sign_app_bundle"):
                pack_cmd.sign_app_bundle = _patched_sign_app_bundle
        except Exception:
            pass

    import flet_cli.cli as flet_cli

    try:
        flet_cli.main()
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise

    if sys.platform == "darwin":
        distpath = _extract_distpath(sys.argv[1:])
        app_bundles = sorted(glob.glob(os.path.join(distpath, "*.app")))
        for app_bundle in app_bundles:
            if os.path.isdir(app_bundle):
                print(f"[flet_pack] Re-signing outer macOS bundle with entitlements: {app_bundle}")
                sign_macos_bundle_with_entitlements(app_bundle, strict=True)
                subprocess.run(
                    ["codesign", "--verify", "--deep", "--strict", app_bundle],
                    check=True,
                )


if __name__ == "__main__":
    main()
