#include "codex_init.hpp"

#include <iostream>
#include <vector>

int main(int argc, char** argv) {
    std::vector<std::string> arguments;
    for (int i = 1; i < argc; ++i) {
        arguments.emplace_back(argv[i]);
    }

    codex::ParseResult parsed = codex::parse_arguments(arguments);
    if (!parsed.ok) {
        std::cerr << "codex-init: " << parsed.error << "\n";
        return 2;
    }
    if (parsed.config.help_requested) {
        return 0;
    }
    return codex::run_init(parsed.config);
}
