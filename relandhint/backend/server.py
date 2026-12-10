#!/usr/bin/env python3
"""Local backend of RelandHint.

    python server.py                       # http://127.0.0.1:5057
    GET /predict?change=<Gerrit change number>
    GET /health
Nothing is sent anywhere except read-only requests to the public Chromium Gerrit.
"""
import time
import joblib
from flask import Flask, jsonify, request

import gerrit
from drivers import explain
from features import compute_features, is_revert, to_frame

app = Flask(__name__)
_bundle = joblib.load("model.joblib")
MODEL = _bundle["model"]
BASE_RATE = 0.43   # share of relanded pairs in the training data (35,361 pairs)
CACHE = {}


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


def band(p):
    return "high" if p >= 0.60 else ("low" if p <= 0.35 else "medium")


def predict_from_changes(revert, original):
    row = compute_features(revert, original)
    p = float(MODEL.predict_proba(to_frame(row))[0, 1])
    return p, row


@app.get("/health")
def health():
    return jsonify(ok=True)


@app.get("/predict")
def predict():
    t0 = time.time()
    num = request.args.get("change", "").strip()
    if not num.isdigit():
        return jsonify(error="change must be a Gerrit change number"), 400
    if num in CACHE:
        return jsonify(CACHE[num] | {"cached": True})
    try:
        revert = gerrit.get_change(num)
        if not is_revert(revert):
            out = {"change": num, "is_revert": False, "subject": revert.get("subject", "")[:120]}
        else:
            original = gerrit.find_original(revert)
            if original is None:
                out = {"change": num, "is_revert": True, "error": "original change not found"}
            elif revert.get("status") == "ABANDONED":
                out = {"change": num, "is_revert": True, "error": "revert is abandoned"}
            else:
                p, row = predict_from_changes(revert, original)
                out = {"change": num, "is_revert": True, "probability": round(p, 3), "band": band(p),
                       "base_rate": BASE_RATE, "drivers": explain(MODEL, row, p), "original_change": original.get("_number"),
                       "features": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in row.items()}}
    except Exception as e:  # network or Gerrit error
        return jsonify(error=f"{type(e).__name__}: {e}"), 502
    out["latency_ms"] = round((time.time() - t0) * 1000)
    CACHE[num] = out
    return jsonify(out)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5057)
