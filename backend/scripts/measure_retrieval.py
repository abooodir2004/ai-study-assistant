"""Measure how chunk settings change retrieval, on the sample documents.

Run from the backend folder:  python -m scripts.measure_retrieval

Each question below has a known right page. "Found first" is the share of questions whose
best passage comes from that page; "in top 3" allows three attempts. This is a small test on
short documents: it is good for spotting bad settings, not for proving fine differences.
"""

from app.api.system import SAMPLE_DIR
from app.core.config import get_settings
from app.services.cleaning import clean_pages
from app.services.extraction import extract
from app.services.preferences import ChunkingPreferences, RetrievalPreferences
from app.services.rag.chunking import chunk_pages
from app.services.rag.embeddings import MiniLmEmbedder

ML = "Machine Learning Foundations"
NN = "Neural Networks Study Notes"
TR = "Transformers and Attention"
LA = "Linear Algebra Glossary"
EV = "Evaluation Metrics (partly scanned)"

QUESTIONS = [
    ("What is machine learning?", ML, 1),
    ("How does a spam filter learn?", ML, 1),
    ("What does it mean for a model to generalise?", ML, 1),
    ("What is the difference between supervised and unsupervised learning?", ML, 2),
    ("Give an example of clustering", ML, 2),
    ("Why are labels expensive?", ML, 2),
    ("How do you calculate the mean squared error?", ML, 3),
    ("What do w and b mean in linear regression?", ML, 3),
    ("What happens if the learning rate is too large?", ML, 4),
    ("How does a model find good weights step by step?", ML, 4),
    ("Why does my model do well in training but badly on new data?", ML, 5),
    ("What is the validation set for?", ML, 5),
    ("How does L2 regularisation work?", ML, 5),
    ("Why does a neuron need an activation function?", NN, 1),
    ("When should I use softmax or sigmoid?", NN, 2),
    ("How are the gradients of all layers computed?", NN, 3),
    ("Why are transformers faster to train than older networks?", TR, 1),
    ("What is a token?", TR, 2),
    ("What are query, key and value?", TR, 3),
    ("What limits how much text a language model can read?", TR, 4),
    ("How long is a vector?", LA, 1),
    ("How do I multiply two vectors to get one number?", LA, 2),
    ("How can the meaning of two texts be compared?", LA, 3),
    ("Why can accuracy be misleading?", EV, 1),
    ("What is a confusion matrix?", EV, 1),
]
NOT_IN_THE_DOCUMENTS = [
    "What is the capital of France?",
    "How do I bake sourdough bread?",
    "Who won the football world cup?",
    "What causes inflation in an economy?",
    "How does photosynthesis work?",
    "What is a convolutional neural network?",
    "Which optimiser is better, Adam or RMSprop?",
    "How do I install Python on Windows?",
]
SETTINGS = [
    ("sentence", 40, 0),
    ("sentence", 80, 20),
    ("sentence", 120, 30),
    ("sentence", 200, 0),
    ("sentence", 200, 40),
    ("sentence", 250, 50),
    ("fixed", 40, 0),
    ("fixed", 80, 20),
    ("fixed", 200, 40),
]


def main() -> None:
    settings = get_settings()
    embedder = MiniLmEmbedder(settings.resolved_model_dir)
    documents = {}
    for path in sorted(SAMPLE_DIR.iterdir()):
        extracted = extract(path, path.suffix[1:], settings)
        texts, _ = clean_pages([p.text for p in extracted.pages], path.suffix == ".pdf")
        documents[path.stem] = list(enumerate(texts, start=1))

    asked = embedder.embed([q for q, _, _ in QUESTIONS])
    unanswerable = embedder.embed(NOT_IN_THE_DOCUMENTS)
    default = ChunkingPreferences()

    print("strategy  size overlap | chunks  found first  in top 3 | tokens in 5 passages")
    for strategy, size, overlap in SETTINGS:
        options = ChunkingPreferences(strategy=strategy, chunk_size=size, chunk_overlap=overlap)
        chunks = [
            (name, chunk)
            for name, pages in documents.items()
            for chunk in chunk_pages(pages, options, embedder.token_spans)
        ]
        vectors = embedder.embed([chunk.text for _, chunk in chunks])
        scores = asked @ vectors.T
        first = top3 = tokens = 0
        for row, (_, name, page) in zip(scores, QUESTIONS, strict=True):
            best = [chunks[i] for i in (-row).argsort()[:5]]
            right = [n == name and c.page_number == page for n, c in best]
            first += right[0]
            top3 += any(right[:3])
            tokens += sum(c.token_count for _, c in best)
        total = len(QUESTIONS)
        print(
            f"{strategy:9} {size:4} {overlap:7} | {len(chunks):6}  {first / total:11.0%}  "
            f"{top3 / total:8.0%} | {tokens / total:.0f}"
        )
        if options == default:
            report = (scores.max(axis=1), (unanswerable @ vectors.T).max(axis=1))

    answerable, other = report
    print(f"\nBest similarity per question, default settings ({default})")
    for title, names, values in (
        ("The answer is in the documents", [q for q, _, _ in QUESTIONS], answerable),
        ("The answer is not there", NOT_IN_THE_DOCUMENTS, other),
    ):
        print(f"  {title}:")
        for value, question in sorted(zip(values, names, strict=True)):
            print(f"    {value:.2f}  {question}")
    limit = RetrievalPreferences().min_score
    print(
        f"\nMinimum similarity {limit}: {(answerable >= limit).sum()} of {len(answerable)} "
        f"answerable questions pass, {(other < limit).sum()} of {len(other)} others are stopped."
    )


if __name__ == "__main__":
    main()
