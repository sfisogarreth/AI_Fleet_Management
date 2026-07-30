/**
 * Enhanced Obstacle Detector with hysteresis, trend analysis,
 * and velocity-based approach planning
 */
#ifndef OBSTACLE_DETECTOR_H
#define OBSTACLE_DETECTOR_H

#include <Arduino.h>
#include "config.h"
#include "sensor_manager.cpp.h"

class ObstacleDetector {
private:
    SensorManager* sensors = nullptr;
    float lastDistance = 400.0f;
    float filteredDistance = 400.0f;
    float distanceVelocity = 0.0f;  // cm/s (negative = approaching)
    unsigned long lastReadTime = 0;
    
    // Hysteresis state
    bool obstacleDetected = false;
    bool criticalDetected = false;
    
    // Exponential smoothing
    const float alpha = 0.3f;
    const float velocityAlpha = 0.2f;

public:
    void init() {}

    void setSensorManager(SensorManager* sm) {
        sensors = sm;
    }

    float update() {
        if (!sensors) return filteredDistance;
        
        unsigned long now = millis();
        float dt = (now - lastReadTime) / 1000.0f;
        if (dt < 0.05f) return filteredDistance;  // Max 20Hz update
        
        float raw = sensors->readUltrasonic();
        
        // Compute approach velocity
        if (dt > 0) {
            float instantVel = (filteredDistance - raw) / dt;  // cm/s
            distanceVelocity = velocityAlpha * instantVel + (1.0f - velocityAlpha) * distanceVelocity;
        }
        
        // Low-pass filter
        filteredDistance = alpha * raw + (1.0f - alpha) * filteredDistance;
        lastDistance = raw;
        lastReadTime = now;

        // Hysteresis for obstacle detection
        if (!obstacleDetected && filteredDistance < (OBSTACLE_DISTANCE_CM - OBSTACLE_HYSTERESIS_CM)) {
            obstacleDetected = true;
        } else if (obstacleDetected && filteredDistance > (OBSTACLE_DISTANCE_CM + OBSTACLE_HYSTERESIS_CM)) {
            obstacleDetected = false;
        }

        // Critical detection
        if (!criticalDetected && filteredDistance < OBSTACLE_CRITICAL_CM) {
            criticalDetected = true;
        } else if (criticalDetected && filteredDistance > (OBSTACLE_CRITICAL_CM + OBSTACLE_HYSTERESIS_CM)) {
            criticalDetected = false;
        }

        return filteredDistance;
    }

    float getDistance() { return filteredDistance; }
    float getRawDistance() { return lastDistance; }
    float getApproachVelocity() { return distanceVelocity; }
    
    bool isObstacleDetected() { return obstacleDetected; }
    bool isCritical() { return criticalDetected; }
    
    float getTimeToCollision() {
        if (distanceVelocity < 1.0f) return 999.0f;  // Not approaching or too slow
        return filteredDistance / distanceVelocity;     // seconds
    }

    float getRecommendedSpeed() {
        float dist = filteredDistance;
        float ttc = getTimeToCollision();
        
        // Emergency stop
        if (criticalDetected) return 0;
        
        // Time-based deceleration
        if (ttc < 1.0f) return 0;
        if (ttc < 2.0f) return 30;
        
        // Distance-based
        if (dist < 20) return 20;
        if (dist < 40) return 50;
        if (dist < 80) return 100;
        return 150;
    }

    void reset() {
        filteredDistance = 400.0f;
        distanceVelocity = 0.0f;
        obstacleDetected = false;
        criticalDetected = false;
    }
};

#endif // OBSTACLE_DETECTOR_H