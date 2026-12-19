# AI-Powered Kubernetes Incident Management & Self-Healing Platform

## Overview

An end-to-end DevOps and AIOps platform that automates Kubernetes
incident detection, AI-assisted diagnosis, policy-controlled rollback
and recovery verification.

## Key Achievements

| Metric | Result |
|---|---|
| AI diagnosis duration | 1.69 seconds |
| Automated remediation duration | 3.24 seconds |
| Total recovery processing duration | 4.93 seconds |
| Application test coverage | 88.68% |
| Unit tests | 7 passed |
| Container image size reduction | 53.6% |
| Healthy replicas after recovery | 2/2 |

## Architecture

```mermaid
flowchart TD
    A[GitHub Repository] --> B[GitHub Actions]
    B --> C[Unit Tests and Coverage]
    C --> D[Docker Build]
    D --> E[Trivy Security Scan]
    E --> F[GitHub Container Registry]
    F -->|Manual Deployment| G[Kubernetes Application]
    G --> H[Prometheus]
    H --> I[Grafana]
    H --> J[Alertmanager]
    J -->|Authenticated Webhook| K[Python Incident Handler]
    K --> L[K8sGPT]
    L --> M[Google Gemini]
    M --> K
    K --> N[Remediation Policy Engine]
    N -->|Restricted Kubernetes API| G
    N --> O[Recovery Verification]
```

## Technology Stack

- Python, Flask and Gunicorn
- Docker and Alpine Linux
- Kubernetes and Helm
- GitHub Actions and GHCR
- Trivy
- Prometheus, Grafana and Alertmanager
- K8sGPT and Google Gemini
- Kubernetes REST API, RBAC and Secrets
- Pytest and Pytest-cov

## Key Features

### CI/CD and DevSecOps

- Automated application testing and Docker image builds.
- Minimum 80% code coverage quality gate.
- HIGH and CRITICAL vulnerability scanning using Trivy.
- Commit SHA-based image tagging.
- Automated image publishing to GHCR.
- Non-root container execution.
- Container image optimization from 127 MB to 58.9 MB.

### Kubernetes

- Two application replicas.
- Rolling update deployment strategy.
- Startup, readiness and liveness probes.
- CPU and memory resource requests and limits.
- Native Kubernetes pod replacement.
- Deployment revision history.

### Monitoring and Observability

- Prometheus application and infrastructure metrics.
- Grafana dashboards for application health, request rate,
  HTTP error percentage and P95 response latency.
- Alertmanager integration with an authenticated webhook.

| Alert | Condition |
|---|---|
| HighErrorRate | HTTP 5xx errors exceed 5% with minimum traffic |
| HighResponseLatency | P95 latency exceeds 2 seconds |
| PodCrashLooping | Application container enters CrashLoopBackOff |

### AI-Assisted Incident Diagnosis

- Automated incident notification processing.
- K8sGPT Kubernetes diagnostics.
- Google Gemini diagnostic explanations.
- Asynchronous incident processing.
- In-memory incident deduplication.

### Policy-Controlled Self-Healing

- Validates pod and deployment ownership.
- Confirms actual container failure signatures.
- Identifies a matching healthy ReplicaSet.
- Restores the approved deployment configuration.
- Uses resourceVersion checks to prevent conflicting updates.
- Verifies replica health and faulty pod removal.
- Records recovery processing duration.

AI recommendations are not executed directly as commands.
Remediation is controlled by deterministic safety policies.

### Security

- Restricted namespace-level Kubernetes RBAC.
- Deployment-specific patch permissions.
- Bearer authentication for incoming webhooks.
- Kubernetes Secrets for credential management.
- TLS verification for Kubernetes API communication.
- Disabled container privilege escalation.
- Dropped Linux capabilities.
- RuntimeDefault seccomp profile.

## Repository Structure

