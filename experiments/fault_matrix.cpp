// Laboratory perturbations injected between the production encoder and controller.
// The CLI and v2 timing policy remain unchanged.
#include "axis.hpp"
#include "replay.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace {
constexpr int steps = 80;
using Rows = std::vector<Sample>;

Rows trial(std::string_view mode, int speed, int direction, int onset) {
    Actuator axis;
    axis.position = direction == 1 ? 0 : 100000;
    const int target = direction == 1 ? 80 : 20;
    Encoder encoder;
    Controller controller(speed);
    Rows rows;
    std::vector<int> readings;
    for (int k = 0; k < steps; ++k) {
        readings.push_back(encoder.sample(axis.position, false));
        int measured = readings.back();
        const int elapsed = k - onset;
        if (elapsed > 0) {
            if (mode == "frozen") measured = readings[onset];
            if (mode == "delay3" || mode == "delay12") {
                const int lag = mode == "delay3" ? 3 : 12;
                measured = readings[std::max(onset, k - lag)];
            }
            if (mode == "intermittent") {
                // Hold each fresh reading for eight subsequent ticks.
                measured = readings[k - elapsed % 9];
            }
            if (mode == "noise" || mode == "jam_noise") {
                measured = std::clamp(measured + (elapsed % 2 ? 1 : -1), 0, 100);
            }
        }
        const int command = controller.update(target, measured);
        rows.push_back({k, target, measured, command, axis.position, axis.velocity,
                        controller.stopped()});
        axis.step(command, elapsed >= 0 && (mode == "jam" || mode == "jam_noise"));
    }
    return rows;
}

std::string csv(const Rows& rows) {
    std::ostringstream stream;
    write_trace(stream, rows);
    return stream.str();
}

void measure(std::string_view mode, int speed, int direction, int onset) {
    const auto rows = trial(mode, speed, direction, onset);
    const auto original = csv(rows);
    const bool repeat = original == csv(trial(mode, speed, direction, onset));
    std::istringstream input(original);
    const auto report = analyze_simulation(read_replay(input), steps);
    const int alert = report.observed_stop;
    const int latency = alert < 0 ? -1 : alert - onset;
    // Distinguish a seized actuator from a stop requested later by the controller.
    // Count from the first post-injection sample that stays still through the end.
    int first_rest = -1;
    for (int k = steps - 1; k > onset && rows[k].velocity == 0; --k)
        first_rest = k - onset;
    int rest = -1;
    int travel = -1;
    if (alert >= onset) {
        travel = 0;
        // First stationary sample after both injection and the zero command.
        for (int k = onset + 1; k < steps; ++k) {
            travel += std::abs(rows[k].position - rows[k - 1].position);
            if (k >= alert && rows[k].velocity == 0) {
                rest = k - onset;
                break;
            }
        }
        if (rest == -1) travel = -1;
    }
    std::cout << mode << ',' << speed << ',' << direction << ',' << onset << ','
              << alert << ',' << latency << ',' << (latency < 0 ? -1 : latency * step_us / 1000)
              << ',' << first_rest << ',' << rest << ',' << travel << ',' << report.violations.size() << ','
              << repeat << '\n';
    const bool lost_clean_fault = (mode == "jam" || mode == "frozen") &&
                                  (latency < 0 || latency > quiet_limit || rest < 0);
    if (lost_clean_fault || (mode == "normal" && alert >= 0))
        throw std::runtime_error("clean feedback case missed its expected response");
    if (!repeat || !report.violations.empty() || (alert >= 0 && alert < onset))
        throw std::runtime_error("non-repeatable trace, invalid replay or pre-injection alarm");
}
}

int main() {
    std::cout << "mode,speed,direction,onset,alert_tick,latency_ticks,latency_ms,"
                 "stationary_ticks,alert_and_rest_ticks,travel_subcounts,violations,repeat_equal\n";
    for (const auto mode : {"normal", "jam", "frozen", "delay3", "delay12",
                            "intermittent", "noise", "jam_noise"})
        for (const int speed : {100, 250, 500, 1000})
            for (const int direction : {-1, 1})
                for (const int onset : {0, 7, 23, 39})
                    if (mode != std::string_view("normal") || onset == 0)
                        measure(mode, speed, direction, onset);
    return std::cout ? 0 : 2;
}
