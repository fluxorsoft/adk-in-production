# Shared by the Google Cloud labs (chapters 23 to 26 and 30): source it after lib.sh, do not run it.
#
#   GOOGLE_CLOUD_PROJECT=your-project-id bash labs/ch23/run.sh
#
# Optional: GCLOUD_ARGS="--configuration=<name>" if your gcloud has several configurations.
: "${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT to your project id}"
export GOOGLE_CLOUD_PROJECT
GCLOUD_ARGS="${GCLOUD_ARGS:-}"
# shellcheck disable=SC2086
# (env -u: Git Bash on Windows breaks the gcloud wrapper when lib.sh turns path conversion off)
gc() { env -u MSYS_NO_PATHCONV gcloud $GCLOUD_ARGS --project="$GOOGLE_CLOUD_PROJECT" "$@"; }
# The cloud labs use their own venv: pip install -e ".[cloud,dev]" (see README, Part 6).
PYBIN="$REPO/.venv-cloud/bin/python"
[ -x "$REPO/.venv-cloud/Scripts/python" ] && [ ! -x "$PYBIN" ] && PYBIN="$REPO/.venv-cloud/Scripts/python"
ADK="$(dirname "$PYBIN")/adk"
# Windows: the adk CLI prints an emoji after a successful deploy; on a cp1252 console that raised
# "'charmap' codec can't encode character" and the CLI reported "Deploy failed" for a deploy that had worked.
export PYTHONIOENCODING=utf-8
AGENT_REGION="${WRENFIELD_AGENT_REGION:-europe-west1}"
DATA_REGION="${WRENFIELD_DATA_REGION:-europe-west2}"
STATE="$REPO/out/cloud"   # resource names the labs create (git-ignored); scripts/cloud-down.sh deletes them
mkdir -p "$STATE"
if [ -z "${WRENFIELD_PROJECT_NUMBER:-}" ]; then
  WRENFIELD_PROJECT_NUMBER="$(gc projects describe "$GOOGLE_CLOUD_PROJECT" --format='value(projectNumber)')"
fi
export WRENFIELD_PROJECT_NUMBER
# Recorded outputs say your-project-id and your-project-number, never the real ones.
mask() { sed -u -e "s/${GOOGLE_CLOUD_PROJECT}/your-project-id/g" -e "s/${WRENFIELD_PROJECT_NUMBER}/your-project-number/g" \
  -e "s/-[a-z0-9]\{10\}-\([a-z][a-z]\)\.a\.run\.app/-xxxxxxxxxx-\1.a.run.app/g" \
  -e 's#[A-Z]:[/\\]\(c[/\\]\)\{0,1\}Users[/\\][^/\\ ]*#~#g'; }
RUNTIME_SA="wrenfield-triage-agent@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com"
RUN_SA="wrenfield-run-agent@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com"
BUILD_SA="wrenfield-build@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com"
