#include "codex_init.hpp"

#include <cassert>
#include <iostream>

int main() {
    codex::ParseResult parsed = codex::parse_arguments({
        "--base-dir", "/base",
        "--toolchain-dir", "/tools",
        "--upper-dir", "/upper",
        "--work-dir", "/work",
        "--overlay-root", "/root",
        "--interface", "enp0s3",
        "--dhcp-command", "/bin/dhcp",
        "--codex", "/bin/codex",
        "--base-device", "/dev/vdb",
        "--toolchain-device", "/dev/vdc",
        "--workspace-dir", "/workdir",
        "--workspace-tag", "host-workspace",
        "--no-mounts", "--no-network", "--no-overlay", "--dry-run",
        "--", "--help", "task"
    });

    assert(parsed.ok);
    assert(parsed.config.base_dir == "/base");
    assert(parsed.config.toolchain_dir == "/tools");
    assert(parsed.config.upper_dir == "/upper");
    assert(parsed.config.work_dir == "/work");
    assert(parsed.config.overlay_root == "/root");
    assert(parsed.config.network_interface == "enp0s3");
    assert(parsed.config.dhcp_command == "/bin/dhcp");
    assert(parsed.config.codex_command == "/bin/codex");
    assert(parsed.config.base_device == "/dev/vdb");
    assert(parsed.config.toolchain_device == "/dev/vdc");
    assert(parsed.config.workspace_dir == "/workdir");
    assert(parsed.config.workspace_tag == "host-workspace");
    assert(parsed.config.setup_layers);
    assert(parsed.config.setup_workspace);
    assert(!parsed.config.setup_mounts);
    assert(!parsed.config.setup_network);
    assert(!parsed.config.setup_overlay);
    assert(parsed.config.dry_run);
    assert(parsed.config.codex_arguments.size() == 2);
    assert(parsed.config.codex_arguments[0] == "--help");
    assert(parsed.config.codex_arguments[1] == "task");

    codex::ParseResult missing = codex::parse_arguments({"--codex"});
    assert(!missing.ok);
    assert(missing.error == "missing value for --codex");

    codex::ParseResult unknown = codex::parse_arguments({"--unknown"});
    assert(!unknown.ok);
    assert(unknown.error == "unknown option: --unknown");

    codex::ParseResult help = codex::parse_arguments({"--help"});
    assert(help.ok);
    assert(help.config.help_requested);

    std::cout << "config tests passed\n";
    return 0;
}
