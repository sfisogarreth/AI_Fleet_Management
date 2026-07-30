/**
 * MAZI VisionPilot - Enhanced Main Firmware
 * FreeRTOS-based multitasking with safety watchdog
 */
#include <Arduino.h>
#include <ArduinoJson.h>
#include "config.h"
#include "motor_controller.cpp.h"
#include "sensor_manager.cpp.h"
#include "bluetooth_comm.cpp.h"
#include "line_follower.cpp.h"
#include "obstacle_detector.cpp.h"
#include "speed_controller.cpp.h"
#include "color_sensor.cpp.h"

// ============ GLOBAL OBJECTS ============
MotorController motors;
SensorManager sensors;
BluetoothComm btComm;
LineFollower lineFollower;
ObstacleDetector obstacleDetector;
SpeedController speedController;
ColorSensor colorSensor;

// ============ STATE ============
DriveMode currentMode = DriveMode::MANUAL;
TelemetryPacket telemetry;
bool emergencyStop = false;
unsigned long lastCommandTime = 0;
unsigned long lastTelemetryTime = 0;
float totalDistance = 0.0f;

// ============ RTOS HANDLES ============
TaskHandle_t controlTaskHandle = nullptr;
TaskHandle_t commTaskHandle = nullptr;
TaskHandle_t sensorTaskHandle = nullptr;
SemaphoreHandle_t stateMutex = nullptr;

// ============ TASKS ============
void controlTask(void* parameter);
void commTask(void* parameter);
void sensorTask(void* parameter);

// ============ SETUP ============
void setup() {
    Serial.begin(SERIAL_BAUDRATE);
    delay(1000);
    
    Serial.println("\n╔════════════════════════════════════╗");
    Serial.println("║   MAZI VisionPilot v" FIRMWARE_VERSION "     ║");
    Serial.println("║   AI Self-Driving Controller       ║");
    Serial.println("╚════════════════════════════════════╝\n");

    // Initialize hardware
    motors.init();
    sensors.init();
    btComm.init(BT_DEVICE_NAME);
    lineFollower.init();
    lineFollower.setSensorManager(&sensors);
    obstacleDetector.init();
    obstacleDetector.setSensorManager(&sensors);
    speedController.init(&motors);
    colorSensor.init();

    // Create mutex
    stateMutex = xSemaphoreCreateMutex();

    // Create tasks on different cores
    // Core 0: Communication (WiFi/BT/Serial heavy)
    xTaskCreatePinnedToCore(commTask, "CommTask", 8192, nullptr, 2, &commTaskHandle, 0);
    
    // Core 1: Control loop (real-time critical)
    xTaskCreatePinnedToCore(controlTask, "ControlTask", 8192, nullptr, 3, &controlTaskHandle, 1);
    
    // Core 1: Sensor fusion (high frequency)
    xTaskCreatePinnedToCore(sensorTask, "SensorTask", 4096, nullptr, 2, &sensorTaskHandle, 1);

    Serial.println("All tasks created. System operational.");
    vTaskDelete(nullptr);  // Delete setup/loop task
}

void loop() {
    // Empty - everything runs in FreeRTOS tasks
    vTaskDelay(portMAX_DELAY);
}

