"""Compare regex baseline and AI extraction against hand-written expected results."""  # what this script does

import sys  # access to the list of folders Python imports from
import time  # pause between AI calls
from pathlib import Path  # work with file paths

import pandas as pd  # tables: compare columns, compute percentages

SRC_DIR = Path(__file__).resolve().parent.parent / "src"  # path to src/ (this file is in eval/)
sys.path.insert(0, str(SRC_DIR))  # let Python import our modules from src/

from baseline_regex import extract_incident_regex  # extraction without AI
from data_utils import load_csv  # reads CSV files from data/
from extraction import extract_incident  # extraction with AI (Gemini)
from routing import normalize_plate  # unify plate format ("2ac-1111" = "2AC 1111")

EXPECTED_FILE = Path(__file__).parent / "expected_extractions.csv"  # the answer key
RESULTS_FILE = Path(__file__).parent / "results.csv"  # detailed results saved here
FIELDS = ["plate", "delay_minutes", "problem_type", "delivered_stops"]  # fields we grade
AI_PAUSE_SECONDS = 4  # wait between AI calls (free tier limits)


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
    """Run both extractions, compare with the answer key, print the scores."""
    expected = pd.read_csv(EXPECTED_FILE, dtype=str, keep_default_na=False)  # all as text, empty cells stay ''
    expected = expected.set_index("message_id")  # look up rows by M001, M002, ...
    rows = []  # one row per message and field

    for message in load_csv("carrier_messages.csv"):  # the 12 test messages
        message_id = message["message_id"]  # e.g. "M001"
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
                "ai": to_text(field, ai_result.get(field)) if incident else "FAILED",  # AI answer
            })
        print(f"{message_id} done")  # progress (AI takes a few seconds per message)

    results = pd.DataFrame(rows)  # list of rows -> table
    results["regex_ok"] = results["regex"] == results["expected"]  # True / False per row
    results["ai_ok"] = results["ai"] == results["expected"]  # True / False per row
    results.to_csv(RESULTS_FILE, index=False)  # save detail for EXPERIMENTS.md

    summary = results.groupby("field")[["regex_ok", "ai_ok"]].mean() * 100  # % correct per field
    summary.loc["TOTAL"] = results[["regex_ok", "ai_ok"]].mean() * 100  # % correct overall
    print("\nAccuracy in % (12 messages):")  # heading
    print(summary.round(1))  # table rounded to 1 decimal

    errors = results[~(results["regex_ok"] & results["ai_ok"])]  # rows where at least one was wrong
    print("\nMismatches:")  # heading
    print(errors.to_string(index=False) if not errors.empty else "none")  # list them or say none


if __name__ == "__main__":  # runs only when started directly
    main()  # start the evaluation