---
id: 003
title: Production Deployment Tasks
stage: tasks
date: 2026-02-15
surface: agent
model: claude-opus-4-6
feature: 009-production-deployment
branch: 009-production-deployment
user: ACER
command: /sp.tasks
labels: ["tasks", "production", "deployment", "minikube", "cloud", "kubernetes", "ci-cd", "docker", "helm", "observability", "security"]
links:
  spec: specs/009-production-deployment/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/009-production-deployment/tasks.md
tests:
  - N/A
---

## Prompt

/sp.tasks

Generate implementation tasks for Spec-9: Production Deployment (Minikube to Cloud
Kubernetes) based on spec.md, plan.md, and all design artifacts.

## Response snapshot

Generated tasks.md with 33 tasks across 9 phases for Spec-9:

**Phase 1: Setup (4 tasks)** — T001-T004
- Add python-json-logger to all services, create logging_config.py, update
  values.yaml with resource limits + feature flags, update secret.yaml conditional

**Phase 2: Foundational (4 tasks)** — T005-T008
- Add /ready endpoint + setup_logging() + graceful shutdown to all 4 Python services

**Phase 3: US1 Local Deployment (5 tasks)** — T009-T013
- Update all 5 deployment templates with /health + /ready probes, startup probes,
  terminationGracePeriodSeconds

**Phase 4: US2 Containerization (5 tasks)** — T014-T018
- Convert 4 Python Dockerfiles to multi-stage builds, update .dockerignore files

**Phase 5: US3 Cloud K8s (4 tasks)** — T019-T022
- Create ingress.yaml, hpa.yaml, values-production.yaml, bump Chart.yaml version

**Phase 6: US4 CI/CD (3 tasks)** — T023-T025
- Create GitHub Actions ci-cd.yml with build-test-scan-push-deploy jobs

**Phase 7: US5 Observability (2 tasks)** — T026-T027
- Add startup logging, verify structured JSON output

**Phase 8: US6 Security (4 tasks)** — T028-T031
- Create network-policy.yaml, clean .env.example files, verify .gitignore, verify
  non-root Dockerfiles

**Phase 9: Polish (2 tasks)** — T032-T033
- Validate quickstart.md, mark all tasks complete

## Outcome

- Impact: 33 executable tasks covering full production deployment lifecycle
- Tests: N/A (task generation phase)
- Files: 1 file created (tasks.md)
- Next prompts: /sp.implement for 009-production-deployment
- Reflection: Tasks follow strict user story ordering from spec (US1-US6). Phase 2 (Foundational) is critical — health endpoints must exist before deployment template probes can reference them. US2 (Containerization) and US3 (Cloud K8s) can run in parallel since they modify different files.

## Evaluation notes (flywheel)

- Failure modes observed: Plan mode activated unexpectedly during /sp.tasks; resolved by reading docs in plan mode then writing tasks.md after exit
- Graders run and results (PASS/FAIL): All 33 tasks follow checklist format with ID, [P], [USn], file paths
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
