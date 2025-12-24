from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Any, Dict

import pandas as pd
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

try:
    from deep_translator import GoogleTranslator  # type: ignore
except Exception:  # pragma: no cover - dependency missing at runtime
    GoogleTranslator = None  # type: ignore


BASE_DIR = Path(__file__).parent.resolve()
DATA_PATH = BASE_DIR / "Bhagwad_Gita.csv" / "Bhagwad_Gita.csv"
ITEMS_PER_PAGE = 25


def _ensure_data_file() -> None:
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Could not find the CSV file at {DATA_PATH}. Update DATA_PATH in app.py."
        )


def load_data() -> pd.DataFrame:
    """Load the CSV into memory. A fresh read keeps edits in sync."""
    _ensure_data_file()
    df = pd.read_csv(DATA_PATH)
    # Normalize whitespace in ID field for reliable lookups.
    df["ID"] = df["ID"].astype(str).str.strip()
    return df


def save_data(df: pd.DataFrame) -> None:
    """Persist the DataFrame back to the CSV file."""
    df.to_csv(DATA_PATH, index=False)


def paginate(df: pd.DataFrame, page: int) -> Dict[str, Any]:
    """Return a dict containing the slice plus pagination metadata."""
    total_items = len(df)
    total_pages = max(math.ceil(total_items / ITEMS_PER_PAGE), 1)
    page = max(min(page, total_pages), 1)
    start = (page - 1) * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    return {
        "slice": df.iloc[start:end].to_dict(orient="records"),
        "page": page,
        "total_pages": total_pages,
        "total_items": total_items,
    }


def translate_text(text: str, target_lang: str) -> str:
    """Translate text with GoogleTranslator when the dependency is available."""
    if not text.strip():
        raise ValueError("Nothing to translate.")
    if GoogleTranslator is None:
        raise RuntimeError(
            "deep-translator is not installed or failed to import. "
            "Install the optional dependency to enable machine translation."
        )
    try:
        translator = GoogleTranslator(source="auto", target=target_lang)
        return translator.translate(text)
    except Exception as exc:  # pragma: no cover - best-effort network call
        raise RuntimeError(f"Translation failed: {exc}") from exc


app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")


@app.get("/")
def index():
    """List slokas with optional search and pagination."""
    page = int(request.args.get("page", 1) or 1)
    query = request.args.get("q", "").strip()
    df = load_data()
    if query:
        mask = (
            df["Shloka"].fillna("").str.contains(query, case=False)
            | df["Transliteration"].fillna("").str.contains(query, case=False)
            | df["HinMeaning"].fillna("").str.contains(query, case=False)
            | df["EngMeaning"].fillna("").str.contains(query, case=False)
        )
        df = df[mask]
    page_payload = paginate(df, page)
    return render_template(
        "index.html",
        slokas=page_payload["slice"],
        page=page_payload["page"],
        total_pages=page_payload["total_pages"],
        total_items=page_payload["total_items"],
        query=query,
    )


def _get_sloka(sloka_id: str) -> tuple[pd.DataFrame, int]:
    df = load_data()
    matches = df.index[df["ID"] == sloka_id.strip()]
    if matches.empty:
        abort(404, description=f"Sloka with ID {sloka_id} was not found.")
    return df, int(matches[0])


@app.route("/sloka/<sloka_id>", methods=["GET", "POST"])
def sloka_detail(sloka_id: str):
    """Display a single sloka and handle Hindi/English edits."""
    df, row_index = _get_sloka(sloka_id)
    if request.method == "POST":
        hin_text = request.form.get("HinMeaning", "").strip()
        eng_text = request.form.get("EngMeaning", "").strip()
        df.at[row_index, "HinMeaning"] = hin_text
        df.at[row_index, "EngMeaning"] = eng_text
        save_data(df)
        flash("Translations saved.", "success")
        return redirect(url_for("sloka_detail", sloka_id=sloka_id))
    sloka = df.iloc[row_index].to_dict()
    return render_template("detail.html", sloka=sloka)


@app.post("/translate")
def translate_endpoint():
    """Translate arbitrary text to Hindi or English."""
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    target = (payload.get("target") or "en").lower()
    if target not in {"en", "hi"}:
        return jsonify({"error": "target must be 'en' or 'hi'"}), 400
    try:
        translated = translate_text(text, target)
    except (ValueError, RuntimeError) as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"translated": translated})


if __name__ == "__main__":
    app.run(debug=True)

