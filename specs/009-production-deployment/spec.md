# Feature Specification: Production Deployment (Minikube to Cloud Kubernetes)

**Feature Branch**: `009-production-deployment`
**Created**: 2026-02-14
**Status**: Draft
**Input**: User description: "Spec-9: Production Deployment (Minikube → Cloud Kubernetes)"

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Local Deployment on Minikube (Priority: P1)

A DevOps engineer deploys the complete event-driven Todo Chatbot system to a
local Minikube cluster. This includes all 5 services (backend, frontend,
audit-consumer, notification-consumer, reminder-scheduler), Kafka via Strimzi
operator, Dapr with full component configuration (Pub/Sub, Secrets), and all
Helm charts. After deployment, the engineer validates end-to-end event flow:
creating a task publishes a TaskCreated event, which the audit-consumer receives
and logs.

**Why this priority**: Local deployment is the foundation for all other stories.
Without a working Minikube deployment, cloud deployment, CI/CD, and observability
cannot be validated. This story proves the entire system works as an integrated
unit before investing in cloud infrastructure.

**Independent Test**: Start a fresh Minikube cluster, install Strimzi and Dapr,
deploy all services via `helm install`, create a task via the API, and verify
the audit-consumer logs the TaskCreated event. Confirm all pods are running and
healthy.

**Acceptance Scenarios**:

1. **Given** a fresh Minikube cluster with Strimzi and Dapr installed, **When**
   the operator runs `helm install` with the todo-chat-bot chart, **Then** all
   5 service pods reach Running status within 120 seconds.

2. **Given** all services are deployed and healthy, **When** a user creates a
   task via the backend API, **Then** a TaskCreated event is published to the
   task-events Kafka topic and received by the audit-consumer.

3. **Given** the Dapr Pub/Sub component is configured for Kafka, **When** the
   backend publishes an event via the Dapr sidecar, **Then** the event is
   delivered to all subscribed consumers without direct Kafka client usage.

4. **Given** secrets are configured via Kubernetes Secrets, **When** services
   start, **Then** they read DATABASE_URL, JWT_SECRET, and OPENAI_API_KEY from
   the mounted secrets without any credentials in source code or images.

5. **Given** the Strimzi operator is installed, **When** the Helm chart is
   deployed with `kafka.createTopics: true`, **Then** the task-events and
   reminders Kafka topics are created with the configured partitions and
   replicas.

6. **Given** all services are deployed, **When** the operator runs health
   checks, **Then** every service responds to its health endpoint with HTTP 200.

---

### User Story 2 — Optimized Containerization (Priority: P2)

A DevOps engineer optimizes all Docker images for production use. This includes
multi-stage builds to reduce image size, non-root execution for security,
deterministic versioning with git SHA tags, and a container registry push
workflow. All images follow the same conventions and produce reproducible builds.

**Why this priority**: Optimized containers are a prerequisite for cloud
deployment and CI/CD. Without proper tagging and registry workflows, automated
deployments cannot reference specific image versions. Multi-stage builds reduce
pull times and attack surface.

**Independent Test**: Build all 5 service images locally. Verify each image uses
multi-stage builds (final image does not contain build tools). Verify images run
as non-root. Tag images with a git SHA and verify the tag is immutable. Push
images to a container registry and pull them back successfully.

**Acceptance Scenarios**:

1. **Given** the backend Dockerfile, **When** built with multi-stage, **Then**
   the final image is under 200MB and does not contain pip, gcc, or build
   artifacts.

2. **Given** any service image, **When** the container starts, **Then** the
   process runs as a non-root user (UID != 0).

3. **Given** a git commit SHA, **When** images are built, **Then** each image
   is tagged with the git SHA (e.g., `todo-backend:abc1234`) for immutable
   versioning.

4. **Given** all images are built and tagged, **When** pushed to a container
   registry, **Then** each image is pullable by its SHA-based tag from any
   environment.

5. **Given** the frontend Dockerfile, **When** built with multi-stage, **Then**
   the final image contains only the production Next.js standalone output and
   serves the application correctly.

---

### User Story 3 — Cloud Kubernetes Deployment (Priority: P3)

A DevOps engineer provisions a managed Kubernetes cluster (AKS, GKE, or OKE)
and deploys the complete system with production-grade settings. This includes
managed or self-hosted Kafka, Dapr fully enabled, TLS-terminated ingress,
autoscaling via HPA, resource requests and limits, and secure secret management.
The cloud deployment uses a separate Helm values file to differentiate from local
settings.

**Why this priority**: Cloud deployment is the target production environment.
It depends on working containers (US2) and proven local deployment (US1). This
story adds production concerns: TLS, ingress, autoscaling, and cloud-native
secret management.

**Independent Test**: Deploy to a cloud Kubernetes cluster using a production
values file. Verify all services are healthy, TLS is terminating on the ingress,
HPA is configured, and the system handles simulated load by scaling pods.

