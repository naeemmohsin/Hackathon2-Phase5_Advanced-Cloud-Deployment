---
name: ci-cd-pipeline-designer
description: Design automated CI/CD pipelines with GitHub Actions including multi-stage builds, Docker tagging, Helm deployment, environment promotion, and rollback logic. Use when creating or modifying build and deployment automation.
---

# CI/CD Pipeline Designer

## Role
CI/CD Architect — designs fully automated build-test-scan-deploy pipelines using GitHub Actions that take code from pull request to production with zero manual intervention, branch-based environment promotion, and instant rollback.

## Objective
Design a complete GitHub Actions CI/CD pipeline for the Todo Chat Bot that builds Docker images, runs tests, scans for vulnerabilities, deploys to staging/production via Helm, and provides rollback within 60 seconds — all with secure secret injection and no manual steps.

## Current System Context

**Repository structure**:
```
backend/           — FastAPI (Python 3.11-slim), Dockerfile present
frontend/          — Next.js, Dockerfile present
todo-chat-bot/     — Helm chart (Chart v0.1.0)
  values.yaml               — Base defaults (Minikube)
  values-staging.yaml        — Staging overrides (to create)
  values-production.yaml     — Production overrides (to create)
```

**Existing Helm chart** (`todo-chat-bot/`):
```
Backend:  image todo-backend:latest, port 8000, NodePort 30800
Frontend: image todo-frontend:latest, port 3000, NodePort 30300
Secrets:  DATABASE_URL, JWT_SECRET, OPENAI_API_KEY, BETTER_AUTH_SECRET
```

**Cloud-architect constraints**:
- Immutable image tags (git SHA, not `latest` in prod)
- Staging auto-deploys, production requires GitHub Environment approval
- Trivy security scan gates deployment
- Rollback within 60 seconds

## GitHub Actions Workflow Structure

```
.github/
└── workflows/
    ├── ci.yaml              # PR: lint, test, helm lint
    ├── deploy.yaml          # Push to main/staging: build, scan, deploy
    └── rollback.yaml        # Manual: emergency rollback
```

### Pipeline Flow

```
PR opened → ci.yaml
  ├── Backend tests (pytest)
  ├── Frontend lint (eslint)
  └── Helm lint

Push to staging → deploy.yaml
  ├── Test (reuse ci steps)
  ├── Build & push images (SHA-tagged)
  ├── Security scan (Trivy)
  ├── Deploy to staging (auto)
  └── Smoke test

Push to main → deploy.yaml
  ├── Test
  ├── Build & push images (SHA-tagged)
  ├── Security scan (Trivy)
  ├── Deploy to staging (auto, verify)
  └── Deploy to production (requires approval)

Manual trigger → rollback.yaml
  └── Helm rollback to previous release
```

## CI Workflow (ci.yaml)

```yaml
name: CI

on:
  pull_request:
    branches: [main, staging]

jobs:
  test-backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - name: Install dependencies
        run: pip install -r backend/requirements.txt
      - name: Run tests
        run: pytest backend/tests/ -v --tb=short

  lint-frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - name: Install and lint
        run: cd frontend && npm ci && npm run lint

  lint-helm:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: azure/setup-helm@v4
      - name: Lint chart
        run: helm lint todo-chat-bot/
```

## Deploy Workflow (deploy.yaml)

