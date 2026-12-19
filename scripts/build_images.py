#!/usr/bin/env python3
"""Build BaseOS.sqfs and Toolchain.sqfs from directory trees."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create CodexOS read-only SquashFS images"
    )
    parser.add_argument("--base-dir", type=Path, required=True)
    parser.add_argument("--toolchain-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("images"))
    parser.add_argument(
        "--mksquashfs", default="mksquashfs", help="mksquashfs executable"
    )
    parser.add_argument(
        "--compression", default="xz", help="SquashFS compression (default: xz)"
    )
    parser.add_argument(
        "--max-base-mb", type=float, default=30.0, help="BaseOS size warning"
    )
    parser.add_argument(
        "--fail-on-size", action="store_true", help="fail if BaseOS exceeds limit"
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    return parser.parse_args(arguments)


def build_image(
    mksquashfs: str,
    source: Path,
    output: Path,
    compression: str,
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        mksquashfs,
        str(source),
        str(output),
        "-noappend",
        "-all-root",
        "-comp",
        compression,
    ]
    subprocess.run(command, check=True)


def main(arguments: list[str] | None = None) -> int:
    args = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    executable = shutil.which(args.mksquashfs)
    if executable is None:
        print(
            f"build-images: mksquashfs executable not found: {args.mksquashfs}",
            file=sys.stderr,
        )
        return 1

    for label, source in (
        ("BaseOS", args.base_dir),
        ("Toolchain", args.toolchain_dir),
    ):
        if not source.is_dir():
            print(f"build-images: {label} directory not found: {source}", file=sys.stderr)
            return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    base_output = args.output_dir / "BaseOS.sqfs"
    toolchain_output = args.output_dir / "Toolchain.sqfs"
    try:
        build_image(executable, args.base_dir, base_output, args.compression)
        build_image(
            executable, args.toolchain_dir, toolchain_output, args.compression
        )
    except subprocess.CalledProcessError as error:
        print(f"build-images: mksquashfs failed: {error}", file=sys.stderr)
        return 1

    base_mb = base_output.stat().st_size / (1024 * 1024)
    toolchain_mb = toolchain_output.stat().st_size / (1024 * 1024)
    result = {
        "base_image": str(base_output),
        "base_size_mb": round(base_mb, 3),
        "toolchain_image": str(toolchain_output),
        "toolchain_size_mb": round(toolchain_mb, 3),
        "base_limit_mb": args.max_base_mb,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"BaseOS: {base_output} ({base_mb:.3f} MiB)")
        print(f"Toolchain: {toolchain_output} ({toolchain_mb:.3f} MiB)")

    if base_mb > args.max_base_mb:
        message = (
            f"BaseOS exceeds {args.max_base_mb:.3f} MiB "
            f"({base_mb:.3f} MiB)"
        )
        if args.fail_on_size:
            print(f"build-images: {message}", file=sys.stderr)
            return 1
        print(f"build-images: warning: {message}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
