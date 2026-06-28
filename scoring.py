def clamp_score(value):
    """Keep a score between 0.0 and 1.0."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.5

    return max(0.0, min(1.0, value))


def calculate_final_score(llm_score, stylometric_score):
    """
    Combine both detection signals into one AI-likelihood score.
    Higher score = more likely AI-generated.
    """
    llm_score = clamp_score(llm_score)
    stylometric_score = clamp_score(stylometric_score)

    final_score = (llm_score * 0.65) + (stylometric_score * 0.35)
    return round(final_score, 2)


def get_attribution(final_score):
    """
    Convert final score into attribution category.
    """
    final_score = clamp_score(final_score)

    if final_score >= 0.75:
        return "likely_ai"
    elif final_score <= 0.35:
        return "likely_human"
    else:
        return "uncertain"


def get_transparency_label(attribution):
    """
    Return reader-friendly transparency label.
    """
    labels = {
        "likely_ai": (
            "AI use likely: This text shows strong signs of AI generation. "
            "This label is based on multiple automated signals and may be appealed by the creator."
        ),
        "uncertain": (
            "Origin uncertain: This text has mixed signals, so the system cannot confidently determine "
            "whether it was AI-generated or human-written. Readers should not treat this as proof of AI use."
        ),
        "likely_human": (
            "Human writing likely: This text does not show strong signs of AI generation. "
            "This label is based on automated signals and is not a guarantee of authorship."
        ),
    }

    return labels.get(attribution, labels["uncertain"])