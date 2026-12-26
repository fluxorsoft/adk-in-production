# ADK in Production: lab repository

The labs for the book *ADK in Production: Build, test, govern and run AI agents that finish the job with the
open-source ADK 2.0, on any laptop or cloud*. One folder per chapter under `labs/`, each with a `run.sh` and the
output it produced when it was recorded (`*.out.txt`), so you can compare your run with ours.

The running example is **Wrenfield Homes**, an invented housing association in England, and its repairs line under
Awaab's Law. Every name, address, policy, job and number is invented. Test values only: the published test card
`4111 1111 1111 1111` and the HMRC example NI number `QQ 12 34 56 C`; `example.com` and Example Road.

Steps 1 to 6 cover the **open-source path** (chapters 4 to 22): Google's Agent Development Kit (ADK 2.17.1, Python)
with the Gemini API free tier or a local model, and four services in Docker Compose on your own machine.
Part 6 (chapters 23 to 26) runs the same agents on **Google Cloud** (see "The Google Cloud labs" below); chapters 28
to 30 cover CI, the improvement loop and the end-to-end run on both paths.

## What you need

| | |
|---|---|
| Machine | Linux, macOS or Windows (WSL 2 or Git Bash) with Docker; tested on Ubuntu 24.04 |
| Memory for Docker | 8 GB with Ollama (peak measured in chapter 4); 4 GB without it (`up.sh --no-ollama`) |
| CPU | 4 cores or more (on 8 cloud vCPUs, an Ollama turn with a tool call took 5 to 8 s once the model was loaded, 16 to 24 s for the first call) |
| Disk | 20 GB free (images about 10 GB, the local model 2 GB) |
| Software | Docker with Compose v2.20+, Python 3.11 to 3.14 with venv, git, bash, ffmpeg (chapter 14 only) |
| A model | a free Gemini API key from Google AI Studio, or none at all (Ollama on your CPU) |
| Cost | nothing on the free tier. On a Google Cloud Spot VM about USD 0.07 an hour (free trial credit) |

## Step 1. Choose where to run it

- **Your own Linux machine or laptop**: go to step 2.
- **A Google Cloud Spot VM** (what the book was tested on): no public SSH, reached through IAP only.

  ```bash
  PROJECT=your-project-id bash scripts/vm-create.sh      # VPC, subnet, IAP-only firewall, e2-standard-8 Spot VM
  gcloud compute start-iap-tunnel adk-lab-vm 22 --zone=europe-west2-b --local-host-port=localhost:2225 \
    --project=your-project-id                           # leave running; the first try may fail with 4047, retry
  ssh -i ~/.ssh/adk-lab-vm -p 2225 lab@localhost         # in another terminal
  ```

  Delete it all when you finish: `PROJECT=your-project-id bash scripts/vm-delete.sh` (it lists what is left; every
  list should be empty). A Spot VM can be stopped by Google at any time; it is then deleted, and you start again.

## Step 2. Install Docker, Python and ffmpeg

