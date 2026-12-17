from pathlib import Path
import sys


def set_config(config: str, key: str, value: str) -> str:
    prefix = f"{key}="
    lines = config.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = f"{prefix}{value}"
            return "\n".join(lines) + "\n"
    lines.append(f"{prefix}{value}")
    return "\n".join(lines) + "\n"


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} .config", file=sys.stderr)
        return 2

    path = Path(sys.argv[1])
    config = path.read_text(encoding="utf-8")
    config = set_config(
        config,
        "BR2_ROOTFS_OVERLAY",
        '"/mnt/d/1/buildroot-overlay"',
    )
    config = set_config(
        config,
        "BR2_TARGET_GENERIC_GETTY_PORT",
        '"ttyS0"',
    )
    path.write_text(config, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
