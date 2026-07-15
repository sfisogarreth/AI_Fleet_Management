/**
 * Line Follower - IR sensor array for lane detection
 */
#ifndef LINE_FOLLOWER_H
#define LINE_FOLLOWER_H

#include <Arduino.h>
#include "config.h"
#include "sensor_manager.cpp.h"

class LineFollower {
private:
    int sensorValues[5];
    int weights[5] = {-2, -1, 0, 1, 2};
    SensorManager* sensors = nullptr;

public:
    void init() {
        // Sensors initialized in SensorManager
    }

    void setSensorManager(SensorManager* sm) {
        sensors = sm;
    }

    int* readSensors() {
        if (sensors) {
            for (int i = 0; i < 5; i++) {
                sensorValues[i] = sensors->readLineSensor(i);
            }
        }
        return sensorValues;
    }

    int calculateSteering(int* values) {
        // Weighted average for line position
        long weightedSum = 0;
        long total = 0;

        for (int i = 0; i < 5; i++) {
            // Invert: lower ADC = darker (line detected)
            int inverted = 4095 - values[i];
            weightedSum += inverted * weights[i];
            total += inverted;
        }

        if (total == 0) return 0; // No line detected

        float position = (float)weightedSum / total; // Range: -2 to +2
        int steeringAngle = (int)(position * 22.5); // Map to -45 to +45 degrees
        return constrain(steeringAngle, -45, 45);
    }

    bool isOnLine(int* values) {
        for (int i = 0; i < 5; i++) {
            if (values[i] < LINE_THRESHOLD) return true;
        }
        return false;
    }
};

#endif // LINE_FOLLOWER_H
