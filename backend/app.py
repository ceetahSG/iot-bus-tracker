"""Flask API for the software-only IoT bus tracker foundation."""

from __future__ import annotations

import os

from flask import Flask, jsonify, request

if __package__:
    from .location_store import HISTORY_FILE, latest_locations, location_lock, process_location, valid_location
else:
    from location_store import HISTORY_FILE, latest_locations, location_lock, process_location, valid_location

app = Flask(__name__)

@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "bus-tracker-backend"})


@app.post("/api/location")
def receive_location():
    data = request.get_json(silent=True)
    is_valid, error = valid_location(data)
    if not is_valid:
        return jsonify({"success": False, "error": error}), 400

    record = process_location(data)
    return jsonify({"success": True, "message": "Location received", "data": record}), 201


@app.get("/api/buses/latest")
def get_latest_locations():
    with location_lock:
        result = list(latest_locations.values())
    return jsonify({"count": len(result), "buses": result})


@app.get("/api/buses/<bus_id>/history")
def get_bus_history(bus_id: str):
    records: list[dict[str, Any]] = []
    if HISTORY_FILE.exists():
        with HISTORY_FILE.open("r", encoding="utf-8") as log_file:
            for line in log_file:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if record.get("bus_id") == bus_id:
                    records.append(record)
    return jsonify({"bus_id": bus_id, "count": len(records), "history": records})


if __name__ == "__main__":
    print("Starting Bus Tracker backend...")
    mqtt_client = None
    if os.getenv("ENABLE_MQTT", "true").lower() == "true":
        try:
            from mqtt_subscriber import start_subscriber
            mqtt_client = start_subscriber()
        except Exception as exc:
            print(f"[MQTT] Could not start subscriber: {exc}")
            print("[MQTT] Continuing with the HTTP API.")
    app.run(host="127.0.0.1", port=5000, debug=False)