```text
aiops-self-healing-platform/
├── .github/workflows/
│   └── ci-cd.yaml
├── application/
│   ├── app.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements-dev.txt
├── aiops/
│   ├── webhook.py
│   ├── diagnostics.py
│   ├── remediation.py
│   ├── entrypoint.sh
│   ├── Dockerfile
│   └── requirements.txt
├── kubernetes/
│   ├── namespace.yaml
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── webhook-deployment.yaml
│   ├── webhook-rbac.yaml
│   └── webhook-service.yaml
├── monitoring/
│   ├── values.yaml
│   ├── service-monitor.yaml
│   ├── alert-rules.yaml
│   └── grafana-dashboard.json
├── tests/
│   └── test_app.py
├── docs/
│   └── automated-recovery-evidence.txt
└── README.md
```

## Prerequisites

- Docker Desktop with Kubernetes enabled
- kubectl
- Helm
- Python 3.12
- Git
- OpenSSL
- GHCR access
- Google Gemini API key
- K8sGPT v0.4.41 Linux AMD64 binary

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/AdarshiniPriyaa/aiops-self-healing-platform.git
cd aiops-self-healing-platform
```

Access to the private repository and container image is required.

### 2. Run application tests

```bash
python3 -m venv ~/.venvs/aiops
source ~/.venvs/aiops/bin/activate

pip install -r application/requirements-dev.txt

python -m pytest tests/ -v \
  --cov=application \
  --cov-fail-under=80
```

### 3. Create namespaces

```bash
kubectl apply -f kubernetes/namespace.yaml
kubectl create namespace monitoring
```

Skip namespace creation if it already exists.

### 4. Configure GHCR credentials

Use an authorized GHCR token with read:packages permission.

```bash
read -rp "GHCR username: " GHCR_USERNAME
read -rsp "GHCR token: " GHCR_TOKEN
echo

kubectl create secret docker-registry ghcr-secret \
  --docker-server=ghcr.io \
  --docker-username="$GHCR_USERNAME" \
  --docker-password="$GHCR_TOKEN" \
  -n aiops

unset GHCR_TOKEN GHCR_USERNAME
```

### 5. Deploy the application

```bash
kubectl apply -f kubernetes/deployment.yaml
kubectl apply -f kubernetes/service.yaml

kubectl rollout status deployment/aiops-task-api -n aiops
```

### 6. Configure Gemini credentials

```bash
read -rsp "Gemini API key: " GEMINI_API_KEY
echo

kubectl create secret generic gemini-api-secret \
  --from-literal=GEMINI_API_KEY="$GEMINI_API_KEY" \
  -n aiops

unset GEMINI_API_KEY
```

The configured model is gemini-3.5-flash-lite.

### 7. Configure webhook authentication

```bash
WEBHOOK_TOKEN=$(openssl rand -hex 32)

kubectl create secret generic aiops-webhook-auth \
  --from-literal=token="$WEBHOOK_TOKEN" \
  -n aiops

kubectl create secret generic aiops-webhook-auth \
  --from-literal=token="$WEBHOOK_TOKEN" \
  -n monitoring

unset WEBHOOK_TOKEN
```

### 8. Prepare K8sGPT

Download and install K8sGPT v0.4.41 Linux AMD64 from:

https://github.com/k8sgpt-ai/k8sgpt/releases/tag/v0.4.41

Verify the official artifact checksum when available.

```bash
mkdir -p aiops/bin
cp "$(command -v k8sgpt)" aiops/bin/k8sgpt
chmod +x aiops/bin/k8sgpt
k8sgpt version
```

The binary is excluded from Git and must be prepared before
building the webhook image.

### 9. Build and deploy the AIOps engine

```bash
docker build -t aiops-webhook:1.6.0 aiops/

kubectl apply -f kubernetes/webhook-rbac.yaml
kubectl apply -f kubernetes/webhook-service.yaml
kubectl apply -f kubernetes/webhook-deployment.yaml

