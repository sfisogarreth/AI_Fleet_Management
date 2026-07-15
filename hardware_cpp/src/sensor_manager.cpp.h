/**
 * Sensor Manager - Unified interface for all hardware sensors
 */
#ifndef SENSOR_MANAGER_H
#define SENSOR_MANAGER_H

#include <Arduino.h>
#include "config.h"

class SensorManager {
private:
    float batteryVoltage = 12.0;

public:
    void init() {
        pinMode(ULTRASONIC_TRIG, OUTPUT);
        pinMode(ULTRASONIC_ECHO, INPUT);
        pinMode(LINE_SENSOR_1, INPUT);
        pinMode(LINE_SENSOR_2, INPUT);
        pinMode(LINE_SENSOR_3, INPUT);
        pinMode(LINE_SENSOR_4, INPUT);
        pinMode(LINE_SENSOR_5, INPUT);
    }

    float readUltrasonic() {
        digitalWrite(ULTRASONIC_TRIG, LOW);
        delayMicroseconds(2);
        digitalWrite(ULTRASONIC_TRIG, HIGH);
        delayMicroseconds(10);
        digitalWrite(ULTRASONIC_TRIG, LOW);

        long duration = pulseIn(ULTRASONIC_ECHO, HIGH, 30000); // 30ms timeout
        if (duration == 0) return 400.0; // Max range

        float distance = duration * 0.034 / 2; // cm
        return constrain(distance, 0.0, 400.0);
    }

    float readBatteryVoltage() {
        // Read from voltage divider on analog pin
        // int raw = analogRead(36); // Example pin
        // batteryVoltage = raw * (3.3 / 4095.0) * (11.0 / 1.0); // Adjust divider ratio
        // return (batteryVoltage / 12.6) * 100.0; // Percentage
        return batteryVoltage; // Placeholder
    }

    int readLineSensor(int index) {
        switch (index) {
            case 0: return analogRead(LINE_SENSOR_1);
            case 1: return analogRead(LINE_SENSOR_2);
            case 2: return analogRead(LINE_SENSOR_3);
            case 3: return analogRead(LINE_SENSOR_4);
            case 4: return analogRead(LINE_SENSOR_5);
            default: return 0;
        }
    }
};

#endif // SENSOR_MANAGER_H
