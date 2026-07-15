/**
 * Bluetooth Communication - Serial over Bluetooth for wireless control
 */
#ifndef BLUETOOTH_COMM_H
#define BLUETOOTH_COMM_H

#include <Arduino.h>
#include "config.h"

// For ESP32, we use Serial Bluetooth
#include "BluetoothSerial.h"

class BluetoothComm {
private:
    BluetoothSerial btSerial;
    bool connected = false;

public:
    void init(const char* deviceName) {
        btSerial.begin(deviceName);
        Serial.print("Bluetooth initialized as: ");
        Serial.println(deviceName);
    }

    bool available() {
        return btSerial.available();
    }

    String readCommand() {
        String cmd = btSerial.readStringUntil('\n');
        cmd.trim();
        return cmd;
    }

    void sendData(const String& data) {
        btSerial.println(data);
    }

    bool isConnected() {
        return btSerial.hasClient();
    }
};

#endif // BLUETOOTH_COMM_H
