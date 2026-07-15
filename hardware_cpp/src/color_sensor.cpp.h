/**
 * Color Sensor - TCS3200 color detection for traffic lights/signs
 */
#ifndef COLOR_SENSOR_H
#define COLOR_SENSOR_H

#include <Arduino.h>
#include "config.h"

class ColorSensor {
private:
    int redFreq = 0;
    int greenFreq = 0;
    int blueFreq = 0;
    int clearFreq = 0;

    void setFilter(int s2, int s3) {
        digitalWrite(COLOR_S2, s2);
        digitalWrite(COLOR_S3, s3);
        delayMicroseconds(100); // Stabilization
    }

    int readFrequency() {
        // Read pulse width from color sensor output
        // Lower value = more of that color
        return pulseIn(COLOR_OUT, LOW, 10000);
    }

public:
    void init() {
        pinMode(COLOR_S0, OUTPUT);
        pinMode(COLOR_S1, OUTPUT);
        pinMode(COLOR_S2, OUTPUT);
        pinMode(COLOR_S3, OUTPUT);
        pinMode(COLOR_OUT, INPUT);

        // Set frequency scaling to 20%
        digitalWrite(COLOR_S0, HIGH);
        digitalWrite(COLOR_S1, LOW);
    }

    void readRaw() {
        setFilter(LOW, LOW);    // Red
        redFreq = readFrequency();

        setFilter(HIGH, HIGH);  // Green
        greenFreq = readFrequency();

        setFilter(LOW, HIGH);   // Blue
        blueFreq = readFrequency();

        setFilter(HIGH, LOW);   // Clear
        clearFreq = readFrequency();
    }

    String detectColor() {
        readRaw();

        // Simple threshold-based classification
        // Lower frequency = more light of that color
        if (redFreq < greenFreq && redFreq < blueFreq && redFreq < 1000) {
            return "red";
        } else if (greenFreq < redFreq && greenFreq < blueFreq && greenFreq < 1000) {
            return "green";
        } else if (blueFreq < redFreq && blueFreq < greenFreq && blueFreq < 1000) {
            return "blue";
        } else if (clearFreq > 2000) {
            return "none";
        }
        return "unknown";
    }

    int getRed() { return redFreq; }
    int getGreen() { return greenFreq; }
    int getBlue() { return blueFreq; }
};

#endif // COLOR_SENSOR_H
