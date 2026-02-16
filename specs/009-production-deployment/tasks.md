# Tasks: Production Deployment (Minikube to Cloud Kubernetes)

**Input**: Design documents from `specs/009-production-deployment/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/

**Organization**: Tasks are grouped by user story (6 stories from spec.md) to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

---

## Phase 1: Setup (4 tasks)

**Purpose**: Add shared dependencies and configuration required by all subsequent phases

- [x] T001 Add `python-json-logger` dependency to backend/requirements.txt, services/audit-consumer/requirements.txt, services/notification-consumer/requirements.txt, and services/reminder-scheduler/requirements.txt
- [x] T002 [P] Create backend/app/logging_config.py — implement `setup_logging(service_name, level)` function using `pythonjsonlogger.jsonlogger.JsonFormatter` per contracts/observability.md (structured JSON output to stdout with timestamp, level, service, message fields)
- [x] T003 [P] Update todo-chat-bot/values.yaml — add resource requests/limits for all 5 services (backend: 100m/500m CPU, 128Mi/512Mi mem; frontend: 100m/300m, 128Mi/256Mi; consumers+scheduler: 50m/200m, 64Mi/256Mi), add disabled defaults for `ingress.enabled: false`, `autoscaling.backend.enabled: false`, `networkPolicy.enabled: false`, and add `secrets.createFromValues: true` flag
- [x] T004 [P] Update todo-chat-bot/templates/secret.yaml — wrap entire Secret resource with `{{- if .Values.secrets.createFromValues }}` conditional so production deployments can use pre-created secrets

---

## Phase 2: Foundational — Health & Observability (4 tasks)

**Purpose**: Add health endpoints, structured logging, and graceful shutdown to all services. MUST complete before user story implementation.

- [x] T005 Update backend/app/main.py — import and call `setup_logging("todo-backend")` at module level, add `GET /ready` endpoint with database connectivity check (`SELECT 1`), update lifespan shutdown block with `logger.info("Shutting down gracefully")` and any DB cleanup
- [x] T006 [P] Update services/audit-consumer/app/main.py — import and call `setup_logging("audit-consumer")`, add `GET /ready` endpoint with DB connectivity check, add shutdown logging in lifespan context
- [x] T007 [P] Update services/notification-consumer/app/main.py — import and call `setup_logging("notification-consumer")`, add `GET /ready` endpoint with DB connectivity check, add shutdown logging in lifespan context
- [x] T008 [P] Update services/reminder-scheduler/app/main.py — import and call `setup_logging("reminder-scheduler")`, add `GET /ready` endpoint with DB connectivity check (graceful shutdown already implemented via task cancellation)

**Checkpoint**: All services have /health, /ready, structured JSON logging, and graceful shutdown

---

## Phase 3: User Story 1 — Local Deployment on Minikube (Priority: P1) MVP

**Goal**: All 5 services deploy to Minikube via `helm install` with working health probes, Dapr Pub/Sub, and end-to-end event flow.

**Independent Test**: Start Minikube, install Strimzi+Dapr, run `helm install todo-chat-bot ./todo-chat-bot`, verify all pods Running and healthy, create a task via API, verify audit-consumer logs TaskCreated event.

- [x] T009 [US1] Update todo-chat-bot/templates/backend-deployment.yaml — change liveness probe path from `/docs` to `/health`, change readiness probe path to `/ready`, add startup probe (`/health`, initialDelaySeconds: 5, periodSeconds: 5, failureThreshold: 30), add `terminationGracePeriodSeconds: 30`
- [x] T010 [P] [US1] Update todo-chat-bot/templates/frontend-deployment.yaml — add startup probe (`/`, initialDelaySeconds: 5, periodSeconds: 5, failureThreshold: 30), add `terminationGracePeriodSeconds: 30`
- [x] T011 [P] [US1] Update todo-chat-bot/templates/audit-consumer-deployment.yaml — change readiness probe path to `/ready`, add startup probe (`/health`, initialDelaySeconds: 5, periodSeconds: 5, failureThreshold: 30), add `terminationGracePeriodSeconds: 30`
- [x] T012 [P] [US1] Update todo-chat-bot/templates/notification-consumer-deployment.yaml — change readiness probe path to `/ready`, add startup probe, add `terminationGracePeriodSeconds: 30`
- [x] T013 [P] [US1] Update todo-chat-bot/templates/reminder-scheduler-deployment.yaml — change readiness probe path to `/ready`, add startup probe, add `terminationGracePeriodSeconds: 30`

**Checkpoint**: Local `helm install` deploys all services with correct probes; pods reach Running status

---

## Phase 4: User Story 2 — Optimized Containerization (Priority: P2)

**Goal**: All Docker images use multi-stage builds, run as non-root, and follow the standard template from contracts/dockerfile-standards.md.

**Independent Test**: Build all 5 images, verify final images don't contain pip/gcc, verify non-root execution (UID 1001), verify image sizes under target (Python <200MB, frontend <300MB).

- [x] T014 [US2] Convert backend/Dockerfile to multi-stage build — Stage 1 (builder): install deps with `--prefix=/install`; Stage 2 (runtime): copy from builder, create appuser UID 1001, COPY ./app, USER appuser, EXPOSE 8000
- [x] T015 [P] [US2] Convert services/audit-consumer/Dockerfile to multi-stage build — same pattern as T014 with port 8001
- [x] T016 [P] [US2] Convert services/notification-consumer/Dockerfile to multi-stage build — same pattern as T014 with port 8002
- [x] T017 [P] [US2] Convert services/reminder-scheduler/Dockerfile to multi-stage build + add non-root user (currently runs as root) — same pattern as T014 with port 8003
- [x] T018 [US2] Update .dockerignore files for backend, audit-consumer, notification-consumer, and reminder-scheduler — ensure .git, __pycache__, .env, *.pyc, tests/, docs/, .venv/ are excluded

**Checkpoint**: All images build with multi-stage, run as non-root, under size targets

---

## Phase 5: User Story 3 — Cloud Kubernetes Deployment (Priority: P3)

**Goal**: Cloud deployment works with production Helm values, TLS ingress, HPA autoscaling, and proper resource limits.

**Independent Test**: Run `helm template todo-chat-bot ./todo-chat-bot -f todo-chat-bot/values-production.yaml` and verify ingress, HPA, and production resource limits render correctly.

- [x] T019 [US3] Create todo-chat-bot/templates/ingress.yaml — conditional on `.Values.ingress.enabled`, with ingressClassName, TLS section, cert-manager annotation, host-based path routing to backend (/api → port 8000) and frontend (/ → port 3000) per contracts/kubernetes-resources.md
- [x] T020 [P] [US3] Create todo-chat-bot/templates/hpa.yaml — conditional on `.Values.autoscaling.backend.enabled`, target backend Deployment, autoscaling/v2 API, CPU metric at `.Values.autoscaling.backend.targetCPUUtilizationPercentage`, min/max replicas from values per contracts/kubernetes-resources.md
- [x] T021 [US3] Create todo-chat-bot/values-production.yaml — override all 5 service images with `ghcr.io/OWNER/<service>` repository + `pullPolicy: IfNotPresent`, set service types to ClusterIP, increase replica counts (backend: 2, consumers: 2, scheduler: 1), set higher resource limits, enable `ingress` with nginx className + TLS + cert-manager, enable `autoscaling.backend` (min: 2, max: 10, CPU: 70%), enable `networkPolicy`, set `secrets.createFromValues: false`, set `kafka.topicReplicas: 3` per contracts/helm-values.md
- [x] T022 [US3] Update todo-chat-bot/Chart.yaml — bump chart version to 0.2.0 to reflect production deployment capabilities

**Checkpoint**: `helm template` with values-production.yaml renders Ingress, HPA, production resources correctly

---

## Phase 6: User Story 4 — CI/CD Pipeline (Priority: P4)

**Goal**: GitHub Actions pipeline automates build, test, scan, push, and deploy with branch-based environment separation.

**Independent Test**: Verify ci-cd.yml is valid YAML, check job dependencies are correct, verify feature branches only run build+test while main runs full pipeline.

- [x] T023 [US4] Create .github/workflows directory structure (`mkdir -p .github/workflows`)
- [x] T024 [US4] Create .github/workflows/ci-cd.yml — `build-and-test` job: checkout, setup Python 3.11 + Node 18, install deps, run frontend lint, build all 5 Docker images with `${{ github.sha }}` tag; `security-scan` job (needs: build-and-test): install Trivy, scan all 5 images, fail on CRITICAL severity per contracts/ci-cd-pipeline.md
- [x] T025 [US4] Extend .github/workflows/ci-cd.yml — add `push-images` job (needs: security-scan, if: github.ref == 'refs/heads/main'): login to GHCR, push all 5 images with SHA tag + latest; add `deploy` job (needs: push-images): install Helm+kubectl, configure kubeconfig from secret, run `helm upgrade --install` with values-production.yaml and SHA-based image tags, wait for rollout

**Checkpoint**: CI/CD workflow file is valid, jobs have correct dependencies and branch conditions

---

## Phase 7: User Story 5 — Observability and Monitoring (Priority: P5)

**Goal**: All services emit structured JSON logs, respond to health probes, and log operational state on startup.

**Independent Test**: Start any Python service, verify stdout is JSON-formatted with timestamp, level, service, message fields. Verify /health returns 200, /ready returns 200 (or 503 if DB unavailable).

- [x] T026 [US5] Add startup logging to all 4 Python services — log service name, port, and key config values (e.g., poll interval for scheduler, Dapr status for backend) in the lifespan startup block using `logger.info()` with structured `extra={}` fields
- [x] T027 [US5] Verify all services emit structured JSON output — review logging_config.py is imported and `setup_logging()` is called before any logger usage in backend/app/main.py, audit-consumer/app/main.py, notification-consumer/app/main.py, reminder-scheduler/app/main.py

**Checkpoint**: All services produce structured JSON logs and respond to health probes

---

## Phase 8: User Story 6 — Security Hardening (Priority: P6)

**Goal**: Network policies restrict pod-to-pod traffic, no credentials in source code, all containers non-root.

**Independent Test**: Verify network-policy.yaml renders with deny-all default + explicit allow rules. Verify no API keys or passwords in .env.example files. Verify all Dockerfiles have USER directive.

- [x] T028 [US6] Create todo-chat-bot/templates/network-policy.yaml — conditional on `.Values.networkPolicy.enabled`, implement deny-all default ingress policy + explicit allow rules: backend from ingress-nginx namespace, frontend from ingress-nginx, consumers from Dapr sidecar only per contracts/kubernetes-resources.md
- [x] T029 [P] [US6] Clean frontend/.env.example and backend/.env.example — replace any exposed API keys (OPENAI_API_KEY) with placeholder values like `sk-your-openai-api-key-here`, replace real DATABASE_URL with `postgresql://username:password@your-host.neon.tech/dbname`, ensure all secrets use obvious placeholder text
- [x] T030 [P] [US6] Verify .gitignore properly excludes .env files — check that `.env`, `.env.local`, and `.env*.local` patterns are in the root .gitignore; add if missing (do NOT delete the user's actual .env files)
- [x] T031 [US6] Verify all 5 Dockerfiles have non-root USER directive — confirm appuser (UID 1001) for Python services and nextjs (UID 1001) for frontend; confirm reminder-scheduler was fixed in T017

**Checkpoint**: NetworkPolicy renders correctly, no credentials in example files, all containers non-root

---

## Phase 9: Polish & Cross-Cutting Concerns (2 tasks)

**Purpose**: Final validation and cleanup

- [x] T032 Validate quickstart.md against all implemented changes — verify documented commands, file paths, and expected outputs match actual implementation (update quickstart.md if needed)
- [x] T033 Mark all tasks complete in specs/009-production-deployment/tasks.md

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on T001 (python-json-logger) and T002 (logging_config.py)
- **US1 Local Deployment (Phase 3)**: Depends on Phase 2 (health endpoints must exist before probes reference them)
- **US2 Containerization (Phase 4)**: Independent of Phase 3; depends only on Phase 1 setup
- **US3 Cloud K8s (Phase 5)**: Depends on T003 (values.yaml defaults) and T004 (secret.yaml conditional)
- **US4 CI/CD (Phase 6)**: Depends on US2 (Dockerfiles must be finalized for build stage)
- **US5 Observability (Phase 7)**: Depends on Phase 2 (logging already configured)
- **US6 Security (Phase 8)**: Depends on US2 (Dockerfile non-root verification) and US3 (values for networkPolicy)
- **Polish (Phase 9)**: Depends on all phases complete

### User Story Dependencies

- **US1 (P1)**: Depends on Foundational — can start after Phase 2
- **US2 (P2)**: Can start after Phase 1 — independent of US1
- **US3 (P3)**: Can start after Phase 1 — independent of US1/US2
- **US4 (P4)**: Depends on US2 (Dockerfiles must exist for build jobs)
- **US5 (P5)**: Depends on Phase 2 — independent of other stories
- **US6 (P6)**: Depends on US2 (non-root verification) and US3 (networkPolicy values)

### Parallel Opportunities

- T002, T003, T004 can run in parallel (Phase 1, different files)
- T006, T007, T008 can run in parallel (Phase 2, different services)
- T010, T011, T012, T013 can run in parallel (Phase 3, different templates)
- T015, T016, T017 can run in parallel (Phase 4, different Dockerfiles)
- T019, T020 can run in parallel (Phase 5, different templates)
- T029, T030 can run in parallel (Phase 8, different files)
- US1 and US2 can be worked in parallel after Phase 2

---

## Parallel Example: Phase 4 (US2 Containerization)

```bash
# Launch all Dockerfile conversions together:
Task: "Convert audit-consumer/Dockerfile to multi-stage" (T015)
Task: "Convert notification-consumer/Dockerfile to multi-stage" (T016)
Task: "Convert reminder-scheduler/Dockerfile to multi-stage + non-root" (T017)

# Then sequentially:
Task: "Update .dockerignore files" (T018)
```

---

## Implementation Strategy

### MVP First (US1 Only)

1. Complete Phase 1: Setup (T001-T004)
2. Complete Phase 2: Foundational (T005-T008)
3. Complete Phase 3: US1 Local Deployment (T009-T013)
4. **STOP and VALIDATE**: Deploy to Minikube, verify all pods Running
5. Continue with US2-US6 incrementally

### Incremental Delivery

1. Setup + Foundational → infrastructure ready
2. US1 (Local Deployment) → Minikube works end-to-end (MVP!)
3. US2 (Containerization) → optimized images ready for registry
4. US3 (Cloud K8s) → production Helm values + ingress + HPA
5. US4 (CI/CD) → automated pipeline
6. US5 (Observability) → verified logging + probes
7. US6 (Security) → network policies + credential cleanup

---

## Notes

- Total tasks: 33 across 9 phases
- [P] tasks = different files, no dependencies on incomplete tasks
- [USn] label maps task to specific user story
- Frontend Dockerfile is already multi-stage compliant — no changes needed
- Reminder-scheduler already has graceful shutdown — only needs logging + /ready
- .env files with real secrets (OPENAI_API_KEY, DATABASE_URL, etc.) must NOT be deleted
- Commit after each phase or logical group
