/**
 * Hardware configuration for AI Self-Driving Car
 * ESP32-based microcontroller
 */
#ifndef CONFIG_H
#define CONFIG_H

// ============== PIN DEFINITIONS ==============
// Motor Driver Pins (L298N or similar)
#define MOTOR_LEFT_EN   25   // Left motor PWM enable
#define MOTOR_LEFT_IN1  26   // Left motor direction 1
#define MOTOR_LEFT_IN2  27   // Left motor direction 2
#define MOTOR_RIGHT_EN  14   // Right motor PWM enable
#define MOTOR_RIGHT_IN1 12   // Right motor direction 1
#define MOTOR_RIGHT_IN2 13   // Right motor direction 2

// Servo for steering (if using servo)
#define STEERING_SERVO_PIN  18

// Ultrasonic Sensor Pins
#define ULTRASONIC_TRIG     5
#define ULTRASONIC_ECHO     4

// Color Sensor (TCS3200 or similar)
#define COLOR_S0          19
#define COLOR_S1          21
#define COLOR_S2          22
#define COLOR_S3          23
#define COLOR_OUT         34   // Analog input

// Line Follower IR Sensors
#define LINE_SENSOR_1     32
#define LINE_SENSOR_2     33
#define LINE_SENSOR_3     35
#define LINE_SENSOR_4     36
#define LINE_SENSOR_5     39

// Bluetooth
#define BT_DEVICE_NAME    "AI-SelfDrivingCar"

// ============== CONSTANTS ==============
#define MAX_SPEED         255
#define MIN_SPEED         0
#define STEERING_CENTER   90   // Servo center position (degrees)
#define STEERING_MAX_LEFT 45
#define STEERING_MAX_RIGHT 135

// Sensor thresholds
#define OBSTACLE_DISTANCE_CM  30.0
#define LINE_THRESHOLD        500   // ADC threshold for line detection

// Serial communication
#define SERIAL_BAUDRATE     115200
#define COMMAND_BUFFER_SIZE 64

// ============== ENUMS ==============
enum DriveMode {
    MODE_MANUAL,
    MODE_AUTO,
    MODE_ASSIST
};

enum MotorDirection {
    DIR_STOP,
    DIR_FORWARD,
    DIR_BACKWARD
};

#endif // CONFIG_H
