#!/bin/bash

# exit immediately if a command exits with a non-zero status
set -e

# Set variables
# CHANGED: GCP_PROJECT comes from your shell, for example:  export GCP_PROJECT=my-project
export GCP_PROJECT="${GCP_PROJECT:?set GCP_PROJECT to your GCP project ID}" # CHANGED: was "ac215-project"
export GOOGLE_APPLICATION_CREDENTIALS="/secrets/llm-service-account.json"
export IMAGE_NAME="llm-rag-cli"

# Run all containers using docker compose run --rm
docker compose run --rm $IMAGE_NAME
