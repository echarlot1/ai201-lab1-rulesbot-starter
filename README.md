# 🎲 RulesBot

> A board game rules assistant — because "just read the rulebook" isn't always helpful at 11pm on game night.

RulesBot answers natural language questions about board game rules using a RAG (Retrieval-Augmented Generation) pipeline. Ask it anything: it retrieves relevant rule passages and generates an answer grounded in the actual text, **with a citation to the source game** so you can verify it.

A full write-up of design decisions lives in [planning.md](planning.md), with deeper notes in [domain-knowledge.md](domain-knowledge.md) and [technical.md](technical.md). The evaluation report (5 test questions + a documented failure case) is in [evaluation.md](evaluation.md).

---

## Getting Started

### 1. Fork and clone

Fork this repo, then clone your fork locally.

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate      # Mac/Linux
# or: .venv\Scripts\activate   # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note:** `sentence-transformers` will download the embedding model (~80MB) on first run. This only happens once — it's cached locally afterward.

### 4. Add your Groq API key

```bash
cp .env.example .env
```

Open `.env` and replace `your_key_here` with your key from [console.groq.com](https://console.groq.com). No credit card required.

### 5. Run the app

```bash
python app.py
```

RulesBot will start and open in your browser. Before you implement the retrieval pipeline, it will load and display the UI but won't be able to answer questions.

---

## Project Structure

```
ai201-lab1-rulesbot-starter/
├── app.py              # Gradio UI and startup logic
├── config.py           # Settings (models, paths, retrieval params)
├── ingest.py           # Document loading + chunking
├── retriever.py        # Vector store + semantic search (embed_and_store, retrieve)
├── generator.py        # LLM grounded response generation (generate_response)
├── docs/               # Board game rule documents (10)
│   ├── catan.txt
│   ├── clue.txt
│   ├── codenames.txt
│   ├── monopoly.txt
│   ├── pandemic.txt
│   ├── risk.txt
│   ├── scrabble.txt
│   ├── sorry.txt
│   ├── ticket_to_ride.txt
│   └── uno.txt
├── specs/              # Design documents — start here before writing any code
│   ├── system-design.md         # Complete — read this first
│   ├── chunk-document-spec.md   # Partial — you complete before Milestone 1
│   ├── retrieve-spec.md         # Partial — you complete before Milestone 2
│   └── generate-response-spec.md # Partial — you complete before Milestone 3
└── planning.md         # Your observations and reflections — fill in as you go
```

## Where to Start

Before opening any `.py` file, read `specs/system-design.md`. It explains what's built, what's left for you, and why the technical decisions were made. Each milestone then begins by completing the corresponding spec file before writing code — that spec becomes the brief you hand to your AI tool when you're ready to implement.

---

## Re-ingesting After Changes

ChromaDB persists to disk in `./chroma_db`. If you change your chunking strategy and want to re-ingest, delete that folder and restart the app:

```bash
rm -rf chroma_db/   # Mac/Linux
# or: rmdir /s chroma_db   # Windows
python app.py
```

---

## How It Works

A five-stage RAG pipeline (diagram and rationale in [planning.md](planning.md)):

1. **Document Ingestion** — `load_documents()` in [ingest.py](ingest.py) reads every
   `.txt` rulebook from `docs/`, deriving the game name from the filename
   (`ticket_to_ride.txt` → `"Ticket To Ride"`) and storing it as metadata so every
   answer can cite its source. The rulebooks are already plain text, so cleaning is
   minimal — `chunk_document()` strips whitespace and discards fragments shorter than
   50 characters during chunking.
2. **Chunking** — a 300-character sliding window with 50-character overlap. Rulebooks
   are semantically dense (a rule is usually 1–3 sentences), so small chunks keep
   retrieval targeted. See [planning.md](planning.md) for the trade-offs.
3. **Embedding + Vector Store** — chunks are embedded with `all-MiniLM-L6-v2` and
   stored in a persistent ChromaDB collection using cosine distance.
4. **Retrieval** — the query is embedded into the same space; the top-3 nearest
   chunks come back ranked by distance (`retrieve()` in [retriever.py](retriever.py)).
5. **Generation** — retrieved chunks are formatted with `[Source: <Game>]` labels and
   passed to Groq's `llama-3.3-70b-versatile` under a grounding prompt that prohibits
   answering from outside the provided text (`generate_response()` in
   [generator.py](generator.py)).

### Embedding model & production trade-offs

This project uses **`all-MiniLM-L6-v2`** (sentence-transformers, 384-dimensional,
runs locally). It needs no API key, has no rate limits or per-call cost, and adds no
network latency — ideal for a free local lab. The trade-off is accuracy: it's a small
model that's weaker on nuanced or long-form text than larger hosted models.

If choosing for **production**, I'd weigh:
- **Cost:** local models are free to run but cost compute/memory at scale; hosted
  embedding APIs (e.g. OpenAI `text-embedding-3-large`, Cohere) charge per token but
  remove infra burden.
- **Accuracy vs. context length:** larger models embed longer passages more faithfully,
  which would let me use bigger chunks without losing retrieval precision.
- **Multilingual support:** MiniLM is English-centric; a multilingual model would be
  needed for non-English rulebooks.
- **Local vs. API:** local keeps data private and latency near zero but caps quality at
  the model you can host; an API gives higher quality at the cost of network dependency,
  rate limits, and data leaving your machine.

## Sample Chunks

Five representative chunks produced by `chunk_document()`, each labeled with its source
document. These are real output from the pipeline (300-char window, 50-char overlap).

**1. `docs/monopoly.txt`**
> Tax requires paying the Bank $100.
>
> FREE PARKING
> Landing on Free Parking has no effect in the standard rules — it is simply a resting place. House rules vary widely on this space, but officially, no money is collected here.
>
> GO
> Every time you pass or land on Go, collect $200 from the Bank.

**2. `docs/pandemic.txt`**
> Increase the infection rate by moving the marker one space to the right. (2) Infect: flip the bottom card of the infection draw pile and place 3 cubes of that color on that city. (3) Intensify: shuffle the infection discard pile (including the newly added card) and place it back on top of the infection deck.

**3. `docs/uno.txt`**
> COMPONENTS
> 108 cards: 19 blue cards (0–9), 19 green cards (0–9), 19 red cards (0–9), 19 yellow cards (0–9), 8 Draw Two cards (2 per color), 8 Reverse cards (2 per color), 8 Skip cards (2 per color), 4 Wild cards, and 4 Wild Draw Four cards.

**4. `docs/sorry.txt`**
> SETUP
> Each player chooses a color and places all four pawns of that color on the matching Start space. Shuffle the cards and place them face down in the center of the board. Decide who goes first; play proceeds to the left (clockwise).

**5. `docs/catan.txt`** *(illustrates a known limitation — see below)*
> OURCE PRODUCTION
> At the start of your turn, roll both dice. Every settlement adjacent to a hex with the rolled number produces one resource card of that hex's type. Every city adjacent to that hex produces two resource cards. If the robber is on a hex, that hex produces no resources that turn.

Chunks 1–4 are readable and self-contained. Chunk 5 starts mid-word ("OURCE" is the
tail of "RESOURCE PRODUCTION") because the fixed-character window cut through a heading.
This is the expected trade-off of character-based chunking and is the same mechanism
behind the documented failure case in the evaluation report.

## Evaluation

5 test questions with ground-truth answers were run through the full pipeline. 4/5 were
accurate; 1 is a documented retrieval failure (the **Sorry!** card effect was split out
of the retrieved chunks by the 300-char window). Full report — including which chunks
were retrieved per question and a grounding control on an out-of-corpus question — is in
[evaluation.md](evaluation.md).

## Spec Reflection

The spec helped most on retrieval. The `retrieve-spec.md` field on handling the nested
result structure called out that `_collection.query()` returns lists nested one level
per query, so I needed to index `[0]` to get the actual results. Writing that down before
coding meant I pulled `results["documents"][0]` from the start instead of hitting the
`IndexError` that the technical notes flag as the most common bug in this milestone.

Where I diverged: the retrieve spec left the relevance threshold open — return all
`n_results`, or filter out weak matches. I went further than the spec by adding a
`MAX_DISTANCE = 0.9` cutoff in `generator.py`. I made that call after testing an
out-of-corpus question ("How many players can play Chess?") and deciding I'd rather the
system give an honest "not in the rules" than stretch a far-off chunk into an answer.
The spec didn't require it; the test results pushed me to add it.

## AI Usage

**Implementing the pipeline functions.** I gave the AI the design fields from
`retrieve-spec.md` and `generate-response-spec.md` — the grounding instruction, the
context format, and the message structure — rather than handing over the whole file. It
produced working `retrieve()` and `generate_response()` functions. I checked that the
grounding instruction landed word-for-word (AI tends to soften prompt text when it
generates code), removed the explanatory comments it added so the code reads as my own,
and added the `MAX_DISTANCE` filter myself.

**Reaching the 10-document minimum.** The starter shipped with 8 rulebooks, but the
project requires at least 10. I directed the AI to draft two more — Scrabble and Sorry! —
matching the format and tone of the existing files, then reviewed both against the actual
rules of each game before adding them to `docs/`. The Sorry! file is also what surfaced
the documented failure case, since its long card list is exactly the kind of structured
content the fixed-character chunker splits badly.

## Rule Books Included (10)

| Game | File |
|------|------|
| Catan | `docs/catan.txt` |
| Clue | `docs/clue.txt` |
| Codenames | `docs/codenames.txt` |
| Monopoly | `docs/monopoly.txt` |
| Pandemic | `docs/pandemic.txt` |
| Risk | `docs/risk.txt` |
| Scrabble | `docs/scrabble.txt` |
| Sorry! | `docs/sorry.txt` |
| Ticket to Ride | `docs/ticket_to_ride.txt` |
| Uno | `docs/uno.txt` |
