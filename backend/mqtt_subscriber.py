"""Mosquitto subscriber for virtual bus location messages."""

from __future__ import annotations

import json
import os

import paho.mqtt.client as mqtt
from app import process_location, valid_location

MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "bus-tracker/buses/+/location")


def on_connect(
    client: mqtt.Client,
    userdata: object,
    flags: mqtt.ConnectFlags,
    reason_code: mqtt.ReasonCode,
    properties: mqtt.Properties | None,
) -> None:
    if reason_code == 0:
        client.subscribe(MQTT_TOPIC, qos=1)
        print(f"[MQTT] Connected to {MQTT_HOST}:{MQTT_PORT}")
        print(f"[MQTT] Subscribed to {MQTT_TOPIC}")
    else:
        print(f"[MQTT] Connection failed: {reason_code}")


def on_message(
    client: mqtt.Client, userdata: object, message: mqtt.MQTTMessage
) -> None:
    try:
        data = json.loads(message.payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"[MQTT] Invalid JSON on {message.topic}: {exc}")
        return

    is_valid, error = valid_location(data)
    if not is_valid:
        print(f"[MQTT] Invalid location on {message.topic}: {error}")
        return
    process_location(data)


def start_subscriber() -> mqtt.Client:
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="bus-tracker-backend",
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()
    return client
