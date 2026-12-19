#include "codex_init.hpp"

#include <iostream>
#include <stdexcept>

namespace codex {
namespace {

bool take_value(const std::string& option,
                const std::vector<std::string>& arguments,
                size_t& index,
                std::string& value,
                std::string& error) {
    if (index + 1 >= arguments.size()) {
        error = "missing value for " + option;
        return false;
    }
    value = arguments[++index];
    return true;
}

} // namespace

ParseResult parse_arguments(const std::vector<std::string>& arguments) {
    ParseResult result;
    Config& config = result.config;

    for (size_t i = 0; i < arguments.size(); ++i) {
        const std::string& arg = arguments[i];

        if (arg == "--") {
            for (++i; i < arguments.size(); ++i) {
                config.codex_arguments.push_back(arguments[i]);
            }
            break;
        }
        if (arg == "--help" || arg == "-h") {
            config.help_requested = true;
            std::cout
                << "Usage: codex-init [options] -- [codex arguments]\n"
                << "  --base-dir DIR       Mounted BaseOS directory\n"
                << "  --toolchain-dir DIR  Mounted Toolchain directory\n"
                << "  --base-device DEV    Read-only BaseOS SquashFS device\n"
                << "  --toolchain-device DEV\n"
                << "                       Read-only Toolchain SquashFS device\n"
                << "  --upper-dir DIR      Overlay upper directory\n"
                << "  --work-dir DIR       Overlay work directory\n"
                << "  --overlay-root DIR   Overlay mount target (default /)\n"
                << "  --interface NAME     Network interface (default eth0)\n"
                << "  --dhcp-command PATH  DHCP client executable\n"
                << "  --codex PATH         Codex executable\n"
                << "  --workspace-dir DIR  Host workspace mount target\n"
                << "  --workspace-tag TAG  VirtIO 9P mount tag\n"
                << "  --no-mounts          Skip proc/sys/dev mount setup\n"
                << "  --no-network         Skip network setup\n"
                << "  --no-overlay         Skip overlay mount setup\n"
                << "  --no-layers          Skip BaseOS/Toolchain device mounts\n"
                << "  --no-workspace       Skip host workspace mount\n"
                << "  --dry-run            Print actions without changing the system\n";
            result.ok = true;
            return result;
        }
        if (arg == "--no-mounts") {
            config.setup_mounts = false;
        } else if (arg == "--no-network") {
            config.setup_network = false;
        } else if (arg == "--no-overlay") {
            config.setup_overlay = false;
        } else if (arg == "--no-layers") {
            config.setup_layers = false;
        } else if (arg == "--no-workspace") {
            config.setup_workspace = false;
        } else if (arg == "--dry-run") {
            config.dry_run = true;
        } else if (arg == "--base-dir") {
            if (!take_value(arg, arguments, i, config.base_dir, result.error)) {
                return result;
            }
        } else if (arg == "--toolchain-dir") {
            if (!take_value(arg, arguments, i, config.toolchain_dir, result.error)) {
                return result;
            }
        } else if (arg == "--base-device") {
            if (!take_value(arg, arguments, i, config.base_device, result.error)) {
                return result;
            }
            config.setup_layers = true;
        } else if (arg == "--toolchain-device") {
            if (!take_value(
                    arg, arguments, i, config.toolchain_device, result.error)) {
                return result;
            }
            config.setup_layers = true;
        } else if (arg == "--upper-dir") {
            if (!take_value(arg, arguments, i, config.upper_dir, result.error)) {
                return result;
            }
        } else if (arg == "--work-dir") {
            if (!take_value(arg, arguments, i, config.work_dir, result.error)) {
                return result;
            }
        } else if (arg == "--overlay-root") {
            if (!take_value(arg, arguments, i, config.overlay_root, result.error)) {
                return result;
            }
        } else if (arg == "--interface") {
            if (!take_value(arg, arguments, i, config.network_interface, result.error)) {
                return result;
            }
        } else if (arg == "--dhcp-command") {
            if (!take_value(arg, arguments, i, config.dhcp_command, result.error)) {
                return result;
            }
        } else if (arg == "--codex") {
            if (!take_value(arg, arguments, i, config.codex_command, result.error)) {
                return result;
            }
        } else if (arg == "--workspace-dir") {
            if (!take_value(
                    arg, arguments, i, config.workspace_dir, result.error)) {
                return result;
            }
            config.setup_workspace = true;
        } else if (arg == "--workspace-tag") {
            if (!take_value(
                    arg, arguments, i, config.workspace_tag, result.error)) {
                return result;
            }
            config.setup_workspace = true;
        } else {
            result.error = "unknown option: " + arg;
            return result;
        }
    }

    result.ok = true;
    return result;
}

} // namespace codex
