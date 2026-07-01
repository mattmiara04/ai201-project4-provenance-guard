# ai201-project4-provenance-guard# 

## Provenance Guard

Provenance Guard is a Flask backend system for classifying submitted creative writing as likely AI-generated, likely human-written, or uncertain. The goal is not to prove authorship perfectly. The goal is to provide transparent attribution context, show confidence honestly, and give creators a way to appeal classifications they believe are wrong.

## Project Features

* `POST /submit` endpoint for text attribution analysis
* Multi-signal detection pipeline using:

  * Groq LLM classification
  * Stylometric heuristic analysis
* Confidence scoring with uncertainty
* Three reader-facing transparency label variants
* `POST /appeal` endpoint for creator disputes
* `GET /log` endpoint for structured audit log visibility
* Rate limiting with Flask-Limiter
* Structured JSON audit logging

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/mattmiara04/ai201-project4-provenance-guard.git
cd ai201-project4-provenance-guard
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create a `.env` file

Create a `.env` file in the repo root:

```env
GROQ_API_KEY=your_groq_key_here
```

The `.env` file is ignored by Git and should not be committed.

### 5. Run the app

```bash
python app.py
```

The app runs locally at:

```text
http://127.0.0.1:5000
```

---

## API Endpoints

### Home Route

```http
GET /
```

Example response:

```json
{
  "endpoints": {
    "appeal": "POST /appeal",
    "log": "GET /log",
    "submit": "POST /submit"
  },
  "message": "Provenance Guard API is running."
}
```

---

## Submission Endpoint

```http
POST /submit
```

Expected request:

```json
{
  "text": "Text to analyze goes here.",
  "creator_id": "test-user-1"
}
```

The endpoint returns:

* `content_id`
* `creator_id`
* `attribution`
* `confidence`
* `label`
* individual signal scores
* `status`

---

## Detection Signals

The system uses two distinct detection signals.

### Signal 1: Groq LLM Classifier

The first signal asks a Groq-hosted language model to evaluate whether the submitted text appears AI-generated or human-written. It returns an AI-likelihood score between `0.0` and `1.0`.

What it captures:

* Generic polished wording
* Broad claims without personal detail
* Balanced paragraph structure
* Neutral essay-like tone
* Common AI-style transitions such as “it is important to note” and “furthermore”

What it misses:

* Polished human writing may be mistaken for AI writing.
* AI writing that has been heavily edited by a human may score lower.
* The model’s reasoning is less transparent than a hand-written rule.

### Signal 2: Stylometric Heuristics

The second signal uses Python calculations to analyze structural writing patterns.

It measures:

* Average sentence length
* Sentence length variation
* Type-token ratio, meaning vocabulary variety
* Punctuation density
* Repetition ratio

What it captures:

* Writing that is unusually uniform
* Repetitive or formulaic structure
* Low vocabulary variety
* Balanced sentence patterns

What it misses:

* Short submissions may not provide enough data.
* Poetry or stylized writing may be misread as unusual or suspicious.
* Some human writing is naturally repetitive.
* Some AI writing becomes more varied after editing.

---

## Confidence Scoring

Each signal returns a score from `0.0` to `1.0`, where higher means more likely AI-generated.

The final score uses this formula:

```text
final_score = (llm_score * 0.65) + (stylometric_score * 0.35)
```

I weighted the LLM signal more heavily because it can judge the full meaning and style of the text. The stylometric score still matters because it provides a separate structural signal that does not depend on the LLM.

### Thresholds

| Final Score Range | Attribution    |
| ----------------- | -------------- |
| `0.75 - 1.00`     | `likely_ai`    |
| `0.36 - 0.74`     | `uncertain`    |
| `0.00 - 0.35`     | `likely_human` |

The uncertain range is intentionally wide. A false positive, meaning labeling human writing as AI-generated, can be harmful to a creator. The system should only show a high-confidence AI label when the combined score is strong.

---

## Transparency Label Variants

The system returns plain-language labels instead of only returning raw scores.

| Attribution    | Exact Label Text                                                                                                                                                                              |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `likely_ai`    | `"AI use likely: This text shows strong signs of AI generation. This label is based on multiple automated signals and may be appealed by the creator."`                                       |
| `uncertain`    | `"Origin uncertain: This text has mixed signals, so the system cannot confidently determine whether it was AI-generated or human-written. Readers should not treat this as proof of AI use."` |
| `likely_human` | `"Human writing likely: This text does not show strong signs of AI generation. This label is based on automated signals and is not a guarantee of authorship."`                               |

