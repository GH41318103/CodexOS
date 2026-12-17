# CodexOS `codex-init`

以 C++17 實作的極簡 Linux PID 1。它負責建立 `/proc`、`/sys`、`/dev` 與
`/run`，掛載 BaseOS/Toolchain OverlayFS，啟用 `eth0`、執行 DHCP client，最後
以 process group 啟動 Codex CLI 並回收其子行程。

## 建置

```sh
make
```

在 Linux 上可用 musl 靜態連結：

```sh
make CXX=g++ CXXFLAGS="-O2 -std=c++17 -static"
```

## 執行

```sh
/sbin/codex-init --base-dir /mnt/base \
  --toolchain-dir /mnt/toolchain \
  --upper-dir /run/codex/upper \
  --work-dir /run/codex/work \
  --overlay-root / \
  --interface eth0 \
  --dhcp-command /sbin/udhcpc \
  --codex /usr/bin/codex -- --help
```

`--base-dir` 與 `--toolchain-dir` 必須先由 initramfs 掛載為可讀目錄。
`--overlay-root /` 會把 OverlayFS 掛到根目錄，因此只有在 PID 1
initramfs/Buildroot 環境中才應使用。

## 測試

```sh
make test
```

`--dry-run` 可在不修改系統的情況下驗證參數：

```sh
./codex-init --dry-run --no-mounts --no-overlay --no-network
```

## Buildroot / QEMU 最小開機

Buildroot overlay 已放在 `buildroot-overlay/`，其中 `/sbin/init`
會啟動靜態 `codex-init` 並拉起 `/bin/sh`。

在 Linux/WSL2 中建立靜態 overlay binary：

```sh
make overlay
```

Buildroot 設定可由專案腳本套用：

```sh
python3 scripts/configure_buildroot.py /path/to/buildroot/.config
```

腳本會設定：

```text
BR2_ROOTFS_OVERLAY="/mnt/d/1/buildroot-overlay"
BR2_TARGET_GENERIC_GETTY_PORT="ttyS0"
```

Buildroot 完成後，使用 KVM 自動開機與驗證：

```sh
cd /path/to/buildroot/output/images
python3 /mnt/d/1/scripts/boot_qemu.py bzImage rootfs.ext2
```

驗證腳本會等待 `/bin/sh` prompt，執行 `ps`，確認 PID 1 是
`/sbin/codex-init`，再以 `poweroff -f` 結束 QEMU。

<img width="1920" height="1073" alt="{CA402111-80D9-4C4F-9CD7-FD5EC350C644}" src="https://github.com/user-attachments/assets/208f25f0-2679-4afd-85c2-f5ea48d95afc" />

