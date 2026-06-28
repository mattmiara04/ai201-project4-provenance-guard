# Provenance Guard Planning

## Project Overview

Provenance Guard is a backend attribution system for a creative writing platform. A user submits a piece of text, and the system analyzes whether the text appears more likely to be AI-generated, human-written, or uncertain. The goal is not to punish writers or claim perfect detection. The goal is to give readers transparent context while protecting creators from unfair high-confidence accusations.

The system will use a multi-signal pipeline because one detector alone is not trustworthy enough. It will combine an LLM-based judgment with measurable stylometric features. The final output will include an attribution result, a confidence score, individual signal scores, and plain-language transparency label text.

---

## Architecture

### Submission Flow

A submitted piece of text follows this path:

1. The creator sends text and a creator ID to `POST /submit`.
2. The Flask API validates that the required fields exist.
3. The system creates a unique `content_id` for the submission.
4. Signal 1, the Groq LLM classifier, reviews the text and returns an AI-likelihood score.
5. Signal 2, the stylometric heuristic detector, measures structural writing features and returns another AI-likelihood score.
6. The confidence scoring function combines both signal scores into one final confidence score.
7. The label generator maps the final confidence score to one of three transparency labels.
8. The audit logger records the decision, timestamp, content ID, creator ID, signal scores, final confidence, label, and status.
9. The API returns a structured JSON response to the user.

### Appeal Flow

1. A creator sends a `content_id` and `creator_reasoning` to `POST /appeal`.
2. The system finds the matching content item.
3. The content status is updated to `"under_review"`.
4. The appeal reasoning is logged alongside the original classification information.
5. The API returns a confirmation response.
6. A human reviewer could later inspect the audit log and decide whether the label should be changed.

### Diagram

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

---

## API Surface

### `POST /submit`

Purpose: Analyze a text submission and return an attribution result.

Expected JSON request:

```json
{
  "text": "The submitted writing goes here.",
  "creator_id": "creator-123"
}
```

Expected JSON response:

```json
{
  "content_id": "generated-content-id",
  "creator_id": "creator-123",
  "attribution": "likely_ai",
  "confidence": 0.82,
  "label": "AI use likely: This text shows strong signs of AI generation. This label is based on multiple automated signals and may be appealed by the creator.",
  "signals": {
    "llm_score": 0.88,
    "stylometric_score": 0.71
  },
  "status": "classified"
}
```

### `POST /appeal`

Purpose: Allow a creator to challenge a classification.

Expected JSON request:

```json
{
  "content_id": "generated-content-id",
  "creator_reasoning": "I wrote this myself and can provide drafts or notes showing my process."
}
```

Expected JSON response:

```json
{
  "content_id": "generated-content-id",
  "status": "under_review",
  "message": "Appeal received. This content has been marked for human review."
}
```

### `GET /log`

Purpose: Return recent structured audit log entries for documentation and grading visibility.

Expected JSON response:

```json
{
  "entries": [
    {
      "content_id": "generated-content-id",
      "creator_id": "creator-123",
      "timestamp": "2026-06-28T12:00:00",
      "attribution": "likely_ai",
      "confidence": 0.82,
      "llm_score": 0.88,
      "stylometric_score": 0.71,
      "label": "AI use likely: This text shows strong signs of AI generation. This label is based on multiple automated signals and may be appealed by the creator.",
      "status": "classified"
    }
  ]
}
```

---

## Detection Signals

### Signal 1: Groq LLM Classifier

The first signal uses Groq with an LLM prompt. The model will be asked to judge whether the submitted text appears AI-generated or human-written. It will return a score between `0.0` and `1.0`, where higher means more likely AI-generated.

What it measures:

* Overall writing style
* Generic phrasing
* Repetitive structure
* Overly polished or neutral tone
* Semantic and stylistic patterns that may suggest AI generation

Why I chose it:

* It can judge the text holistically instead of only counting surface-level features.
* It can notice patterns that simple Python rules may miss.
* It gives the system a flexible first signal.

What it misses:

* It may incorrectly flag polished human writing as AI-generated.
* It may be biased against formal academic writing.
* It may miss AI text that was heavily edited by a human.
* It is not perfectly explainable because the reasoning comes from a model.

Output format:

```json
{
  "llm_score": 0.0 to 1.0
}
```

---

### Signal 2: Stylometric Heuristics

The second signal uses pure Python calculations to measure structural patterns in the text. This signal does not ask another AI model. It looks at measurable writing features.

Metrics used:

