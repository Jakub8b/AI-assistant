"""Compare regex baseline and AI extraction against hand-written expected results."""  # what this script does

import sys  # command-line arguments and the list of folders Python imports from
import time  # pause between AI calls
from pathlib import Path  # work with file paths

import pandas as pd  # tables: compare columns, compute percentages

SRC_DIR = Path(__file__).resolve().parent.parent / "src"  # path to src/ (this file is in eval/)
sys.path.insert(0, str(SRC_DIR))  # let Python import our modules from src/

from baseline_regex import extract_incident_regex  # extraction without AI
from data_utils import load_csv  # reads CSV files from data/
from extraction import extract_incident  # extraction with AI (Gemini)
from routing import normalize_plate  # unify plate format ("2ac-1111" = "2AC 1111")

EVAL_DIR = Path(__file__).parent  # the eval/ folder
DATASETS = {  # which files belong to which test set
    "dev": ("carrier_messages.csv", "expected_extractions.csv", "results.csv"),  # messages used while tuning
    "holdout": ("carrier_messages_holdout.csv", "expected_holdout.csv", "results_holdout.csv"),  # unseen messages
}
FIELDS = ["plate", "delay_minutes", "problem_type", "delivered_stops"]  # fields we grade
AI_PAUSE_SECONDS = 4  # wait between AI calls (free tier limits)
FAILED = "FAILED"  # marker for "AI service did not answer"


def to_text(field: str, value) -> str:
    """Turn any value into comparable text; '' means empty."""
    if value is None or value == "":  # nothing extracted / empty cell in the answer key
        return ""  # both count as empty
    if field == "plate":  # plates: ignore spaces, dashes, upper/lower case
        return normalize_plate(str(value))  # same normalization as the real pipeline
    if field == "delivered_stops" and not isinstance(value, str):  # a list from regex or AI
        return ";".join(sorted(str(stop) for stop in value))  # [2] -> "2", [3, 2] -> "2;3"
    return str(getattr(value, "value", value))  # enum -> its text, 40 -> "40"


def main() -> None:
    """Run both extractions on one test set, compare with its answer key, print the scores."""
    dataset = sys.argv[1] if len(sys.argv) > 1 else "dev"  # "python eval/evaluate.py holdout" -> holdout
    if dataset not in DATASETS:  # unknown name typed
        sys.exit(f"Unknown dataset '{dataset}', use one of: {', '.join(DATASETS)}")  # stop with a clear message
    messages_file, expected_file, results_file = DATASETS[dataset]  # file names for this set

    expected = pd.read_csv(EVAL_DIR / expected_file, dtype=str, keep_default_na=False)  # all as text, empty stays ''
    expected = expected.set_index("message_id")  # look up rows by message id
    rows = []  # one row per message and field

    for message in load_csv(messages_file):  # all messages of this set
        message_id = message["message_id"]  # e.g. "M013"
        regex_result = extract_incident_regex(message["text"])  # dict, no AI
        incident = extract_incident(message["text"])  # pydantic object from AI, or None if it failed
        ai_result = incident.model_dump() if incident else {}  # object -> dict; failure -> empty dict
        time.sleep(AI_PAUSE_SECONDS)  # pause before the next AI call

        for field in FIELDS:  # grade each field separately
            rows.append({  # one graded cell
                "message_id": message_id,  # which message
                "field": field,  # which field
                "expected": to_text(field, expected.loc[message_id, field]),  # correct answer
                "regex": to_text(field, regex_result.get(field)),  # regex answer
                "ai": to_text(field, ai_result.get(field)) if incident else FAILED,  # AI answer or FAILED
            })
        print(f"{message_id} done")  # progress (AI takes a few seconds per message)

    results = pd.DataFrame(rows)  # list of rows -> table
    results["regex_ok"] = results["regex"] == results["expected"]  # True / False per row
    results["ai_ok"] = results["ai"] == results["expected"]  # True / False per row (FAILED counts as wrong)
    results["ai_answered"] = results["ai"] != FAILED  # True if the AI service actually answered
    results.to_csv(EVAL_DIR / results_file, index=False)  # save detail for EXPERIMENTS.md

    answered = results[results["ai_answered"]]  # only rows where AI answered
    summary = pd.DataFrame({  # one row per field, three score columns
        "regex_%": results.groupby("field")["regex_ok"].mean() * 100,  # regex accuracy
        "ai_all_%": results.groupby("field")["ai_ok"].mean() * 100,  # AI accuracy, outages count as wrong
        "ai_answered_%": answered.groupby("field")["ai_ok"].mean() * 100,  # AI accuracy when it answered
    })
    summary.loc["TOTAL"] = [  # overall row
        results["regex_ok"].mean() * 100,  # regex overall
        results["ai_ok"].mean() * 100,  # AI overall incl. outages
        answered["ai_ok"].mean() * 100,  # AI overall when it answered
    ]
    print(f"\nAccuracy in % ({dataset}, {results['message_id'].nunique()} messages):")  # heading with set name
    print(summary.round(1))  # table rounded to 1 decimal

    failed_ids = results.loc[~results["ai_answered"], "message_id"].unique()  # messages where AI was unavailable
    print(f"\nAI unavailable (503 etc.): {len(failed_ids)} message(s) {', '.join(failed_ids)}")  # availability info

    errors = results[~(results["regex_ok"] & results["ai_ok"])]  # rows where at least one was wrong
    print("\nMismatches:")  # heading
    print(errors.to_string(index=False) if not errors.empty else "none")  # list them or say none


if __name__ == "__main__":  # runs only when started directly
    main()  # start the evaluation