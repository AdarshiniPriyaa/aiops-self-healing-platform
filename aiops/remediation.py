import copy
import json
import logging
import ssl
import time

from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import quote

logger = logging.getLogger(__name__)

NAMESPACE = "aiops"
APPLICATION = "aiops-task-api"
CONTAINER = "task-api"

API_SERVER = "https://kubernetes.default.svc"

SA_PATH = Path(
    "/var/run/secrets/kubernetes.io/serviceaccount"
)

DEPLOYMENT_PATH = (
    f"/apis/apps/v1/namespaces/{NAMESPACE}"
    f"/deployments/{APPLICATION}"
)

REPLICASET_PATH = (
    f"/apis/apps/v1/namespaces/{NAMESPACE}/replicasets"
)

POD_PATH = f"/api/v1/namespaces/{NAMESPACE}/pods"

RECOVERY_TIMEOUT = 120
POLL_INTERVAL = 3

FAILURE_ENV = "SIMULATE_STARTUP_FAILURE"
FAILURE_SIGNATURE = "RuntimeError: Simulated startup failure"


def kubernetes_request(
    path,
    method="GET",
    payload=None,
    raw=False
):
    """Communicate securely with Kubernetes API."""

    token = (SA_PATH / "token").read_text().strip()

    context = ssl.create_default_context(
        cafile=str(SA_PATH / "ca.crt")
    )

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json"
    }

    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

        headers["Content-Type"] = (
            "application/json-patch+json"
        )

    request = Request(
        API_SERVER + path,
        data=data,
        headers=headers,
        method=method
    )

    with urlopen(
        request,
        context=context,
        timeout=10
    ) as response:

        body = response.read().decode("utf-8")

        if raw:
            return body

        return json.loads(body)


def require(condition, message):
    """Fail closed when a policy check fails."""

    if not condition:
        raise ValueError(message)


def controller_owner(resource, kind):
    """Identify the controlling Kubernetes owner."""

    for owner in resource["metadata"].get(
        "ownerReferences", []
    ):
        if (
            owner.get("kind") == kind
            and owner.get("controller") is True
        ):
            return owner

    raise ValueError(
        f"Expected controller owner not found: {kind}"
    )


def normalize_template(template):
    """Remove controller-generated template labels."""

    result = copy.deepcopy(template)

    labels = result.get(
        "metadata", {}
    ).get("labels", {})

    labels.pop("pod-template-hash", None)

    return result


def is_crash_looping(pod):

    for status in pod.get("status", {}).get(
        "containerStatuses", []
    ):
        if status.get("name") != CONTAINER:
            continue

        waiting = status.get(
            "state", {}
        ).get("waiting", {})

        return (
            waiting.get("reason") == "CrashLoopBackOff"
        )

    return False


def verify_recovery(expected_template, pod_name):

    deadline = time.monotonic() + RECOVERY_TIMEOUT

    while time.monotonic() < deadline:

        deployment = kubernetes_request(
            DEPLOYMENT_PATH
        )

        metadata = deployment["metadata"]
        spec = deployment["spec"]
        status = deployment.get("status", {})

        desired = spec.get("replicas", 1)

        require(
            normalize_template(spec["template"])
            == expected_template,
            "Deployment changed during recovery"
        )

        try:
            kubernetes_request(
                f"{POD_PATH}/{pod_name}"
            )
            faulty_pod_removed = False

        except HTTPError as exc:
            if exc.code != 404:
                raise

            faulty_pod_removed = True

        recovered = (
            status.get("observedGeneration", 0)
            >= metadata["generation"]
            and status.get("updatedReplicas", 0)
            == desired
            and status.get("readyReplicas", 0)
            == desired
            and status.get("availableReplicas", 0)
            == desired
            and status.get("replicas", 0)
            == desired
            and faulty_pod_removed
        )

        if recovered:
            logger.info(
                "Recovery verified | deployment=%s | "
                "ready_replicas=%s/%s",
                APPLICATION,
                desired,
                desired
            )

            return True

        time.sleep(POLL_INTERVAL)

    logger.error(
        "Recovery verification timed out"
    )

    return False


