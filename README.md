# CodexOS

CodexOS 是以自主程式碼代理人為目標的極簡 Linux/MicroVM。專案包含：

- C++17 `codex-init` PID 1：掛載 proc/sys/dev/run、建立 OverlayFS、
  啟用網路、啟動 Codex CLI 且回收子行程。
- Buildroot external tree：可重現的 musl、x86_64、最小核心與 rootfs。
- SquashFS 分層映像建置：`BaseOS.sqfs` 與 `Toolchain.sqfs`。
- QMP Host 端 Checkpoint/Rollback：以 QEMU VM snapshot 執行快速復原。
- QEMU MicroVM 開機驗證與可重複基準測試工具。

## 專案結構

```text
src/                         codex-init C++ 原始碼
include/                     codex-init 設定介面
buildroot-overlay/sbin/      Buildroot rootfs overlay
buildroot-overlay/sbin/init-full
                             完整 BaseOS/Toolchain/workspace 啟動腳本
buildroot-external/          Buildroot external tree 與 codex-init package
config/kernel-codexos.config Linux 核心裁剪 fragment
scripts/boot_qemu.py         MicroVM 開機與 PID 1 驗證
scripts/host_controller.py   QMP checkpoint / rollback
scripts/build_images.py      BaseOS/Toolchain SquashFS 建置
scripts/benchmark.py         重複基準測試
tests/                       設定與控制器測試
docs/architecture.md         系統、軟體與功能架構
```

## 建置 codex-init

Linux/WSL2：

```sh
make
make test
make overlay
```

`make overlay` 產生靜態 `buildroot-overlay/sbin/codex-init`。若在
Windows 上使用 MinGW，可直接編譯測試：

```powershell
g++ -Iinclude -O2 -Wall -Wextra -Wpedantic -std=c++17 `
  tests/config_test.cpp src/config.cpp -o tests/config_test.exe
.\tests\config_test.exe
```

## Buildroot

在 Buildroot 目錄：

```sh
make BR2_EXTERNAL=/path/to/CodexOS/buildroot-external codexos_defconfig
make
```

`codexos_defconfig` 會：

- 使用 musl 與 C++ toolchain。
- 安裝 `codex-init`、BusyBox 與 QEMU guest agent。
- 套用 `config/kernel-codexos.config`。
- 使用 `buildroot-overlay/` 作為 rootfs overlay。
- 建置 ext2 rootfs 與 host SquashFS tools。

若已有 `.config`，可套用專案設定：

```sh
python3 /path/to/CodexOS/scripts/configure_buildroot.py .config \
  --overlay /path/to/CodexOS/buildroot-overlay \
  --external /path/to/CodexOS/buildroot-external
```

## 分層映像

Buildroot 完成後，將其 rootfs 目錄與獨立工具鏈目錄交給：

```sh
python3 scripts/build_images.py \
  --base-dir /path/to/buildroot/output/target \
  --toolchain-dir /path/to/toolchain-root \
  --output-dir images \
  --fail-on-size
```

此指令產生 `images/BaseOS.sqfs` 與 `images/Toolchain.sqfs`。
BaseOS 預設警告門檻為 30 MiB；`--fail-on-size` 會讓超標時失敗。

## QEMU MicroVM

使用 Buildroot 的 `bzImage` 與 ext2 rootfs：

```sh
python3 scripts/boot_qemu.py output/images/bzImage output/images/rootfs.ext2 \
  --kvm --qmp /tmp/codexos-qmp.sock --json
```

腳本會等待 shell prompt、執行 `ps`、確認 PID 1 是 `codex-init`，
並以 `poweroff -f` 結束 QEMU。

完整分層與 Host workspace 模式：

```sh
python3 scripts/boot_qemu.py output/images/bzImage output/images/rootfs.ext2 \
  --kvm --init /sbin/init-full \
  --base-image images/BaseOS.sqfs \
  --toolchain-image images/Toolchain.sqfs \
  --workspace /path/to/workspace \
  --qmp /tmp/codexos-qmp.sock --json
```

完整分層驗證（不需 Codex CLI）：

```sh
python3 scripts/boot_qemu.py output/images/bzImage output/images/rootfs.ext2 \
  --kvm --full-test \
  --base-image images/BaseOS.sqfs \
  --toolchain-image images/Toolchain.sqfs \
  --workspace /path/to/workspace \
  --qmp /tmp/codexos-qmp.sock --json
```

`--full-test` 使用 `/sbin/init-full-test`，依序驗證 BaseOS、Toolchain、
OverlayFS、VirtIO 9P workspace 與 PID 1，最後以 marker 結束。

`init-full` 會掛載 `/dev/vdb` BaseOS、`/dev/vdc` Toolchain，
透過 VirtIO 9P 掛載 Host workspace，執行 DHCP，最後在 workspace
目錄啟動 `/usr/bin/codex`。

## Checkpoint / Rollback

以統一 Host Controller 啟動完整 MicroVM：

```sh
python3 scripts/host_controller.py run \
  --kernel output/images/bzImage \
  --rootfs output/images/rootfs.ext2 \
  --init /sbin/init-full \
  --base-image images/BaseOS.sqfs \
  --toolchain-image images/Toolchain.sqfs \
  --workspace /path/to/workspace \
  --socket /tmp/codexos-qmp.sock --kvm --json
```

`run` 會把 `--socket` 轉交給 QEMU `-qmp`。啟動後可由同一 CLI 控制：

```sh
python3 scripts/host_controller.py checkpoint \
  --socket /tmp/codexos-qmp.sock --checkpoint codexos-clean

python3 scripts/host_controller.py rollback \
  --socket /tmp/codexos-qmp.sock --checkpoint codexos-clean
```

控制器使用 QEMU QMP HMP `savevm` / `loadvm`。Checkpoint 名稱僅允許
字母、數字、`_`、`.` 與 `-`，避免 QMP monitor command injection。

## 基準測試

`benchmark.py` 可對任意 CodexOS、Docker 或 Ubuntu 命令重複量測：

```sh
python3 scripts/benchmark.py --name codexos --iterations 5 --json -- \
  python3 scripts/boot_qemu.py output/images/bzImage \
  output/images/rootfs.ext2 --kvm --json
```

可用相同格式執行 Docker：

```sh
python3 scripts/benchmark.py --name docker --iterations 5 --json -- \
  docker run --rm ubuntu:24.04 /bin/sh -c 'echo ready'
```

結果包含平均、最小、最大 wall time、最大 child RSS 與失敗次數。
實際對照環境需使用相同 workload 與硬體。

## 目前限制

- Codex CLI 需由 `--codex` 指定；專案不內嵌其二進位檔。
- `BaseOS.sqfs` 與 `Toolchain.sqfs` 需由實際 Buildroot/工具鏈 rootfs 建置。
- `codex-init` 的完整 OverlayFS 根目錄掛載需要在 initramfs/Buildroot
  環境中執行；一般桌面 Linux 不應以 `/` 作為 overlay target。
- QMP snapshot 依賴 QEMU `savevm/loadvm`，並需要啟動時提供 `-qmp`。
