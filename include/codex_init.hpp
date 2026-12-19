#pragma once

#include <string>
#include <vector>

namespace codex {

struct Config {
    bool setup_mounts = true;
    bool setup_network = true;
    bool setup_overlay = true;
    bool setup_layers = false;
    bool setup_workspace = false;
    bool dry_run = false;
    bool help_requested = false;
    std::string base_dir = "/mnt/base";
    std::string toolchain_dir = "/mnt/toolchain";
    std::string base_device;
    std::string toolchain_device;
    std::string upper_dir = "/run/codex/upper";
    std::string work_dir = "/run/codex/work";
    std::string overlay_root = "/";
    std::string network_interface = "eth0";
    std::string dhcp_command = "/sbin/udhcpc";
    std::string codex_command = "/usr/bin/codex";
    std::string workspace_dir = "/workspace";
    std::string workspace_tag = "workspace";
    std::vector<std::string> codex_arguments;
};

struct ParseResult {
    Config config;
    bool ok = false;
    std::string error;
};

ParseResult parse_arguments(const std::vector<std::string>& arguments);

int run_init(const Config& config);

} // namespace codex
