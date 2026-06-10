from groq import Groq
from config import GROQ_API_KEY, LLM_MODEL

_client = Groq(api_key=GROQ_API_KEY)

MAX_DISTANCE = 0.9

SYSTEM_PROMPT = (
    "You are RulesBot, a board game rules assistant. Answer the user's "
    "question using ONLY the rule text provided in the context below. "
    "If the answer is not contained in that text, say so explicitly — do "
    "not draw on outside knowledge or fill in gaps from what you already "
    "know about board games. "
    "Every answer must name the game it came from, e.g. \"According to the "
    "Catan rules, ...\". If the context contains rules from more than one "
    "game, make clear which game each part of your answer refers to. "
    "Keep answers concise and specific to what the rules actually say."
)

NOT_FOUND_MESSAGE = (
    "I couldn't find that in the loaded rule books, so I can't answer it "
    "reliably. Try rephrasing, or it may be a rule that isn't covered in "
    "the documents RulesBot has loaded."
)


def generate_response(query, retrieved_chunks):
    """Generate a grounded answer from retrieved rule chunks."""
    if not retrieved_chunks:
        return (
            "I couldn't find anything relevant in the loaded rule books. "
            "Try rephrasing your question — or check that your ingestion pipeline is working."
        )

    relevant = [c for c in retrieved_chunks if c["distance"] <= MAX_DISTANCE]
    if not relevant:
        return NOT_FOUND_MESSAGE

    context = "\n\n".join(
        f"[Source: {c['game']}]\n{c['text']}" for c in relevant
    )

    user_message = (
        f"Context (rule excerpts):\n{context}\n\n"
        f"Question: {query}"
    )

    response = _client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.2,
    )

    return response.choices[0].message.content
