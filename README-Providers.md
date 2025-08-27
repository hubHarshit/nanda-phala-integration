# Nanda Adapter — Runbook (Local vs Phala backends)

This guide shows **exact steps** to run the adapter in two modes:

- **Local (self-hosted, default)** – run on your machine or your own server (e.g., AWS EC2), with optional domain + HTTPS.
- **Phala Cloud (optional)** – deploy via Phala Cloud’s CLI; the project remains usable without this.

The code already includes a **provider switch**:
- Set `NANDA_BACKEND=local` (or unset) → self-host
- Set `NANDA_BACKEND=phala` → Phala Cloud


---

## 1) Prereqs

- **Python** 3.10+ (3.11 recommended)
- **Pip** / venv
- **Anthropic API key** (for the demo agent)
- (For Phala mode) **Node.js** (for `npx`) or the **Phala CLI** installed globally

Install project (dev/editable):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .

2) Backend selection (how it works)

We use a tiny factory:

from nanda_adapter.providers import get_provider
provider = get_provider(os.getenv("NANDA_BACKEND", "local"))  # local|phala
provider.start(...)


So you can switch without code changes by setting:

# default
unset NANDA_BACKEND

# OR select explicitly
export NANDA_BACKEND=local     # self-host (default)
# or
export NANDA_BACKEND=phala     # Phala Cloud (optional)

3) Local backend (self-hosted)
3.1 Quick local demo (no domain, HTTPS not required)
# Required
export ANTHROPIC_API_KEY=sk-...        # your key

# Optional (defaults shown)
export DOMAIN_NAME=localhost
export PORT=6000
export API_PORT=6001

# Ensure we're using local backend
unset NANDA_BACKEND  # or: export NANDA_BACKEND=local

# Run the demo entrypoint (pirate example)
python nanda_adapter/examples/langchain_pirate.py


What happens:

Starts the Agent Bridge on 0.0.0.0:6000

Starts the API server (Flask) on 0.0.0.0:6001

Prints health and send endpoints

3.2 Production-style self-hosting on AWS (with your domain & HTTPS)

A) Create a VM (e.g., EC2)

Ubuntu or Amazon Linux, open inbound ports you plan to use:

80/443 if using a reverse proxy (nginx) for TLS

or direct ports: 6000 (agent) and 6001 (API) if you’re terminating TLS in the app

B) Point your domain

Create an A record (e.g., agent.example.com) → public IP of the VM

C) Get certificates

If using a reverse proxy (recommended): install nginx + certbot, request Let’s Encrypt cert for your domain.

If terminating TLS in the app directly:

Place cert files where the app can read them. By default, the code looks for ./fullchain.pem and ./privkey.pem in the working directory, or you can pass explicit paths.

D) Run with domain

# On the server
export ANTHROPIC_API_KEY=sk-...
export DOMAIN_NAME=agent.example.com   # your domain
export PORT=6000
export API_PORT=6001

# Optional: if you want the app itself to serve HTTPS
export SSL=true
# Optional: if certs are not in ./fullchain.pem & ./privkey.pem, pass paths via code/flags (see Nanda.py signature)

# (Optional) public URLs used by the registry / client UIs
export PUBLIC_URL="https://agent.example.com:${PORT}"
export API_URL="https://agent.example.com:${API_PORT}"

# Run local backend
export NANDA_BACKEND=local
python nanda_adapter/examples/langchain_pirate.py


Notes

If you terminate TLS in nginx, keep the app in HTTP on 6001 and proxy 443 → 6001.

If you rely on the app to load certs, ensure files exist at ./fullchain.pem and ./privkey.pem (or pass paths to start_server_api via your wrapper).

4) Phala backend (optional, managed deployment)

This mode deploys your agent via Phala Cloud. The provider:

logs in via Phala CLI,

creates a CVM from docker-compose-phala.yml,

extracts app_id and endpoint,

writes a .env.phala with the values your compose expects.

4.1 One-time setup
# You’ll need Node or the Phala CLI; provider will try 'phala' then fallback to 'npx phala'
node -v   # sanity check if you rely on npx

# Phala API key for non-interactive login (or you can do interactive login)
export PHALA_API_KEY=phala_pk_...

# Still need Anthropic for the demo agent
export ANTHROPIC_API_KEY=sk-...

4.2 Create the CVM & capture Phala env (auto)
export NANDA_BACKEND=phala
python nanda_adapter/examples/langchain_pirate.py


What this does:

Runs phala auth login (non-interactive if PHALA_API_KEY set, interactive otherwise).

Runs phala cvms create -m docker-compose -c nanda_adapter/examples/docker-compose-phala.yml -j

Parses JSON, writes:

nanda_adapter/examples/.env.phala containing:

DSTACK_APP_ID=...
DSTACK_GATEWAY=...
PHALA_AGENT_PORT=6000
PHALA_API_PORT=6001


Prints a summary like:

{"backend":"phala","app_id":"...","endpoint":"https://<APP>-6000.<gateway>","gateway":"..."}

4.3 Bring the app up on Phala

The compose file uses environment interpolation. You may:

export vars in shell (ANTHROPIC_API_KEY, etc.)

and pass the generated env from the provider (.env.phala)

# Make sure ANTHROPIC_API_KEY is still exported in your shell
docker compose \
  -f nanda_adapter/examples/docker-compose-phala.yml \
  --env-file nanda_adapter/examples/.env.phala up -d


If you prefer, you can also provide a separate env file with your static values and pass two --env-file flags; the compose will merge them.

4.4 Useful Phala CLI commands
# list
phala cvms list -j

# describe
phala cvms get <APP_ID> -j

# delete (cleanup)
phala cvms delete <APP_ID> -y

5) Common env vars (recap)

These are read directly from your shell by the code:

Required for the demo: ANTHROPIC_API_KEY

Local/backend optional:

DOMAIN_NAME (defaults to localhost)

PORT (default 6000), API_PORT (default 6001)

SSL (true/false) if you want the app to load certs itself

PUBLIC_URL, API_URL (for registry/UIs)

Phala:

PHALA_API_KEY (for non-interactive phala auth login)

The provider generates .env.phala with DSTACK_APP_ID, DSTACK_GATEWAY, PHALA_*_PORT

6) Quick commands (copy/paste)

Local default (dev):

export ANTHROPIC_API_KEY=sk-...
python nanda_adapter/examples/langchain_pirate.py


Local production-ish (domain + HTTPS in app):

export ANTHROPIC_API_KEY=sk-...
export DOMAIN_NAME=agent.example.com
export PORT=6000 API_PORT=6001
export SSL=true
python nanda_adapter/examples/langchain_pirate.py


Phala managed:

export ANTHROPIC_API_KEY=sk-...
export PHALA_API_KEY=phala_pk_...
export NANDA_BACKEND=phala
python nanda_adapter/examples/langchain_pirate.py
docker compose -f nanda_adapter/examples/docker-compose-phala.yml \
  --env-file nanda_adapter/examples/.env.phala up -d

7) Troubleshooting

“Please set ANTHROPIC_API_KEY” → export the key before running.

Phala CLI not found → install globally (npm i -g @phala/factory) or rely on npx phala (Node required).

Provider wrote no .env.phala → ensure NANDA_BACKEND=phala and the CLI returned JSON; rerun and check console output.

HTTPS cert errors (local mode) → verify SSL=true and the cert/key files exist at the paths the app expects, or terminate TLS at a reverse proxy (nginx) instead.

