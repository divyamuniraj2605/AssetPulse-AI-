# CloudWatch monitoring checklist (what to show in the demo)

| What | Where | How |
|---|---|---|
| Backend / nginx logs | CloudWatch → Logs → `/assetpulse/backend`, `/assetpulse/frontend` | `docker-compose.aws.yml` (awslogs driver). Backend logs are JSON: `level`, `logger`, `message`. |
| Lambda validation logs | `/aws/lambda/assetpulse-csv-validator` | one `csv_validation` JSON line per uploaded file |
| Application errors | Metric filter `AppErrors` on `/assetpulse/backend` (pattern `{ $.level = "ERROR" }`) | created by the CloudFormation template; alarm `assetpulse-app-errors` |
| EC2 CPU | Alarm `assetpulse-ec2-cpu-high` (> 80 % for 10 min) | CloudFormation |
| EC2 health | Alarm `assetpulse-ec2-status-check-failed` | CloudFormation |
| Cost | Billing → Budgets → `assetpulse-monthly` + **Cost Explorer** (group by Service) | `scripts/create_budget.sh` |

Alarm notifications go to the SNS topic `assetpulse-alerts` (confirm the e-mail subscription you receive).

## Useful Logs Insights queries
```
fields @timestamp, level, message | filter level = "ERROR" | sort @timestamp desc | limit 50
fields @timestamp, message | filter message like /-> 5\d\d/ | sort @timestamp desc
fields @timestamp, message | filter message like /POST \/api\/data\/upload/ | sort @timestamp desc
```
