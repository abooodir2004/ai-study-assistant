"""Recreate the sample documents in sample_data/.  Run: python scripts/make_samples.py

The text was written for this project, so it is free to share. The PDF deliberately has a
running header, page numbers and words broken across lines, so cleaning has work to do.
"""

import io
from pathlib import Path

import docx
import pymupdf
from pptx import Presentation

OUT = Path(__file__).resolve().parents[1] / "sample_data"
A4 = pymupdf.paper_rect("a4")
BODY = pymupdf.Rect(60, 80, A4.width - 60, A4.height - 70)
CSS = "body{font-family:sans-serif;font-size:11.5px;line-height:1.5} h1{font-size:19px}"

ML_PAGES = [
    """<h1>Chapter 1: What is machine learning?</h1>
<p>In ordinary programming, a person writes the rules and the computer follows them. In machine
learning, the computer is given examples and works out the rules itself. We call this process
training, and the result of training is called a model.</p>
<p>Consider spam filtering. Writing rules by hand is slow, because spammers change their wording
every week. A learning algorithm instead receives thousands of emails labelled "spam" or "not
spam" and finds the word patterns that separate them.</p>
<p>A feature is a measurable property of an example, such as the number of links in an email.
A label is the answer we want the model to predict. A dataset is a collection of examples.</p>
<p>The purpose of a model is to generalise: to perform well on examples it has<br>never seen be-<br>
fore. A model that only remembers its training examples has not learned anything useful.</p>""",
    """<h1>Chapter 2: Supervised and unsupervised learning</h1>
<p>In supervised learning every training example comes with a label. The model compares its
prediction with the correct answer and adjusts itself to reduce the error. There are two main
kinds. Classification predicts a category, such as the type of a tumour. Regression predicts a
number, such as the price of a house.</p>
<p>In unsupervised learning there are no labels. The algorithm looks for structure in the data by
itself. Clustering groups similar examples together, for instance customers with similar
habits. Dimensionality reduction compresses many features into a few while keeping most of the
information.</p>
<p>The key difference is therefore the presence of labels. Supervised learning answers the
question "what is the correct output for this input?". Unsupervised learning answers the question
"what patterns exist in this data?".</p>
<p>Labels are often expensive, because people must create them. This is why unsupervised methods
are attractive when large amounts of unlabelled data are avail-<br>able.</p>""",
    """<h1>Chapter 3: Linear regression and the loss function</h1>
<p>Linear regression predicts a number as a weighted sum of the features. With one feature the
model is:</p><p>ŷ = w·x + b</p>
<p>Here x is the input feature, w is the weight (the slope), b is the bias (the value when x is
zero) and ŷ is the prediction.</p>
<p>To train the model we need to measure how wrong it is. The mean squared error does this:</p>
<p>MSE = (1/n) Σ (yᵢ − ŷᵢ)²</p>
<p>Here n is the number of examples, yᵢ is the true value of example i and ŷᵢ is the predicted
value. Squaring makes every error positive and punishes large errors more than small ones.</p>
<p>Example: suppose the true values are 3 and 5 and the predictions are 2 and 7. The errors are 1
and −2, their squares are 1 and 4, and the mean squared error is (1 + 4) / 2 = 2.5.</p>""",
    """<h1>Chapter 4: Gradient descent</h1>
<p>Gradient descent finds good weights by taking many small steps downhill on the loss surface.
The gradient points in the direction in which the loss increases fastest, so we move in the
opposite direction:</p><p>w ← w − η · ∂L/∂w</p>
<p>Here w is a weight, L is the loss, ∂L/∂w is the gradient and η (eta) is the learning rate,
which controls the size of each step.</p>
<p>If the learning rate is too small, training is very slow. If it is too large, the steps jump
over the minimum and the loss may grow instead of shrinking.</p>
<p>Example: let w = 2, let the gradient be 4 and let η = 0.1. The new weight is
2 − 0.1 × 4 = 1.6.</p>
<p>Stochastic gradient descent estimates the gradient from a small random batch of examples. Each
step is less accurate but much cheaper, so training is usually faster over-<br>all.</p>""",
    """<h1>Chapter 5: Overfitting and regularisation</h1>
<p>Overfitting happens when a model learns the noise in the training data as well as the pattern.
The sign is a low error on the training data and a high error on new data. Underfitting is the
opposite problem: the model is too simple and performs badly on both.</p>
<p>We detect overfitting by splitting the data. The training set is used to fit the weights, the
validation set to choose settings, and the test set once, at the end, to estimate real
performance.</p>
<p>Common remedies are collecting more data, choosing a simpler model, stopping training early, and
regularisation. L2 regularisation adds a penalty for large weights to the loss:</p>
<p>L_total = L + λ Σ wⱼ²</p>
<p>Here λ (lambda) sets the strength of the penalty. A larger λ gives smaller weights and a
simpler model.</p>""",
]

METRICS_TYPED = """<h1>Evaluating a classifier</h1>
<p>A confusion matrix counts four outcomes: true positives (TP), false positives (FP), true
negatives (TN) and false negatives (FN).</p>
<p>Accuracy = (TP + TN) / (TP + TN + FP + FN)</p>
<p>Accuracy is misleading when one class is rare. If 1% of patients are ill, a model that always
answers "healthy" is 99% accurate and completely useless.</p>
<p>The next page is a scanned picture, included to demonstrate OCR.</p>"""
METRICS_SCANNED = """<h1>Precision and recall</h1>
<p>Precision asks: of everything the model flagged, how much was correct?</p>
<p>Precision = TP / (TP + FP)</p>
<p>Recall asks: of everything it should have found, how much did it find?</p>
<p>Recall = TP / (TP + FN)</p>
<p>Example: with 8 true positives, 2 false positives and 4 false negatives, precision is 0.80 and
recall is 0.67.</p>"""


