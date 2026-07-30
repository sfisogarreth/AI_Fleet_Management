/**
 * Enhanced Bluetooth Communication with JSON command parsing,
 * buffer management, and connection heartbeat
 */
#ifndef BLUETOOTH_COMM_H
#define BLUETOOTH_COMM_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include "config.h"
#include "BluetoothSerial.h"

struct Command {
    String type;           // "move", "mode", "stop", "pid", "calibrate"
    int speed = 0;
    int steering = 0;
    String mode;
    float kp = 0, ki = 0, kd = 0;
    bool valid = false;
};

class BluetoothComm {
private:
    BluetoothSerial btSerial;
    bool connected = false;
    String buffer;
    unsigned long lastHeartbeat = 0;
    const unsigned long HEARTBEAT_INTERVAL = 1000;

public:
    void init(const char* deviceName) {
        btSerial.begin(deviceName);
        buffer.reserve(256);
        Serial.print("BT: Initialized as ");
        Serial.println(deviceName);
    }

    bool available() {
        return btSerial.available();
    }

    Command parseCommand() {
        Command cmd;
        cmd.valid = false;
        
        while (btSerial.available()) {
            char c = btSerial.read();
            if (c == '\n') {
                cmd = processBuffer(buffer);
                buffer = "";
                return cmd;
            } else if (buffer.length() < 255) {
                buffer += c;
            }
        }
        return cmd;
    }

    Command processBuffer(const String& jsonStr) {
        Command cmd;
        StaticJsonDocument<256> doc;
        
        DeserializationError error = deserializeJson(doc, jsonStr);
        if (error) {
            // Try legacy plain-text format
            return parseLegacyCommand(jsonStr);
        }

        const char* type = doc["type"] | "";
        cmd.type = String(type);
        cmd.valid = true;

        if (cmd.type == "move") {
            cmd.speed = doc["speed"] | 0;
            cmd.steering = doc["steering"] | 0;
        }
        else if (cmd.type == "mode") {
            cmd.mode = doc["mode"] | "manual";
        }
        else if (cmd.type == "stop") {
            cmd.type = "stop";
        }
        else if (cmd.type == "pid") {
            cmd.kp = doc["kp"] | 0.0f;
            cmd.ki = doc["ki"] | 0.0f;
            cmd.kd = doc["kd"] | 0.0f;
        }
        else if (cmd.type == "calibrate") {
            cmd.mode = doc["target"] | "color";
        }

        return cmd;
    }

    Command parseLegacyCommand(const String& cmd) {
        Command result;
        result.valid = true;
        
        if (cmd.startsWith("M:")) {
            result.type = "move";
            int first = cmd.indexOf(':');
            int second = cmd.indexOf(':', first + 1);
            if (first > 0 && second > first) {
                result.speed = cmd.substring(first + 1, second).toInt();
                result.steering = cmd.substring(second + 1).toInt();
            }
        }
        else if (cmd == "STOP") {
            result.type = "stop";
        }
        else if (cmd.startsWith("MODE:")) {
            result.type = "mode";
            result.mode = cmd.substring(5);
        }
        else if (cmd == "STATUS") {
            result.type = "status";
        }
        else {
            result.valid = false;
        }
        return result;
    }

    void sendJson(const JsonDocument& doc) {
        if (!btSerial.hasClient()) return;
        String output;
        serializeJson(doc, output);
        btSerial.println(output);
    }

    void sendTelemetry(const TelemetryPacket& telem) {
        if (!btSerial.hasClient()) return;
        
        StaticJsonDocument<512> doc;
        doc["type"] = "telemetry";
        doc["timestamp"] = telem.timestamp;
        
        JsonObject data = doc.createNestedObject("data");
        data["speed"] = telem.speed;
        data["steering"] = telem.steering;
        data["battery"] = telem.battery;
        data["temp"] = telem.temperature;
        data["obstacle_cm"] = telem.obstacle_distance_cm;
        data["distance"] = telem.distance_traveled;
        data["mode"] = (int)telem.mode;
        data["line"] = telem.line_detected;
        data["color"] = telem.color_class;
        data["estop"] = telem.emergency_stop;

        String output;
        serializeJson(doc, output);
        btSerial.println(output);
    }

    void sendLog(const String& level, const String& message) {
        if (!btSerial.hasClient()) return;
        StaticJsonDocument<256> doc;
        doc["type"] = "log";
        doc["level"] = level;
        doc["message"] = message;
        doc["time"] = millis();
        
        String output;
        serializeJson(doc, output);
        btSerial.println(output);
    }

    bool isConnected() {
        bool wasConnected = connected;
        connected = btSerial.hasClient();
        if (connected && !wasConnected) {
            Serial.println("BT: Client connected");
        }
        return connected;
    }

    void sendHeartbeat() {
        if (millis() - lastHeartbeat > HEARTBEAT_INTERVAL) {
            lastHeartbeat = millis();
            StaticJsonDocument<64> doc;
            doc["type"] = "heartbeat";
            doc["uptime"] = millis();
            String output;
            serializeJson(doc, output);
            btSerial.println(output);
        }
    }
};

#endif // BLUETOOTH_COMM_H