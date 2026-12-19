import os
import hmac
import logging
import re
import time

from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request, jsonify

from diagnostics import diagnose_pod
from remediation import remediate_pod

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

APPLICATION = "aiops-task-api"
NAMESPACE = "aiops"

WEBHOOK_AUTH_TOKEN = os.environ["WEBHOOK_AUTH_TOKEN"]

if not WEBHOOK_AUTH_TOKEN:
    raise RuntimeError("Webhook authentication token is empty")

COOLDOWN_SECONDS = 300

executor = ThreadPoolExecutor(max_workers=1)

incident_lock = Lock()
active_incidents = set()
processed_incidents = {}


def process_incident(pod_name, incident_id):
    """Execute AI diagnosis and policy-controlled remediation."""

    start_time = time.monotonic()
    success = False

    try:
        # Phase 1: Automated AI diagnosis

        diagnosis = diagnose_pod(pod_name)

        if diagnosis is None:
            logger.warning(
                "Diagnosis unavailable | pod=%s",
                pod_name
            )
            return

        logger.info(
            "AI recommendation | pod=%s | recommendation=%s",
            pod_name,
            diagnosis["recommendation"]
        )

        diagnosis_duration = time.monotonic() - start_time

        logger.info(
            "Incident diagnosis completed | pod=%s | duration=%.2fs",
            pod_name,
            diagnosis_duration
        )

        # Phase 2: Policy-controlled remediation

        logger.info(
            "Initiating remediation policy | pod=%s",
            pod_name
        )

        recovered = remediate_pod(pod_name)

        if not recovered:
            logger.warning(
                "Automated recovery unsuccessful or rejected | pod=%s",
                pod_name
            )
            return

        # Phase 3: Record verified recovery

        total_duration = time.monotonic() - start_time

        logger.info(
            "Incident automatically resolved | "
            "pod=%s | diagnosis_duration=%.2fs | "
            "total_recovery_duration=%.2fs",
            pod_name,
            diagnosis_duration,
            total_duration
        )

        success = True

    except Exception:
        logger.exception("Incident processing failed")

    finally:
        with incident_lock:

            active_incidents.discard(incident_id)

            if success:
                processed_incidents[incident_id] = time.monotonic()


@app.get("/health")
def health():
    """Health endpoint for Kubernetes probes."""

    return jsonify({"status": "healthy"}), 200


@app.post("/webhook")
def receive_alert():
    """Receive and process authenticated Alertmanager notifications."""

    # 1. Authenticate incoming requests

    authorization = request.headers.get("Authorization", "")
    expected = f"Bearer {WEBHOOK_AUTH_TOKEN}"

    if not hmac.compare_digest(
        authorization.encode("utf-8"),
        expected.encode("utf-8")
    ):
        logger.warning("Unauthorized webhook request")

        return jsonify({
            "error": "Unauthorized"
        }), 401

    # 2. Validate incoming JSON payload

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON"}), 400

    alerts = payload.get("alerts")

    if not isinstance(alerts, list):
        return jsonify({"error": "Invalid alerts list"}), 400

    processed = 0
    queued = 0

    # 3. Process incoming alerts

    for alert in alerts:

        if not isinstance(alert, dict):
            continue

        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        if not isinstance(labels, dict):
            continue

        if not isinstance(annotations, dict):
            continue

        alert_name = labels.get("alertname")
        status = alert.get("status")
        pod_name = labels.get("pod")

        # 4. Validate alert and application

        if not isinstance(alert_name, str):
            continue

        if alert_name not in ALLOWED_ALERTS:
            continue

        if labels.get("application") != APPLICATION:
            continue

        logger.info(
            "Incident received | alert=%s | status=%s | "
            "severity=%s | pod=%s | description=%s",
            alert_name,
            status,
            labels.get("severity"),
            pod_name,
            annotations.get("description")
        )

        processed += 1

        # 5. Only remediate active CrashLoopBackOff incidents

        if status != "firing":
            continue

        if alert_name != "PodCrashLooping":
            continue

        if labels.get("namespace") != NAMESPACE:
            continue

        if not isinstance(pod_name, str):
            continue

        if not re.fullmatch(
            r"aiops-task-api-[a-z0-9]+-[a-z0-9]+",
            pod_name
        ):
            continue

        incident_id = f"{alert_name}:{pod_name}"

        # 6. Prevent duplicate and concurrent remediation

        with incident_lock:

            now = time.monotonic()

            expired = [
                key for key, timestamp
                in processed_incidents.items()
                if now - timestamp >= COOLDOWN_SECONDS
            ]

            for key in expired:
                del processed_incidents[key]

            if (
                incident_id in active_incidents
                or incident_id in processed_incidents
            ):
                logger.info(
                    "Duplicate incident skipped | pod=%s",
                    pod_name
                )
                continue

            if active_incidents:
                logger.info(
                    "Diagnostic worker busy | pod=%s",
                    pod_name
                )
                continue

            active_incidents.add(incident_id)

        # 7. Execute diagnosis and remediation asynchronously

        try:
            executor.submit(
                process_incident,
                pod_name,
                incident_id
            )

        except RuntimeError:
            with incident_lock:
                active_incidents.discard(incident_id)

            logger.exception("Unable to schedule incident processing")

            return jsonify({
                "error": "Incident worker unavailable"
            }), 503

        queued += 1

    # 8. Acknowledge Alertmanager notification

    return jsonify({
        "status": "received",
        "processed_alerts": processed,
        "queued_diagnoses": queued
    }), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=9095)