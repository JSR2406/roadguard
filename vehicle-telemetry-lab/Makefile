CC ?= gcc
CXX ?= g++
CFLAGS := -std=c11 -Wall -Wextra -Werror -O1 -g
CXXFLAGS := -std=c++17 -Wall -Wextra -Werror -O1 -g
SAN ?= -fsanitize=undefined -fno-sanitize-recover=all
BUILD := build
.PHONY: all test clean
all: $(BUILD)/telemetry-lab
$(BUILD):
	mkdir -p $(BUILD)
$(BUILD)/decoder.o: src/decoder.c src/decoder.h | $(BUILD)
	$(CC) $(CFLAGS) $(SAN) -c $< -o $@
$(BUILD)/telemetry-lab: src/main.cpp src/monitor.hpp $(BUILD)/decoder.o
	$(CXX) $(CXXFLAGS) $(SAN) -Isrc src/main.cpp $(BUILD)/decoder.o -o $@
$(BUILD)/test-monitor: tests/test_monitor.cpp src/monitor.hpp $(BUILD)/decoder.o
	$(CXX) $(CXXFLAGS) $(SAN) -Isrc tests/test_monitor.cpp $(BUILD)/decoder.o -o $@
test: all $(BUILD)/test-monitor
	./$(BUILD)/test-monitor
	python3 tests/test_replay.py
clean:
	rm -rf $(BUILD)
