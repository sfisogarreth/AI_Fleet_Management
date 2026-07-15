/**
 * Motor Controller - Handles DC motor and steering servo control
 */
#ifndef MOTOR_CONTROLLER_H
#define MOTOR_CONTROLLER_H

#include <Arduino.h>
#include "config.h"

class MotorController {
private:
    int currentSpeed = 0;
    int currentSteering = 0;

    void setMotor(int enPin, int in1, int in2, int speed, MotorDirection dir) {
        if (dir == DIR_STOP) {
            digitalWrite(in1, LOW);
            digitalWrite(in2, LOW);
            analogWrite(enPin, 0);
            return;
        }
        digitalWrite(in1, dir == DIR_FORWARD ? HIGH : LOW);
        digitalWrite(in2, dir == DIR_FORWARD ? LOW : HIGH);
        analogWrite(enPin, constrain(abs(speed), MIN_SPEED, MAX_SPEED));
    }

public:
    void init() {
        pinMode(MOTOR_LEFT_EN, OUTPUT);
        pinMode(MOTOR_LEFT_IN1, OUTPUT);
        pinMode(MOTOR_LEFT_IN2, OUTPUT);
        pinMode(MOTOR_RIGHT_EN, OUTPUT);
        pinMode(MOTOR_RIGHT_IN1, OUTPUT);
        pinMode(MOTOR_RIGHT_IN2, OUTPUT);

        // Steering servo
        // ledcSetup(0, 50, 16); // channel 0, 50Hz, 16-bit
        // ledcAttachPin(STEERING_SERVO_PIN, 0);

        stopAll();
    }

    void setSpeed(int speed) {
        currentSpeed = constrain(speed, -MAX_SPEED, MAX_SPEED);
        MotorDirection dir = (currentSpeed > 0) ? DIR_FORWARD :
                             (currentSpeed < 0) ? DIR_BACKWARD : DIR_STOP;
        setMotor(MOTOR_LEFT_EN, MOTOR_LEFT_IN1, MOTOR_LEFT_IN2, currentSpeed, dir);
        setMotor(MOTOR_RIGHT_EN, MOTOR_RIGHT_IN1, MOTOR_RIGHT_IN2, currentSpeed, dir);
    }

    void setSteering(int angle) {
        currentSteering = constrain(angle, -45, 45);
        // Map steering angle to servo PWM
        // int servoPos = map(currentSteering, -45, 45, STEERING_MAX_LEFT, STEERING_MAX_RIGHT);
        // ledcWrite(0, map(servoPos, 0, 180, 1638, 8192)); // 16-bit PWM
    }

    void stopAll() {
        setSpeed(0);
        setSteering(0);
    }

    int getSpeed() { return currentSpeed; }
    int getSteering() { return currentSteering; }
};

#endif // MOTOR_CONTROLLER_H
