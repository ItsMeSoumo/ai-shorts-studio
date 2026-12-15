#!/usr/bin/env bash
# Build and deploy the keyer Lambda (ADR-0011). Run in AWS CloudShell (ap-southeast-2) as an admin:
#   bash build.sh <folder with keyer.py and handler.py>
# Idempotent: re-running updates the code and settings. It never touches the render stack or the server.
set -euo pipefail

REGION=ap-southeast-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET=${KEYER_BUCKET:-shorts-studio-keyer-$ACCOUNT}
FN=${KEYER_LAMBDA_FUNCTION:-shorts-keyer}
ROLE=shorts-keyer-lambda
MEMORY_MB=2048
SRC=${1:?usage: build.sh <folder with keyer.py and handler.py>}
NUMPY=2.5.1      # same pins as deploy/constraints.txt
PILLOW=13.0.0
FFMPEG_URL=https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz

echo "== bucket $BUCKET (private, jobs/ expire after 1 day)"
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" \
    --create-bucket-configuration LocationConstraint="$REGION" >/dev/null
fi
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-lifecycle-configuration --bucket "$BUCKET" --lifecycle-configuration \
  '{"Rules":[{"ID":"expire-jobs","Status":"Enabled","Filter":{"Prefix":"jobs/"},"Expiration":{"Days":1},
    "AbortIncompleteMultipartUpload":{"DaysAfterInitiation":1}}]}'

echo "== role $ROLE (logs + this bucket's jobs/ only)"
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document \
    '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$ROLE" \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  sleep 10   # a new role is not usable by Lambda for a few seconds
fi
aws iam put-role-policy --role-name "$ROLE" --policy-name keyer-s3 --policy-document \
  "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"s3:GetObject\",\"s3:PutObject\"],\"Resource\":\"arn:aws:s3:::$BUCKET/jobs/*\"}]}"

echo "== package (numpy $NUMPY, Pillow $PILLOW, static ffmpeg, keyer.py, handler.py)"
WORK=$(mktemp -d)
PKG="$WORK/pkg"
mkdir -p "$PKG/bin"
pip3 install -q --target "$PKG" --implementation cp --python-version 3.12 --only-binary=:all: \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 "numpy==$NUMPY" "pillow==$PILLOW"
(cd "$WORK" && curl -sSfLO "$FFMPEG_URL" && curl -sSfLO "$FFMPEG_URL.md5" && md5sum -c "$(basename "$FFMPEG_URL").md5")
tar -xJf "$WORK/$(basename "$FFMPEG_URL")" -C "$WORK"
cp "$WORK"/ffmpeg-*-amd64-static/ffmpeg "$PKG/bin/"
cp "$SRC/keyer.py" "$SRC/handler.py" "$PKG/"
find "$PKG" -name "__pycache__" -prune -exec rm -rf {} + ; rm -rf "$PKG"/numpy/*/tests "$PKG"/numpy/tests
(cd "$PKG" && zip -qr9 "$WORK/keyer-lambda.zip" .)
echo "   unzipped $(du -sm "$PKG" | cut -f1) MB, zip $(du -m "$WORK/keyer-lambda.zip" | cut -f1) MB"
aws s3 cp --only-show-errors "$WORK/keyer-lambda.zip" "s3://$BUCKET/artifacts/keyer-lambda.zip"

echo "== function $FN ($MEMORY_MB MB, 5 min timeout)"
ROLE_ARN=$(aws iam get-role --role-name "$ROLE" --query Role.Arn --output text)
if aws lambda get-function --function-name "$FN" --region "$REGION" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$FN" --region "$REGION" \
    --s3-bucket "$BUCKET" --s3-key artifacts/keyer-lambda.zip --query LastUpdateStatus --output text
  aws lambda wait function-updated --function-name "$FN" --region "$REGION"
  aws lambda update-function-configuration --function-name "$FN" --region "$REGION" --memory-size "$MEMORY_MB" \
    --timeout 300 --ephemeral-storage Size=2048 --query LastUpdateStatus --output text
else
  aws lambda create-function --function-name "$FN" --region "$REGION" --runtime python3.12 --architectures x86_64 \
    --handler handler.handler --role "$ROLE_ARN" --code S3Bucket="$BUCKET",S3Key=artifacts/keyer-lambda.zip \
    --memory-size "$MEMORY_MB" --timeout 300 --ephemeral-storage Size=2048 \
    --tags app=shorts-studio --query FunctionArn --output text
fi
aws lambda wait function-updated --function-name "$FN" --region "$REGION"
rm -rf "$WORK"
echo "== done: function $FN, bucket $BUCKET"
