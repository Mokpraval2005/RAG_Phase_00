"""Flask backend serving the customer-care chat interface."""

from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

from generation_pipeline import answer_customer_question
from settings import POLICY_DIR, TOP_K

logger = logging.getLogger(__name__)
app = Flask(__name__)


@app.errorhandler(500)
def handle_internal_server_error(error: Exception):
    logger.exception("Unhandled server error", exc_info=error)
    return jsonify({"error": "An internal error occurred. Please try again or contact support."}), 500


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/policies/<path:filename>")
def policy_document(filename: str):
    safe_name = secure_filename(filename)
    if not safe_name or safe_name != filename or not (POLICY_DIR / safe_name).is_file():
        return jsonify({"error": "Policy document not found."}), 404
    return send_from_directory(POLICY_DIR, safe_name, as_attachment=False)


@app.post("/chat")
def chat():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("message"), str):
        return jsonify({"error": "Send a JSON object with a string 'message'."}), 400
    message = payload["message"].strip()
    if not message:
        return jsonify({"error": "Please enter a question."}), 400
    try:
        result = answer_customer_question(message, top_k=TOP_K)
    except (RuntimeError, ValueError) as error:
        logger.warning("Could not answer customer question: %s", error)
        return jsonify({"error": str(error)}), 503 if isinstance(error, RuntimeError) else 400
    except Exception:
        logger.exception("Policy question answering failed")
        return jsonify({"error": "The policy search failed. Please try again."}), 500
    return jsonify(result)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(host="127.0.0.1", port=5000, debug=False)
