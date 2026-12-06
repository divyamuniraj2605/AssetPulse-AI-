# 09 · AWS Documentation

> **Status:** all AWS assets are written and statically checked (cfn-lint clean, shell syntax checked, JSON validated).
> **They have NOT been deployed** by the author — no AWS account was available. Screenshots of the live deployment
> (EC2, S3, CloudWatch, Budgets) must be captured by the team after running the steps below.

## 1. Services
| Service | Use | File |
|---------|-----|------|
| EC2 (t3.small, AL2023, 20 GB encrypted gp3, IMDSv2) | Runs Docker Compose (nginx+React, FastAPI, MongoDB) | `deploy/aws/cloudformation/assetpulse.yaml`, `scripts/ec2_user_data.sh` |
| S3 | Uploads, processed data, reports; versioned, encrypted, public access blocked | same template |
| IAM | Instance role with least privilege | template, `deploy/aws/iam/*.json` |
| Security Group | 80/443 public; 22 only from `AdminCidr`; **MongoDB never exposed** | template |
| CloudWatch Logs | `/assetpulse/backend`, `/assetpulse/frontend` (docker `awslogs` via `docker-compose.aws.yml`), 30-day retention | template |
| CloudWatch Alarms + SNS | App errors (metric filter, ≥5 / 5 min), CPU >80 % ×2, status check failed → e-mail | template |
| Lambda | `csv_validator` on S3 `uploads/*.csv` | `deploy/aws/lambda/`, `scripts/deploy_lambda.sh` |
| Secrets Manager | `assetpulse/*` (JWT secret, Mongo password, Anthropic key) | read by instance role only |
| Budgets / Cost Explorer | Monthly budget with e-mail alerts; cost review | `scripts/create_budget.sh` |

## 2. Deployment architecture (diagram: `docs/diagrams/architecture.png`)
User → HTTP(S) → EC2: nginx serves React and proxies `/api` → FastAPI → MongoDB (internal Docker network, no published port).
FastAPI → S3 (boto3 via instance role, no keys on disk). Logs → CloudWatch. Alarms → SNS → e-mail. S3 event → Lambda → verdict object.

## 3. Deploy steps
1. Push the repository to GitHub (public, or add a deploy token).
2. Create an EC2 key pair; note your public IP.
3. Create the stack:
   `aws cloudformation deploy --template-file deploy/aws/cloudformation/assetpulse.yaml --stack-name assetpulse --capabilities CAPABILITY_NAMED_IAM --parameter-overrides BucketName=<unique> AdminCidr=<ip>/32 KeyPairName=<key> RepoUrl=<https url> AlertEmail=<mail>`
4. Create secrets: `aws secretsmanager create-secret --name assetpulse/app --secret-string '{"JWT_SECRET":"…","MONGO_PASSWORD":"…"}'` (generate with `openssl rand -hex 32`).
5. Confirm the SNS e-mail subscription; open `AppUrl` from stack outputs.
6. `bash deploy/aws/scripts/deploy_lambda.sh <bucket>`; `bash deploy/aws/scripts/create_budget.sh <email> 20`.
7. Change the demo passwords or set `SEED_DEMO_DATA=false`.
8. Delete the stack when finished (the S3 bucket is retained by policy; empty and delete it manually) to stop charges.
See also `deploy/aws/cloudwatch/dashboard_and_alarms.md`.

## 4. Security
- No credentials in code or images; instance role + Secrets Manager; `.env` ignored by git.
- Least-privilege IAM: object-level S3 only on three prefixes, log writes to `/assetpulse/*`, secrets `assetpulse/*` only.
- SSH restricted to one IP; IMDSv2 required; encrypted disk and bucket; versioning on.
- App: JWT + bcrypt, RBAC, 5-failure/300 s lockout, refuses to start with the default JWT secret on a real database.
- HTTPS: the stack opens 443 but ships **no certificate**; add an ALB + ACM or Caddy/Let's Encrypt with a domain ("where feasible" in the guide). Until then traffic is HTTP — do not use real credentials.
- Docker backend runs as non-root.

## 5. Monitoring and cost
Logs (JSON lines, level field), CPU and status-check alarms, application-error metric. Cost: t3.small ≈ US$15–17/month if left running 24×7 plus small S3/CloudWatch charges (estimate; check the AWS pricing page for your region). Budget alert at the amount you set; review Cost Explorer weekly; stop or delete the stack after the demo.
