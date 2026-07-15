/**
 * Obstacle Detector - Ultrasonic-based collision avoidance
 */
#ifndef OBSTACLE_DETECTOR_H
#define OBSTACLE_DETECTOR_H

#include <Arduino.h>
#include "config.h"
#include "sensor_manager.cpp.h"

class ObstacleDetector {
private:
    SensorManager* sensors = nullptr;
    float lastDistance = 400.0;
    unsigned long lastReadTime = 0;

public:
    void init() {
        // Initialized in SensorManager
    }

    void setSensorManager(SensorManager* sm) {
        sensors = sm;
    }

    float getDistance() {
        if (sensors && millis() - lastReadTime > 50) {
            lastDistance = sensors->readUltrasonic();
            lastReadTime = millis();
        }
        return lastDistance;
    }

    bool isObstacleDetected(float threshold = OBSTACLE_DISTANCE_CM) {
        return getDistance() < threshold;
    }

    bool isCritical(float threshold = 10.0) {
        return getDistance() < threshold;
    }

    float getApproachSpeed() {
        // Return recommended speed based on distance
        float dist = getDistance();
        if (dist < 10) return 0;
        if (dist < 30) return 20;
        if (dist < 60) return 50;
        return 100;
    }
};

#endif // OBSTACLE_DETECTOR_H
