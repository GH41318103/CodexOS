#!/usr/bin/env python3
"""Boot a CodexOS QEMU image and verify the PID 1 shell."""

from __future__ import annotations

import argparse
import json
import selectors
import subprocess
import sys
import time
from pathlib import Path


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Boot and verify CodexOS")
    parser.add_argument("kernel", type=Path)
    parser.add_argument("rootfs", type=Path)
    parser.add_argument(
        "--machine", default="microvm", help="QEMU machine (default: microvm)"
    )
    parser.add_argument(
        "--qmp", type=Path, help="QMP Unix socket path for checkpoint control"
    )
    parser.add_argument(
        "--base-image", type=Path, help="read-only BaseOS SquashFS image"
    )
    parser.add_argument(
        "--toolchain-image",
        type=Path,
        help="read-only Toolchain SquashFS image",
    )
    parser.add_argument(
        "--workspace", type=Path, help="host workspace directory for VirtIO 9P"
    )
    parser.add_argument(
        "--init", help="guest init executable (for example /sbin/init-full)"
    )
    parser.add_argument(
        "--init-test",
        action="store_true",
        help="run /sbin/init-test and verify codex-init PID 1",
    )
    parser.add_argument(
        "--full-test",
        action="store_true",
        help="mount layers/workspace and verify CodexOS full init",
    )
    parser.add_argument("--kvm", action="store_true", help="enable KVM acceleration")
    parser.add_argument(
        "--timeout", type=float, default=30.0, help="boot timeout in seconds"
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    return parser.parse_args(arguments)


def build_command(args: argparse.Namespace) -> list[str]:
    kernel_append = "rootwait root=/dev/vda console=ttyS0"
    if args.full_test:
        kernel_append += " init=/sbin/init-full-test"
    elif args.init_test:
        kernel_append += " init=/sbin/init-test"
    elif args.init:
        kernel_append += f" init={args.init}"
    command = [
        "qemu-system-x86_64",
        "-M",
        args.machine,
        "-nodefaults",
        "-no-reboot",
        "-kernel",
        str(args.kernel.resolve()),
        "-drive",
        f"file={args.rootfs.resolve()},if=none,id=rootfs,format=raw",
        "-device",
        "virtio-blk-device,drive=rootfs",
        "-append",
        kernel_append,
        "-serial",
        "stdio",
        "-monitor",
        "none",
        "-display",
        "none",
        "-snapshot",
    ]
    if args.machine == "microvm":
        command.extend(["-machine", "microvm,rtc=off,pit=off,pic=off"])
        command.remove("-M")
        command.remove("microvm")
    if args.kvm:
        command.append("-enable-kvm")
    if args.base_image:
        command.extend(
            [
                "-drive",
                f"file={args.base_image.resolve()},if=none,id=base,"
                "format=raw,readonly=on",
                "-device",
                "virtio-blk-device,drive=base",
            ]
        )
    if args.toolchain_image:
        command.extend(
            [
                "-drive",
                f"file={args.toolchain_image.resolve()},if=none,id=toolchain,"
                "format=raw,readonly=on",
                "-device",
                "virtio-blk-device,drive=toolchain",
            ]
        )
    if args.workspace:
        command.extend(
            [
                "-fsdev",
                f"local,id=workspace,path={args.workspace.resolve()},"
                "security_model=none",
                "-device",
                "virtio-9p-device,fsdev=workspace,mount_tag=workspace",
            ]
        )
    if args.qmp:
        command.extend(
            [
                "-qmp",
                f"unix:{args.qmp.resolve()},server=on,wait=off",
            ]
        )
    return command


def read_until(
    process: subprocess.Popen[str],
    selector: selectors.BaseSelector,
    needle: str,
    deadline: float,
    output: list[str],
) -> bool:
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        events = selector.select(timeout=max(0.01, remaining))
        if not events:
            continue
        char = process.stdout.read(1)
        if char == "":
            return False
        output.append(char)
        if needle in "".join(output[-len(needle) - 256 :]):
            return True
    return False


def main(arguments: list[str] | None = None) -> int:
    args = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    if not args.kernel.is_file():
        print(f"boot-qemu: kernel not found: {args.kernel}", file=sys.stderr)
        return 2
    if not args.rootfs.is_file():
        print(f"boot-qemu: rootfs not found: {args.rootfs}", file=sys.stderr)
        return 2
    if args.base_image and not args.base_image.is_file():
        print(
            f"boot-qemu: BaseOS image not found: {args.base_image}",
            file=sys.stderr,
        )
        return 2
    if args.toolchain_image and not args.toolchain_image.is_file():
        print(
            f"boot-qemu: Toolchain image not found: {args.toolchain_image}",
            file=sys.stderr,
        )
        return 2
    if args.workspace and not args.workspace.is_dir():
        print(
            f"boot-qemu: workspace directory not found: {args.workspace}",
            file=sys.stderr,
        )
        return 2
    if args.full_test and (
        args.base_image is None
        or args.toolchain_image is None
        or args.workspace is None
    ):
        print(
            "boot-qemu: --full-test requires --base-image, "
            "--toolchain-image and --workspace",
            file=sys.stderr,
        )
        return 2

    command = build_command(args)
    started = time.monotonic()
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except OSError as error:
        print(f"boot-qemu: cannot launch QEMU: {error}", file=sys.stderr)
        return 1

    assert process.stdin is not None
    assert process.stdout is not None
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    output: list[str] = []
    deadline = started + args.timeout
    if args.full_test:
        prompt_seen = read_until(
            process, selector, "CODEX_FULL_INIT_OK", deadline, output
        )
    elif args.init_test:
        prompt_seen = read_until(
            process, selector, "CODEX_INIT_OK", deadline, output
        )
    else:
        process.stdin.write("\n")
        process.stdin.flush()
        prompt_seen = read_until(
            process, selector, "~ #", deadline, output
        )
    pid1_verified = False
    if prompt_seen and not args.init_test and not args.full_test:
        process.stdin.write("echo CODEX_INIT_OK; ps; echo CODEX_PS_DONE\r")
        process.stdin.flush()
        pid1_verified = read_until(
            process, selector, "CODEX_PS_DONE", deadline, output
        )
    if prompt_seen:
        pid1_verified = "codex-init" in "".join(output)
        process.stdin.write("poweroff -f\r")
        process.stdin.flush()

    try:
        process.wait(timeout=max(1.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        process.terminate()
        process.wait(timeout=5)
    selector.close()
    elapsed_ms = (time.monotonic() - started) * 1000
    result = {
        "prompt_seen": prompt_seen,
        "pid1_verified": pid1_verified,
        "exit_code": process.returncode,
        "boot_ms": round(elapsed_ms, 3),
        "qemu_command": command,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print("".join(output))
        print(
            f"prompt={prompt_seen} pid1={pid1_verified} "
            f"boot_ms={elapsed_ms:.3f}"
        )

    if not prompt_seen or not pid1_verified or process.returncode != 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
