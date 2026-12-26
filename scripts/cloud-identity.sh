#!/usr/bin/env bash
# One service account per agent, least privilege (chapters 23 and 25). Safe to run again.
#   wrenfield-triage-agent  the triage graph on Agent Runtime: call models, use its sessions and memory, write traces
#                           and logs
#   wrenfield-run-agent     the same graph on Cloud Run: call models, write logs
# Without these, Cloud Run runs as the project's default compute service account (often Editor on the whole
# project) and Agent Runtime as Google's shared Reasoning Engine service agent: every agent would share one identity
# and the audit log could not tell them apart.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
. "$(dirname "$0")/cloud.sh"

make_sa() {  # make_sa NAME "Display name" ROLE...
  local name=$1 display=$2; shift 2
  local email="$name@$GOOGLE_CLOUD_PROJECT.iam.gserviceaccount.com"
  if ! gc iam service-accounts describe "$email" >/dev/null 2>&1; then
    gc iam service-accounts create "$name" --display-name="$display" >/dev/null
    echo "  created $name"
    sleep 10   # a new service account takes a few seconds before IAM accepts bindings for it
  else
    echo "  exists  $name"
  fi
  for role in "$@"; do
    gc projects add-iam-policy-binding "$GOOGLE_CLOUD_PROJECT" --member="serviceAccount:$email" --role="$role" \
      --condition=None --quiet >/dev/null
    echo "    $role"
  done
}

make_sa wrenfield-triage-agent "Wrenfield triage agent (Agent Runtime)" \
  roles/aiplatform.user roles/cloudtrace.agent roles/logging.logWriter
make_sa wrenfield-run-agent "Wrenfield triage agent (Cloud Run)" \
  roles/aiplatform.user roles/logging.logWriter

# Building the Cloud Run image from source. Cloud Build runs as the default compute service account unless told
# otherwise, and in a newer project that account has no access to the uploaded source: the first deploy failed with
# "...-compute@developer.gserviceaccount.com does not have storage.objects.get access" (build log, chapter 23).
# Rather than widen the default account (other workloads use it), the build gets its own account, allowed to read
# the one source bucket, push to the one image repository, and write build logs.
make_sa wrenfield-build "Wrenfield Cloud Run source builds" roles/logging.logWriter
BUILD_SA="wrenfield-build@$GOOGLE_CLOUD_PROJECT.iam.gserviceaccount.com"
SRC_BUCKET="run-sources-$GOOGLE_CLOUD_PROJECT-$DATA_REGION"   # the names gcloud run deploy --source uses
gc storage buckets describe "gs://$SRC_BUCKET" >/dev/null 2>&1 ||
  gc storage buckets create "gs://$SRC_BUCKET" --location="$DATA_REGION" --uniform-bucket-level-access >/dev/null
gc storage buckets add-iam-policy-binding "gs://$SRC_BUCKET" --member="serviceAccount:$BUILD_SA" \
  --role=roles/storage.objectViewer >/dev/null
echo "    roles/storage.objectViewer on gs://$SRC_BUCKET only"
gc artifacts repositories describe cloud-run-source-deploy --location="$DATA_REGION" >/dev/null 2>&1 ||
  gc artifacts repositories create cloud-run-source-deploy --location="$DATA_REGION" --repository-format=docker >/dev/null
gc artifacts repositories add-iam-policy-binding cloud-run-source-deploy --location="$DATA_REGION" \
  --member="serviceAccount:$BUILD_SA" --role=roles/artifactregistry.writer >/dev/null
echo "    roles/artifactregistry.writer on cloud-run-source-deploy ($DATA_REGION) only"
