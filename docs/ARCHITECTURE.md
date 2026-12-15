# Architecture

Shorts Studio uses a split serverless + container architecture on AWS:

1. **Web UI & API (`deploy/serverless/poc.yaml`)**
   - FastAPI + Mangum packaged as an AWS Lambda function (`python3.12`) serving both `/api/*` and the built React (`web/dist`) single-page app.
   - HTTP API Gateway in front with optional custom domain + TLS certificate, and PBKDF2-SHA256 password login + signed `HttpOnly` session cookies (`app/auth.py`), with the password hash stored in SSM Parameter Store.
   - Automated builds and deploys via GitHub Actions + AWS OIDC (`.github/workflows/studio-next.yml`).

2. **Edit Worker (`deploy/ecs/stack.yaml`)**
   - Containerized Python + Node + HyperFrames + FFmpeg worker pushed to Amazon ECR by `.github/workflows/worker-image.yml`.
   - Runs per-job on ECS Fargate inside public subnets (no NAT Gateway overhead), reading/writing job inputs and artifacts in a private S3 bucket.
   - Least-privilege IAM roles and permissions boundary (`deploy/serverless/access.yaml`).