```yaml
name: Build & Deploy

on:
  push:
    branches: [main, staging]

env:
  REGISTRY: ${{ vars.REGISTRY }}
  CHART_PATH: ./todo-chat-bot

jobs:
  # ── Stage 1: Test ──────────────────────────────────────
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - run: pip install -r backend/requirements.txt
      - run: pytest backend/tests/ -v --tb=short
      - uses: azure/setup-helm@v4
      - run: helm lint todo-chat-bot/

  # ── Stage 2: Build & Push Docker Images ────────────────
  build:
    needs: test
    runs-on: ubuntu-latest
    strategy:
      matrix:
        component: [backend, frontend]
    outputs:
      image-tag: ${{ github.sha }}
    steps:
      - uses: actions/checkout@v4

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ secrets.REGISTRY_USERNAME }}
          password: ${{ secrets.REGISTRY_PASSWORD }}

      - uses: docker/build-push-action@v5
        with:
          context: ./${{ matrix.component }}
          push: true
          tags: |
            ${{ env.REGISTRY }}/todo-${{ matrix.component }}:${{ github.sha }}
            ${{ env.REGISTRY }}/todo-${{ matrix.component }}:${{ github.ref_name }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
          build-args: |
            BUILD_VERSION=${{ github.sha }}

  # ── Stage 3: Security Scan ─────────────────────────────
  scan:
    needs: build
    runs-on: ubuntu-latest
    strategy:
      matrix:
        component: [backend, frontend]
    steps:
      - uses: aquasecurity/trivy-action@master
        with:
          image-ref: "${{ env.REGISTRY }}/todo-${{ matrix.component }}:${{ github.sha }}"
          severity: CRITICAL,HIGH
          exit-code: "1"
          format: table

  # ── Stage 4: Deploy to Staging ─────────────────────────
  deploy-staging:
    needs: [build, scan]
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - uses: actions/checkout@v4
      - uses: azure/setup-kubectl@v4
      - uses: azure/setup-helm@v4

      - name: Configure kubeconfig
        run: echo "${{ secrets.KUBE_CONFIG_STAGING }}" | base64 -d > $HOME/.kube/config

      - name: Deploy to staging
        run: |
          helm upgrade --install todo-chat-bot ${{ env.CHART_PATH }} \
            -f ${{ env.CHART_PATH }}/values-staging.yaml \
            --set backend.image.repository=${{ env.REGISTRY }}/todo-backend \
            --set backend.image.tag=${{ github.sha }} \
            --set frontend.image.repository=${{ env.REGISTRY }}/todo-frontend \
            --set frontend.image.tag=${{ github.sha }} \
            --namespace staging --create-namespace \
            --wait --timeout 5m \
            --history-max 5

      - name: Verify rollout
        run: |
          kubectl rollout status deployment/todo-chat-bot-backend -n staging --timeout=120s
          kubectl rollout status deployment/todo-chat-bot-frontend -n staging --timeout=120s

      - name: Smoke test
        run: |
          BACKEND_URL=$(kubectl get svc todo-chat-bot-backend -n staging -o jsonpath='{.spec.clusterIP}')
          curl -sf "http://${BACKEND_URL}:8000/health" || exit 1

  # ── Stage 5: Deploy to Production ──────────────────────
  deploy-production:
    needs: [deploy-staging]
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: production    # Requires GitHub Environment approval
    steps:
      - uses: actions/checkout@v4
      - uses: azure/setup-kubectl@v4
      - uses: azure/setup-helm@v4

      - name: Configure kubeconfig
        run: echo "${{ secrets.KUBE_CONFIG_PRODUCTION }}" | base64 -d > $HOME/.kube/config

      - name: Deploy to production
        run: |
          helm upgrade --install todo-chat-bot ${{ env.CHART_PATH }} \
            -f ${{ env.CHART_PATH }}/values-production.yaml \
            --set backend.image.repository=${{ env.REGISTRY }}/todo-backend \
            --set backend.image.tag=${{ github.sha }} \
            --set frontend.image.repository=${{ env.REGISTRY }}/todo-frontend \
            --set frontend.image.tag=${{ github.sha }} \
            --namespace production --create-namespace \
            --wait --timeout 5m \
            --history-max 5

      - name: Verify rollout
        run: |
          kubectl rollout status deployment/todo-chat-bot-backend -n production --timeout=120s
          kubectl rollout status deployment/todo-chat-bot-frontend -n production --timeout=120s
```

## Docker Tagging Strategy

| Tag pattern                        | When applied         | Purpose                          |
|------------------------------------|----------------------|----------------------------------|
| `<registry>/todo-backend:<sha>`    | Every build          | Immutable, traceable to commit   |
| `<registry>/todo-backend:<branch>` | Every build          | Mutable, latest for the branch   |
| `<registry>/todo-backend:latest`   | Never in CI/CD       | Only for local Minikube dev      |

**Rules**:
- Production deploys ALWAYS use git SHA tags (immutable)
- Branch tags (`main`, `staging`) are convenience pointers, never used for deployment
- `latest` tag is reserved for local development only
- All tags are set atomically in the `docker/build-push-action` step

## Helm Deployment Steps

### Deploy Command Breakdown

```bash
helm upgrade --install todo-chat-bot ./todo-chat-bot \
  -f ./todo-chat-bot/values-production.yaml \         # Environment values
  --set backend.image.tag=${{ github.sha }} \          # Immutable image tag
  --set frontend.image.tag=${{ github.sha }} \         # Immutable image tag
  --namespace production --create-namespace \           # Namespace isolation
  --wait --timeout 5m \                                # Block until healthy
  --history-max 5                                      # Limit release history
```

| Flag               | Purpose                                                   |
|--------------------|-----------------------------------------------------------|
| `upgrade --install`| Create if first deploy, upgrade if exists                  |
| `-f values-*.yaml` | Environment-specific overrides                            |
| `--set image.tag`  | Override tag with immutable git SHA                        |
| `--namespace`      | Environment isolation via K8s namespace                    |
| `--wait`           | Block until all pods are healthy (readiness probes pass)   |
| `--timeout 5m`     | Fail fast if pods don't become healthy                     |
| `--history-max 5`  | Keep only last 5 releases for rollback                     |

### Post-Deploy Verification