// ============ CONTROL TASK (100Hz on Core 1) ============
void controlTask(void* parameter) {
    TickType_t lastWake = xTaskGetTickCount();
    const TickType_t frequency = pdMS_TO_TICKS(10);  // 100Hz

    while (true) {
        vTaskDelayUntil(&lastWake, frequency);

        if (xSemaphoreTake(stateMutex, pdMS_TO_TICKS(5)) == pdTRUE) {
            // Safety: E-stop if no recent command in manual/assist
            if ((currentMode == DriveMode::MANUAL || currentMode == DriveMode::ASSIST) &&
                (millis() - lastCommandTime > COMMAND_TIMEOUT_MS)) {
                emergencyStop = true;
            }

            // Update obstacle detector
            obstacleDetector.update();

            // Check emergency conditions
            if (emergencyStop || obstacleDetector.isCritical()) {
                speedController.emergencyStop();
                motors.update();
                xSemaphoreGive(stateMutex);
                continue;
            }

            // Mode-specific logic
            switch (currentMode) {
                case DriveMode::AUTO:
                    runAutonomousMode();
                    break;
                case DriveMode::ASSIST:
                    runAssistMode();
                    break;
                case DriveMode::MANUAL:
                default:
                    // Manual: speed/steering set via commands
                    break;
            }

            // Update motor controller (handles ramping & differential)
            motors.update();
            
            // Update speed controller if in auto/assist
            if (currentMode != DriveMode::MANUAL) {
                speedController.update(motors.getSpeed());
            }

            // Odometry
            float speed = motors.getSpeed() / 255.0f * 2.0f;  // Approx m/s
            totalDistance += speed * 0.01f;  // 10ms tick

            xSemaphoreGive(stateMutex);
        }
    }
}

// ============ SENSOR TASK (50Hz on Core 1) ============
void sensorTask(void* parameter) {
    TickType_t lastWake = xTaskGetTickCount();
    const TickType_t frequency = pdMS_TO_TICKS(20);

    while (true) {
        vTaskDelayUntil(&lastWake, frequency);

        if (xSemaphoreTake(stateMutex, pdMS_TO_TICKS(5)) == pdTRUE) {
            // Read all sensors
            float usDist = sensors.readUltrasonic();
            float battery = sensors.readBatteryVoltage();
            int* lineVals = lineFollower.getValues();
            lineFollower.readSensors();  // Updates internal state
            
            auto colorResult = colorSensor.detectColor();

            // Update telemetry
            telemetry.speed = motors.getSpeed();
            telemetry.steering = motors.getSteering();
            telemetry.battery = battery;
            telemetry.temperature = 25.0f;  // Placeholder - add thermistor
            telemetry.obstacle_distance_cm = usDist;
            telemetry.distance_traveled = totalDistance;
            telemetry.mode = currentMode;
            telemetry.line_detected = lineFollower.isOnLine();
            telemetry.color_class = colorResult.className;
            telemetry.timestamp = millis();
            telemetry.emergency_stop = emergencyStop;

            xSemaphoreGive(stateMutex);
        }
    }
}

