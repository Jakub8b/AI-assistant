"""Baseline extraction without AI: regular expressions and keywords."""  # what this module does

import re  # regular expressions = searching text by patterns

from data_utils import load_csv  # our function for reading CSV files from data/

# Plate patterns, tried in this order
PLATE_PATTERNS = [
    r"\b\d[A-Z]{2}\s?\d{3,4}\b",  # CZ: digit, 2 letters, optional space, 3-4 digits (2AC 1111)
    r"\b[A-Z]{2}-?\d{3}[A-Z]{2}\b",  # SK / UK: 2 letters, optional dash, 3 digits, 2 letters (BA-123AB)
]

# Keywords for each problem type, searched in lowercase text
PROBLEM_KEYWORDS = {
    "ACCIDENT": ["nehod", "accident"],  # nehoda, nehodu
    "BREAKDOWN": ["poruch", "defekt", "breakdown"],  # porucha, poruchu, defekt
    "TRAFFIC": ["zácp", "zacp", "zápch", "kolon", "traffic"],  # zácpa, zápcha, kolona
    "BORDER": ["hranic", "border"],  # hranice, hraniciach
}

# Phrases meaning "no delay, everything on schedule"
NO_DELAY_PHRASES = ["podle plánu", "podľa plánu", "v pořádku", "v poriadku"]


def find_plate(text: str) -> str | None:
    """Return the first plate found in the text, or None."""
    for pattern in PLATE_PATTERNS:  # try each plate pattern
        match = re.search(pattern, text)  # look for the pattern anywhere in the text
        if match:  # pattern found
            return match.group()  # return the matched part of the text
    return None  # no pattern matched


def find_delay(text: str) -> int | None:
    """Return delay in minutes, 0 if on schedule, None if unknown."""
    lower = text.lower()  # lowercase so "Min" and "min" are the same
    if any(phrase in lower for phrase in NO_DELAY_PHRASES):  # driver says all is fine
        return 0  # explicitly no delay
    hours = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:hod|h\b)", lower)  # number + "hod"/"h", e.g. "1,5 hod"
    if hours:  # delay given in hours
        return round(float(hours.group(1).replace(",", ".")) * 60)  # "1,5" -> 1.5 -> 90 minutes
    minutes = re.search(r"(\d+)\s*(?:-\s*(\d+)\s*)?min", lower)  # "40 min" or range "30-45 min"
    if minutes:  # delay given in minutes
        return int(minutes.group(2) or minutes.group(1))  # range -> upper bound (worse case), else the number
    return None  # no number found -> delay unknown


def find_problem_type(text: str) -> str:
    """Return problem type based on keywords."""
    lower = text.lower()  # lowercase for keyword search
    if any(phrase in lower for phrase in NO_DELAY_PHRASES):  # all on schedule
        return "NONE"  # no problem
    for problem, keywords in PROBLEM_KEYWORDS.items():  # go through each problem type
        if any(word in lower for word in keywords):  # any of its keywords in the text?
            return problem  # first match wins
    return "UNKNOWN"  # delay without a recognisable reason


def find_delivered_stops(text: str) -> list[str]:
    """Return stop numbers written as 'zastávka 2' (words like 'dvojku' are not understood)."""
    return re.findall(r"zast[aá]vk\w*\s+(\d+)", text.lower())  # all numbers right after "zastávk..."


def extract_incident_regex(text: str) -> dict:
    """Same fields as the AI extraction, but using only patterns and keywords."""
    return {
        "plate": find_plate(text),  # vehicle plate or None
        "delay_minutes": find_delay(text),  # minutes, 0, or None
        "problem_type": find_problem_type(text),  # ACCIDENT / BREAKDOWN / TRAFFIC / BORDER / NONE / UNKNOWN
        "delivered_stops": find_delivered_stops(text),  # list of stop numbers
    }


if __name__ == "__main__":  # runs only when this file is started directly
    for message in load_csv("carrier_messages.csv"):  # all 12 sample messages
        result = extract_incident_regex(message["text"])  # extract without AI
        print(message["message_id"], result)  # show message id and result