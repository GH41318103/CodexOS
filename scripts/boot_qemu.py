from pathlib import Path
import subprocess
import sys
import time


def main() -> int:
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} bzImage rootfs.ext2", file=sys.stderr)
        return 2

    kernel = Path(sys.argv[1]).resolve()
    rootfs = Path(sys.argv[2]).resolve()
    command = [
        "qemu-system-x86_64",
        "-M",
        "pc",
        "-kernel",
        str(kernel),
        "-drive",
        f"file={rootfs},if=virtio,format=raw",
        "-append",
        "rootwait root=/dev/vda console=ttyS0",
        "-net",
        "nic,model=virtio",
        "-net",
        "user",
        "-enable-kvm",
        "-serial",
        "stdio",
        "-monitor",
        "none",
        "-display",
        "none",
    ]

    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert process.stdin is not None
    assert process.stdout is not None

    output = []
    prompt_seen = False
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        char = process.stdout.read(1)
        if char:
            output.append(char)
            if "".join(output[-4:]) == "~ # ":
                prompt_seen = True
                break
        elif process.poll() is not None:
            break

    if not prompt_seen:
        print("".join(output))
        print("QEMU shell prompt not detected", file=sys.stderr)
        process.terminate()
        return 1

    process.stdin.write("echo CODEX_INIT_OK\n")
    process.stdin.flush()
    time.sleep(1)
    process.stdin.write("ps\n")
    process.stdin.flush()
    time.sleep(1)
    process.stdin.write("poweroff -f\n")
    process.stdin.flush()
    process.wait(timeout=30)
    print("".join(output))
    print(process.stdout.read())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
