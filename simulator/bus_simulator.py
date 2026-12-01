"""Virtual GPS device that publishes simulated bus locations over MQTT."""

from __future__ import annotations

import time
import os
import json
from datetime import datetime, timezone
from itertools import cycle

import requests
import paho.mqtt.client as mqtt

BUS_ID = "BUS-01"
BACKEND_URL = "http://127.0.0.1:5000/api/location"
UPDATE_INTERVAL_SECONDS = 2
MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC_TEMPLATE = os.getenv("MQTT_TOPIC_TEMPLATE", "bus-tracker/buses/{bus_id}/location")
USE_HTTP_FALLBACK = os.getenv("USE_HTTP_FALLBACK", "false").lower() == "true"

# Synthetic sample coordinates around Dhaka for testing only.
# They are not road-snapped or verified as a real bus route.
ROUTE = [
    (23.81030, 90.41250),
    (23.81060, 90.41290),
    (23.81100, 90.41330),
    (23.81140, 90.41380),
    (23.81180, 90.41420),
    (23.81220, 90.41460),
    (23.81260, 90.41500),
]


def send_location(session: requests.Session, latitude: float, longitude: float, step: int) -> None:
    payload = {
        "bus_id": BUS_ID,
        "latitude": latitude,
        "longitude": longitude,
        "speed": 30 + (step % 4) * 2,
        "heading": 120,
        "status": "moving",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    try:
        response = session.post(BACKEND_URL, json=payload, timeout=5)
        response.raise_for_status()
        print(
            f"[SENT] {BUS_ID} | lat={latitude:.6f}, lon={longitude:.6f} | "
            f"HTTP {response.status_code}"
        )
    except requests.RequestException as exc:
        print(f"[SEND FAILED] Could not reach backend at {BACKEND_URL}: {exc}")
        print("Make sure the backend is running in the other terminal.")


def publish_location(client: mqtt.Client, latitude: float, longitude: float, step: int) -> None:
    payload = {
        "bus_id": BUS_ID,
        "latitude": latitude,
        "longitude": longitude,
        "speed": 30 + (step % 4) * 2,
        "heading": 120,
        "status": "moving",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    topic = MQTT_TOPIC_TEMPLATE.format(bus_id=BUS_ID)
    result = client.publish(topic, json.dumps(payload), qos=1)
    result.wait_for_publish(timeout=5)
    if result.rc != mqtt.MQTT_ERR_SUCCESS:
        print(f"[PUBLISH FAILED] Could not publish to {topic}: {mqtt.error_string(result.rc)}")
        return
    print(
        f"[PUBLISHED] {BUS_ID} | lat={latitude:.6f}, lon={longitude:.6f} | "
        f"topic={topic}"
    )


def main() -> None:
    print(f"Virtual GPS device started for {BUS_ID}.")
    if USE_HTTP_FALLBACK:
        print(f"HTTP fallback enabled: {BACKEND_URL}")
    else:
        print(f"Publishing MQTT updates to: {MQTT_HOST}:{MQTT_PORT}")
    print(f"Update interval: {UPDATE_INTERVAL_SECONDS} seconds")
    print("Press Ctrl+C to stop.\n")

    if USE_HTTP_FALLBACK:
        with requests.Session() as session:
            for step, (latitude, longitude) in enumerate(cycle(ROUTE), start=1):
                send_location(session, latitude, longitude, step)
                time.sleep(UPDATE_INTERVAL_SECONDS)
        return

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"bus-simulator-{BUS_ID}")
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()
    try:
        for step, (latitude, longitude) in enumerate(cycle(ROUTE), start=1):
            publish_location(client, latitude, longitude, step)
            time.sleep(UPDATE_INTERVAL_SECONDS)
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nVirtual GPS device stopped.")
