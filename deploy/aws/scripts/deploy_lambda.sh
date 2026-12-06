#!/usr/bin/env bash
# Package + deploy the CSV-validation Lambda and connect it to the S3 bucket's uploads/ prefix.
# Usage: BUCKET=assetpulse-yourname-123456 REGION=ap-south-1 ./deploy_lambda.sh
# Requires: aws cli v2 configured with an admin-ish profile (used once, by a human), zip.
set -euo pipefail
: "${BUCKET:?set BUCKET}"; REGION="${REGION:-ap-south-1}"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$HERE/.."
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
FN=assetpulse-csv-validator; ROLE=assetpulse-lambda-role

sub() { sed -e "s/BUCKET_NAME/$BUCKET/g" -e "s/ACCOUNT_ID/$ACCOUNT_ID/g" -e "s/REGION/$REGION/g" "$1"; }

if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document "file://$ROOT/iam/trust_lambda.json" >/dev/null
  sleep 10
fi
sub "$ROOT/iam/lambda_policy.json" > /tmp/lambda_policy.json
aws iam put-role-policy --role-name "$ROLE" --policy-name assetpulse-lambda-least-privilege --policy-document file:///tmp/lambda_policy.json

(cd "$ROOT/lambda/csv_validator" && zip -q -j /tmp/csv_validator.zip lambda_function.py)
ROLE_ARN="arn:aws:iam::$ACCOUNT_ID:role/$ROLE"
if aws lambda get-function --function-name "$FN" --region "$REGION" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$FN" --zip-file fileb:///tmp/csv_validator.zip --region "$REGION" >/dev/null
else
  aws lambda create-function --function-name "$FN" --runtime python3.12 --handler lambda_function.lambda_handler \
    --role "$ROLE_ARN" --zip-file fileb:///tmp/csv_validator.zip --timeout 30 --memory-size 256 --region "$REGION" >/dev/null
fi
aws lambda add-permission --function-name "$FN" --statement-id s3invoke --action lambda:InvokeFunction \
  --principal s3.amazonaws.com --source-arn "arn:aws:s3:::$BUCKET" --source-account "$ACCOUNT_ID" --region "$REGION" 2>/dev/null || true

cat > /tmp/notification.json <<JSON
{"LambdaFunctionConfigurations":[{"LambdaFunctionArn":"arn:aws:lambda:$REGION:$ACCOUNT_ID:function:$FN",
 "Events":["s3:ObjectCreated:*"],"Filter":{"Key":{"FilterRules":[{"Name":"prefix","Value":"uploads/"},{"Name":"suffix","Value":".csv"}]}}}]}
JSON
aws s3api put-bucket-notification-configuration --bucket "$BUCKET" --notification-configuration file:///tmp/notification.json
echo "Done. Test:  aws s3 cp data/sample/sensor_readings.csv s3://$BUCKET/uploads/test/readings.csv ; then read s3://$BUCKET/validation/uploads/test/readings.csv.json"
