CXX ?= g++
CXXFLAGS ?= -O2 -Wall -Wextra -Wpedantic -std=c++17
CPPFLAGS ?= -Iinclude

SOURCES := src/main.cpp src/config.cpp src/codex_init.cpp
OBJECTS := $(SOURCES:.cpp=.o)
OVERLAY_BINARY := buildroot-overlay/sbin/codex-init

.PHONY: all clean test overlay

all: codex-init

codex-init: $(OBJECTS)
	$(CXX) $(CXXFLAGS) $^ -o $@

src/%.o: src/%.cpp include/codex_init.hpp
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -c $< -o $@

test: tests/config_test
	./tests/config_test

tests/config_test: tests/config_test.cpp src/config.cpp include/codex_init.hpp
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $< src/config.cpp -o $@

overlay: $(OVERLAY_BINARY)

$(OVERLAY_BINARY): $(SOURCES) include/codex_init.hpp
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -static $(SOURCES) -o $@

clean:
	rm -f codex-init src/*.o tests/config_test $(OVERLAY_BINARY)
