/**
 * Speed Controller - PID-based speed regulation
 */
#ifndef SPEED_CONTROLLER_H
#define SPEED_CONTROLLER_H

#include <Arduino.h>
#include "config.h"
#include "motor_controller.cpp.h"

class SpeedController {
private:
    MotorController* motors = nullptr;
    float targetSpeed = 0;
    float currentSpeed = 0;
    float lastError = 0;
    float integral = 0;

    // PID constants (tune these!)
    float Kp = 1.0;
    float Ki = 0.1;
    float Kd = 0.5;

    unsigned long lastUpdate = 0;

public:
    void init(MotorController* mc) {
        motors = mc;
    }

    void setSpeed(float speed) {
        targetSpeed = constrain(speed, -MAX_SPEED, MAX_SPEED);
    }

    void update() {
        if (!motors) return;

        unsigned long now = millis();
        float dt = (now - lastUpdate) / 1000.0;
        if (dt < 0.01) return; // Min 10ms update interval
        lastUpdate = now;

        float error = targetSpeed - currentSpeed;
        integral += error * dt;
        integral = constrain(integral, -100, 100); // Anti-windup
        float derivative = (error - lastError) / dt;
        lastError = error;

        float output = Kp * error + Ki * integral + Kd * derivative;
        currentSpeed += output * dt;
        currentSpeed = constrain(currentSpeed, -MAX_SPEED, MAX_SPEED);

        motors->setSpeed((int)currentSpeed);
    }

    void emergencyStop() {
        targetSpeed = 0;
        currentSpeed = 0;
        integral = 0;
        lastError = 0;
        if (motors) motors->stopAll();
    }

    float getCurrentSpeed() { return currentSpeed; }
    float getTargetSpeed() { return targetSpeed; }

    void setPID(float p, float i, float d) {
        Kp = p; Ki = i; Kd = d;
    }
};

#endif // SPEED_CONTROLLER_H
