#!/usr/bin/env python3
"""QMP-based checkpoint and rollback controller for CodexOS."""

from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any


CHECKPOINT_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


class QMPError(RuntimeError):
    pass


def validate_checkpoint_name(name: str) -> str:
    if not CHECKPOINT_PATTERN.fullmatch(name):
        raise ValueError(
            "checkpoint name must contain 1-64 letters, digits, '_', '.' or '-'"
        )
    return name


class QMPClient:
    def __init__(self, socket_path: Path, timeout: float = 5.0) -> None:
        self.socket_path = socket_path
        self.timeout = timeout
        self._socket: socket.socket | None = None
        self._reader: Any = None
        self._next_id = 1

    def connect(self) -> None:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.settimeout(self.timeout)
        connection.connect(str(self.socket_path))
        self._socket = connection
        self._reader = connection.makefile("r", encoding="utf-8")

        greeting = self._read_message()
        if "QMP" not in greeting:
            raise QMPError("QMP greeting not received")
        self.execute("qmp_capabilities")

    def close(self) -> None:
        if self._reader is not None:
            self._reader.close()
            self._reader = None
        if self._socket is not None:
            self._socket.close()
            self._socket = None

    def execute(
        self, command: str, arguments: dict[str, Any] | None = None
    ) -> Any:
        if self._socket is None:
            raise QMPError("QMP client is not connected")

        request_id = self._next_id
        self._next_id += 1
        request: dict[str, Any] = {"execute": command, "id": request_id}
        if arguments:
            request["arguments"] = arguments
        payload = json.dumps(request, separators=(",", ":")) + "\n"
        self._socket.sendall(payload.encode("utf-8"))

        while True:
            response = self._read_message()
            if response.get("id") != request_id:
                continue
            if "error" in response:
                error = response["error"]
                description = error.get("desc", str(error))
                raise QMPError(description)
            if "return" not in response:
                raise QMPError("QMP response did not contain a return value")
            return response["return"]

    def _read_message(self) -> dict[str, Any]:
        assert self._reader is not None
        line = self._reader.readline()
        if not line:
            raise QMPError("QMP connection closed")
        try:
            message = json.loads(line)
        except json.JSONDecodeError as error:
            raise QMPError(f"invalid QMP JSON: {error}") from error
        if not isinstance(message, dict):
            raise QMPError("QMP response is not an object")
        return message

    def checkpoint(self, name: str) -> None:
        validate_checkpoint_name(name)
        self.execute(
            "human-monitor-command", {"command": f"savevm {name}"}
        )

    def rollback(self, name: str) -> None:
        validate_checkpoint_name(name)
        self.execute(
            "human-monitor-command", {"command": f"loadvm {name}"}
        )

    def status(self) -> dict[str, Any]:
        response = self.execute("query-status")
        if not isinstance(response, dict):
            raise QMPError("query-status returned an invalid response")
        return response


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Checkpoint or rollback a running CodexOS QEMU VM"
    )
    parser.add_argument(
        "action", choices=("run", "checkpoint", "rollback", "status")
    )
    parser.add_argument(
        "--socket",
        type=Path,
        default=Path("/tmp/codexos-qmp.sock"),
        help="QMP Unix socket (default: /tmp/codexos-qmp.sock)",
    )
    parser.add_argument(
        "--checkpoint",
        default="codexos",
        help="checkpoint name (default: codexos)",
    )
    parser.add_argument(
        "--timeout", type=float, default=5.0, help="QMP timeout in seconds"
    )
    parser.add_argument("--kernel", type=Path)
    parser.add_argument("--rootfs", type=Path)
    parser.add_argument("--base-image", type=Path)
    parser.add_argument("--toolchain-image", type=Path)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--init")
    parser.add_argument("--machine", default="microvm")
    parser.add_argument("--kvm", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(arguments)


def run_qemu(args: argparse.Namespace) -> int:
    if args.kernel is None or args.rootfs is None:
        print(
            "host-controller: run requires --kernel and --rootfs",
            file=sys.stderr,
        )
        return 2

    command = [
        sys.executable,
        str(Path(__file__).with_name("boot_qemu.py")),
        str(args.kernel),
        str(args.rootfs),
        "--machine",
        args.machine,
        "--qmp",
        str(args.socket),
        "--timeout",
        str(args.timeout),
    ]
    for flag, value in (
        ("--base-image", args.base_image),
        ("--toolchain-image", args.toolchain_image),
        ("--workspace", args.workspace),
        ("--init", args.init),
    ):
        if value is not None:
            command.extend([flag, str(value)])
    if args.kvm:
        command.append("--kvm")
    if args.json:
        command.append("--json")
    completed = subprocess.run(command, check=False)
    return completed.returncode


def main(arguments: list[str] | None = None) -> int:
    args = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    if args.action == "run":
        try:
            return run_qemu(args)
        except OSError as error:
            print(f"host-controller: cannot launch QEMU: {error}", file=sys.stderr)
            return 1
    try:
        validate_checkpoint_name(args.checkpoint)
        client = QMPClient(args.socket, args.timeout)
        client.connect()
        try:
            if args.action == "checkpoint":
                client.checkpoint(args.checkpoint)
                result = {
                    "action": "checkpoint",
                    "checkpoint": args.checkpoint,
                    "status": "ok",
                }
            elif args.action == "rollback":
                client.rollback(args.checkpoint)
                result = {
                    "action": "rollback",
                    "checkpoint": args.checkpoint,
                    "status": "ok",
                }
            else:
                result = {"action": "status", "status": client.status()}
        finally:
            client.close()
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, QMPError, ValueError) as error:
        print(f"host-controller: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