def remediate_pod(pod_name):
    """Perform policy-controlled configuration rollback."""

    start_time = time.monotonic()

    logger.info(
        "Remediation started | pod=%s",
        pod_name
    )

    try:
        # 1. Verify the live pod

        pod = kubernetes_request(
            f"{POD_PATH}/{pod_name}"
        )

        require(
            not pod["metadata"].get("deletionTimestamp"),
            "Pod is already terminating"
        )

        require(
            is_crash_looping(pod),
            "Pod is not in CrashLoopBackOff"
        )

        # 2. Verify ReplicaSet ownership

        pod_owner = controller_owner(
            pod, "ReplicaSet"
        )

        faulty_rs = kubernetes_request(
            f"{REPLICASET_PATH}/{pod_owner['name']}"
        )

        require(
            faulty_rs["metadata"]["uid"]
            == pod_owner["uid"],
            "ReplicaSet UID mismatch"
        )

        # 3. Verify Deployment ownership

        deployment = kubernetes_request(
            DEPLOYMENT_PATH
        )

        deployment_uid = deployment["metadata"]["uid"]

        rs_owner = controller_owner(
            faulty_rs, "Deployment"
        )

        require(
            rs_owner["name"] == APPLICATION
            and rs_owner["uid"] == deployment_uid,
            "ReplicaSet belongs to another deployment"
        )

        # 4. Confirm current faulty configuration

        current_template = normalize_template(
            deployment["spec"]["template"]
        )

        require(
            normalize_template(
                faulty_rs["spec"]["template"]
            ) == current_template,
            "Incident belongs to an outdated revision"
        )

        # 5. Verify actual container failure

        logs = kubernetes_request(
            f"{POD_PATH}/{pod_name}/log"
            f"?container={CONTAINER}"
            "&previous=true&tailLines=100",
            raw=True
        )

        require(
            FAILURE_SIGNATURE in logs,
            "Failure signature does not match policy"
        )

        # 6. Calculate approved rollback configuration

        expected_template = copy.deepcopy(
            current_template
        )

        containers = expected_template["spec"][
            "containers"
        ]

        matching = [
            container for container in containers
            if container["name"] == CONTAINER
        ]

        require(
            len(matching) == 1,
            "Application container not found"
        )

        container = matching[0]

        environment = container.get("env", [])

        failure_entries = [
            entry for entry in environment
            if entry["name"] == FAILURE_ENV
        ]

        require(
            failure_entries == [
                {
                    "name": FAILURE_ENV,
                    "value": "true"
                }
            ],
            "Failure configuration does not match policy"
        )

        container["env"] = [
            entry for entry in environment
            if entry["name"] != FAILURE_ENV
        ]

        # 7. Find matching healthy ReplicaSet

        selector = quote(
            f"app={APPLICATION}",
            safe=""
        )

        replicasets = kubernetes_request(
            f"{REPLICASET_PATH}"
            f"?labelSelector={selector}"
        )

        desired = deployment["spec"].get(
            "replicas", 1
        )

        require(
            desired > 0,
            "Deployment has no desired replicas"
        )

        candidates = []

        for rs in replicasets.get("items", []):

            try:
                owner = controller_owner(
                    rs, "Deployment"
                )
            except ValueError:
                continue

            if owner["uid"] != deployment_uid:
                continue

            if rs["metadata"].get("deletionTimestamp"):
                continue

            if rs.get("status", {}).get(
                "readyReplicas", 0
            ) < desired:
                continue

            if rs.get("status", {}).get(
                "availableReplicas", 0
            ) < desired:
                continue

            if normalize_template(
                rs["spec"]["template"]
            ) != expected_template:
                continue

            candidates.append(rs)

        require(
            len(candidates) == 1,
            "No unique matching healthy ReplicaSet"
        )

        healthy_rs = candidates[0]

        revision = healthy_rs["metadata"].get(
            "annotations", {}
        ).get(
            "deployment.kubernetes.io/revision",
            "unknown"
        )

        logger.info(
            "Remediation policy approved | "
            "healthy_revision=%s | replicaset=%s",
            revision,
            healthy_rs["metadata"]["name"]
        )

        # 8. Execute controlled rollback

        patch = [
            {
                "op": "test",
                "path": "/metadata/resourceVersion",
                "value": deployment["metadata"][
                    "resourceVersion"
                ]
            },
            {
                "op": "replace",
                "path": "/spec/template",
                "value": expected_template
            }
        ]

        kubernetes_request(
            DEPLOYMENT_PATH,
            method="PATCH",
            payload=patch
        )

        logger.info(
            "Configuration rollback executed | "
            "deployment=%s | source_revision=%s",
            APPLICATION,
            revision
        )

        # 9. Verify recovery

        recovered = verify_recovery(
            expected_template,
            pod_name
        )

        if not recovered:
            return False

        elapsed = time.monotonic() - start_time

        logger.info(
            "Automated remediation completed | "
            "deployment=%s | duration=%.2fs",
            APPLICATION,
            elapsed
        )

        return True

    except ValueError as exc:
        logger.warning(
            "Remediation rejected | reason=%s",
            exc
        )

    except HTTPError as exc:
        logger.error(
            "Kubernetes API request failed | status=%s",
            exc.code
        )

    except Exception:
        logger.exception(
            "Unexpected remediation failure"
        )

    return False