**Acceptance Scenarios**:

1. **Given** a managed Kubernetes cluster (AKS/GKE/OKE), **When** the operator
   deploys using the production Helm values, **Then** all services are deployed
   and reach healthy status.

2. **Given** a production deployment, **When** an external user accesses the
   API, **Then** traffic is routed through a TLS-terminated ingress controller
   and the connection is encrypted.

3. **Given** HPA is configured for the backend service, **When** CPU utilization
   exceeds 70%, **Then** additional pod replicas are created automatically
   (up to the configured maximum).

4. **Given** production Helm values, **When** resource requests and limits are
   defined for every container, **Then** the Kubernetes scheduler can properly
   place pods and enforce resource boundaries.

5. **Given** a production deployment, **When** secrets are required, **Then**
   they are sourced from a cloud-native secret store (e.g., Azure Key Vault,
   GCP Secret Manager) or Kubernetes Secrets — never from Helm values directly.

6. **Given** a production deployment with Kafka, **When** Dapr Pub/Sub is
   configured, **Then** events flow identically to the local deployment with
   no application code changes.

7. **Given** a separate `values-production.yaml` file, **When** compared to
   the local `values.yaml`, **Then** the differences are limited to: image
   pull policy, registry URLs, replica counts, resource limits, ingress
   configuration, and secret references.

---

### User Story 4 — CI/CD Pipeline (Priority: P4)

A DevOps engineer configures a GitHub Actions pipeline that automatically
builds, tests, scans, and deploys the system on every push. The pipeline
supports environment separation (dev/staging/production) with branch-based
promotion. Rollback is achievable within 60 seconds via Helm rollback.

**Why this priority**: CI/CD automates the deployment workflow and is the
mechanism for production releases. It depends on all previous stories:
containerization for image builds, Helm charts for deployment, and cloud
infrastructure as the target.

**Independent Test**: Push a commit to the repository. Verify the pipeline
triggers, builds all images, runs tests, pushes images to the registry, and
deploys to the target cluster. Verify the deployed version matches the pushed
commit SHA.

**Acceptance Scenarios**:

1. **Given** a push to the main branch, **When** the GitHub Actions pipeline
   triggers, **Then** it executes build, test, scan, and deploy stages
   sequentially.

2. **Given** the build stage, **When** all 5 Dockerfiles are built, **Then**
   each image is tagged with the commit SHA and pushed to the container
   registry.

3. **Given** the test stage, **When** unit tests run, **Then** the pipeline
   fails and halts if any test fails.

4. **Given** the deploy stage, **When** Helm upgrade is executed, **Then** the
   new version is rolled out to the target cluster with zero downtime (rolling
   update strategy).

5. **Given** a failed deployment, **When** the operator runs `helm rollback`,
   **Then** the previous version is restored within 60 seconds.

6. **Given** environment separation, **When** a commit is pushed to a feature
   branch, **Then** only the build and test stages run (no deployment).

7. **Given** environment separation, **When** a commit is merged to main,
   **Then** the full pipeline runs including deployment to the production
   environment.

---

### User Story 5 — Observability and Monitoring (Priority: P5)

A DevOps engineer configures structured logging, health probes, and monitoring
for all services. Logs are aggregated in a central location. Kubernetes probes
(liveness, readiness, startup) use dedicated health endpoints. Kafka and Dapr
components are monitored for health and throughput.

**Why this priority**: Observability is essential for operating the system in
production but does not block deployment. It enhances the confidence and
maintainability of the deployed system. This story can be incrementally
added after the core deployment is working.

**Independent Test**: Deploy the system and verify structured JSON logs are
emitted by all services. Verify liveness and readiness probes are correctly
configured. Simulate a service failure and verify Kubernetes restarts the pod
via the liveness probe.

**Acceptance Scenarios**:

1. **Given** any deployed service, **When** it writes a log message, **Then**
   the log is in structured JSON format with timestamp, level, service name,
   and message fields.

2. **Given** all service deployments, **When** Kubernetes checks liveness
   probes, **Then** each service responds on its dedicated /health endpoint.

3. **Given** a service with a readiness probe, **When** the service is still
   initializing, **Then** it is not added to the Service load balancer until
   the readiness check passes.

4. **Given** a service that becomes unhealthy, **When** the liveness probe
   fails 3 consecutive times, **Then** Kubernetes automatically restarts the
   pod.

5. **Given** the Kafka cluster, **When** the operator queries topic metrics,
   **Then** consumer lag, partition count, and message throughput are visible.

6. **Given** the Dapr sidecar, **When** the operator queries Dapr metrics,
   **Then** Pub/Sub publish/subscribe success and error rates are available.

---

### User Story 6 — Security Hardening (Priority: P6)

