#!/bin/bash

# exit immediately if a command exits with a non-zero status
set -e

# Set vairables
export BASE_DIR=$(pwd)
export SECRETS_DIR=$(pwd)/../../secrets/
# CHANGED: GCP_PROJECT comes from your shell, for example:  export GCP_PROJECT=my-project
export GCP_PROJECT="${GCP_PROJECT:?set GCP_PROJECT to your GCP project ID}" # CHANGED: was "ac215-project"
export GOOGLE_APPLICATION_CREDENTIALS="/secrets/llm-service-account.json"
export IMAGE_NAME="llm-rag-analysis-api-service"


docker network inspect cheese-app-network >/dev/null 2>&1 || docker network create cheese-app-network # CHANGED: create it only if it is missing (a plain create stopped the script, under set -e, once the network existed)
# Build the image based on the Dockerfile
docker build -t $IMAGE_NAME -f Dockerfile .

# Run the container
# CHANGED: -e FINE_TUNE_GENERATIVE_MODEL passes your tuned endpoint (for page 5) into the container when it is set in your shell
docker run --rm --name $IMAGE_NAME -ti \
-p 9000:9000 \
-e DEV=1 \
-v "$BASE_DIR":/app \
-v "$SECRETS_DIR":/secrets \
-e GOOGLE_APPLICATION_CREDENTIALS=$GOOGLE_APPLICATION_CREDENTIALS \
-e GCP_PROJECT=$GCP_PROJECT \
-e FINE_TUNE_GENERATIVE_MODEL \
--network cheese-app-network \
$IMAGE_NAME