// ============ COMM TASK (on Core 0) ============
void commTask(void* parameter) {
    while (true) {
        // Process serial commands
        if (Serial.available()) {
            String cmd = Serial.readStringUntil('\n');
            cmd.trim();
            processCommandString(cmd);
        }

        // Process Bluetooth commands
        if (btComm.available()) {
            Command cmd = btComm.parseCommand();
            if (cmd.valid) executeCommand(cmd);
        }

        // Send telemetry at 10Hz
        if (millis() - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
            lastTelemetryTime = millis();
            
            if (xSemaphoreTake(stateMutex, pdMS_TO_TICKS(5)) == pdTRUE) {
                // Serial JSON telemetry
                sendSerialTelemetry();
                
                // Bluetooth telemetry
                btComm.sendTelemetry(telemetry);
                
                xSemaphoreGive(stateMutex);
            }
        }

        btComm.sendHeartbeat();
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

// ============ COMMAND PROCESSING ============
void processCommandString(const String& cmdStr) {
    Command cmd = btComm.processBuffer(cmdStr);
    if (cmd.valid) executeCommand(cmd);
}

void executeCommand(const Command& cmd) {
    lastCommandTime = millis();
    
    if (cmd.type == "move") {
        speedController.setTarget(cmd.speed);
        motors.setSteering(cmd.steering);
        emergencyStop = false;
    }
    else if (cmd.type == "stop") {
        emergencyStop = true;
        speedController.emergencyStop();
        Serial.println("{\"type\":\"ack\",\"cmd\":\"stop\"}");
    }
    else if (cmd.type == "mode") {
        if (cmd.mode == "manual") currentMode = DriveMode::MANUAL;
        else if (cmd.mode == "auto") currentMode = DriveMode::AUTO;
        else if (cmd.mode == "assist") currentMode = DriveMode::ASSIST;
        
        StaticJsonDocument<128> doc;
        doc["type"] = "ack";
        doc["cmd"] = "mode";
        doc["mode"] = cmd.mode;
        String out;
        serializeJson(doc, out);
        Serial.println(out);
    }
    else if (cmd.type == "pid") {
        speedController.setPID(cmd.kp, cmd.ki, cmd.kd);
        lineFollower.setPID(cmd.kp, cmd.ki, cmd.kd);
    }
    else if (cmd.type == "calibrate") {
        if (cmd.mode == "color_white") colorSensor.calibrateWhite();
        else if (cmd.mode == "color_black") colorSensor.calibrateBlack();
    }
    else if (cmd.type == "status") {
        sendStatus();
    }
}

// ============ AUTONOMOUS MODE ============
void runAutonomousMode() {
    float usDist = obstacleDetector.getDistance();
    
    // Priority 1: Obstacle avoidance
    if (obstacleDetector.isObstacleDetected()) {
        float recSpeed = obstacleDetector.getRecommendedSpeed();
        speedController.setTarget(recSpeed);
        if (usDist < 20) {
            motors.setSteering(0);  // Straighten to stop
        }
        return;
    }

    // Priority 2: Line following
    if (lineFollower.isOnLine()) {
        float steering = lineFollower.calculateSteering();
        motors.setSteering((int)steering);
        
        // Speed based on line confidence
        float linePos = abs(lineFollower.getLinePosition());
        float speedFactor = 1.0f - (linePos * 0.3f);  // Slow down on curves
        speedController.setTarget(100 * speedFactor);
    } else {
        // Line lost - slow search
        speedController.setTarget(30);
    }

    // Priority 3: Traffic light
    auto color = colorSensor.detectColor();
    if (color.className == "red" && color.confidence > 0.7f) {
        speedController.setTarget(0);
    } else if (color.className == "green" && color.confidence > 0.7f) {
        // Resume speed handled next loop
    }
}

// ============ ASSIST MODE ============
void runAssistMode() {
    float usDist = obstacleDetector.getDistance();
    
    // Safety override only
    if (obstacleDetector.isCritical()) {
        speedController.emergencyStop();
        emergencyStop = true;
        btComm.sendLog("warn", "Assist: Critical obstacle detected");
    } else if (obstacleDetector.isObstacleDetected() && motors.getSpeed() > 50) {
        // Gentle slowdown
        speedController.setTarget(40);
    }
}

// ============ TELEMETRY ============
void sendSerialTelemetry() {
    StaticJsonDocument<512> doc;
    doc["type"] = "telemetry";
    doc["timestamp"] = telemetry.timestamp;
    
    JsonObject data = doc.createNestedObject("data");
    data["speed"] = telemetry.speed;
    data["steering"] = telemetry.steering;
    data["battery"] = round(telemetry.battery * 10) / 10.0;
    data["temp"] = telemetry.temperature;
    data["obstacle_cm"] = round(telemetry.obstacle_distance_cm * 10) / 10.0;
    data["distance"] = round(telemetry.distance_traveled * 100) / 100.0;
    data["mode"] = (int)telemetry.mode;
    data["line"] = telemetry.line_detected;
    data["color"] = telemetry.color_class;
    data["estop"] = telemetry.emergency_stop;
    data["approach_vel"] = round(obstacleDetector.getApproachVelocity() * 10) / 10.0;

    String output;
    serializeJson(doc, output);
    Serial.println(output);
}

void sendStatus() {
    StaticJsonDocument<256> doc;
    doc["type"] = "status";
    doc["firmware"] = FIRMWARE_VERSION;
    doc["mode"] = (int)currentMode;
    doc["speed"] = motors.getSpeed();
    doc["steering"] = motors.getSteering();
    doc["obstacle"] = obstacleDetector.getDistance();
    doc["battery"] = sensors.readBatteryVoltage();
    doc["color_calibrated"] = colorSensor.isCalibrated();
    doc["uptime"] = millis();

    String output;
    serializeJson(doc, output);
    Serial.println(output);
}