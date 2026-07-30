/**
 * Enhanced Motor Controller with PWM ramping, deadband compensation,
 * and independent left/right control for differential steering
 */
#ifndef MOTOR_CONTROLLER_H
#define MOTOR_CONTROLLER_H

#include <Arduino.h>
#include "config.h"

class MotorController {
private:
    int targetSpeed = 0;
    int currentSpeed = 0;
    int targetSteering = 0;
    int currentSteering = 0;
    
    // Differential drive mixing
    int leftOutput = 0;
    int rightOutput = 0;

    void applyMotor(int enPin, int in1, int in2, int speed) {
        speed = constrain(speed, -MAX_SPEED, MAX_SPEED);
        
        if (abs(speed) < MOTOR_DEADBAND) {
            // Coast to stop (braking)
            digitalWrite(in1, LOW);
            digitalWrite(in2, LOW);
            ledcWrite(enPin == MOTOR_LEFT_EN ? PWM_LEFT_CHANNEL : PWM_RIGHT_CHANNEL, 0);
            return;
        }

        bool forward = speed > 0;
        digitalWrite(in1, forward ? HIGH : LOW);
        digitalWrite(in2, forward ? LOW : HIGH);
        
        int pwm = abs(speed);
        ledcWrite(enPin == MOTOR_LEFT_EN ? PWM_LEFT_CHANNEL : PWM_RIGHT_CHANNEL, pwm);
    }

    void updateDifferential() {
        // Ackermann-style differential steering
        // Steering -45 to +45 maps to speed differential
        float steerFactor = currentSteering / 45.0f;  // -1 to +1
        
        // Reduce inner wheel speed based on steering angle
        float reduction = abs(steerFactor) * 0.4f;  // Max 40% reduction
        
        if (currentSteering > 0) {  // Turning right
            leftOutput = currentSpeed;
            rightOutput = (int)(currentSpeed * (1.0f - reduction));
        } else if (currentSteering < 0) {  // Turning left
            leftOutput = (int)(currentSpeed * (1.0f - reduction));
            rightOutput = currentSpeed;
        } else {
            leftOutput = currentSpeed;
            rightOutput = currentSpeed;
        }
    }

public:
    void init() {
        // Setup motor pins
        pinMode(MOTOR_LEFT_IN1, OUTPUT);
        pinMode(MOTOR_LEFT_IN2, OUTPUT);
        pinMode(MOTOR_RIGHT_IN1, OUTPUT);
        pinMode(MOTOR_RIGHT_IN2, OUTPUT);

        // Setup PWM channels
        ledcSetup(PWM_LEFT_CHANNEL, PWM_FREQUENCY, PWM_RESOLUTION);
        ledcSetup(PWM_RIGHT_CHANNEL, PWM_FREQUENCY, PWM_RESOLUTION);
        ledcAttachPin(MOTOR_LEFT_EN, PWM_LEFT_CHANNEL);
        ledcAttachPin(MOTOR_RIGHT_EN, PWM_RIGHT_CHANNEL);

        // Setup servo PWM
        ledcSetup(PWM_SERVO_CHANNEL, SERVO_FREQUENCY, SERVO_RESOLUTION);
        ledcAttachPin(STEERING_SERVO_PIN, PWM_SERVO_CHANNEL);

        stopAll();
    }

    void update() {  // Call at 100Hz
        // Speed ramping (acceleration limiting)
        int speedDiff = targetSpeed - currentSpeed;
        if (abs(speedDiff) > SPEED_RAMP_STEP) {
            currentSpeed += (speedDiff > 0) ? SPEED_RAMP_STEP : -SPEED_RAMP_STEP;
        } else {
            currentSpeed = targetSpeed;
        }

        // Steering rate limit
        int steerDiff = targetSteering - currentSteering;
        if (abs(steerDiff) > STEERING_RATE_LIMIT) {
            currentSteering += (steerDiff > 0) ? STEERING_RATE_LIMIT : -STEERING_RATE_LIMIT;
        } else {
            currentSteering = targetSteering;
        }

        // Apply differential drive
        updateDifferential();
        applyMotor(MOTOR_LEFT_EN, MOTOR_LEFT_IN1, MOTOR_LEFT_IN2, leftOutput);
        applyMotor(MOTOR_RIGHT_EN, MOTOR_RIGHT_IN1, MOTOR_RIGHT_IN2, rightOutput);

        // Update servo
        int servoPos = map(currentSteering, -45, 45, STEERING_MAX_LEFT, STEERING_MAX_RIGHT);
        int servoDuty = map(servoPos, 0, 180, 1638, 8192);  // 16-bit duty for 50Hz
        ledcWrite(PWM_SERVO_CHANNEL, servoDuty);
    }

    void setSpeed(int speed) {
        targetSpeed = constrain(speed, -MAX_SPEED, MAX_SPEED);
    }

    void setSteering(int angle) {
        targetSteering = constrain(angle, -45, 45);
    }

    void stopAll() {
        targetSpeed = 0;
        currentSpeed = 0;
        targetSteering = 0;
        currentSteering = 0;
        leftOutput = 0;
        rightOutput = 0;
        
        applyMotor(MOTOR_LEFT_EN, MOTOR_LEFT_IN1, MOTOR_LEFT_IN2, 0);
        applyMotor(MOTOR_RIGHT_EN, MOTOR_RIGHT_IN1, MOTOR_RIGHT_IN2, 0);
        ledcWrite(PWM_SERVO_CHANNEL, map(STEERING_CENTER, 0, 180, 1638, 8192));
    }

    int getSpeed() { return currentSpeed; }
    int getSteering() { return currentSteering; }
    int getLeftOutput() { return leftOutput; }
    int getRightOutput() { return rightOutput; }
};

#endif // MOTOR_CONTROLLER_H