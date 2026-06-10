# RulesBot — Planning Doc

Design decisions for the RulesBot RAG pipeline, written before and refined during
implementation. Pairs with [domain-knowledge.md](domain-knowledge.md) and
[technical.md](technical.md).

---

## Domain

**Domain:** Board game rules Q&A.

Board game rulebooks are written for *reference*, not for answering one specific
question mid-game. To settle "can I build a settlement next to an existing city?"
you skim several pages — if you find it at all. This knowledge is technically
public but practically hard to use: it's buried in dense PDFs, scattered across
sections, and phrased for completeness rather than for the question you actually
have at 11pm on game night. RulesBot makes rulebooks *queryable* — plain-language
question in, specific cited answer out.

**Core constraint:** answers must be grounded in the loaded rulebooks, not in what
the model already "knows." A confident wrong answer is worse than no answer,
because users learn to trust the bot — which is exactly when a wrong answer does
the most damage.

---

## Documents

10 rulebooks, one `.txt` file per game in [docs/](docs/). The game name is derived
from the filename and stored as chunk metadata so every answer can cite its source.

| File | Game | Why included (coverage) |
|------|------|-------------------------|
| `catan.txt` | Catan | Robber/roll-7, resource trading, settlement placement |
| `monopoly.txt` | Monopoly | Jail rules, property trading, Go |
| `pandemic.txt` | Pandemic | Cooperative play, outbreak/loss conditions |
| `risk.txt` | Risk | Territory control, combat dice |
| `clue.txt` | Clue | Deduction, suggestions/accusations |
| `codenames.txt` | Codenames | One-word spymaster clues, team guessing |
| `ticket_to_ride.txt` | Ticket to Ride | Routes, train cards, destination tickets |
| `uno.txt` | Uno | Action cards, calling "Uno", scoring |
| `scrabble.txt` | Scrabble | Tile values, premium squares, 50-pt bingo bonus |
| `sorry.txt` | Sorry! | Card-driven movement, slides, safety zones, bumping |

These were chosen so the corpus answers a *range* of questions (setup, scoring,
movement, win conditions, edge-case rules) rather than ten variations of one
thing. The mix of mechanics also makes wrong-game retrieval visible during eval.

---

## Architecture

Five-stage RAG pipeline. Each stage maps to one file.

```
User query
    │
    ▼
[1] Document Ingestion   load_documents()  — read .txt files from docs/, derive
    ingest.py                                game name from filename
    │
    ▼
[2] Chunking             chunk_document()  — 300-char sliding window, 50 overlap
    ingest.py
    │
    ▼
[3] Embedding + Vector   embed_and_store() — all-MiniLM-L6-v2 (384-dim) →
    Store  retriever.py                      ChromaDB persistent, cosine distance
    │
    ▼
[4] Retrieval            retrieve()        — embed query, return top-3 chunks
    retriever.py                             by cosine distance
    │
    ▼
[5] Generation           generate_response() — Groq llama-3.3-70b, grounded +
    generator.py                               cited answer from retrieved text
    │
    ▼
   Gradio chat UI (app.py)
```

---

## Chunking Strategy

**Chunk size:** 300 characters
**Overlap:** 50 characters
**Min length:** 50 characters (shorter fragments discarded as noise)
**Method:** character-based sliding window (`chunk_size - overlap` = 250-char stride)

**Why this strategy fits rulebook text:** rulebooks are *semantically dense* — a
single rule is usually 1–3 sentences. 300 chars is long enough to hold one
complete, self-contained rule but short enough that retrieval returns a targeted
passage instead of a whole section covering setup + trading + building at once.
The 50-char overlap means a rule that straddles a boundary still survives intact
in at least one chunk, at the cost of a slightly larger DB.

**Known limitation (confirmed in testing):** character splitting ignores
sentence/paragraph boundaries, so a chunk can start mid-sentence and a long list
can be split across chunks. This caused our documented failure case — see the
evaluation report. A sentence- or paragraph-aware splitter would handle this
better at the cost of more complexity.

---

## Retrieval Approach

