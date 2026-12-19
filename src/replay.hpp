#pragma once

#include <iosfwd>
#include <string>
#include <vector>

struct Observation {
    int tick, target, encoder, command;
    bool stopped;
};

struct Replay {
    int quiet_ticks = 4;
    std::vector<Observation> rows;
};

struct Violation {
    int tick;
    int expected_stop;
    int observed_stop;
    std::string reason;
};

struct Verification {
    int expected_stop = -1;
    int observed_stop = -1;
    std::vector<Violation> violations;
};

Verification analyze(const Replay& replay);
// Strict contract for recordings made by the fixed-speed v2 simulator.
Verification analyze_simulation(const Replay& replay, int expected_ticks);
void write_verification(std::ostream& out, const Replay& replay, const Verification& result);
void write_verification(std::ostream& out, const Replay& replay);
Replay read_replay(std::istream& input);
std::vector<Violation> verify(const Replay& replay);