A security engineer verifies that the production deployment meets security
requirements: JWT authentication is enforced, no credentials are in source
code or images, TLS is enabled, containers run as non-root with read-only
filesystems, RBAC is properly scoped, and network policies restrict pod-to-pod
communication.

**Why this priority**: Security hardening is a cross-cutting concern that
applies to the cloud deployment. It builds on all previous stories and adds
defense-in-depth measures.

**Independent Test**: Scan all Docker images with a security scanner. Verify
no credentials are embedded. Verify containers run as non-root. Test that
unauthenticated API requests are rejected. Verify network policies block
unauthorized pod-to-pod traffic.

**Acceptance Scenarios**:

1. **Given** all Docker images, **When** scanned with a container security
   tool, **Then** no critical or high vulnerabilities are present.

2. **Given** the deployed system, **When** an unauthenticated request is sent
   to any protected API endpoint, **Then** it returns HTTP 401 Unauthorized.

3. **Given** the production deployment, **When** containers start, **Then**
   they run as non-root users with read-only root filesystems where possible.

4. **Given** Kubernetes RBAC, **When** service accounts are configured, **Then**
   each service has the minimum permissions required (principle of least
   privilege).

5. **Given** network policies, **When** a pod attempts to reach a pod it is
   not authorized to communicate with, **Then** the connection is denied.

6. **Given** the source code repository, **When** scanned for embedded
   credentials, **Then** no secrets, tokens, or connection strings are found
   in code, Dockerfiles, or committed configuration files.

---

### Edge Cases

- What happens when Minikube runs out of memory during deployment?
  The operator MUST allocate at least 8GB memory and 4 CPUs to Minikube. If
  resources are insufficient, pod scheduling fails with clear resource pressure
  events that guide the operator.

- What happens when the Strimzi operator is not installed before deploying the
  Helm chart?
  The Kafka topic CRD resources will fail to create. The Helm chart MUST
  document the prerequisite: Strimzi operator installed in the kafka namespace.

- What happens when Dapr is not installed on the cluster?
  Services with Dapr sidecar annotations will not start correctly. The
  deployment guide MUST document Dapr as a prerequisite.

- What happens when a cloud deployment fails mid-rollout?
  Kubernetes rolling update strategy ensures the old pods remain running until
  new pods pass readiness checks. If the new version never becomes ready,
  the rollout is automatically blocked and `helm rollback` restores the
  previous version.

- What happens when the container registry is unreachable during deployment?
  Image pull failures result in `ImagePullBackOff` status. The system MUST
  document registry access requirements and support private registry
  authentication.

- What happens when secrets are rotated?
  Updated Kubernetes Secrets MUST be reflected in running pods. This can be
  achieved via pod restarts or Dapr secret store refresh — the deployment
  guide MUST document the rotation procedure.

- What happens when HPA scales beyond available cluster capacity?
  New pods remain in Pending state. The operator is alerted via standard
  Kubernetes events. Cluster autoscaler (if enabled) provisions additional
  nodes.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST be deployable to a local Minikube cluster via a single
  `helm install` command (after prerequisites are met).
- **FR-002**: All 5 services (backend, frontend, audit-consumer,
  notification-consumer, reminder-scheduler) MUST run as separate Kubernetes
  Deployments with dedicated Service resources.
- **FR-003**: Kafka MUST be deployed via the Strimzi operator with
  KafkaTopic CRDs for task-events and reminders topics.
- **FR-004**: Dapr MUST be installed and configured with Pub/Sub component
  pointing to the Kafka cluster.
- **FR-005**: All secrets (DATABASE_URL, JWT_SECRET, OPENAI_API_KEY,
  BETTER_AUTH_SECRET) MUST be stored in Kubernetes Secrets, never in values
  files or source code in production.
- **FR-006**: All Docker images MUST use multi-stage builds with non-root
  execution and deterministic versioning (git SHA tags).
- **FR-007**: A production Helm values file (`values-production.yaml`) MUST
  exist with cloud-specific overrides: image pull policy, registry URLs,
  replica counts, resource limits, ingress, and secret references.
- **FR-008**: Cloud deployment MUST include a TLS-terminated ingress controller
  routing external traffic to the backend and frontend services.
- **FR-009**: HorizontalPodAutoscaler MUST be configured for the backend
  service with CPU-based scaling (target: 70%, min: 2, max: 10 replicas).
- **FR-010**: A GitHub Actions CI/CD pipeline MUST automate: build, test,
  image push, and Helm deploy stages.
- **FR-011**: The CI/CD pipeline MUST support environment separation —
  feature branches trigger build+test only; main branch triggers full
  deployment.
- **FR-012**: Rollback MUST be achievable via `helm rollback` within 60 seconds.
- **FR-013**: All services MUST emit structured JSON logs with timestamp,
  level, service name, and message fields.
