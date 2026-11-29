#include "axis.hpp"
#include "replay.hpp"
#include <charconv>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>

namespace {
constexpr auto usage =
    "usage: axialtrace SCENARIO [--fault-tick N] [--ticks N] [--speed N] [--json]\n"
    "       axialtrace verify TRACE.csv [--json]\n"
    "       axialtrace --help | --version\n"
    "scenarios: forward reversal arrival limits jam frozen slow\n"
    "speed: 100..1000 subcounts/tick; one tick is 10 ms\n";

int integer(std::string_view value) {
    int result = 0;
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), result);
    if (value.empty() || parsed.ec != std::errc{} || parsed.ptr != value.data() + value.size())
        throw std::invalid_argument("option requires an integer");
    return result;
}
}

int main(int argc, char** argv) {
    try {
        if (argc < 2) throw std::invalid_argument(usage);
        const std::string_view action(argv[1]);
        if (action == "--help" || action == "--version") {
            if (argc != 2) throw std::invalid_argument("unexpected arguments");
            if (action == "--help") std::cout << usage;
            else std::cout << "AxialTrace " << AXIALTRACE_VERSION << '\n';
            return std::cout ? 0 : 2;
        }
        if (std::string_view(argv[1]) == "verify") {
            const bool json = argc == 4 && std::string_view(argv[3]) == "--json";
            if (argc != 3 && !json)
                throw std::invalid_argument("usage: axialtrace verify TRACE.csv [--json]");
            std::ifstream input(argv[2]);
            if (!input) throw std::runtime_error("cannot open trace");
            const auto replay = read_replay(input);
            const auto issues = verify(replay);
            if (json) {
                write_verification(std::cout, replay);
                std::cout << '\n';
                if (!std::cout) return 2;
                return issues.empty() ? 0 : 1;
            }
            for (const auto& issue : issues)
                std::cout << "tick=" << issue.tick << " expected_stop=" << issue.expected_stop
                          << " observed_stop=" << issue.observed_stop << " " << issue.reason << '\n';
            if (issues.empty()) std::cout << "PASS " << replay.rows.size() << " recorded ticks (checked window only)\n";
            if (!std::cout) return 2;
            return issues.empty() ? 0 : 1;
        }
        int fault_tick = 7;
        int ticks = 64;
        bool json = false;
        std::optional<int> speed;
        for (int i = 2; i < argc; ++i) {
            if (std::string_view(argv[i]) == "--json") {
                json = true;
                continue;
            }
            if (i + 1 >= argc) throw std::invalid_argument("missing option value");
            const std::string_view option(argv[i]);
            if (option == "--fault-tick") fault_tick = integer(argv[++i]);
            else if (option == "--ticks") ticks = integer(argv[++i]);
            else if (option == "--speed") speed = integer(argv[++i]);
            else throw std::invalid_argument("unknown option");
        }
        const auto samples = simulate(argv[1], fault_tick, ticks, speed);
        if (json) write_trace_json(std::cout, samples);
        else write_trace(std::cout, samples);
        return std::cout ? 0 : 2;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
