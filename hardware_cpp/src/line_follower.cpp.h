/**
 * Enhanced Line Follower with PID control, line loss detection,
 * and memory-based recovery
 */
#ifndef LINE_FOLLOWER_H
#define LINE_FOLLOWER_H

#include <Arduino.h>
#include "config.h"
#include "sensor_manager.cpp.h"

class LineFollower {
private:
    SensorManager* sensors = nullptr;
    int sensorValues[5];
    
    // PID for steering
    float Kp = 35.0f;
    float Ki = 0.0f;
    float Kd = 8.0f;
    float lastError = 0;
    float integral = 0;
    
    // State
    bool lineDetected = false;
    unsigned long lineLostTime = 0;
    int lastKnownDirection = 0;  // -1 left, 1 right
    float lastSteering = 0;

public:
    void init() {}

    void setSensorManager(SensorManager* sm) {
        sensors = sm;
    }

    void readSensors() {
        if (!sensors) return;
        for (int i = 0; i < 5; i++) {
            sensorValues[i] = sensors->readLineSensor(i);
        }
        lineDetected = sensors->isLineDetected(sensorValues);
        
        if (lineDetected) {
            // Determine dominant side for memory
            float pos = sensors->getLinePosition(sensorValues);
            lastKnownDirection = (pos > 0) ? 1 : -1;
            lineLostTime = 0;
        } else if (lineLostTime == 0) {
            lineLostTime = millis();
        }
    }

    int* getValues() { return sensorValues; }

    float calculateSteering() {
        if (!sensors) return 0;
        
        readSensors();

        if (!lineDetected) {
            // Line lost - search pattern or hold last direction
            if (millis() - lineLostTime > LINE_LOSS_TIMEOUT_MS) {
                // Full loss - gentle search
                float searchAngle = sin(millis() / 500.0f) * 20.0f;
                return searchAngle;
            }
            // Brief loss - continue last known direction
            return lastKnownDirection * 15.0f;
        }

        float position = sensors->getLinePosition(sensorValues);  // -1 to +1
        
        // Scale to steering angle range (-45 to +45)
        float error = position * 45.0f;  // Error in degrees

        // PID
        float P = Kp * error;
        integral += error * 0.01f;  // 10ms dt
        integral = constrain(integral, -10, 10);
        float I = Ki * integral;
        float D = Kd * (error - lastError) / 0.01f;
        lastError = error;

        float steering = P + I + D;
        steering = constrain(steering, -45.0f, 45.0f);
        lastSteering = steering;
        
        return steering;
    }

    bool isOnLine() { return lineDetected; }
    
    float getLinePosition() {
        return sensors ? sensors->getLinePosition(sensorValues) : 0;
    }

    void setPID(float p, float i, float d) {
        Kp = p; Ki = i; Kd = d;
    }
};

#endif // LINE_FOLLOWER_H