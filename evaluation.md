# RulesBot — Evaluation Report

Five test questions with ground-truth answers, run through the full pipeline
(retrieve → generate). For each: the question, the correct answer, what RulesBot
returned, which chunks were retrieved, and a verdict (accurate / partially
accurate / inaccurate). The corpus is the 10 rulebooks in [docs/](docs/);
retrieval returns top-3 chunks by cosine distance (lower = more similar).

**Summary:** 4 / 5 accurate, 1 documented failure (Q4). Plus an out-of-corpus
control showing the system correctly declines when the answer isn't loaded.

---

## Q1 — Catan: rolling a 7

**Question:** What happens when you roll a 7 in Catan?

**Ground truth:** No hex produces resources. Every player holding more than 7
resource cards discards half (rounded down). The roller moves the robber to any
hex and steals one resource card from a player adjacent to it.

**Retrieved chunks:**
| # | Game | Distance | Snippet |
|---|------|----------|---------|
| 1 | Catan | 0.461 | "…that hex produces no resources that turn, regardless of the number…" |
| 2 | Catan | 0.524 | "CATAN — OFFICIAL RULES SUMMARY … Catan is a strategy board game…" |
| 3 | Scrabble | 0.592 | "…PASSING — A player may…" *(irrelevant filler to fill top-3)* |

**RulesBot returned:** "According to the Catan rules, when a 7 is rolled, no
resources are produced. Every player with more than 7 resource cards in hand must
discard half (rounded down). The player who rolled moves the robber to any terrain
hex and steals one resource."

**Verdict: ✅ Accurate.** Grounded and cited to Catan. Note the irrelevant Scrabble
chunk in slot 3 — the grounding prompt held and the model ignored it.

---

## Q2 — Monopoly: leaving Jail

**Question:** How do you get out of Jail in Monopoly?

**Ground truth:** Pay a $50 fine, use a Get Out of Jail Free card, or roll doubles —
within three turns. After three turns without doubles, you must pay the $50.

**Retrieved chunks:**
| # | Game | Distance | Snippet |
|---|------|----------|---------|
| 1 | Monopoly | 0.367 | "…When sent to Jail, move directly to Jail — do not pass Go…" |
| 2 | Monopoly | 0.437 | "…If you land directly on Go…" |
| 3 | Monopoly | 0.453 | "…If you have not rolled doubles after three turns, pay the $50 fine…" |

**RulesBot returned:** "According to the Monopoly rules, to get out of Jail, you
can: pay a $50 fine before rolling on any of your next three turns, use a Get Out
of Jail Free card, or roll doubles on any of your three turns in Jail."

**Verdict: ✅ Accurate.** All three exit methods correct, grounded, cited to Monopoly.

---

## Q3 — Scrabble: the 50-point bonus

**Question:** What is the 50-point bonus in Scrabble?

**Ground truth:** Using all 7 tiles in a single turn (a "bingo") earns 50 points on
top of the word's normal score, added after premium squares are counted.

**Retrieved chunks:**
| # | Game | Distance | Snippet |
|---|------|----------|---------|
| 1 | Scrabble | 0.260 | "…THE 50-POINT BONUS (BINGO) — If a player…" |
| 2 | Scrabble | 0.400 | "SCRABBLE — OFFICIAL RULES SUMMARY … a word game for…" |
| 3 | Scrabble | 0.449 | "…apply any word premiums. If a play forms more than one word…" |

**RulesBot returned:** "According to the Scrabble rules, the 50-point bonus is
awarded when a player uses all 7 of their tiles in a single turn, and it is added
to the word's normal score after all premium squares are counted."

**Verdict: ✅ Accurate.** Lowest distance of any query (0.26) — the question reused
the exact heading, so retrieval was a near-direct hit.

---

## Q4 — Sorry!: the Sorry! card  ⚠️ FAILURE CASE

**Question:** What does drawing a Sorry! card let you do?

**Ground truth (present in `docs/sorry.txt`):** Take one pawn from your Start,
place it on any space occupied by an opponent's pawn, and send that opponent's pawn
back to its own Start.