These labels avoid saying the system has proven authorship. The wording uses “likely” and clearly communicates uncertainty.

---

## Example Submission Results

### Example 1: Likely Human

Input text:

```text
ok so i finally tried that new ramen place downtown and honestly? underwhelming. the broth was fine but they put WAY too much sodium in it and i was thirsty for like three hours after. my friend got the spicy version and said it was better. probably won't go back unless someone drags me there
```

Output:

```json
{
  "attribution": "likely_human",
  "confidence": 0.18,
  "content_id": "746ee1f3-bace-4cae-afac-1de087cb6d60",
  "creator_id": "test-user-2",
  "label": "Human writing likely: This text does not show strong signs of AI generation. This label is based on automated signals and is not a guarantee of authorship.",
  "signals": {
    "llm_score": 0.05,
    "stylometric_score": 0.41
  },
  "status": "classified"
}
```

### Example 2: Uncertain

Input text:

```text
Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment.
```

Output:

```json
{
  "attribution": "uncertain",
  "confidence": 0.7,
  "content_id": "6fabbcf0-4e2d-4dcd-9192-b1717fbb88be",
  "creator_id": "test-user-1",
  "label": "Origin uncertain: This text has mixed signals, so the system cannot confidently determine whether it was AI-generated or human-written. Readers should not treat this as proof of AI use.",
  "signals": {
    "llm_score": 0.82,
    "stylometric_score": 0.49
  },
  "status": "classified"
}
```

### Example 3: Likely AI

Input text:

```text
In conclusion, artificial intelligence represents a transformative and multifaceted innovation that continues to reshape the modern digital landscape. It is important to note that organizations must leverage emerging technologies in a responsible, ethical, and forward-thinking manner. Furthermore, stakeholders across industries should collaborate to ensure transparency, accountability, scalability, and sustainable implementation. Ultimately, the responsible adoption of artificial intelligence will empower society, enhance productivity, streamline workflows, and unlock unprecedented opportunities for future growth.
```

Output:

```json
{
  "attribution": "likely_ai",
  "confidence": 0.81,
  "content_id": "ef3ca3ef-2f59-461f-b810-3eef4d9ac559",
  "creator_id": "test-user-3",
  "label": "AI use likely: This text shows strong signs of AI generation. This label is based on multiple automated signals and may be appealed by the creator.",
  "signals": {
    "llm_score": 0.92,
    "stylometric_score": 0.6
  },
  "status": "classified"
}
```

These examples show that the scoring system produces meaningfully different confidence scores across human-like, uncertain, and AI-like text.

---

## Appeals Workflow

Creators can appeal a classification by sending the original `content_id` and their reasoning.

```http
POST /appeal
```

Example request:

```json
{
  "content_id": "ef3ca3ef-2f59-461f-b810-3eef4d9ac559",
  "creator_reasoning": "I wrote this myself and can provide drafts, notes, and revision history showing my process."
}
```

Example response:

```json
{
  "content_id": "ef3ca3ef-2f59-461f-b810-3eef4d9ac559",
  "message": "Appeal received. This content has been marked for human review.",
  "status": "under_review"
}
```

The appeal does not automatically reclassify the content. Instead, the status changes to `under_review`, and the creator’s reasoning is stored in the audit log for a human reviewer.

---

## Audit Log

The audit log is structured JSON. It records classification decisions and appeals.

The log includes:

* Timestamp
* Content ID
* Creator ID
* Attribution result
* Confidence score
* LLM score
* Stylometric score
* Label text
* Status
* Appeal reasoning when applicable

Example appeal log entry:

```json
{
  "appeal_reasoning": "I wrote this myself and can provide drafts, notes, and revision history showing my process.",
  "content_id": "ef3ca3ef-2f59-461f-b810-3eef4d9ac559",
  "creator_id": "test-user-3",
  "original_attribution": "likely_ai",
  "original_confidence": 0.81,
  "original_label": "AI use likely: This text shows strong signs of AI generation. This label is based on multiple automated signals and may be appealed by the creator.",
  "original_llm_score": 0.92,
  "original_stylometric_score": 0.6,
  "status": "under_review",
  "timestamp": "2026-07-01T00:23:25.532379+00:00"
}
```

