import time                                # built-in module, used to wait between calls (free tier limit)
from typing import Literal                 # Literal = only listed values are allowed (like a dropdown)

from pydantic import BaseModel, field_validator   # BaseModel = form definition, field_validator = own rule for one field

from data_utils import load_csv            # our function for loading CSV files
from llm import ask_llm_json               # the only place where the model is called


class Incident(BaseModel):
    """Form that the model fills in for one carrier message."""
    plate: str | None                      # vehicle plate only (letters, digits, spaces, dashes), None if missing
    delay_minutes: int | None              # delay in minutes; 0 = on time; None = delay mentioned without a number
    problem_type: Literal["ACCIDENT", "BREAKDOWN", "TRAFFIC", "BORDER", "OTHER", "UNKNOWN", "NONE"]   # category of the problem
    delivered_stops: list[int]             # stop numbers the driver says are already done, e.g. [2]

    @field_validator("delay_minutes")      # run the function below when delay_minutes is checked
    @classmethod                           # technical requirement of pydantic for validators
    def check_delay(cls, value: int | None) -> int | None:
        """Allow only a realistic delay: 0 to 600 minutes (10 hours)."""
        if value is not None and not 0 <= value <= 600:   # number outside the allowed range
            raise ValueError("delay_minutes must be between 0 and 600")   # reject the whole answer
        return value                                      # value is OK -> keep it


PROMPT = """You extract data from messages that carriers send to a logistics dispatcher.
Messages can be in Czech, Slovak or English, with typos and without diacritics.

Rules:
- plate: only the vehicle licence plate - letters and digits, with spaces or dashes as written.
  Never add other words to the plate (for example "XL", "dropboxy", "kamion"). If there is no plate, use null.
- delay_minutes: delay as a whole number of minutes.
  "hodinu" / "asi hodinu" = 60, "1,5 hod" = 90. For a range like "30-45 min" use the higher number.
  If the driver says everything is on time, use 0.
  If a delay is mentioned but without any number, use null.
- problem_type:
  ACCIDENT = accident, BREAKDOWN = vehicle defect or failure, TRAFFIC = traffic jam,
  BORDER = waiting at a border, OTHER = another stated reason,
  UNKNOWN = there is a delay but the message does not say why,
  NONE = no delay and no problem.
- delivered_stops: numbers of stops the driver says are already delivered ("dvojku mám hotovou" = 2). Empty list if none.
Do not guess anything that is not in the message.

Message:
{text}
"""                                        # {text} is replaced by the real message in extract_incident


def extract_incident(text: str) -> Incident | None:
    """Send one carrier message to the model and return the filled and checked form, or None."""
    return ask_llm_json(PROMPT.format(text=text), Incident)   # put the message into the prompt and ask the model


if __name__ == "__main__":                                   # run only when this file is started directly
    for message in load_csv("carrier_messages.csv"):         # go through all 12 sample messages
        incident = extract_incident(message["text"])         # ask the model to fill in the form
        print(message["message_id"], incident)               # message ID and the result (or None)
        time.sleep(4)                                        # short pause - free tier allows only a few calls per minute