* Average sentence length
* Sentence length variation
* Type-token ratio, meaning vocabulary variety
* Punctuation density
* Repetition of words

What it measures:

* Whether the writing is unusually uniform
* Whether sentence lengths are too consistent
* Whether vocabulary variety is low
* Whether the text has patterns that often appear in generated writing

Why I chose it:

* It is independent from the LLM signal.
* It is transparent and easy to explain.
* It gives the system a structural signal instead of only a semantic signal.

What it misses:

* Short texts may not provide enough data.
* Some human writing is naturally repetitive.
* Some AI writing can look more varied after editing.
* Poetry, lyrics, and highly stylized writing may confuse the heuristic rules.

Output format:

```json
{
  "stylometric_score": 0.0 to 1.0
}
```

---

## Confidence Scoring and Uncertainty

The final confidence score represents how likely the text is AI-generated. It is not a certainty score. A score of `0.80` means the system sees strong evidence of AI generation. A score of `0.20` means the system sees stronger evidence of human writing. A score near the middle means the system is unsure.

The two signals will be combined with this weighted formula:

```text
final_score = (llm_score * 0.65) + (stylometric_score * 0.35)
```

I chose this weighting because the LLM signal can evaluate meaning and tone more holistically, but the stylometric signal adds a separate structural check. The LLM signal gets more weight, but it does not fully control the result.

### Thresholds

The system will use three ranges:

| Final Score Range | Attribution Result | Meaning                         |
| ----------------- | ------------------ | ------------------------------- |
| `0.75 - 1.00`     | `likely_ai`        | Strong signs of AI generation   |
| `0.36 - 0.74`     | `uncertain`        | Mixed or weak evidence          |
| `0.00 - 0.35`     | `likely_human`     | Stronger signs of human writing |

The uncertain range is intentionally wide because a false positive is harmful. Labeling a human creator’s work as AI-generated can damage trust and attribution. The system should avoid making a strong AI claim unless the confidence is high.

A confidence score of `0.60` means the system sees some AI-like patterns, but not enough evidence to confidently label the work as AI-generated. That should produce an uncertain label, not a strong accusation.

---

## Transparency Label Design

The transparency label must be plain enough for a non-technical reader to understand. It should not use terms like “classifier output,” “logit,” or “stylometric confidence.”

### High-Confidence AI Label

```text
AI use likely: This text shows strong signs of AI generation. This label is based on multiple automated signals and may be appealed by the creator.
```

### Uncertain Label

```text
Origin uncertain: This text has mixed signals, so the system cannot confidently determine whether it was AI-generated or human-written. Readers should not treat this as proof of AI use.
```

### High-Confidence Human Label

```text
Human writing likely: This text does not show strong signs of AI generation. This label is based on automated signals and is not a guarantee of authorship.
```

These labels are designed to be careful. The AI label says “likely,” not “confirmed.” The uncertain label directly warns readers not to treat the result as proof. The human label also avoids overclaiming because the system cannot truly prove authorship.

---

## Appeals Workflow

A creator can submit an appeal when they believe their work was mislabeled. The appeal endpoint will require:

* `content_id`
* `creator_reasoning`

When an appeal is received, the system will:

1. Check that the `content_id` exists.
2. Update the content status to `"under_review"`.
3. Add the creator’s reasoning to the audit log.
4. Preserve the original classification and signal scores.
5. Return a message confirming that the appeal was received.

The system will not automatically reclassify the content after an appeal. That is intentional because an appeal should be reviewed by a human, not decided by the same automated process that caused the dispute.

A human reviewer would see:

* Original submitted content ID
* Original attribution result
* Original confidence score
* LLM score
* Stylometric score
* Label text shown to the user
* Creator appeal reasoning
* Current status

---

## Rate Limiting Plan

The `POST /submit` endpoint will use Flask-Limiter.

Chosen limit:

```text
10 submissions per minute and 100 submissions per day
```

Reasoning:

* A normal creator might submit a few pieces of writing while editing or testing.
* Ten submissions per minute is enough for normal use but blocks rapid automated spam.
* One hundred submissions per day is enough for a real user but limits abuse from one client.
* The appeal endpoint does not need the same strict limit because appeals should be less frequent, but it can still use a simple protective limit if needed.

---

## Audit Log Plan

Every classification decision will be recorded in a structured audit log. I plan to use a JSON file or in-memory list for the class project because it is simple to inspect and easy to include in the README. In a real platform, this would be stored in a database.

Each classification log entry will include:

* `timestamp`
* `content_id`
* `creator_id`
* `attribution`
* `confidence`
* `llm_score`
* `stylometric_score`
* `label`
* `status`

Appeal entries will include:

* `timestamp`
* `content_id`
* `creator_id`
* `status`
* `appeal_reasoning`
* Original classification information if available

The `GET /log` endpoint will return recent entries as structured JSON.

---

## Anticipated Edge Cases

### Edge Case 1: Formal Human Writing

A student essay, research paragraph, or professional article may look polished and neutral. The LLM signal and stylometric signal might both treat that as AI-like. This is dangerous because the writer may have done nothing wrong.

How the system handles it:

* The threshold for likely AI is high at `0.75`.
* Mid-range scores become uncertain instead of likely AI.
* The label avoids saying AI use is proven.
* The creator can appeal and provide reasoning.

### Edge Case 2: Poetry or Repetitive Creative Writing

A poem may use repetition, short lines, unusual punctuation, or intentionally simple vocabulary. The stylometric signal might misread this as suspicious because it does not understand artistic intent.

How the system handles it:

* Stylometric heuristics only count for 35% of the final score.
* The LLM signal can provide a more holistic judgment.
* If the signals disagree, the score may fall into the uncertain range.
* The README will document that stylized creative writing is a limitation.

### Edge Case 3: AI Text Edited by a Human

A creator may generate text with AI and then heavily edit it. The stylometric signal might detect more human variation, while the LLM signal might still notice generic phrasing.

How the system handles it:

* Both signal scores are shown separately.
* The final score may become uncertain if evidence is mixed.
* The system does not pretend to know the full writing process.

### Edge Case 4: Very Short Text

A one-sentence submission does not provide enough data for reliable stylometric analysis. The system may produce a weak or uncertain result.

How the system handles it:

* Short text should reduce confidence.
* The stylometric signal should avoid making a strong claim from too little data.
* The label may become uncertain.

---

## AI Tool Plan

### Milestone 3: Submission Endpoint and First Signal

I will provide the AI tool with:

* The architecture section
* API surface section
* Groq LLM classifier signal description

I will ask it to generate:

* A basic Flask app
* A `POST /submit` route
* A Groq-based classifier function
* A temporary response structure for testing

I will verify it by:

* Running the Flask app locally
* Sending a test request with curl
* Checking that the JSON response contains `content_id`, `attribution`, `confidence`, and `label`
* Making sure the function returns a numeric score instead of a vague text answer

What I may revise:

* I may adjust the prompt if the Groq response is not consistent.
* I may edit the JSON parsing so the app does not crash on unexpected model output.

---

### Milestone 4: Second Signal and Confidence Scoring

I will provide the AI tool with:

* Detection signals section
* Confidence scoring section
* Edge cases section

I will ask it to generate:

* A stylometric heuristic function
* A scoring function that combines the LLM and stylometric scores
* Threshold logic for `likely_ai`, `uncertain`, and `likely_human`

I will verify it by:

* Testing clearly AI-like text
* Testing casual human-like text
* Testing formal borderline text
* Checking that scores vary across examples
* Printing individual signal scores to see whether one signal is dominating too much

What I may revise:

* I may adjust the heuristic formula if everything scores too high or too low.
* I may keep the uncertain range wide to reduce false positives.

---

### Milestone 5: Production Layer

I will provide the AI tool with:

* Transparency label section
* Appeals workflow section
* Audit log section
* Rate limiting plan
* Architecture diagram

I will ask it to generate:

* A label generation function
* A `POST /appeal` endpoint
* A `GET /log` endpoint
* Flask-Limiter setup

I will verify it by:

* Submitting texts that reach all three label variants
* Submitting an appeal using a real `content_id`
* Checking that the appeal changes the status to `"under_review"`
* Checking that `GET /log` shows at least three structured entries
* Running repeated requests to confirm rate limiting returns a `429` response

What I may revise:

* I may edit the label wording to exactly match the planned text.
* I may simplify the audit log if the first version is too complicated.
* I may adjust the rate limit if it is too strict during testing.

---

## Known Design Priorities

The most important design priority is avoiding unfair accusations. AI detection is not perfect, so the system must communicate uncertainty honestly. That is why the final result has three categories instead of only AI or human.

A second priority is explainability. The API response and audit log will show the individual signal scores so the result is not just a mystery number.

A third priority is appealability. If a creator disagrees with the label, the system gives them a path to contest it and marks the content for human review.

---

## Stretch Features

I am not planning to implement stretch features until all required features are complete. If I add one later, I will update this planning document before starting that feature.