Ubuntu 24.04 (65 seconds on the test VM):

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 docker-buildx python3-venv python3-pip git ffmpeg
sudo usermod -aG docker "$USER"      # then log out and in again
```

On a brand-new VM, `apt-get` can fail for the first minute while the system updates itself; run it again.
macOS and Windows: Docker Desktop (give it 8 GB in Settings > Resources; on Windows WSL 2 gets half your RAM by
default, set `memory=8GB` in `%UserProfile%\.wslconfig`), Python 3.12 from python.org, Git for Windows (Git Bash).

## Step 3. Get the code

```bash
git clone https://github.com/fluxorsoft/adk-in-production.git
cd adk-in-production
```

## Step 4. A free Gemini API key (optional, recommended)

1. Open Google AI Studio (aistudio.google.com), sign in, and create an API key in a project **with no billing
   account**. A key in a project with billing is charged.
2. Save it where the labs look for it (git-ignored; never commit it):

   ```bash
   cp .env.example .env
   chmod 600 .env
   # edit .env: GEMINI_API_KEY=your-key
   ```

**Fake data only.** On the free tier Google may use prompts and answers to improve its products. Never type real
tenant data into the labs.

**Free-tier limits** (measured while building the labs, December 2026; they change, check AI Studio):

| Model | Used for | Limit we hit |
|---|---|---|
| `gemini-3.5-flash-lite` | the main model | about 20 requests a minute |
| `gemini-3.1-flash-lite` | fallback, eval judge, simulated tenant | about 20 requests a minute |
| `gemini-3.5-flash` | not used | counted against `gemini-3.6-flash`: **20 requests a day** |
| `gemini-3.8-live` | voice (chapter 14) | worked for every call we made |
| `gemini-embedding-2` | policies and memories (chapters 9, 15) | worked for every call we made |

The labs use a chain: `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite` when the first answers 429 (quota) or
5xx (busy), and Ollama when there is no key. Chapter 5 explains it; chapter 22 counts what each lab spends.

## Step 5. Check the machine, start the lab

```bash
bash scripts/preflight.sh     # OK / WARN / FAIL per check
bash scripts/up.sh            # Python venv, PostgreSQL+pgvector, Jaeger, Keycloak, Ollama + qwen2.5:3b
```

| Service | Port (127.0.0.1 only) | Chapters |
|---|---|---|
| PostgreSQL 17 + pgvector | 5432 | 7, 9, 12, 15 |
| Jaeger 2.13 | 16686 (UI), 4318 (OTLP) | 21 |
| Keycloak 26.4 | 8180 | 17 |
| Ollama 0.40 + qwen2.5:3b | 11434 | 5 |

Passwords default to `lab-only`: nothing listens beyond this machine. To look at a web page on a VM, forward the port
through the tunnel: `ssh -i ~/.ssh/adk-lab-vm -p 2225 -L 16686:127.0.0.1:16686 lab@localhost`, then open
http://localhost:16686.

## Step 6. Run a lab

Every lab runs from the repo root and prints what it does; compare with the recorded output next to it.

```bash
bash labs/ch05/run.sh 2>&1 | tee labs/ch05/my-run.txt
```

### The labs

Times are from the recorded runs on an e2-standard-8 VM. "Calls" is model calls; on the free tier every lab costs
nothing, and at paid list prices the whole set costs about 4 US cents (chapter 22). Pace yourself: about 20 model
calls a minute per model on the free tier.

| Lab | What it shows | Needs | Time | Calls |
|---|---|---|---|---|
| ch03 | A minimal agent and every event it emits | key | 5 s | 2 |
| ch04 | Preflight, `up`, memory use of the stack, which models your key sees, a free-tier 429 | stack, key | 4 min (first `up`) | 4 |
| ch05 | First agent with `adk run` and `adk web`, LiteLLM, Ollama tool calls, the fallback chain (429 moves on, 404 does not) | stack, key | 2 min | 12 |
| ch06 | Confirmations: approve, reject, the re-ask after a rejection and its fix, honest wording | key | 1 min | 19 |
| ch07 | Sessions and state in PostgreSQL, `app:` `user:` `temp:` scopes, a pause that survives a restart | postgres, key | 30 s | 3 |
| ch08 | The six callback points in order; a guard plugin preview | key | 20 s | 6 |
| ch09 | Memory: SQLite keyword memory (empty query, invented memory) and a pgvector memory that stores facts only, per tenant | postgres, key | 1 min | 14 |
| ch10 | Graph workflow basics: function nodes, routes, an agent node | key | 10 s | 3 |
| ch11 | The triage graph with legal deadlines (Awaab's Law) in state | key | 15 s | 3 |
| ch12 | Human in the loop: approve, reject, time-out with the sweeper, each from a new process; the camelCase inbox bug | postgres, key | 1.5 min | 4 |
| ch13 | Dynamic workflows: fan-out, retries, time-outs, rerun on resume, cancel and resume | none | 20 s | 0 |
| ch14 | Live voice with recorded audio: reply times and who the caller is told they are talking to | key (Live model) | 3 min | Live |
| ch15 | Answers with citations from pgvector: 3 must answer, 2 must hand over; the one-vector embedding trap | postgres, key | 30 s | 12 |
| ch16 | Research with parallel researchers; the surveyor reviews before anything is used | key | 15 s | 4 |
| ch17 | Signing off as yourself with Keycloak: roles in the token, refusals, declined consent | keycloak, key | 30 s | 0 |
| ch18 | An audit record per decision, built from session events | postgres, key (runs after ch07 and ch12) | 10 s | 3 |
| ch19 | Guardrails: a red-team table with and without the guard plugin, and the review queue | key | 3 min | 32 |
| ch20 | Evals: rubrics, must-answer cases, simulated tenants, a rubric change a person approves | postgres, key (after ch15) | 7 min | judge + agent |
| ch21 | One trace per call in Jaeger; the paused job's two traces; the person as a span | postgres, jaeger, key | 20 s | 2 |
| ch22 | Tokens per lab from the recorded outputs, the 429s met, a day of calls at list prices | nothing | 1 s | 0 |

"key" is a Gemini API key on the free tier (Step 3). "stack" is the Compose stack from Step 5.

## The Google Cloud labs (chapters 23 to 26, and ch30's cloud path)

These use a Google Cloud project with billing (a free trial credit is enough: the recorded runs cost well under a
dollar at list prices). They create resources that cost money while they exist, so finish with the teardown.

```bash
gcloud auth application-default login               # the Python SDKs use these credentials
gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com cloudtrace.googleapis.com telemetry.googleapis.com modelarmor.googleapis.com \
  dlp.googleapis.com iam.googleapis.com --project=your-project-id
