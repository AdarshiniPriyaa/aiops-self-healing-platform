
import logging
from flask import Flask, request, jsonify

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

logger = logging.getLogger(__name__)

ALLOWED_ALERTS = {
    "HighErrorRate",
    "HighResponseLatency",
    "PodCrashLooping"
}


@app.get("/health")
def health():
    return jsonify({"status": "healthy"}), 200


@app.post("/webhook")
def receive_alert():

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON"}), 400

    alerts = payload.get("alerts")

    if not isinstance(alerts, list):
        return jsonify({"error": "Invalid alerts list"}), 400

    processed = 0

    for alert in alerts:

        if not isinstance(alert, dict):
            continue

        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        alert_name = labels.get("alertname")
        status = alert.get("status")

        if alert_name not in ALLOWED_ALERTS:
            continue

        if labels.get("application") != "aiops-task-api":
            continue

        logger.info(
            "Incident received | alert=%s | status=%s | "
            "severity=%s | pod=%s | description=%s",
            alert_name,
            status,
            labels.get("severity"),
            labels.get("pod"),
            annotations.get("description")
        )

        processed += 1

    return jsonify({
        "status": "received",
        "processed_alerts": processed
    }), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=9095)