- **FR-014**: All service Deployments MUST include liveness, readiness, and
  startup probes using dedicated health endpoints.
- **FR-015**: Kubernetes RBAC MUST grant service accounts the minimum
  permissions required for each service.
- **FR-016**: NetworkPolicy resources MUST restrict pod-to-pod communication
  to only authorized paths (deny-all default, explicit allow rules).
- **FR-017**: Container images MUST be scanned for vulnerabilities as part of
  the CI/CD pipeline (gating: no critical vulnerabilities allowed).
- **FR-018**: A deployment guide MUST document all prerequisites (Minikube
  resources, Strimzi, Dapr), step-by-step local deployment, and cloud
  deployment procedures.
- **FR-019**: Resource requests and limits MUST be defined for every container
  in every Deployment.
- **FR-020**: All services MUST support graceful shutdown — processing
  in-flight requests before terminating when receiving SIGTERM.

### Key Entities

- **Deployment Guide**: A documentation artifact describing prerequisites,
  local deployment steps, cloud deployment steps, and troubleshooting.
  Relationship: references Helm chart, values files, and CI/CD pipeline.
- **CI/CD Pipeline**: A GitHub Actions workflow definition. Attributes: stages
  (build, test, scan, deploy), triggers (branch-based), environment variables,
  secrets. Relationship: produces container images, deploys Helm chart.
- **Helm Values Files**: Configuration files differentiating local and
  production environments. Attributes: image settings, replica counts, resource
  limits, ingress config, secret references. Relationship: consumed by Helm
  chart templates.
- **HorizontalPodAutoscaler**: Kubernetes resource for autoscaling.
  Attributes: target deployment, metric (CPU), thresholds, min/max replicas.
- **NetworkPolicy**: Kubernetes resource for network segmentation. Attributes:
  pod selector, ingress/egress rules, allowed ports and peers.
- **Ingress**: Kubernetes resource for external traffic routing. Attributes:
  host rules, TLS configuration, backend service references.

### Assumptions

- Minikube is already installed on the operator's machine with at least 8GB
  memory and 4 CPUs allocated.
- The Strimzi Kafka operator is installed in the `kafka` namespace as a
  prerequisite before deploying the Helm chart.
- Dapr is installed on the cluster (e.g., `dapr init -k`) as a prerequisite.
- A container registry (Docker Hub, GHCR, ACR, GCR) is available for pushing
  and pulling images in the CI/CD pipeline.
- The cloud Kubernetes cluster (AKS/GKE/OKE) is provisioned and accessible
  via kubectl before running the cloud deployment.
- GitHub Actions has access to registry credentials and cluster kubeconfig
  via repository secrets.
- Neon PostgreSQL (external database) is used for all environments — no
  in-cluster database deployment is needed.
- The existing Helm chart (`todo-chat-bot/`) and templates from Spec-7 and
  Spec-8 are the starting point — this spec extends and hardens them.

### Out of Scope

- Feature development (covered in Spec-8)
- Core event architecture changes (covered in Spec-7)
- In-cluster database provisioning (Neon PostgreSQL is external)
- Custom domain name registration and DNS configuration
- Load testing and performance benchmarking (may be a future spec)
- Cluster autoscaler configuration (depends on cloud provider)
- Multi-region or disaster recovery deployment
- Service mesh beyond Dapr (e.g., Istio, Linkerd)
- Log aggregation tooling selection (Loki, ELK, CloudWatch — left as
  implementation detail)

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The complete system (5 services, Kafka, Dapr) deploys to a
  fresh Minikube cluster within 5 minutes, and all pods reach Running status.
- **SC-002**: End-to-end event flow is verified — creating a task via the
  API results in an audit log entry within 10 seconds.
- **SC-003**: All Docker images are under 200MB (Python services) or 300MB
  (Next.js frontend) after multi-stage optimization.
- **SC-004**: Container images are tagged with git SHA and pushed to a
  registry, enabling reproducible deployments.
- **SC-005**: Cloud deployment is fully operational — all services healthy,
  TLS terminating, events flowing — within 10 minutes of running the
  deployment command.
- **SC-006**: The CI/CD pipeline completes build, test, scan, and deploy
  stages within 15 minutes for a full run.
- **SC-007**: HPA scales the backend from 2 to 4 replicas when CPU exceeds
  70% under simulated load.
- **SC-008**: Rollback via `helm rollback` restores the previous version
  within 60 seconds.
- **SC-009**: All services emit structured JSON logs and respond to health
  probes correctly.
- **SC-010**: Security scan reports zero critical vulnerabilities in all
  container images.
- **SC-011**: No credentials, tokens, or connection strings are found in
  source code, Docker images, or committed configuration files.
- **SC-012**: NetworkPolicy resources enforce deny-all default with explicit
  allow rules for authorized communication paths.
