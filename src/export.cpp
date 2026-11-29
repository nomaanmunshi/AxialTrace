#include "axis.hpp"
#include "replay.hpp"
#include <locale>
#include <ostream>

void write_trace_json(std::ostream& out, const std::vector<Sample>& samples) {
    Replay replay;
    replay.quiet_ticks = quiet_limit;
    for (const auto& row : samples)
        replay.rows.push_back({row.tick, row.target, row.encoder, row.command, row.stopped});

    out.imbue(std::locale::classic());
    out << "{\"step_us\":" << step_us << ",\"subcounts_per_count\":" << subcounts_per_count
        << ",\"quiet_limit\":" << quiet_limit << ",\"samples\":[";
    for (size_t i = 0; i < samples.size(); ++i) {
        const auto& row = samples[i];
        if (i) out << ',';
        out << "{\"tick\":" << row.tick << ",\"target\":" << row.target
            << ",\"encoder\":" << row.encoder << ",\"command\":" << row.command
            << ",\"position\":" << row.position << ",\"velocity\":" << row.velocity
            << ",\"stopped\":" << (row.stopped ? "true" : "false") << '}';
    }
    out << "],\"verification\":";
    write_verification(out, replay);
    out << "}\n";
}
