在 Windows PowerShell 先進入 Ubuntu：
```
    wsl -d Ubuntu-24.04
```
進入 Ubuntu 後，自動開機並驗證 PID 1：
```
cd /home/account/codexos-buildroot/output/images
python3 /mnt/d/1/scripts/boot_qemu.py bzImage rootfs.ext2
```
此方式會自動執行 ps、確認 PID 1 是 codex-init，並以 poweroff -f 結束 QEMU。

若要手動互動式開機：
```
cd /home/account/codexos-buildroot/output/images
./start-qemu.sh --serial-only --use-system-qemu -- -enable-kvm
```
開機後會看到 ~ #；可輸入：
```
ps
```
應會看到 PID 1 是 /sbin/codex-init，而 /bin/sh 是其子行程。可再試：
```
mount
cat /proc/mounts
ls /
```
要退出 QEMU，按 Ctrl+A 再按 X。
若要關閉 QEMU，輸入：
```
poweroff -f
```