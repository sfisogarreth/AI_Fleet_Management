/**
 * Main entry point for AI Self-Driving Car firmware
 * ESP32-based hardware controller
 */
#include <Arduino.h>
#include "config.h"
#include "motor_controller.cpp.h"
#include "sensor_manager.cpp.h"
#include "bluetooth_comm.cpp.h"
#include "line_follower.cpp.h"
#include "obstacle_detector.cpp.h"
#include "speed_controller.cpp.h"
#include "color_sensor.cpp.h"

// Global objects
MotorController motors;
SensorManager sensors;
BluetoothComm btComm;
LineFollower lineFollower;
ObstacleDetector obstacleDetector;
SpeedController speedController;
ColorSensor colorSensor;

DriveMode currentMode = MODE_MANUAL;
unsigned long lastSensorRead = 0;
const unsigned long SENSOR_INTERVAL = 100; // ms

void setup() {
    Serial.begin(SERIAL_BAUDRATE);
    Serial.println("\n=================================");
    Serial.println("  AI Self-Driving Car Starting");
    Serial.println("=================================\n");

    // Initialize all subsystems
    motors.init();
    sensors.init();
    btComm.init(BT_DEVICE_NAME);
    lineFollower.init();
    obstacleDetector.init();
    speedController.init(&motors);
    colorSensor.init();

    Serial.println("All systems initialized.");
    Serial.println("Waiting for commands...");
}

void loop() {
    // Read incoming serial/Bluetooth commands
    processCommands();

    // Read sensors at regular intervals
    if (millis() - lastSensorRead >= SENSOR_INTERVAL) {
        lastSensorRead = millis();
        readAndBroadcastSensors();
    }

    // Mode-specific behavior
    switch (currentMode) {
        case MODE_AUTO:
            runAutonomousMode();
            break;
        case MODE_ASSIST:
            runAssistMode();
            break;
        case MODE_MANUAL:
        default:
            // Manual mode: commands handled in processCommands()
            break;
    }

    delay(10); // Small delay to prevent watchdog issues
}

void processCommands() {
    // Check Serial
    if (Serial.available()) {
        String cmd = Serial.readStringUntil('\n');
        cmd.trim();
        executeCommand(cmd);
    }

    // Check Bluetooth
    if (btComm.available()) {
        String cmd = btComm.readCommand();
        executeCommand(cmd);
    }
}

void executeCommand(String cmd) {
    Serial.print("CMD: ");
    Serial.println(cmd);

    if (cmd.startsWith("M:")) {
        // Movement command: M:speed:steering
        int firstColon = cmd.indexOf(':');
        int secondColon = cmd.indexOf(':', firstColon + 1);
        if (firstColon > 0 && secondColon > firstColon) {
            int speed = cmd.substring(firstColon + 1, secondColon).toInt();
            int steering = cmd.substring(secondColon + 1).toInt();
            speedController.setSpeed(speed);
            motors.setSteering(steering);
        }
    }
    else if (cmd == "STOP") {
        speedController.emergencyStop();
        motors.setSteering(0);
    }
    else if (cmd.startsWith("MODE:")) {
        String modeStr = cmd.substring(5);
        if (modeStr == "manual") currentMode = MODE_MANUAL;
        else if (modeStr == "auto") currentMode = MODE_AUTO;
        else if (modeStr == "assist") currentMode = MODE_ASSIST;
        Serial.print("Mode set to: ");
        Serial.println(modeStr);
    }
    else if (cmd == "STATUS") {
        sendStatus();
    }
}

void readAndBroadcastSensors() {
    // Ultrasonic distance
    float distance = sensors.readUltrasonic();
    Serial.print("{"type":"ultrasonic","value":");
    Serial.print(distance);
    Serial.println(","unit":"cm"}");

    // Speed
    float speed = speedController.getCurrentSpeed();
    Serial.print("{"type":"speed","value":");
    Serial.print(speed);
    Serial.println(","unit":"units"}");

    // Line sensors
    int* lineValues = lineFollower.readSensors();
    Serial.print("{"type":"line","value":");
    Serial.print(lineValues[2]); // Center sensor
    Serial.println(","unit":"adc"}");

    // Color detection
    String color = colorSensor.detectColor();
    Serial.print("{"type":"color","value":"");
    Serial.print(color);
    Serial.println("","unit":"class"}");

    // Battery voltage (if available)
    float battery = sensors.readBatteryVoltage();
    Serial.print("{"type":"battery","value":");
    Serial.print(battery);
    Serial.println(","unit":"%"}");
}

void runAutonomousMode() {
    // Autonomous driving logic
    float distance = sensors.readUltrasonic();
    int* lineValues = lineFollower.readSensors();

    // Obstacle avoidance
    if (distance < OBSTACLE_DISTANCE_CM) {
        speedController.setSpeed(0);
        motors.setSteering(0);
        return;
    }

    // Line following
    int steering = lineFollower.calculateSteering(lineValues);
    int speed = (distance > 50) ? 80 : 40; // Slow down near obstacles

    speedController.setSpeed(speed);
    motors.setSteering(steering);
}

void runAssistMode() {
    // Assist mode: apply safety limits to manual control
    float distance = sensors.readUltrasonic();

    if (distance < OBSTACLE_DISTANCE_CM) {
        speedController.emergencyStop();
        Serial.println("{"type":"warning","message":"Obstacle detected - stopping"}");
    }
}

void sendStatus() {
    Serial.print("STATUS|mode:");
    Serial.print(currentMode == MODE_MANUAL ? "manual" :
                  currentMode == MODE_AUTO ? "auto" : "assist");
    Serial.print("|speed:");
    Serial.print(speedController.getCurrentSpeed());
    Serial.print("|steering:");
    Serial.print(motors.getSteering());
    Serial.print("|distance:");
    Serial.println(sensors.readUltrasonic());
}