**Embedding model:** `all-MiniLM-L6-v2` via sentence-transformers (local, 384-dim,
no API key, no rate limits). **Vector store:** ChromaDB persistent, cosine
distance. **top-k:** `N_RESULTS = 3`.

**Why top-3:** enough chunks to contain the answer for most single-rule questions
without flooding the model with loosely-related context that drags the answer
off-track. Generation filters chunks with cosine distance > 0.9 so a query that
matches nothing well produces an honest "not in the rules" rather than a stretch.

After implementing retrieval, these test queries returned:

| Query | Top result game | Distance | Does it make sense? |
|-------|----------------|----------|---------------------|
| "What happens when you roll a 7 in Catan?" | Catan | 0.46 | Yes — robber/discard rule |
| "How do you get out of Jail in Monopoly?" | Monopoly | 0.37 | Yes — pay $50 / doubles / card |
| "What is the 50-point bonus in Scrabble?" | Scrabble | 0.26 | Yes — directly on point |

**Anything surprising?** For "roll a 7 in Catan" the third retrieved chunk was a
*Scrabble* passing rule (distance 0.59) — semantically unrelated but pulled in to
fill top-3. The grounding prompt held: the model ignored it and answered only from
the two Catan chunks. This is the value of grounding + citation working together.

---

## Response Quality

| Query | Answer accurate? | Properly grounded? | Cited the right game? |
|-------|-----------------|-------------------|----------------------|
| "How do you get out of Jail in Monopoly?" | Yes | Yes | Yes — Monopoly |
| "What happens when you run out of disease cubes in Pandemic?" | Yes | Yes | Yes — Pandemic |
| "How many players can play Chess?" (not in corpus) | Correctly declined | Yes | N/A — said no Chess info |

**What would you change about the prompt to improve grounding?** The current prompt
*prohibits* a behavior ("do not draw on outside knowledge or fill in gaps") rather
than describing a desired one, which is why the Chess query was declined instead of
answered from training data. It already works well; the next improvement is on the
*retrieval* side, not the prompt — see Anticipated Challenges.

---

## Evaluation Plan

Five test questions with verifiable ground-truth answers (full results in
[evaluation.md](evaluation.md)):

1. **Catan, roll a 7** → no resources produced; players with >7 cards discard half;
   roller moves the robber and steals a card.
2. **Monopoly, leaving Jail** → pay $50, use a Get Out of Jail Free card, or roll
   doubles within three turns.
3. **Scrabble, 50-point bonus** → using all 7 tiles in one turn ("bingo").
4. **Sorry!, the Sorry! card** → move a pawn from Start onto an opponent's pawn and
   bump it home. *(documented failure case — retrieval missed the chunk.)*
5. **Pandemic, out of disease cubes** → immediate loss when a cube must be placed
   and none remain.

Each answer is specific and checkable against the source text — no subjective
"which game is best" questions.

---

## Anticipated Challenges

- **Wrong-game / fragmentary retrieval.** Chunks too small to carry game-specific
  signal can surface the wrong game. Mitigated by 300-char chunks + source-labeled
  context, but still possible for generic questions.
- **List items split across chunks.** Confirmed in the Sorry! failure case: the
  card-effect list was split so the relevant item fell outside top-3. Fixes:
  larger chunks, higher top-k, or paragraph-aware chunking.
- **Generation vs. retrieval failures.** A wrong answer can come from bad chunks
  (retrieval) or good chunks the model ignored (generation). Citations make these
  distinguishable — we check *which chunks were retrieved* before blaming the prompt.
- **Ambiguous queries.** "How do you win?" is genuinely similar to every game's
  victory conditions and returns multiple games. This is correct behavior, not a bug.

---

## AI Tool Plan

AI tools (Claude) were used to: reason through the chunking/retrieval design
trade-offs, draft the grounding system prompt (then verified the prohibition
landed *verbatim* rather than being softened), and generate the two added
rulebooks (Scrabble, Sorry!) in the corpus style. The `retrieve()` and
`generate_response()` implementations were generated from the spec fields in
[specs/](specs/) — not by handing over the whole file — and reviewed line by line.
AI was **not** used to write this planning doc's decisions for me; the design
choices and the failure-case analysis are based on the actual pipeline output.
