/**
 * Enhanced Color Sensor with calibration, ambient light compensation,
 * and confidence scoring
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
    
    // Calibration
    int blackLevel[4] = {0, 0, 0, 0};
    int whiteLevel[4] = {1000, 1000, 1000, 1000};
    bool calibrated = false;
    
    // Moving average buffers
    int redBuffer[COLOR_SAMPLE_SIZE];
    int greenBuffer[COLOR_SAMPLE_SIZE];
    int blueBuffer[COLOR_SAMPLE_SIZE];
    int clearBuffer[COLOR_SAMPLE_SIZE];
    uint8_t sampleIndex = 0;

    void setFilter(int s2, int s3) {
        digitalWrite(COLOR_S2, s2);
        digitalWrite(COLOR_S3, s3);
        delayMicroseconds(50);
    }

    int readFrequency() {
        // Read multiple pulses and average for stability
        long total = 0;
        for (int i = 0; i < 3; i++) {
            total += pulseIn(COLOR_OUT, LOW, 10000);
        }
        return (int)(total / 3);
    }

    float normalize(int value, int index) {
        if (!calibrated) return value;
        float norm = (float)(value - blackLevel[index]) / (whiteLevel[index] - blackLevel[index]);
        return constrain(norm, 0.0f, 1.0f);
    }

public:
    void init() {
        pinMode(COLOR_S0, OUTPUT);
        pinMode(COLOR_S1, OUTPUT);
        pinMode(COLOR_S2, OUTPUT);
        pinMode(COLOR_S3, OUTPUT);
        pinMode(COLOR_OUT, INPUT);

        // 20% frequency scaling
        digitalWrite(COLOR_S0, HIGH);
        digitalWrite(COLOR_S1, LOW);
    }

    void calibrateBlack() {
        delay(500);  // Allow placement
        readRaw();
        blackLevel[0] = redFreq;
        blackLevel[1] = greenFreq;
        blackLevel[2] = blueFreq;
        blackLevel[3] = clearFreq;
        Serial.println("Color: Black calibrated");
    }

    void calibrateWhite() {
        delay(500);
        readRaw();
        whiteLevel[0] = redFreq;
        whiteLevel[1] = greenFreq;
        whiteLevel[2] = blueFreq;
        whiteLevel[3] = clearFreq;
        calibrated = true;
        Serial.println("Color: White calibrated");
    }

    void readRaw() {
        setFilter(LOW, LOW);
        redFreq = readFrequency();
        setFilter(HIGH, HIGH);
        greenFreq = readFrequency();
        setFilter(LOW, HIGH);
        blueFreq = readFrequency();
        setFilter(HIGH, LOW);
        clearFreq = readFrequency();

        // Moving average
        redBuffer[sampleIndex] = redFreq;
        greenBuffer[sampleIndex] = greenFreq;
        blueBuffer[sampleIndex] = blueFreq;
        clearBuffer[sampleIndex] = clearFreq;
        sampleIndex = (sampleIndex + 1) % COLOR_SAMPLE_SIZE;
    }

    void getAverages(int& r, int& g, int& b, int& c) {
        r = g = b = c = 0;
        for (int i = 0; i < COLOR_SAMPLE_SIZE; i++) {
            r += redBuffer[i];
            g += greenBuffer[i];
            b += blueBuffer[i];
            c += clearBuffer[i];
        }
        r /= COLOR_SAMPLE_SIZE;
        g /= COLOR_SAMPLE_SIZE;
        b /= COLOR_SAMPLE_SIZE;
        c /= COLOR_SAMPLE_SIZE;
    }

    struct ColorResult {
        String className;
        float confidence;
        int r, g, b;
    };

    ColorResult detectColor() {
        readRaw();
        
        int r, g, b, c;
        getAverages(r, g, b, c);
        
        float nr = normalize(r, 0);
        float ng = normalize(g, 1);
        float nb = normalize(b, 2);
        float nc = normalize(c, 3);

        ColorResult result;
        result.r = r; result.g = g; result.b = b;

        // Ambient light compensation: use ratios instead of absolutes
        float total = nr + ng + nb;
        if (total < 0.1f) {
            result.className = "none";
            result.confidence = 1.0f;
            return result;
        }

        float ratioR = nr / total;
        float ratioG = ng / total;
        float ratioB = nb / total;

        // Classification with confidence
        if (ratioR > 0.45f && nr > 0.3f) {
            result.className = "red";
            result.confidence = ratioR;
        } else if (ratioG > 0.45f && ng > 0.3f) {
            result.className = "green";
            result.confidence = ratioG;
        } else if (ratioB > 0.4f && nb > 0.2f) {
            result.className = "blue";
            result.confidence = ratioB;
        } else if (nc > 0.8f) {
            result.className = "white";
            result.confidence = nc;
        } else {
            result.className = "unknown";
            result.confidence = 0.3f;
        }

        return result;
    }

    bool isCalibrated() { return calibrated; }
};

#endif // COLOR_SENSOR_H