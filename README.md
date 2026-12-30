# Cheese App v0: RAG Web App

> Based on the AC215 (Harvard) Lecture 10 tutorial ([dlops-io/cheese-app-v0](https://github.com/dlops-io/cheese-app-v0)), which includes the Lecture 5 RAG tutorial ([dlops-io/llm-rag](https://github.com/dlops-io/llm-rag)) as [`llm-rag/`](llm-rag/README.md). Added here: [changes so it runs in your own GCP project, with the agent fixed](#changes-in-this-version), [running notes](#running-notes), [findings](#findings), and Lecture 5 [experiments and findings](llm-rag/README.md#experiments-and-findings).

In this tutorial we will run a Retrieval-Augmented Generation (RAG) web app. The `llm-rag` CLI loads the cheese books into ChromaDB. A FastAPI **api-service** calls Gemini on Vertex AI, and a Next.js **frontend** walks through each RAG step in the browser.

**Step 1: Chunk -> Embed -> Load**

![RAG pipeline — Step 1: chunk documents, embed the chunks, and load them into the vector database](llm-rag/images/llm-rag-flow-1.png)

**Step 2: Query -> Embed -> Retrieve -> LLM -> Generate Answer**

![RAG pipeline — Step 2: embed the query, retrieve the most relevant chunks, and generate a grounded answer](llm-rag/images/llm-rag-flow-2.png)

## What you'll build

The goal: **answer questions about the cheese books through a web UI, using an LLM grounded in your own vector database**.

1. **Text Chunking**: see how different splitters break the books into chunks.
2. **Vector DB UI**: browse the ChromaDB collections and their chunks.
3. **Chat**: ask questions answered by the LLM using chunks retrieved from the vector DB (RAG).
4. **Cheese Expert Agent**: the LLM picks its own retrieval tool and adds a fun fact from Pavlos.
5. **Pavlos Cheese Model**: the same RAG flow, answered by a fine-tuned model.

---

## Contents

- [Prerequisites](#prerequisites)
- [Build the Vector DB](#build-the-vector-db)
- [Optional: LLM RAG Tutorial](#optional-llm-rag-tutorial)
- [Run API Service Container](#run-api-service-container)
- [Run Frontend Container](#run-frontend-container)
- [Text Chunking](#text-chunking)
- [Vector DB UI](#vector-db-ui)
- [Chat](#chat)
- [Cheese Expert Agent](#cheese-expert-agent)
- [Pavlos Cheese Model](#pavlos-cheese-model)
- [API Endpoints](#api-endpoints)
- [Changes in this version](#changes-in-this-version), [Running notes](#running-notes) and [Findings](#findings)

---

## Prerequisites

- Have Docker installed
- Cloned this repository to your local machine
- On Windows, run the `docker-shell.sh` scripts from Git Bash as `MSYS_NO_PATHCONV=1 sh docker-shell.sh` (see [Running notes](#running-notes))

### Setup GCP Service Account

1. To set up a service account, go to the [GCP Console](https://console.cloud.google.com/home/dashboard), search for **"Service accounts"** in the top search box, or navigate to **IAM & Admin → Service accounts** from the top-left menu.
2. Create a new service account called `llm-service-account`.
3. In **"Grant this service account access to project"** select:
   - **Storage Admin** (not needed to run this app: see [Running notes](#running-notes))
   - **Gemini Enterprise Agent Platform User** (listed as "Vertex AI User" in older projects)
4. This will create a service account.
5. Click the service account and navigate to the tab **KEYS**.
6. Click the button **ADD Key (Create New Key)** and select **JSON**. This will download a private key JSON file to your computer.
7. Copy this JSON file into the **secrets** folder and rename it to `llm-service-account.json`.

Your folder structure should look like this:

```text
|-cheese-rag-app          # this repo (cheese-app-v0 in the course)
  |-llm-rag               # CLI: chunk, embed, load into ChromaDB
  |-api-service           # FastAPI server (port 9000)
  |-frontend-ai-chatbot   # Next.js app (port 3200)
|-secrets
  |-llm-service-account.json
```

### Create the Docker Network

The API and frontend containers join `cheese-app-network`. Create it once:

```bash
docker network inspect cheese-app-network >/dev/null 2>&1 || docker network create cheese-app-network
```

---

## Build the Vector DB

***Setup**: load the books into ChromaDB. This is the only `llm-rag` step the app needs. Do it once; the data persists across restarts.*

1. Open a terminal inside the `llm-rag` folder.
2. Set `GCP_PROJECT` to your own project ID in your shell: `export GCP_PROJECT=<your project id>` (`docker-shell.sh` reads it from there).
3. Run:

```bash
sh docker-shell.sh
```

4. Inside the container, run chunk → embed → load for each chunking method:

```bash
python cli.py --chunk --embed --load --chunk_type char-split
python cli.py --chunk --embed --load --chunk_type recursive-split
```

This will:

- Start ChromaDB at `http://localhost:8000` (container `llm-rag-chromadb`)
- Split each book in `input-datasets/books` into chunks and save them as JSONL files in `outputs`
- Generate embeddings with `gemini-embedding-001` (256 dimensions)
- Load them into the collections `char-split-collection` and `recursive-split-collection`
- Store the data in `llm-rag/docker-volumes/chromadb`, so you don't have to re-run these steps

ChromaDB keeps running after you exit the CLI container, and allows requests from the frontend at `http://localhost:3200`. To stop it, run `docker compose down` inside `llm-rag`.

---

## Optional: LLM RAG Tutorial

***Optional**: not required to run the app. Follow it to learn how the vector DB is built, one step at a time.*

The [LLM RAG tutorial](llm-rag/README.md) runs from the same `llm-rag` container and covers:

- Chunking (character, recursive and semantic splitting)
- Generating embeddings
- Loading embeddings into ChromaDB
- Querying the vector DB
- Chatting with the LLM using RAG
- Agents

---

## Run API Service Container

***Setup**: build and start the API server. It generates embeddings and calls the LLM; it does not connect to ChromaDB.*

1. Open a terminal inside the `api-service` folder.
2. Set `GCP_PROJECT` to your own project ID in your shell: `export GCP_PROJECT=<your project id>` (`docker-shell.sh` reads it from there).
3. Run:

```bash
sh docker-shell.sh
```

4. Inside the container, start the server:

```bash
uvicorn_server
```

This will:

- Build the image from `Dockerfile` and install the packages from `Pipfile.lock`
- Mount `../../secrets` into the container at `/secrets`
- Serve the API at `http://localhost:9000`, with auto-reload on changes in `api/`

Go to [http://localhost:9000/docs](http://localhost:9000/docs) to see the API docs.

---

## Run Frontend Container

***Setup**: build and start the Next.js app in dev mode.*

1. Open a new terminal inside the `frontend-ai-chatbot` folder.
2. Run:

```bash
sh docker-shell.sh
```

3. Inside the container, install the packages and start the dev server:

```bash
npm install
npm run dev
```

This will:

- Build the image from `Dockerfile.dev` and mount the folder at `/app`
- Serve the app at `http://localhost:3200`
- Call the API at `http://localhost:9000` (set in `.env.development`)

Go to [http://localhost:3200](http://localhost:3200) to see the home page.

> [!NOTE]
> Use Chrome browser for best performance.

---

## Text Chunking

***Step 1 of 5**: split the books in the browser and compare chunking methods. No API calls.*

Go to [http://localhost:3200/chunkviz](http://localhost:3200/chunkviz).

This will:

- Load the books from `public/books`
- Split the text with the chosen splitter and chunk size
- Show the chunks and their overlaps

---

## Vector DB UI

***Step 2 of 5**: inspect what you loaded into ChromaDB.*

Go to [http://localhost:3200/chromaui](http://localhost:3200/chromaui) and connect to `http://localhost:8000`.

This will:

- List the collections in your ChromaDB (`char-split-collection`, `recursive-split-collection`)
- Show the records in each collection: documents and metadata

---

## Chat

***Step 3 of 5**: the full RAG loop from the browser.*

Go to [http://localhost:3200/chat](http://localhost:3200/chat), pick a collection, and ask a question (e.g. "How is tolminc cheese made?").

This will:

- Send the question to the API to generate an embedding (`gemini-embedding-001`, 256 dimensions)
- Query ChromaDB from the browser for the 10 most similar chunks
- Send the question and chunks to the API, which calls the LLM (`gemini-3.1-flash-lite`)
- Display the LLM's response

---

## Cheese Expert Agent

***Step 4 of 5**: let the LLM decide how to retrieve, then call a server-side tool before answering.*

![Agent flow: the LLM selects a retrieval tool, fetches the relevant chunks, then answers the question](llm-rag/images/llm-rag-flow-3.png)

Go to [http://localhost:3200/agent](http://localhost:3200/agent), pick a collection, and ask a question (e.g. "Describe where cheese making is important in Pavlos's book?").

This will:

- Send the question to the API; the LLM picks a tool (`get_book_by_author` or `get_book_by_search_content`) and the API returns the tool name and the embedded search text
- Query ChromaDB from the browser, filtered by author when the agent chose `get_book_by_author`
- Send the chunks back to the API; the LLM calls `pavlos_fun_fact_tool` on the server (up to 5 steps) and writes the answer
- Display the response, ending with **Pavlos' fun fact**

---

## Pavlos Cheese Model

***Step 5 of 5**: the same RAG flow as Chat, answered by a fine-tuned model.*

Set `FINE_TUNE_GENERATIVE_MODEL` to your own fine-tuned model endpoint (from the [llm-finetuning](https://github.com/dlops-io/llm-finetuning) tutorial) before you start the api-service: `export FINE_TUNE_GENERATIVE_MODEL=projects/<number>/locations/us/endpoints/<id>`. If the api-service is already running, exit its container, export the variable and run `sh docker-shell.sh` again. Without it, this page answers with a message instead.

Go to [http://localhost:3200/finetunechat](http://localhost:3200/finetunechat).

This will:

- Retrieve chunks from ChromaDB the same way as Chat
- Send the question and chunks to the fine-tuned model endpoint
- Display the response

---

## API Endpoints

All routes are under `/rag`:

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/rag/embedding?text=` | Embedding for a text |
| POST | `/rag/llm-response` | RAG answer from the LLM (`{"prompt": ...}`) |
| GET | `/rag/agent_call?query=` | Agent's tool choice and embedded search text |
| POST | `/rag/llm-agent-response` | Agent answer (`{"query", "chunks", "function_name"}`) |
| POST | `/rag/fine-tune-llm-response` | RAG answer from the fine-tuned model (`{"prompt": ...}`) |

---

## Changes in this version

Edited lines are marked `# CHANGED`.

- **`api-service/api/routers/rag.py`:**
  - The Cheese Expert Agent works: it sends Gemini an answer for every search the model asks for. The model often asks for several at once, and Gemini refused the single answer ([finding 1](#findings)).
  - Page 5 calls your tuned model, from `FINE_TUNE_GENERATIVE_MODEL`. Without it, the page answers with a message (HTTP 503) instead of calling the course's endpoint in another project.
- **`api-service/docker-shell.sh`:** `GCP_PROJECT` comes from your shell, and the script stops with a message when it is missing (it was the course project). The network is created only if it is missing ([finding 2](#findings)). `FINE_TUNE_GENERATIVE_MODEL` is passed into the container.
- **`llm-rag/docker-shell.sh`:** `GCP_PROJECT` comes from your shell.
- **README:** the setup steps say to export `GCP_PROJECT` and `FINE_TUNE_GENERATIVE_MODEL` instead of editing files, and the folder layout uses this repo's name.
- **`tests/ui_test.py`** (new): a browser test (Playwright) that follows the five steps above and saves a screenshot of each page. It only reads the collections.
- **`results/`** (new): the screenshots and the summary of the test run described in [Running notes](#running-notes).
- **`llm-rag/experiments/`** (new): the Lecture 5 experiments; their findings are in [llm-rag/README.md](llm-rag/README.md#experiments-and-findings).
- **`.gitattributes`** (new): shell scripts keep LF line endings in Windows clones, which bash in the containers needs.
- **`.gitignore`:** the test's output folder and a local `llm-rag/docker-compose.override.yml`.

## Running notes

From a run on 2026-12-30 in a personal GCP project, on a Windows 11 laptop with Docker Desktop.

- **How the pieces talk:** the browser runs the RAG steps. It asks the api-service for embeddings and Gemini answers, and it queries ChromaDB itself (ChromaDB allows requests from `http://localhost:3200`). The api-service never connects to ChromaDB. The home page's diagram shows why: the course hosted the web app on Google Cloud, while each student's vector DB stayed on their laptop, and only the browser could reach both. The Vector DB page saves the connection in the browser, and Chat, the agent and page 5 reuse it, so connect there first.
- Before each `sh docker-shell.sh`: `export GCP_PROJECT=<your project id>`. In Git Bash on Windows, start the scripts as `MSYS_NO_PATHCONV=1 sh docker-shell.sh`, or Git Bash rewrites the container paths.
- The service account needs only **Vertex AI User** (`roles/aiplatform.user`): neither the CLI nor the app uses Cloud Storage. Tuning a model for page 5 also needs a bucket (see the llm-finetuning tutorial).
- Building the vector DB (both chunk types) took about 40 minutes, including the image build: 8,248 char-split and 14,228 recursive-split chunks. The embeddings cost about $0.30 (an estimate from the token count).
- **Port 8000 taken?** Publish ChromaDB on another port with a `docker-compose.override.yml` in `llm-rag/` ([example](llm-rag/README.md#running-notes)), then connect the Vector DB page to that address. CORS still works: ChromaDB checks the app's address, not its own port.
- In dev mode, Next.js compiles each page on its first visit: 12–71 s per page here, on Windows. After that, pages load at once.
- **Page 5** needs a tuned Gemini model of your own, from the [llm-finetuning](https://github.com/dlops-io/llm-finetuning) tutorial ([my version](https://github.com/VinayakMokashi/cheese-llm-finetuning) runs it in your own project). The tuning job took 1 h 44 min here. Then `export FINE_TUNE_GENERATIVE_MODEL=projects/<number>/locations/us/endpoints/<id>` before you start the api-service. Delete the tuned model and its endpoint when you are done.
- **Browser test:** `pip install -r tests/requirements.txt` and `python -m playwright install chromium`, then, with the three containers running: `python tests/ui_test.py --chroma http://localhost:8000` (add `--finetune` for page 5). Here every step passed, page 5 included, with `--chroma http://localhost:8001` (port 8000 was taken); `results/` has the screenshots and the summary.
- Cost of the whole run (embeddings, tuning, chats): about $0.40 (an estimate from token counts and list prices).

## Findings

1. **The Cheese Expert Agent failed on every question (fixed).** Each question makes two API calls. In the first (`/rag/agent_call`), the model picks a retrieval tool: `gemini-3.1-flash-lite` asked for three searches at once (all `get_book_by_author`, "Pavlos Protopapas", with different search texts). The code keeps the first, and the browser runs it against ChromaDB. The second call (`/rag/llm-agent-response`) asks for the tool choice again (one extra LLM call per question), gets five searches this time, and sends back one function response. Gemini wants one per call: `400 INVALID_ARGUMENT: Please ensure that the number of function response parts is equal to the number of function call parts of the function call turn.` The error response carries no CORS header, so the browser reports a network error and the page says "Network Error". Now the browser's chunks answer the first matching call, and the other calls get a short "not run" note; the later steps already answered every call. After the fix, the agent answered in 7.6–13 s over three runs, each time with a "Pavlos' fun fact" box.
2. **`api-service/docker-shell.sh` stopped before building (fixed).** It ran `docker network create cheese-app-network` under `set -e`, and the README's "Create the Docker Network" step had already created the network, so the script exited with "network with name cheese-app-network already exists".
3. **The course's project and tuned endpoint were hardcoded (fixed).** Both `docker-shell.sh` files set `GCP_PROJECT="ac215-project"`, and `rag.py` called the course's own tuned endpoint, in another project.
4. **The Vector DB page's add, update and delete buttons can't work (not fixed).** Browsing works (version, collections, counts, records). The write buttons call paths without the tenant and database (`frontend-ai-chatbot/src/hooks/hooks.jsx`, lines 94, 185, 214 and 243): `POST /api/v2/collections/<id>/delete`, `/add` and `/update` return 404, and `DELETE /api/v2/collections/<name>?tenant=...` returns 405 on ChromaDB 1.0. On the tenant paths (tried on a throwaway collection), deleting works as the page sends it, update changes the text but keeps the old embedding, and add is refused (422, missing `embeddings`): the form sends no embeddings, and ChromaDB doesn't make them. The page reads errors as `err.detail[0].msg`, a format ChromaDB 1.0 doesn't use, so it shows no readable error.
5. **The pager's Previous and Next always go to pages 1 and 2 (not fixed).** `frontend-ai-chatbot/src/components/chromaui/CollectionRecords/index.jsx`, lines 188 and 190. The numbered buttons, First and Last work.
6. **Chat still makes up a Tolminc recipe on recursive-split.** The app passes the system instruction (Lecture 5's `cli.py` didn't). For "How is tolminc cheese made?", char-split answers honestly that the chunks don't explain it: the Tolminc book is a story, not a recipe. Recursive-split gives a confident recipe that is really chunk 3 of the 10: *The Complete Book of Cheese*'s recipe for "Cooked" (Pennsylvania pot) cheese, whose name the splitter cut off. That is the same made-up answer as in [Lecture 5](llm-rag/README.md#experiments-and-findings). Lecture 5's approximate-search miss didn't repeat: in this fresh index the Tolminc chunk is the top result (distance 0.254).
7. **The agent's answer mixes up the story's characters.** For "Describe where cheese making is important in Pavlos's book?", it described "Anja, who wakes before dawn, and her grandfather", but in *Tolminc Cheese* the grandfather is Mara's, and Anja works at the dairy (`results/screenshots/4_agent.png`). The answer follows one paragraph of Mara's thoughts: "Anja had been awake before dawn. Her grandfather’s hands hurt when the weather changed." There "her" means Mara, but right after Anja's name it reads as Anja. The Lecture 5 CLI agent made the same mix-up.
8. **The tuned model answers like the base model.** With the same chunks, page 5 gave the same answers as Chat: honest on char-split, the "Cooked" cheese recipe on recursive-split. The tuning set is small (85 examples) and changes the style little, and it can't fix a retrieval mistake.
9. **Small code notes.** The routes are `async` but call the blocking Gemini SDK, so the API serves one request at a time. `get_llm_response` is defined twice in `rag.py` (both routes still work). The agent's first call keeps only the first of the parallel searches. In `api-service/agent_tools.py`, the retrieval functions that take a ChromaDB collection are unused leftovers from the CLI: the browser runs those searches.
