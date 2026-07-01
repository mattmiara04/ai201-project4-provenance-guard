import json
import os
import re
import statistics

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


def clamp_score(value):
    """Keep score between 0.0 and 1.0."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.5

    return max(0.0, min(1.0, value))


def classify_with_groq(text):
    """
    Signal 1: Use Groq LLM to estimate whether text is AI-generated.
    Returns a score from 0.0 to 1.0.
    Higher = more likely AI-generated.
    """
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        print("Warning: GROQ_API_KEY missing. Returning neutral LLM score.")
        return 0.5

    client = Groq(api_key=api_key)

    prompt = f"""
You are part of a writing provenance system. Your job is to estimate whether a submitted text was likely AI-generated or human-written.

Return ONLY valid JSON in this exact format:
{{
  "llm_score": 0.0
}}

Score meaning:
- 0.00 to 0.25 = strongly human-written
- 0.26 to 0.45 = probably human-written
- 0.46 to 0.65 = uncertain or mixed
- 0.66 to 0.84 = probably AI-generated
- 0.85 to 1.00 = strongly AI-generated

Signals that should increase the AI score:
- generic polished wording
- phrases like "it is important to note", "furthermore", "in conclusion", "stakeholders must"
- broad claims without personal detail
- very balanced paragraph structure
- neutral essay-like tone
- repetitive transitions
- vague formal language

Signals that should decrease the AI score:
- casual wording
- typos or irregular grammar
- personal details
- unusual phrasing
- uneven sentence structure
- natural human specificity

Important:
A polished formal paragraph can be human-written, so do not automatically score it as AI. However, a generic, highly polished, broad paragraph with common AI-style transitions should receive a higher AI-likelihood score.

Submitted text:
\"\"\"{text}\"\"\"
"""

    try:
        response = client.chat.completions.create(
            model=DEFAULT_GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a careful text attribution classifier that outputs only JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            max_tokens=100,
            response_format={"type": "json_object"},
        )

        raw_content = response.choices[0].message.content
        parsed = json.loads(raw_content)
        return clamp_score(parsed.get("llm_score", 0.5))

    except Exception as error:
        print(f"Groq classifier error: {error}")
        return 0.5


def calculate_stylometric_score(text):
    """
    Signal 2: Use transparent Python heuristics to estimate AI-likeness.
    Returns a score from 0.0 to 1.0.
    Higher = more likely AI-generated.
    """
    clean_text = text.strip()

    if not clean_text:
        return 0.5

    words = re.findall(r"\b[a-zA-Z']+\b", clean_text.lower())
    sentences = [
        sentence.strip()
        for sentence in re.split(r"[.!?]+", clean_text)
        if sentence.strip()
    ]

    word_count = len(words)

    if word_count < 20 or len(sentences) < 2:
        return 0.5

    sentence_lengths = [
        len(re.findall(r"\b[a-zA-Z']+\b", sentence.lower()))
        for sentence in sentences
    ]

    average_sentence_length = sum(sentence_lengths) / len(sentence_lengths)

    if len(sentence_lengths) > 1:
        sentence_length_stdev = statistics.pstdev(sentence_lengths)
    else:
        sentence_length_stdev = 0

    unique_words = len(set(words))
    type_token_ratio = unique_words / word_count

    punctuation_count = len(re.findall(r"[,:;!?]", clean_text))
    punctuation_density = punctuation_count / max(len(clean_text), 1)

    repeated_words = word_count - unique_words
    repetition_ratio = repeated_words / word_count

    # AI-like feature 1: very even sentence lengths
    uniformity_score = 1 - min(sentence_length_stdev / 12, 1)

    # AI-like feature 2: polished medium-length sentences
    if 12 <= average_sentence_length <= 26:
        sentence_length_score = 0.75
    elif 8 <= average_sentence_length < 12 or 26 < average_sentence_length <= 34:
        sentence_length_score = 0.55
    else:
        sentence_length_score = 0.35

    # AI-like feature 3: lower vocabulary variety can suggest formulaic writing
    if type_token_ratio < 0.45:
        vocabulary_score = 0.75
    elif type_token_ratio < 0.60:
        vocabulary_score = 0.55
    else:
        vocabulary_score = 0.35

    # AI-like feature 4: repeated words / phrasing
    repetition_score = min(repetition_ratio * 1.8, 1.0)

    # AI-like feature 5: balanced punctuation density
    if 0.015 <= punctuation_density <= 0.045:
        punctuation_score = 0.65
    else:
        punctuation_score = 0.4

    final_stylometric_score = (
        uniformity_score * 0.30
        + sentence_length_score * 0.25
        + vocabulary_score * 0.20
        + repetition_score * 0.15
        + punctuation_score * 0.10
    )

    return round(clamp_score(final_stylometric_score), 2)


def analyze_text(text):
    """
    Run both detection signals.
    """
    llm_score = classify_with_groq(text)
    stylometric_score = calculate_stylometric_score(text)

    return {
        "llm_score": round(clamp_score(llm_score), 2),
        "stylometric_score": round(clamp_score(stylometric_score), 2),
    }