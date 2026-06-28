from uuid import uuid4

from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import TooManyRequests

from audit_log import add_log_entry, current_timestamp, find_content_by_id, get_recent_entries
from detection import analyze_text
from scoring import calculate_final_score, get_attribution, get_transparency_label


app = Flask(__name__)

limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    storage_uri="memory://",
)


@app.errorhandler(TooManyRequests)
def handle_rate_limit(error):
    return jsonify({
        "error": "rate_limit_exceeded",
        "message": "Too many requests. Please wait before submitting again."
    }), 429


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Provenance Guard API is running.",
        "endpoints": {
            "submit": "POST /submit",
            "appeal": "POST /appeal",
            "log": "GET /log"
        }
    })


@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute")
@limiter.limit("100 per day")
def submit_text():
    data = request.get_json(silent=True) or {}

    text = data.get("text", "").strip()
    creator_id = data.get("creator_id", "").strip()

    if not text:
        return jsonify({
            "error": "missing_text",
            "message": "The request must include a non-empty text field."
        }), 400

    if not creator_id:
        return jsonify({
            "error": "missing_creator_id",
            "message": "The request must include a non-empty creator_id field."
        }), 400

    content_id = str(uuid4())

    signals = analyze_text(text)

    llm_score = signals["llm_score"]
    stylometric_score = signals["stylometric_score"]

    final_score = calculate_final_score(llm_score, stylometric_score)
    attribution = get_attribution(final_score)
    label = get_transparency_label(attribution)

    log_entry = {
        "timestamp": current_timestamp(),
        "content_id": content_id,
        "creator_id": creator_id,
        "attribution": attribution,
        "confidence": final_score,
        "llm_score": llm_score,
        "stylometric_score": stylometric_score,
        "label": label,
        "status": "classified"
    }

    add_log_entry(log_entry)

    return jsonify({
        "content_id": content_id,
        "creator_id": creator_id,
        "attribution": attribution,
        "confidence": final_score,
        "label": label,
        "signals": {
            "llm_score": llm_score,
            "stylometric_score": stylometric_score
        },
        "status": "classified"
    }), 200


@app.route("/appeal", methods=["POST"])
def appeal_classification():
    data = request.get_json(silent=True) or {}

    content_id = data.get("content_id", "").strip()
    creator_reasoning = data.get("creator_reasoning", "").strip()

    if not content_id:
        return jsonify({
            "error": "missing_content_id",
            "message": "The request must include a non-empty content_id field."
        }), 400

    if not creator_reasoning:
        return jsonify({
            "error": "missing_creator_reasoning",
            "message": "The request must include a non-empty creator_reasoning field."
        }), 400

    original_entry = find_content_by_id(content_id)

    if original_entry is None:
        return jsonify({
            "error": "content_not_found",
            "message": "No classified content was found with that content_id."
        }), 404

    appeal_entry = {
        "timestamp": current_timestamp(),
        "content_id": content_id,
        "creator_id": original_entry.get("creator_id"),
        "status": "under_review",
        "appeal_reasoning": creator_reasoning,
        "original_attribution": original_entry.get("attribution"),
        "original_confidence": original_entry.get("confidence"),
        "original_llm_score": original_entry.get("llm_score"),
        "original_stylometric_score": original_entry.get("stylometric_score"),
        "original_label": original_entry.get("label")
    }

    add_log_entry(appeal_entry)

    return jsonify({
        "content_id": content_id,
        "status": "under_review",
        "message": "Appeal received. This content has been marked for human review."
    }), 200


@app.route("/log", methods=["GET"])
def view_log():
    entries = get_recent_entries(limit=20)

    return jsonify({
        "entries": entries
    }), 200


if __name__ == "__main__":
    app.run(debug=True)