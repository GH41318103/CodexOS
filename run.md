# CodexOS 開機與驗證

## 在 WSL2/Ubuntu

以下指令都在 **Ubuntu WSL2 結尾為 `$` 的終端機**執行。
先進入 Windows PowerShell：

```powershell
wsl -d Ubuntu-24.04
```

建置完成後，進入 Buildroot 的 images 目錄：

```sh
cd /path/to/buildroot/output/images
python3 /path/to/CodexOS/scripts/boot_qemu.py bzImage rootfs.ext2 \
  --kvm --qmp /tmp/codexos-qmp.sock --json
```

腳本會：

1. 啟動 `-M microvm`、virtio-mmio block device 與 serial console。
2. 等待 `~ # ` prompt。
3. 執行 `ps` 並確認 PID 1 是 `codex-init`。
4. 送出 `poweroff -f`。

若不使用 KVM，移除 `--kvm`。

> `--kvm` 在 WSL2 若沒有可用的 `/dev/kvm`，可移除；若 KVM
> 無法使用，QEMU 會以軟體模擬執行。

## 完整分層與 workspace

先從 Buildroot 根目錄執行：

```sh
cd /path/to/buildroot
python3 /path/to/CodexOS/scripts/host_controller.py run \
  --kernel output/images/bzImage \
  --rootfs output/images/rootfs.ext2 \
  --kvm --init /sbin/init-full \
  --base-image /path/to/images/BaseOS.sqfs \
  --toolchain-image /path/to/images/Toolchain.sqfs \
  --workspace /path/to/workspace \
  --socket /tmp/codexos-qmp.sock --json
```

此模式會建立：

- `/dev/vdb`：唯讀 BaseOS SquashFS。
- `/dev/vdc`：唯讀 Toolchain SquashFS。
- `workspace` VirtIO 9P mount tag：Host workspace。
- `/sbin/init-full`：掛載分層、workspace、網路後啟動 Codex CLI。

## 完整分層驗證

不需要實際 Codex CLI，可用內建驗證 init。這會依序驗證：

1. `/dev/vdb` BaseOS SquashFS 掛載。
2. `/dev/vdc` Toolchain SquashFS 掛載。
3. OverlayFS 與 tmpfs upperdir。
4. VirtIO 9P workspace 掛載。
5. PID 1 是 `codex-init`。

先建立最小 Toolchain 與 workspace：

```sh
mkdir -p /tmp/codexos-full-toolchain/bin /tmp/codexos-full-workspace
printf '#!/bin/sh\necho toolchain-ok\n' \
  > /tmp/codexos-full-toolchain/bin/toolchain-ok
chmod +x /tmp/codexos-full-toolchain/bin/toolchain-ok
printf 'workspace-ok\n' > /tmp/codexos-full-workspace/README.txt
```

建立 BaseOS/Toolchain 映像：

```sh
cd /mnt/d/CodexOS
python3 scripts/build_images.py \
  --base-dir /home/account/codexos-buildroot/output/target \
  --toolchain-dir /tmp/codexos-full-toolchain \
  --output-dir /tmp/codexos-full-images
```

執行完整分層驗證：

```sh
python3 /path/to/CodexOS/scripts/boot_qemu.py \
  /home/account/codexos-buildroot/output/images/bzImage \
  /home/account/codexos-buildroot/output/images/rootfs.ext2 \
  --kvm --full-test \
  --base-image /tmp/codexos-full-images/BaseOS.sqfs \
  --toolchain-image /tmp/codexos-full-images/Toolchain.sqfs \
  --workspace /tmp/codexos-full-workspace \
  --qmp /tmp/codexos-qmp.sock --json
```

成功結果會包含：

```text
"prompt_seen": true
"pid1_verified": true
"exit_code": 0
```

已驗證結果：

```text
prompt_seen=true
pid1_verified=true
exit_code=0
boot_ms=3198.2
```

目前 `boot_ms` 約 3198 ms，尚未達到規格的 <500 ms cold boot；
這次驗證重點是完整分層與 PID 1 功能。QEMU 若顯示 `CPUID.80000001H:ECX.svm` warning，通常是預設 CPU
feature 與目前 KVM host 不一致；只要最終結果為
`pid1_verified=true`，即可判定 MicroVM 開機與 PID 1 驗證成功。

## 手動互動

```sh
qemu-system-x86_64 -M microvm -nodefaults -no-reboot \
  -kernel bzImage \
  -drive file=rootfs.ext2,if=none,id=rootfs,format=raw \
  -device virtio-blk-device,drive=rootfs \
  -append 'rootwait root=/dev/vda console=ttyS0' \
  -serial stdio -monitor none -display none -snapshot
```

進入 prompt 後可執行：

```sh
ps
mount
cat /proc/mounts
```

若要結束：

```sh
poweroff -f
```

## Host 端 snapshot

啟動時加入 `--qmp /tmp/codexos-qmp.sock`，再執行：

```sh
python3 /path/to/CodexOS/scripts/host_controller.py checkpoint \
  --socket /tmp/codexos-qmp.sock --checkpoint codexos-clean

python3 /path/to/CodexOS/scripts/host_controller.py rollback \
  --socket /tmp/codexos-qmp.sock --checkpoint codexos-clean
```