**Retrieved chunks:**
| # | Game | Distance | Snippet |
|---|------|----------|---------|
| 1 | Sorry | 0.451 | "…THE CARDS — On your turn, draw the top…" *(intro, not the Sorry! card)* |
| 2 | Sorry | 0.464 | "…and cannot draw a 1 or 2, your turn is forfeited. MUST MOVE IF…" |
| 3 | Sorry | 0.480 | "SORRY — OFFICIAL RULES SUMMARY … Sorry! is a board game for 2–…" |

**RulesBot returned:** "According to the Sorry rules, the text does not specify what
drawing a 'Sorry' card lets you do. The provided rules only mention numbered cards
and special cards, but do not describe the effect of a 'Sorry' card."

**Verdict: ❌ Inaccurate (retrieval failure, not generation).**

**Why it happened:** The answer *is* in the corpus, but the card list in
`sorry.txt` is long, and the 300-character sliding window split it so the line
describing the **Sorry!** card landed in a chunk that scored *below* the top-3 by
cosine distance. All three retrieved chunks came from the right game (Sorry!) but
were the *intro/setup* portions of the card section, not the specific card effect.

Crucially, this is a **retrieval** failure, not a **generation** failure: the model
behaved exactly as designed — given chunks that didn't contain the answer, it said
so honestly instead of inventing the effect from training data (which it almost
certainly "knows"). The citation made the failure diagnosable: we can see the right
game was retrieved but the wrong passage.

**How to fix it:**
- Increase `N_RESULTS` (top-k) so the correct chunk is more likely to be included.
- Increase chunk size, or switch to paragraph/sentence-aware chunking so an
  individual card's full description isn't split off from its label.
- This is the concrete trade-off named in [planning.md](planning.md): small chunks
  give targeted retrieval but can fragment list-structured rules.

---

## Q5 — Pandemic: running out of disease cubes

**Question:** What happens when you run out of disease cubes in Pandemic?

**Ground truth:** If a disease cube of some color must be placed and none of that
color remain, the players lose immediately (a loss condition).

**Retrieved chunks:**
| # | Game | Distance | Snippet |
|---|------|----------|---------|
| 1 | Pandemic | 0.373 | "…if: the outbreak marker reaches 8, any color of disease cubes r[uns out]…" |
| 2 | Pandemic | 0.454 | "…chain outbreaks occur, but each city can only outbreak once per chain." |
| 3 | Pandemic | 0.468 | "PANDEMIC — OFFICIAL RULES SUMMARY … a cooperative…" |

**RulesBot returned:** "According to the Pandemic rules, if any color of disease
cubes runs out when a cube must be placed, the players lose immediately."

**Verdict: ✅ Accurate.** Grounded, cited, correctly identifies the loss condition.

---

## Control — out-of-corpus question

**Question:** How many players can play Chess? *(Chess is not in the corpus.)*

**RulesBot returned:** "There is no information about Chess in the provided rule
excerpts. The excerpts are from the games Sorry and Scrabble."

**Verdict: ✅ Correct behavior.** Even though loosely-related chunks (distance ~0.54)
were retrieved to fill top-3, the grounding prompt prevented a hallucinated answer.
This is the most important defensive property of the system: it refuses rather than
invents.

---

## Takeaways

1. **Grounding works.** Across Q1, Q5, and the Chess control, the model ignored
   irrelevant/wrong-game chunks and refused out-of-corpus questions — the system
   never invented an answer.
2. **The weakest link is retrieval, not generation.** The one failure (Q4) was a
   chunk that never made it into context. Citations made this *diagnosable* — we
   could see the right game but the wrong passage was retrieved.
3. **Chunk granularity is the lever.** The same 300-char window that made Q3 a
   near-perfect hit caused Q4's miss by splitting a structured list. The next
   iteration should test a larger chunk size or paragraph-aware chunking against
   this exact question set (see the Chunking Strategy Comparison stretch goal).
