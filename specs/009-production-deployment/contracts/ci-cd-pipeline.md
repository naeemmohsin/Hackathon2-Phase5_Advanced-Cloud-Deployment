# Contract: CI/CD Pipeline (GitHub Actions)

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## Workflow: `.github/workflows/ci-cd.yml`

### Triggers

```yaml
on:
  push:
    branches: [main, "009-*"]
  pull_request:
    branches: [main]
```

### Jobs

#### 1. build-and-test

**Trigger**: Every push and PR
**Runner**: ubuntu-latest

**Steps**:
1. Checkout code
2. Set up Python 3.11
3. Set up Node.js 18
4. Install backend dependencies (`pip install -r backend/requirements.txt`)
5. Run backend lint/tests (`cd backend && python -m pytest` — when tests exist)
6. Install frontend dependencies (`cd frontend && npm ci`)
7. Run frontend lint (`cd frontend && npm run lint`)
8. Build all 5 Docker images with git SHA tag
9. Tag images: `ghcr.io/<owner>/<service>:<git-sha>`

**Outputs**: `image-tag` (git SHA)

#### 2. security-scan

**Trigger**: After build-and-test succeeds
**Runner**: ubuntu-latest

**Steps**:
1. Install Trivy
2. Scan each of the 5 images for vulnerabilities
3. Fail if any CRITICAL severity found
4. Upload scan results as workflow artifact

**Gate**: Pipeline fails if critical vulnerabilities detected (FR-017)

#### 3. push-images

**Trigger**: After security-scan succeeds; only on `main` branch
**Runner**: ubuntu-latest

**Steps**:
1. Log in to GHCR (`docker login ghcr.io`)
2. Push all 5 images with git SHA tag
3. Tag as `latest` for convenience

**Required Secrets**:
- `GITHUB_TOKEN` (automatic)

#### 4. deploy

**Trigger**: After push-images succeeds; only on `main` branch
**Runner**: ubuntu-latest

**Steps**:
1. Install Helm 3
2. Install kubectl
3. Configure kubeconfig from secret
4. Run `helm upgrade --install todo-chat-bot ./todo-chat-bot -f values-production.yaml --set backend.image.tag=$SHA`
5. Wait for rollout: `kubectl rollout status deployment/<name> --timeout=120s`
6. Run smoke test: `helm test todo-chat-bot`

**Required Secrets**:
- `KUBE_CONFIG` (base64-encoded kubeconfig)
- `DATABASE_URL`, `JWT_SECRET`, `OPENAI_API_KEY`, `BETTER_AUTH_SECRET`

### Environment Separation (FR-011)

| Branch | build-and-test | security-scan | push-images | deploy |
|--------|---------------|---------------|-------------|--------|
| Feature branch | YES | YES | NO | NO |
| main | YES | YES | YES | YES |

### Rollback Procedure (FR-012)

```bash
# List Helm releases
helm history todo-chat-bot

# Rollback to previous revision
helm rollback todo-chat-bot <revision>

# Verify (must complete within 60s)
kubectl rollout status deployment/todo-chat-bot-backend --timeout=60s
```
