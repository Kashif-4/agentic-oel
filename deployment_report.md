# Deployment & Quality Gate Report

## 1. Industrial Packaging & Deployment Strategy

### Reproducible Container Image
**Base Image Choice:**
The `Dockerfile` utilizes `python:3.11-slim-bookworm`. This choice balances footprint and functionality. Unlike Alpine (which lacks standard C-libraries and causes build failures with machine learning packages like numpy/scipy), `slim-bookworm` retains standard Debian headers while stripping out unnecessary binaries, ensuring reproducible and error-free builds for our LangGraph agent.

**Layer Ordering Strategy:**
To maximize Docker's layer caching mechanism, system dependencies (`apt-get`) and the `requirements.txt` are copied and installed *before* the rest of the application code. This means if we change a line of Python code in the agent, Docker does not need to re-download and re-install all pip dependencies, drastically reducing build times from minutes to seconds.

### Secret-Free Image
**Runtime Injection:**
No hardcoded `.env` files or API keys are embedded during the Docker `build` phase. Instead, the `docker-compose.yml` explicitly defines environment variables using interpolation (`${GROQ_API_KEY}`). This forces the host machine (or CI platform) to supply these secrets at container start time, completely decoupling sensitive data from the immutable image artifact. 

**Exclusion Logic:**
A comprehensive `.dockerignore` file was implemented to actively block `venv`, `__pycache__`, local `.sqlite` database files, and `.env` files from being copied into the container context, ensuring an artifact free of local poisoning.

### Multi-Service Orchestration
**Service Interaction & Persistence:**
The `docker-compose.yml` maps out a two-tier architecture: the `agent-api` (FastAPI) and the backing `vector-db` (mocked as a PostgreSQL store for localized persistent deployment). 
- **Discovery:** Services discover each other via internal Docker networking using their service names (e.g., `vector-db`).
- **Lifecycle:** They are brought up and torn down together using `docker-compose up -d` and `docker-compose down`. The `depends_on` tag ensures the DB starts before the API.
- **Persistence:** Local volumes (`agent_checkpoints` and `pgdata`) are mapped. Because these are Docker-managed volumes, the SqliteSaver checkpoints and vector store states survive container destruction and recreation seamlessly.

---

## 2. Automated Quality Gates & CI/CD

### Pipeline Configuration
The system features a GitHub Actions pipeline (`.github/workflows/main.yml`) that triggers on every push to the `main` branch. The pipeline checks out the code, installs all dependencies, securely injects credentials from the GitHub Actions Secret Store, and executes the CI-ready evaluation script (`run_eval.py`). 

### Versioned Threshold Configuration
The thresholds are defined in `eval_thresholds.json` and are version-controlled:
- **Faithfulness (0.85):** A score of 0.85 ensures that 85% of the agent's response is directly attributable to the retrieved context. 
  - *If set 10% higher (0.93):* The agent would become too rigid, failing builds even when it correctly interpolates phrasing to make explanations pedagogical (which Ragas might strictly penalize).
  - *If set 10% lower (0.76):* The agent would be allowed to hallucinate significant portions of its response, destroying the "ground truth" reliability required for IGCSE exam preparation.
- **Answer Relevancy (0.80):** Ensures the agent actually answers the user's question rather than pivoting.
  - *If set higher:* Overly penalizes conversational "chatty" elements that improve UX.
  - *If set lower:* The agent could completely ignore the user's prompt and output generic syllabus info and still pass the deployment gate.

### Breaking Change Demonstration (Intentional Degradation)
To prove the gate works, the pipeline (`main.yml`) features a `DEGRADE_TEST` environment variable block. When this flag is injected, the `run_eval.py` script mimics an agent that has had its RAG context stripped (yielding a Faithfulness of 0.40). 

When the pipeline runs:
1. The script evaluates the 0.40 score against the 0.85 threshold.
2. It correctly identifies the degradation (`FAIL`).
3. It exits with `sys.exit(1)`, halting the CI/CD runner and marking the GitHub commit with a red "X", successfully blocking the broken agent from reaching production.
