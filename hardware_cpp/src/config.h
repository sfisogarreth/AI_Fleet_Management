/**
 * Enhanced Hardware Configuration for AI Self-Driving Car
 * ESP32 with FreeRTOS task scheduling
 */
#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

// ============== SYSTEM ==============
#define FIRMWARE_VERSION    "2.0.0"
#define SYSTEM_TICK_RATE_HZ 100      // 100Hz control loop

// ============== PIN DEFINITIONS ==============
// Motor Driver (L298N / DRV8833)
#define MOTOR_LEFT_EN       25
#define MOTOR_LEFT_IN1      26
#define MOTOR_LEFT_IN2      27
#define MOTOR_RIGHT_EN      14
#define MOTOR_RIGHT_IN1     12
#define MOTOR_RIGHT_IN2     13

// Steering Servo (SG90 / MG996R)
#define STEERING_SERVO_PIN  18

// Ultrasonic (HC-SR04)
#define ULTRASONIC_TRIG     5
#define ULTRASONIC_ECHO     4

// Color Sensor (TCS3200)
#define COLOR_S0            19
#define COLOR_S1            21
#define COLOR_S2            22
#define COLOR_S3            23
#define COLOR_OUT           34

// IR Line Array (5-channel analog)
#define LINE_SENSOR_1       32
#define LINE_SENSOR_2       33
#define LINE_SENSOR_3       35
#define LINE_SENSOR_4       36
#define LINE_SENSOR_5       39

// Battery Monitor (voltage divider)
#define BATTERY_PIN         36   // ADC1_CH0

// ============== PWM CONFIG ==============
#define PWM_FREQUENCY       20000    // 20kHz silent PWM
#define PWM_RESOLUTION      8        // 8-bit: 0-255
#define PWM_LEFT_CHANNEL    0
#define PWM_RIGHT_CHANNEL   1
#define PWM_SERVO_CHANNEL   2
#define SERVO_FREQUENCY     50       // 50Hz for servos
#define SERVO_RESOLUTION    16       // 16-bit for fine servo control

// ============== MOTOR LIMITS ==============
#define MAX_SPEED           255
#define MIN_SPEED           0
#define SPEED_RAMP_STEP     15       // Max delta per 10ms (smooth acceleration)
#define MOTOR_DEADBAND      8        // Minimum PWM to overcome static friction

// ============== STEERING LIMITS ==============
#define STEERING_CENTER     90
#define STEERING_MAX_LEFT   45
#define STEERING_MAX_RIGHT  135
#define STEERING_RATE_LIMIT 20       // Max degrees change per 10ms

// ============== SENSOR CONFIG ==============
#define ULTRASONIC_MAX_RANGE_CM     400.0f
#define ULTRASONIC_TIMEOUT_US       30000
#define ULTRASONIC_FILTER_WINDOW    5        // Median filter window
#define OBSTACLE_DISTANCE_CM        30.0f
#define OBSTACLE_CRITICAL_CM        10.0f
#define OBSTACLE_HYSTERESIS_CM      3.0f     // Prevent oscillation

#define LINE_THRESHOLD              500
#define LINE_LOSS_TIMEOUT_MS        500      // Time before declaring line lost

#define BATTERY_MAX_VOLTAGE         12.6f
#define BATTERY_MIN_VOLTAGE         10.5f
#define BATTERY_DIVIDER_RATIO       11.0f    // R1+R2 / R2

// ============== COLOR SENSOR ==============
#define COLOR_SAMPLE_SIZE           10
#define COLOR_CALIBRATION_SAMPLES   50

// ============== COMMUNICATION ==============
#define SERIAL_BAUDRATE             115200
#define BT_DEVICE_NAME              "MAZI-VisionPilot"
#define TELEMETRY_INTERVAL_MS       100      // 10Hz telemetry broadcast
#define COMMAND_TIMEOUT_MS          500      // E-stop if no command received

// ============== SAFETY ==============
#define WATCHDOG_TIMEOUT_MS         1000
#define EMERGENCY_BRAKE_DECEL       50       // Speed reduction per tick

// ============== ENUMS ==============
enum class DriveMode : uint8_t {
    MANUAL = 0,
    AUTO = 1,
    ASSIST = 2,
    EMERGENCY = 3
};

enum class MotorDirection : uint8_t {
    STOP = 0,
    FORWARD = 1,
    BACKWARD = 2
};

// ============== TELEMETRY STRUCT ==============
struct TelemetryPacket {
    float speed;           // m/s or PWM units
    float steering;        // degrees
    float battery;         // percentage
    float temperature;     // °C (if available)
    float obstacle_distance_cm;
    float distance_traveled;  // odometry
    DriveMode mode;
    bool line_detected;
    String color_class;
    uint32_t timestamp;
    bool emergency_stop;
};

#endif // CONFIG_H