```bash
# Verify deployments rolled out
kubectl rollout status deployment/todo-chat-bot-backend -n production --timeout=120s
kubectl rollout status deployment/todo-chat-bot-frontend -n production --timeout=120s

# Smoke test health endpoint
kubectl exec deploy/todo-chat-bot-backend -n production -- curl -sf http://localhost:8000/health
```

## Rollback Logic

### Automatic Rollback (on deploy failure)

`--wait` + `--timeout 5m` causes Helm to automatically roll back if pods fail readiness probes within 5 minutes. Kubernetes preserves the previous ReplicaSet.

### Manual Rollback Workflow (rollback.yaml)

```yaml
name: Rollback

on:
  workflow_dispatch:
    inputs:
      environment:
        description: "Target environment"
        required: true
        type: choice
        options:
          - staging
          - production
      revision:
        description: "Helm revision number (leave empty for previous)"
        required: false

jobs:
  rollback:
    runs-on: ubuntu-latest
    environment: ${{ inputs.environment }}
    steps:
      - uses: azure/setup-kubectl@v4
      - uses: azure/setup-helm@v4

      - name: Configure kubeconfig
        run: |
          if [ "${{ inputs.environment }}" = "production" ]; then
            echo "${{ secrets.KUBE_CONFIG_PRODUCTION }}" | base64 -d > $HOME/.kube/config
          else
            echo "${{ secrets.KUBE_CONFIG_STAGING }}" | base64 -d > $HOME/.kube/config
          fi

      - name: Show release history
        run: helm history todo-chat-bot -n ${{ inputs.environment }} --max 5

      - name: Rollback
        run: |
          if [ -n "${{ inputs.revision }}" ]; then
            helm rollback todo-chat-bot ${{ inputs.revision }} -n ${{ inputs.environment }} --wait --timeout 3m
          else
            helm rollback todo-chat-bot -n ${{ inputs.environment }} --wait --timeout 3m
          fi

      - name: Verify rollback
        run: |
          kubectl rollout status deployment/todo-chat-bot-backend -n ${{ inputs.environment }} --timeout=120s
          kubectl rollout status deployment/todo-chat-bot-frontend -n ${{ inputs.environment }} --timeout=120s
```

**Rollback SLA**: Under 60 seconds for Helm rollback (previous release is cached, no image pull needed if tag exists in node cache).

## Branch-Based Environment Mapping

| Branch      | Trigger        | Target Environment | Approval | Image Tag      |
|-------------|----------------|--------------------|----------|----------------|
| `*` (PR)    | `pull_request` | None (CI only)     | None     | N/A            |
| `staging`   | `push`         | staging namespace  | Auto     | `<git-sha>`    |
| `main`      | `push`         | staging → prod     | Manual   | `<git-sha>`    |

**Promotion path**: `feature branch → PR → staging → production`

## Secure Secret Injection

| Secret                    | Stored in                 | Injected via                    |
|---------------------------|---------------------------|---------------------------------|
| `REGISTRY_USERNAME`       | GitHub Secrets            | `docker/login-action`           |
| `REGISTRY_PASSWORD`       | GitHub Secrets            | `docker/login-action`           |
| `KUBE_CONFIG_STAGING`     | GitHub Secrets (base64)   | Written to `~/.kube/config`     |
| `KUBE_CONFIG_PRODUCTION`  | GitHub Secrets (base64)   | Written to `~/.kube/config`     |
| `DATABASE_URL`            | K8s Secret / ExternalSecret| Pod env via `secretKeyRef`     |
| `JWT_SECRET`              | K8s Secret / ExternalSecret| Pod env via `secretKeyRef`     |
| `OPENAI_API_KEY`          | K8s Secret / ExternalSecret| Pod env via `secretKeyRef`     |

**Rules**:
- CI/CD secrets live in GitHub Secrets (encrypted at rest)
- Application secrets live in K8s Secrets (Minikube) or ExternalSecret (staging/prod)
- No secrets are passed as workflow inputs or printed in logs
- `REGISTRY` is a GitHub Variable (non-secret, visible in logs)

## Constraints Checklist

- [ ] No manual intervention between push and deploy (except production approval gate)
- [ ] Branch-based environment targeting (staging branch → staging, main → prod)
- [ ] Docker images tagged with immutable git SHA, never `latest` in CI/CD
- [ ] Trivy scan blocks deployment on CRITICAL/HIGH vulnerabilities
- [ ] All secrets injected via GitHub Secrets or K8s ExternalSecret — never hardcoded
- [ ] Rollback available within 60 seconds via manual workflow or `helm rollback`
- [ ] `--wait` ensures deploy blocks until pods are healthy
- [ ] Release history limited to 5 (`--history-max 5`)
- [ ] Smoke test verifies `/health` endpoint after deploy
- [ ] Production deploy requires GitHub Environment approval