def make_ml_pdf() -> None:
    with pymupdf.open() as pdf:
        for number, body in enumerate(ML_PAGES, start=1):
            page = pdf.new_page(width=A4.width, height=A4.height)
            page.insert_text((60, 45), "Machine Learning Foundations - Course Notes", fontsize=9)
            page.insert_htmlbox(BODY, body, css=CSS)
            page.insert_text((280, A4.height - 35), f"Page {number} of {len(ML_PAGES)}", fontsize=9)
        pdf.set_metadata({"title": "Machine Learning Foundations", "author": "AI Study Assistant"})
        pdf.subset_fonts()
        pdf.save(OUT / "Machine Learning Foundations.pdf", garbage=4, deflate=True)


def make_scanned_pdf() -> None:
    with pymupdf.open() as source, pymupdf.open() as pdf:
        source.new_page().insert_htmlbox(BODY, METRICS_SCANNED, css=CSS.replace("11.5", "14"))
        picture = source[0].get_pixmap(dpi=150, colorspace=pymupdf.csGRAY).tobytes("png")
        pdf.new_page(width=A4.width, height=A4.height).insert_htmlbox(BODY, METRICS_TYPED, css=CSS)
        pdf.new_page(width=A4.width, height=A4.height).insert_image(A4, stream=picture)
        pdf.set_metadata({"title": "Evaluation Metrics Handout", "author": "AI Study Assistant"})
        pdf.subset_fonts()
        pdf.save(OUT / "Evaluation Metrics (partly scanned).pdf", garbage=4, deflate=True)


def make_docx() -> None:
    document = docx.Document()
    document.core_properties.title = "Neural Networks Study Notes"
    document.core_properties.author = "AI Study Assistant"
    document.add_heading("The artificial neuron", 1)
    document.add_paragraph(
        "A neuron multiplies each input by a weight, adds the results together with a bias and "
        "passes the sum through an activation function: a = f(w₁x₁ + w₂x₂ + ... + b)."
    )
    document.add_paragraph(
        "Without an activation function, stacking layers would be pointless, because a chain of "
        "linear functions is itself just one linear function."
    )
    document.add_heading("Activation functions", 1)
    document.add_paragraph("The table compares three common choices.")
    rows = [
        ("Function", "Formula", "Typical use"),
        ("ReLU", "max(0, x)", "Hidden layers"),
        ("Sigmoid", "1 / (1 + e⁻ˣ)", "Probability of one class"),
        ("Softmax", "eˣⁱ / Σ eˣʲ", "Probabilities over many classes"),
    ]
    table = document.add_table(rows=0, cols=3)
    for row in rows:
        for cell, text in zip(table.add_row().cells, row, strict=True):
            cell.text = text
    document.add_heading("Backpropagation", 1)
    document.add_paragraph(
        "Backpropagation computes how much each weight contributed to the error. It applies the "
        "chain rule from the last layer back to the first and reuses intermediate results, so all "
        "gradients cost roughly as much as one or two forward passes."
    )
    document.save(OUT / "Neural Networks Study Notes.docx")


def make_pptx() -> None:
    deck = Presentation()
    deck.core_properties.title = "Transformers and Attention"
    deck.core_properties.author = "AI Study Assistant"
    slides = [
        ("Why transformers?", "Older networks read text one word at a time\nTransformers look at "
         "all words in parallel\nThis makes training on large datasets practical", ""),
        ("Tokens and embeddings", "Text is split into tokens: words or pieces of words\nEach token "
         "becomes a vector called an embedding\nSimilar meanings get nearby vectors",
         "Mention that one token is about four characters of English on average."),
        ("Self-attention", "Each token builds a query, a key and a value\nAttention(Q, K, V) = "
         "softmax(QKᵀ / √dₖ) V\nThe scores decide how much each token looks at the others",
         "Dividing by √dₖ keeps the scores from growing too large for softmax."),
        ("From transformer to assistant", "A language model predicts the next token\nThe context "
         "window limits how much text it can read\nRetrieval supplies relevant text to that window",
         ""),
    ]  # fmt: skip
    for title, body, notes in slides:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    buffer = io.BytesIO()
    deck.save(buffer)
    (OUT / "Transformers and Attention.pptx").write_bytes(buffer.getvalue())


GLOSSARY = """# Vectors

A vector is an ordered list of numbers, for example a = [1, 2, 2]. In AI, a vector usually
represents a piece of data as a point in space.

The length (norm) of a vector is the square root of the sum of its squared entries. For
a = [1, 2, 2] it is √(1 + 4 + 4) = 3.

# Dot product

The dot product multiplies matching entries and adds the results: a·b = Σ aᵢbᵢ. For [1, 2] and
[3, 4] it is 1×3 + 2×4 = 11.

# Cosine similarity

Cosine similarity compares the direction of two vectors and ignores their length:
cos(θ) = (a·b) / (‖a‖ ‖b‖). A value of 1 means the same direction, 0 means unrelated and -1 means
opposite. Semantic search uses it to compare the meaning of two pieces of text.
"""

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    make_ml_pdf()
    make_scanned_pdf()
    make_docx()
    make_pptx()
    (OUT / "Linear Algebra Glossary.txt").write_text(GLOSSARY, encoding="utf-8", newline="\n")
    for file in sorted(OUT.iterdir()):
        print(f"{file.stat().st_size / 1024:7.1f} KB  {file.name}")
