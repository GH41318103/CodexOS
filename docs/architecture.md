# CodexOS 架構

## 系統架構

```mermaid
flowchart LR
    User[使用者 / 開發者] -->|指令、工作區| Host[Host KVM / Linux]

    subgraph Host[Host 端]
        Controller[Host Controller CLI]
        QEMU[QEMU MicroVM / Firecracker]
        Workspace[工作區目錄]
        Images[BaseOS / Toolchain SquashFS]
        Controller --> QEMU
        Workspace -->|VirtIO 9P| QEMU
        Images -->|VirtIO block / readonly| QEMU
    end

    subgraph Guest[CodexOS MicroVM]
        PID1[自研 codex-init PID 1]
        Runtime[Open-Source Codex CLI]
        Kernel[極簡 Linux 6.x kernel]
        Overlay[OverlayFS + tmpfs upperdir]
        PID1 --> Runtime
        PID1 --> Overlay
        Kernel --> PID1
        Overlay --> Runtime
    end

    QEMU --> Guest
    Guest -->|NAT / DHCP| API[外部 LLM API]
    Controller -->|QMP savevm / loadvm| QEMU
```

## 軟體架構

```mermaid
flowchart TB
    Agent[Open-Source Codex CLI]
    Tools[Git / GCC / Make / Python / Pytest]
    Host[Host Controller / QEMU / KVM]

    Agent --> Storage[OverlayFS unified root]
    Tools --> Storage
    Host --> Storage

    Storage --> PID1[自研 codex-init]
    PID1 --> Kernel[裁剪 Linux kernel]
    Kernel --> MicroVM[MicroVM virtio devices]

    Host -->|Checkpoint / Rollback| MicroVM
    MicroVM -->|VirtIO block| Storage
```

## 功能架構

1. **核心裁剪**：保留 KVM/VirtIO、TCP/IP、OverlayFS、SquashFS、
   tmpfs、proc/sys/dev 與 serial console；以 `initcall_debug` 量測開機。
2. **PID 1**：掛載虛擬檔案系統、BaseOS/Toolchain SquashFS、Host
   workspace、網路，啟動 Codex CLI，並以 `waitpid` 回收子行程。
3. **分層映像**：BaseOS 與 Toolchain 為唯讀 SquashFS；可寫內容集中於
   tmpfs upperdir；Host workspace 使用 9P 分離掛載。
4. **快照與驗證**：Host Controller 使用 QMP `savevm/loadvm` 建立與恢復
   VM checkpoint；QEMU 腳本驗證 PID 1；benchmark 工具量測 cold boot、
   wall time 與 child RSS。

## 執行流程

```text
Host Controller
  -> QEMU MicroVM (kernel + rootfs + BaseOS + Toolchain + workspace)
  -> Linux kernel
  -> /sbin/init-full
  -> codex-init
  -> mount proc/sys/dev/run
  -> mount BaseOS/Toolchain SquashFS
  -> mount OverlayFS
  -> mount Host workspace via VirtIO 9P
  -> DHCP / eth0
  -> chdir(workspace)
  -> exec Codex CLI
```