During testing, the audit log contained 5 entries, including multiple submissions and one appeal.

---

## Rate Limiting

The `POST /submit` endpoint uses Flask-Limiter.

Chosen limits:

```text
10 submissions per minute
100 submissions per day
```

Reasoning:

A normal writer might test a few pieces of writing while drafting or editing, but they should not need to submit dozens of times per minute. The limit of 10 submissions per minute allows normal usage while blocking automated spam or abuse. The daily limit of 100 submissions gives a real user room to work while still limiting excessive use from one client.

Rate limit test result:

```text
1 : 200
2 : 200
3 : 200
4 : 200
5 : 200
6 : 200
7 : 200
8 : 200
9 : 200
10 : 200
11 : 429
12 : 429
```

The `429` responses show that the rate limit triggers after the allowed number of requests.

---

## Known Limitations

### Formal human writing may be misclassified

A polished student essay, professional article, or formal explanation may look AI-like because it can contain neutral tone, balanced sentence structure, and broad phrasing. This is why the project uses a wide uncertain range and avoids labeling mid-range scores as definitely AI-generated.

### Poetry and stylized writing may confuse the stylometric signal

Poetry, lyrics, and creative experimental writing often use repetition, short lines, unusual punctuation, or intentionally simple vocabulary. The stylometric signal may score those patterns incorrectly because it only measures structure, not artistic intent.

### Short text is difficult to classify

A one-sentence submission does not provide enough information for reliable sentence variation, vocabulary variety, or repetition analysis. The system handles very short text conservatively, but the result may still be weak.

### AI text edited by a human can become uncertain

If a user generates AI text and heavily edits it, the final text may contain more human-like variation. The two signals may disagree, which can push the final score into the uncertain range.

---

## Spec Reflection

The planning document helped guide the implementation by forcing the system to define thresholds before coding. That made the confidence labels easier to implement because the code already had clear score ranges for `likely_ai`, `uncertain`, and `likely_human`.

One way the implementation diverged from the original plan was the Groq prompt. The first version returned scores that were too low for generic AI-style writing. I revised the prompt to define score ranges more clearly and list examples of wording that should increase or decrease the AI-likelihood score. After that revision, the system produced more meaningful differences between human-like, uncertain, and AI-like submissions.

---

## AI Usage

### Instance 1: Planning and architecture

I used AI assistance to help draft the system plan before implementation. I directed the AI to turn the assignment requirements into a project architecture with a submission flow, appeal flow, detection signals, confidence scoring thresholds, and an audit log plan.

What I revised:

I kept the uncertain range intentionally wide because I wanted the system to avoid false positives. I also adjusted the transparency label wording so it would not sound like the system was proving authorship.

### Instance 2: Backend implementation

I used AI assistance to generate the initial Flask backend structure, including the `/submit`, `/appeal`, and `/log` endpoints. I also used AI assistance to create the first versions of the detection, scoring, and audit logging functions.

What I revised:

I changed the Groq model to `llama-3.3-70b-versatile` and revised the prompt after testing showed the first AI-style sample scored too low. I also checked the outputs manually and confirmed that the final system produced three different label variants with meaningfully different confidence scores.

### Instance 3: Testing and documentation

I used AI assistance to plan endpoint tests in PowerShell, including tests for `/submit`, `/appeal`, `/log`, and rate limiting.

What I revised:

I selected the final evidence examples based on actual working outputs from my local app. The examples in this README are not theoretical; they came from running the backend and checking the JSON responses.

---

## Architecture Diagram

```mermaid
flowchart TD
    A[Creator submits text] --> B[POST /submit Flask endpoint]
    B --> C[Validate text and creator_id]
    C --> D[Create content_id]
    D --> E[Signal 1: Groq LLM classifier]
    D --> F[Signal 2: Stylometric heuristics]
    E --> G[Confidence scoring]
    F --> G[Confidence scoring]
    G --> H[Transparency label generator]
    H --> I[Structured audit log]
    I --> J[JSON response returned to platform]

    K[Creator disputes result] --> L[POST /appeal endpoint]
    L --> M[Find original content_id]
    M --> N[Update status to under_review]
    N --> O[Log appeal reasoning]
    O --> P[Appeal confirmation response]

    Q[GET /log endpoint] --> I
```



## Video Walkthrough

https://drive.google.com/file/d/11vsUMp9hHnh-Au9XqeCsBMP2bRUAzoUu/view?usp=sharing
