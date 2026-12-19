#include "codex_init.hpp"

#include <fstream>
#include <iostream>

#ifdef __linux__
#include <cerrno>
#include <csignal>
#include <cstring>
#include <iostream>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <net/if.h>
#include <fcntl.h>
#endif

namespace codex {
namespace {

#ifdef __linux__
volatile sig_atomic_t received_signal = 0;
pid_t codex_pid = -1;

void signal_handler(int signal_number) {
    received_signal = signal_number;
}

bool ensure_directory(const std::string& path) {
    const size_t separator = path.find_last_of('/');
    if (separator != std::string::npos && separator > 0) {
        const std::string parent = path.substr(0, separator);
        if (!ensure_directory(parent)) {
            return false;
        }
    }
    if (mkdir(path.c_str(), 0755) == 0) {
        return true;
    }
    if (errno == EEXIST) {
        struct stat status {};
        return stat(path.c_str(), &status) == 0 && S_ISDIR(status.st_mode);
    }
    std::cerr << "codex-init: cannot create " << path << ": " << strerror(errno) << "\n";
    return false;
}

bool is_mounted(const std::string& target) {
    std::ifstream mounts("/proc/mounts");
    std::string source;
    std::string mounted_target;
    std::string filesystem;
    while (mounts >> source >> mounted_target >> filesystem) {
        if (mounted_target == target) {
            return true;
        }
    }
    return false;
}

bool mount_filesystem(const char* source,
                      const char* target,
                      const char* filesystem,
                      unsigned long flags,
                      const char* options) {
    if (!ensure_directory(target)) {
        return false;
    }
    if (mount(source, target, filesystem, flags, options) == 0) {
        return true;
    }
    if (errno == EBUSY && is_mounted(target)) {
        return true;
    }
    std::cerr << "codex-init: mount " << target << ": " << strerror(errno) << "\n";
    return false;
}

bool setup_mounts(const Config& config) {
    if (!config.setup_mounts) {
        return true;
    }
    return mount_filesystem("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, "")
        && mount_filesystem("sysfs", "/sys", "sysfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, "")
        && mount_filesystem("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, "mode=0755")
        && mount_filesystem("tmpfs", "/run", "tmpfs", MS_NOSUID | MS_NODEV, "mode=0755");
}

bool setup_layers(const Config& config) {
    if (!config.setup_layers) {
        return true;
    }
    if (config.base_device.empty() || config.toolchain_device.empty()) {
        std::cerr << "codex-init: both BaseOS and Toolchain devices are required\n";
        return false;
    }
    return mount_filesystem(
               config.base_device.c_str(),
               config.base_dir.c_str(),
               "squashfs",
               MS_RDONLY | MS_NOSUID | MS_NODEV,
               "")
        && mount_filesystem(
               config.toolchain_device.c_str(),
               config.toolchain_dir.c_str(),
               "squashfs",
               MS_RDONLY | MS_NOSUID | MS_NODEV,
               "");
}

bool setup_workspace(const Config& config) {
    if (!config.setup_workspace) {
        return true;
    }
    return mount_filesystem(
        config.workspace_tag.c_str(),
        config.workspace_dir.c_str(),
        "9p",
        MS_NOSUID | MS_NODEV,
        "trans=virtio,version=9p2000.L");
}

bool setup_overlay(const Config& config) {
    if (!config.setup_overlay) {
        return true;
    }
    if (!ensure_directory(config.upper_dir)
        || !ensure_directory(config.work_dir)
        || !ensure_directory(config.overlay_root)) {
        return false;
    }

    const std::string options =
        "lowerdir=" + config.toolchain_dir + ":" + config.base_dir
        + ",upperdir=" + config.upper_dir
        + ",workdir=" + config.work_dir;
    if (mount("overlay", config.overlay_root.c_str(), "overlay", 0, options.c_str()) == 0) {
        if (mount(nullptr, config.overlay_root.c_str(), nullptr,
                  MS_REMOUNT, nullptr) == 0) {
            return true;
        }
        std::cerr << "codex-init: remount overlay at " << config.overlay_root
                  << ": " << strerror(errno) << "\n";
        return false;
    }
    std::cerr << "codex-init: mount overlay at " << config.overlay_root
              << ": " << strerror(errno) << "\n";
    return false;
}

bool bring_interface_up(const std::string& interface) {
    int socket_fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (socket_fd < 0) {
        std::cerr << "codex-init: socket: " << strerror(errno) << "\n";
        return false;
    }

    struct ifreq request {};
    if (interface.size() >= IFNAMSIZ) {
        std::cerr << "codex-init: interface name is too long\n";
        close(socket_fd);
        return false;
    }
    std::strncpy(request.ifr_name, interface.c_str(), IFNAMSIZ - 1);
    if (ioctl(socket_fd, SIOCGIFFLAGS, &request) < 0) {
        std::cerr << "codex-init: query " << interface << ": " << strerror(errno) << "\n";
        close(socket_fd);
        return false;
    }
    request.ifr_flags |= IFF_UP;
    if (ioctl(socket_fd, SIOCSIFFLAGS, &request) < 0) {
        std::cerr << "codex-init: bring up " << interface << ": " << strerror(errno) << "\n";
        close(socket_fd);
        return false;
    }
    close(socket_fd);
    return true;
}

bool setup_network(const Config& config) {
    if (!config.setup_network) {
        return true;
    }
    if (!bring_interface_up(config.network_interface)) {
        return false;
    }

    pid_t dhcp_pid = fork();
    if (dhcp_pid < 0) {
        std::cerr << "codex-init: fork DHCP client: " << strerror(errno) << "\n";
        return false;
    }
    if (dhcp_pid == 0) {
        execl(config.dhcp_command.c_str(),
              config.dhcp_command.c_str(),
              "-i", config.network_interface.c_str(),
              "-q", "-f", static_cast<char*>(nullptr));
        _exit(127);
    }

    int status = 0;
    while (waitpid(dhcp_pid, &status, 0) < 0 && errno == EINTR) {
    }
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        std::cerr << "codex-init: DHCP client failed\n";
        return false;
    }
    return true;
}

bool install_signal_handlers() {
    struct sigaction action {};
    action.sa_handler = signal_handler;
    sigemptyset(&action.sa_mask);
    action.sa_flags = SA_RESTART;
    for (int signal_number : {SIGTERM, SIGINT, SIGHUP, SIGQUIT}) {
        if (sigaction(signal_number, &action, nullptr) < 0) {
            std::cerr << "codex-init: sigaction: " << strerror(errno) << "\n";
            return false;
        }
    }
    return true;
}

int launch_codex(const Config& config) {
    codex_pid = fork();
    if (codex_pid < 0) {
        std::cerr << "codex-init: fork Codex: " << strerror(errno) << "\n";
        return 1;
    }
    if (codex_pid == 0) {
        if (setpgid(0, 0) < 0) {
            _exit(127);
        }
        if (config.setup_workspace && chdir(config.workspace_dir.c_str()) < 0) {
            _exit(127);
        }
        std::vector<char*> command;
        command.push_back(const_cast<char*>(config.codex_command.c_str()));
        for (const std::string& argument : config.codex_arguments) {
            command.push_back(const_cast<char*>(argument.c_str()));
        }
        command.push_back(nullptr);
        execv(config.codex_command.c_str(), command.data());
        std::cerr << "codex-init: exec " << config.codex_command
                  << ": " << strerror(errno) << "\n";
        _exit(127);
    }

    int status = 0;
    while (true) {
        pid_t finished = waitpid(-1, &status, 0);
        if (finished == codex_pid) {
            break;
        }
        if (finished < 0 && errno != EINTR) {
            std::cerr << "codex-init: waitpid: " << strerror(errno) << "\n";
            return 1;
        }
        if (finished > 0) {
            continue;
        }
        if (received_signal != 0) {
            kill(-codex_pid, received_signal);
            received_signal = 0;
        }
    }

    if (WIFEXITED(status)) {
        return WEXITSTATUS(status);
    }
    if (WIFSIGNALED(status)) {
        return 128 + WTERMSIG(status);
    }
    return 1;
}
#endif

} // namespace

int run_init(const Config& config) {
    if (config.dry_run) {
        std::cout << "codex-init: dry run\n"
                  << "  mounts: " << (config.setup_mounts ? "yes" : "no") << "\n"
                  << "  layers: " << (config.setup_layers ? "yes" : "no") << "\n"
                  << "  overlay: " << (config.setup_overlay ? "yes" : "no") << "\n"
                  << "  workspace: "
                  << (config.setup_workspace ? "yes" : "no") << "\n"
                  << "  network: " << (config.setup_network ? "yes" : "no") << "\n"
                  << "  codex: " << config.codex_command << "\n";
        return 0;
    }
#ifdef __linux__
    if (!install_signal_handlers()
        || !setup_mounts(config)
        || !setup_layers(config)
        || !setup_overlay(config)
        || !setup_workspace(config)
        || !setup_network(config)) {
        return 1;
    }
    return launch_codex(config);
#else
    (void)config;
    std::cerr << "codex-init is only supported on Linux\n";
    return 1;
#endif
}

} // namespace codex