python3 -m venv .venv-cloud && .venv-cloud/bin/pip install -e ".[cloud,dev]"   # its own venv, kept apart
export GOOGLE_CLOUD_PROJECT=your-project-id
bash labs/ch23/run.sh 2>&1 | tee labs/ch23/my-run.txt
```

The agents run in `europe-west1`; Gemini is called on the `global` endpoint (no Gemini models are served in
europe-west1); Memory Bank and the RAG corpus's region are set in `wrenfield/gcp.py`. Chapter 25 enables the Vector
Search API if it is off and notes that it did, so the teardown can turn it off again.

| Lab | What it shows | Time | Calls |
|---|---|---|---|
| ch23 | Gemini on Vertex AI by region (404s in europe-west1), the agent on Cloud Run (scale to zero, its own service account, no public access) and on Agent Runtime | 8 min | about 12 |
| ch24 | Sign-off through the deployed Agent Runtime API (snake_case events, camelCase sessions), the sweeper; Memory Bank: empty query, fire-and-forget, wait_for_completion, one custom topic | 9 min | about 20 |
| ch25 | RAG Engine in Serverless mode (us-central1: where your data lives), `rag_resources` not `rag_corpora`; Model Armor alone and layered behind a local guard | 6 min | 75 |
| ch26 | Cloud Trace: the missing `gcp.project_id`, the person as a span, fetch by trace id; the hallucination judge on Vertex AI, every call counted | 6 min | 45 |

Stop everything the labs made (Cloud Run service, Agent Runtime and Memory Bank engines, RAG corpus and the RAG
mode it found, Model Armor templates, the three service accounts and their roles, the build bucket and image repo)
and list what is left:

```bash
GOOGLE_CLOUD_PROJECT=your-project-id bash scripts/cloud-down.sh
```

## CI, the improvement loop and the end-to-end run (chapters 28 to 30)

- **ch28**: `.github/workflows/ci.yml` runs ruff, the unit tests and the deterministic eval gate
  (`scripts/eval_gate.py`) on every push; the model-calling evals run only when a `GEMINI_API_KEY` repository secret
  exists, and skip with a notice otherwise. `docs/RUNBOOK.md` is the day-two runbook: pinning, upgrades, rollback.
- **ch29**: `improve/` is the improvement loop: capture, make a case, propose (instruction or rubric text only, a
  path guard enforces it), gate (whole set plus a held-out set), a person approves, measure. See
  `labs/ch29/README.md`.
- **ch30**: one damp and mould report from the tenant's message to the signed-off close, on the open path
  (`labs/ch30/run-open.sh`, the Compose stack) and on Google Cloud (`labs/ch30/run-cloud.sh`, after ch23 to 26).

## Tests

```bash
.venv/bin/python -m pytest -q     # no network, no keys: every finding that can be a unit check is one
.venv/bin/ruff check .
```

## Stop and clean up

```bash
bash scripts/down.sh            # stop the containers, keep the data
bash scripts/down.sh --wipe     # also delete the volumes and out/
PROJECT=your-project-id bash scripts/vm-delete.sh   # if you made the VM: deletes VM, firewall, subnet, VPC, key
```

## Troubleshooting

- **TLS errors on a work laptop** (`CERTIFICATE_VERIFY_FAILED`): your network inspects TLS. Install the `truststore`
  package and add `import truststore; truststore.inject_into_ssl()` at the top of the lab's Python file, or run the
  labs on a cloud VM.
- **429 RESOURCE_EXHAUSTED** with "retry in 9h": a daily free-tier cap. The chain moves to the fallback model; the
  daily cap resets at midnight Pacific time.
- **503 UNAVAILABLE "high demand"**: the free tier is busy. The chain falls back; workflows retry their model step.
- **Both GEMINI_API_KEY and GOOGLE_API_KEY set**: google-genai uses GOOGLE_API_KEY. The labs drop it; keep one.

## Licence

Apache 2.0 (see `LICENSE` and `NOTICE`).