kubectl rollout status deployment/aiops-webhook -n aiops
```

The Kubernetes cluster must have access to the locally built image.

### 10. Install monitoring

```bash
helm repo add prometheus-community \
  https://prometheus-community.github.io/helm-charts

helm repo update

helm upgrade --install monitoring \
  prometheus-community/kube-prometheus-stack \
  --version 96.8.2 \
  --namespace monitoring \
  --values monitoring/values.yaml \
  --wait --timeout 5m

kubectl apply -f monitoring/service-monitor.yaml
kubectl apply -f monitoring/alert-rules.yaml
```

Import monitoring/grafana-dashboard.json into Grafana.

### 11. Access the application

```bash
kubectl port-forward svc/aiops-task-api 8082:80 -n aiops
```

| Endpoint | Purpose |
|---|---|
| GET / | Application information |
| GET /health | Health status |
| GET /ready | Readiness status |
| GET /api/tasks | Sample task data |
| GET /metrics | Prometheus metrics |
| POST /simulate/error | Simulated HTTP error |
| POST /simulate/latency | Simulated response latency |

Failure simulation endpoints are intended for local testing only.

## Automated Self-Healing Demonstration

Perform this test only in a dedicated local lab environment.

### Verify initial health

```bash
kubectl get pods -n aiops
kubectl rollout status deployment/aiops-task-api -n aiops
```

### Monitor incident processing

```bash
kubectl logs -f deployment/aiops-webhook -n aiops
```

### Inject a startup failure

From a separate terminal:

```bash
kubectl set env deployment/aiops-task-api \
  SIMULATE_STARTUP_FAILURE=true \
  -n aiops
```

The faulty replica enters CrashLoopBackOff while the rolling
update strategy retains the healthy replicas.

### Automated incident lifecycle

1. Prometheus detects the unhealthy container.
2. Alertmanager sends an authenticated notification.
3. K8sGPT analyzes the affected pod.
4. Google Gemini generates a diagnostic explanation.
5. The remediation engine validates the failure.
6. The known-good deployment configuration is restored.
7. Recovery is verified and recorded.
8. Alertmanager delivers a resolved notification.

### Verify recovery

```bash
kubectl get pods -n aiops

kubectl rollout status deployment/aiops-task-api -n aiops

kubectl set env deployment/aiops-task-api --list -n aiops

kubectl diff -f kubernetes/deployment.yaml
```

## Observed Recovery Results

Integration test performed on December 19, 2026.

| Stage | Result |
|---|---|
| Faulty revision | 10 |
| Healthy source revision | 9 |
| Restored revision | 11 |
| AI diagnosis | 1.69 seconds |
| Remediation and verification | 3.24 seconds |
| Total recovery processing | 4.93 seconds |
| Healthy application replicas | 2/2 |
| Faulty pod | Removed automatically |
| Manifest drift | No differences reported |
| Alertmanager resolution | Received |
| Application endpoint verification | HTTP 200 |

[View Automated Recovery Evidence](docs/automated-recovery-evidence.txt)

## Current Limitations

- Local Kubernetes portfolio implementation, not production deployment.
- Automated remediation supports a specific simulated startup failure.
- Recovery duration represents one observed incident processing test,
  not average MTTR or full failure-to-recovery time.
- Zero downtime has not been established through continuous testing.
- Incident tracking is currently in memory.
- Internal webhook communication uses HTTP.
- RBAC does not enforce field-level patch restrictions.
- Application images are published automatically, but Kubernetes
  deployment is performed manually.
- The webhook image is built locally and is not covered by the
  application CI/CD security gate.
- Application task data is stored in memory.
- Fresh-clone setup has not yet been independently validated.

## Future Enhancements

- GitOps-based continuous deployment.
- Terraform-based cloud infrastructure provisioning.
- Durable incident tracking.
- Additional approved remediation policies.
- Automated remediation tests.
- Webhook TLS and network policies.
- Admission-based security controls.

## Author

Adarshini Priyaa

DevOps | Kubernetes | Cloud Infrastructure | CI/CD | AIOps
