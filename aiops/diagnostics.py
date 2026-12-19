import json
import logging
import subprocess

logger = logging.getLogger(__name__)

NAMESPACE = "aiops"
APPLICATION = "aiops-task-api"
DIAGNOSIS_TIMEOUT = 60


def diagnose_pod(pod_name):
    """Generate an AI diagnosis for the affected pod."""

    command = [
        "k8sgpt",
        "analyze",
        "--namespace", NAMESPACE,
        "--filter=Pod",
        "--backend", "google",
        "--explain",
        "--output", "json"
    ]

    logger.info(
        "AI diagnosis started | pod=%s",
        pod_name
    )

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=DIAGNOSIS_TIMEOUT,
            check=True
        )

        report = json.loads(result.stdout)

        if report.get("errors"):
            logger.error("K8sGPT reported analysis errors")
            return None

        for problem in report.get("results", []):

            if problem.get("name") != f"{NAMESPACE}/{pod_name}":
                continue

            if problem.get("parentObject") != f"Deployment/{APPLICATION}":
                continue

            diagnosis = {
                "provider": report.get("provider"),
                "pod": pod_name,
                "deployment": APPLICATION,
                "errors": problem.get("error", []),
                "recommendation": problem.get("details")
            }

            if not diagnosis["recommendation"]:
                logger.warning("AI recommendation is missing")
                return None

            logger.info(
                "AI diagnosis completed | pod=%s | provider=%s",
                pod_name,
                diagnosis["provider"]
            )

            return diagnosis

        logger.warning(
            "No matching problem found | pod=%s",
            pod_name
        )

        return None

    except subprocess.TimeoutExpired:
        logger.error("AI diagnosis timed out")

    except subprocess.CalledProcessError as exc:
        logger.error(
            "K8sGPT execution failed | exit_code=%s",
            exc.returncode
        )

    except (json.JSONDecodeError, TypeError, AttributeError):
        logger.error("Invalid K8sGPT JSON response")

    except OSError:
        logger.error("Unable to execute K8sGPT")

    return None
