import argparse
from pathlib import Path


def set_config(config: str, key: str, value: str) -> str:
    prefix = f"{key}="
    lines = config.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = f"{prefix}{value}"
            return "\n".join(lines) + "\n"
    lines.append(f"{prefix}{value}")
    return "\n".join(lines) + "\n"


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Apply CodexOS settings to a Buildroot .config"
    )
    parser.add_argument("config", type=Path)
    parser.add_argument(
        "--overlay",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "buildroot-overlay",
    )
    parser.add_argument(
        "--external",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "buildroot-external",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    import sys

    args = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    path = args.config
    config = path.read_text(encoding="utf-8")
    config = set_config(
        config,
        "BR2_ROOTFS_OVERLAY",
        f'"{args.overlay.resolve()}"',
    )
    config = set_config(
        config,
        "BR2_EXTERNAL",
        f'"{args.external.resolve()}"',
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
