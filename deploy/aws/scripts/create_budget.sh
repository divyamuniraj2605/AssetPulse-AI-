#!/usr/bin/env bash
# Monthly cost budget with e-mail alerts at 50 % / 80 % / 100 % (actual) of the limit.
# Usage: EMAIL=you@example.com LIMIT_USD=20 ./create_budget.sh
set -euo pipefail
: "${EMAIL:?set EMAIL}"; LIMIT_USD="${LIMIT_USD:-20}"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
notif() { printf '{"Notification":{"NotificationType":"ACTUAL","ComparisonOperator":"GREATER_THAN","Threshold":%s,"ThresholdType":"PERCENTAGE"},"Subscribers":[{"SubscriptionType":"EMAIL","Address":"%s"}]}' "$1" "$EMAIL"; }
aws budgets create-budget --account-id "$ACCOUNT_ID" \
  --budget "{\"BudgetName\":\"assetpulse-monthly\",\"BudgetLimit\":{\"Amount\":\"$LIMIT_USD\",\"Unit\":\"USD\"},\"TimeUnit\":\"MONTHLY\",\"BudgetType\":\"COST\"}" \
  --notifications-with-subscribers "$(notif 50)" "$(notif 80)" "$(notif 100)"
echo "Budget created. View spend by service in the Billing console → Cost Explorer."
