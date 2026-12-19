// Laboratory-only clock sensitivity. No v2 serialization outside the 10 ms model.
#include "axis.hpp"
#include <iostream>

int main() {
    std::cout << "period_ms,counts_per_second,onset_ms,alarm_ms,latency_ms\n";
    for (const int period : {5, 10, 20}) {
        for (const int counts_per_second : {20, 40}) {
            Actuator axis;
            Encoder encoder;
            // 1000 subcounts/count cancels 1000 ms/s.
            Controller controller(counts_per_second * period);
            const int onset_ms = 200;
            int alarm_ms = -1;
            for (int time = 0; time <= 600; time += period) {
                const int command = controller.update(80, encoder.sample(axis.position, false));
                if (controller.stopped()) {
                    alarm_ms = time;
                    break;
                }
                axis.step(command, time >= onset_ms);
            }
            std::cout << period << ',' << counts_per_second << ',' << onset_ms << ','
                      << alarm_ms << ',' << (alarm_ms < 0 ? -1 : alarm_ms - onset_ms) << '\n';
            if (alarm_ms < onset_ms || alarm_ms > onset_ms + quiet_limit * period) return 1;
        }
    }
    return std::cout ? 0 : 2;
}
