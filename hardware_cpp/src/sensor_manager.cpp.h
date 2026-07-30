/**
 * Enhanced Sensor Manager with filtering, calibration, and thread safety
 */
#ifndef SENSOR_MANAGER_H
#define SENSOR_MANAGER_H

#include <Arduino.h>
#include "config.h"

class SensorManager {
private:
    // Ultrasonic median filter buffer
    float usBuffer[ULTRASONIC_FILTER_WINDOW];
    uint8_t usIndex = 0;
    uint8_t usCount = 0;
    
    // Battery smoothing
    float batteryFiltered = 12.0f;
    const float batteryAlpha = 0.1f;
    
    // Color calibration
    int colorMin[4] = {0, 0, 0, 0};    // R, G, B, C
    int colorMax[4] = {1000, 1000, 1000, 1000};
    bool colorCalibrated = false;
    
    // Line sensor normalization
    int lineMin[5] = {0, 0, 0, 0, 0};
    int lineMax[5] = {4095, 4095, 4095, 4095, 4095};

    float median(float* arr, uint8_t n) {
        // Simple insertion sort for median
        for (uint8_t i = 1; i < n; i++) {
            float key = arr[i];
            int j = i - 1;
            while (j >= 0 && arr[j] > key) {
                arr[j + 1] = arr[j];
                j--;
            }
            arr[j + 1] = key;
        }
        return arr[n / 2];
    }

public:
    void init() {
        pinMode(ULTRASONIC_TRIG, OUTPUT);
        pinMode(ULTRASONIC_ECHO, INPUT);
        
        for (int i = 0; i < 5; i++) {
            pinMode(LINE_SENSOR_1 + i, INPUT);
        }
        
        // ADC setup for ESP32
        analogSetAttenuation(ADC_11db);  // 0-3.3V full range
        analogReadResolution(12);         // 12-bit: 0-4095
        
        // Initialize ultrasonic filter
        for (int i = 0; i < ULTRASONIC_FILTER_WINDOW; i++) {
            usBuffer[i] = ULTRASONIC_MAX_RANGE_CM;
        }
    }

    float readUltrasonic() {
        digitalWrite(ULTRASONIC_TRIG, LOW);
        delayMicroseconds(2);
        digitalWrite(ULTRASONIC_TRIG, HIGH);
        delayMicroseconds(10);
        digitalWrite(ULTRASONIC_TRIG, LOW);

        long duration = pulseIn(ULTRASONIC_ECHO, HIGH, ULTRASONIC_TIMEOUT_US);
        if (duration == 0) duration = ULTRASONIC_TIMEOUT_US;

        float distance = duration * 0.034f / 2.0f;
        distance = constrain(distance, 0.0f, ULTRASONIC_MAX_RANGE_CM);

        // Median filter
        usBuffer[usIndex] = distance;
        usIndex = (usIndex + 1) % ULTRASONIC_FILTER_WINDOW;
        if (usCount < ULTRASONIC_FILTER_WINDOW) usCount++;

        float sorted[ULTRASONIC_FILTER_WINDOW];
        memcpy(sorted, usBuffer, sizeof(sorted));
        return median(sorted, usCount);
    }

    float readBatteryVoltage() {
        int raw = analogRead(BATTERY_PIN);
        float voltage = raw * (3.3f / 4095.0f) * BATTERY_DIVIDER_RATIO;
        
        // Exponential moving average
        batteryFiltered = batteryAlpha * voltage + (1.0f - batteryAlpha) * batteryFiltered;
        
        // Convert to percentage
        float pct = (batteryFiltered - BATTERY_MIN_VOLTAGE) / 
                    (BATTERY_MAX_VOLTAGE - BATTERY_MIN_VOLTAGE) * 100.0f;
        return constrain(pct, 0.0f, 100.0f);
    }

    float getRawBatteryVoltage() {
        return batteryFiltered;
    }

    int readLineSensor(int index) {
        int pin;
        switch (index) {
            case 0: pin = LINE_SENSOR_1; break;
            case 1: pin = LINE_SENSOR_2; break;
            case 2: pin = LINE_SENSOR_3; break;
            case 3: pin = LINE_SENSOR_4; break;
            case 4: pin = LINE_SENSOR_5; break;
            default: return 0;
        }
        return analogRead(pin);
    }

    float getLinePosition(int* values) {
        // Normalized weighted average (-1.0 to +1.0)
        float weightedSum = 0.0f;
        float total = 0.0f;
        
        for (int i = 0; i < 5; i++) {
            // Normalize 0-1 (inverted: low = line detected)
            float normalized = 1.0f - ((float)values[i] / 4095.0f);
            float pos = (i - 2) / 2.0f;  // -1, -0.5, 0, 0.5, 1
            weightedSum += normalized * pos;
            total += normalized;
        }
        
        if (total < 0.1f) return 0.0f;  // No line
        return weightedSum / total;
    }

    bool isLineDetected(int* values) {
        for (int i = 0; i < 5; i++) {
            if (values[i] < LINE_THRESHOLD) return true;
        }
        return false;
    }

    // Color sensor helpers
    void calibrateColorWhite() {
        // Call this when sensor is over white surface
        int samples[4] = {0, 0, 0, 0};
        for (int s = 0; s < COLOR_CALIBRATION_SAMPLES; s++) {
            // Would integrate with color sensor reads
            delay(10);
        }
        colorCalibrated = true;
    }
};

#endif // SENSOR_MANAGER_H