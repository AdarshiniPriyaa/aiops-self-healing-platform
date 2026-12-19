
import os
import time
import logging

from flask import Flask, jsonify, request, g
from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST
)
if os.getenv("SIMULATE_STARTUP_FAILURE") == "true":
    raise RuntimeError("Simulated startup failure")

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

logger = logging.getLogger(__name__)

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"]
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["endpoint"]
)

tasks = [
    {"id": 1, "title": "Deploy application"},
    {"id": 2, "title": "Monitor infrastructure"}
]


@app.before_request
def before_request():
    g.start_time = time.monotonic()


@app.after_request
def after_request(response):
    endpoint = request.url_rule.rule if request.url_rule else "unknown"
    duration = time.monotonic() - g.start_time

    REQUEST_COUNT.labels(
        request.method,
        endpoint,
        response.status_code
    ).inc()

    REQUEST_LATENCY.labels(endpoint).observe(duration)

    logger.info(
        "%s %s status=%s duration=%.4fs",
        request.method,
        endpoint,
        response.status_code,
        duration
    )

    return response


@app.route("/")
def home():
    return jsonify({
        "application": "AIOps Task Management API",
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "status": "running"
    })


@app.route("/health")
def health():
    return jsonify({"status": "healthy"}), 200


@app.route("/ready")
def ready():
    return jsonify({"status": "ready"}), 200


@app.route("/api/tasks")
def get_tasks():
    return jsonify(tasks), 200


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {
        "Content-Type": CONTENT_TYPE_LATEST
    }


@app.route("/simulate/error", methods=["POST"])
def simulate_error():
    if os.getenv("ENABLE_FAILURE_SIMULATION") != "true":
        return jsonify({"error": "Disabled"}), 403

    logger.error("Simulated application failure")

    return jsonify({
        "error": "Simulated internal server error"
    }), 500


@app.route("/simulate/latency", methods=["POST"])
def simulate_latency():
    if os.getenv("ENABLE_FAILURE_SIMULATION") != "true":
        return jsonify({"error": "Disabled"}), 403

    time.sleep(5)

    return jsonify({"status": "Delayed response"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)

