import os                                  # built-in module for reading environment variables
import time                                # built-in module, used to wait before trying again

from dotenv import load_dotenv             # reads key=value pairs from the .env file
from google import genai                   # official Google library for the Gemini API
from google.genai import errors            # error types of the Gemini library (e.g. server overloaded)
from pydantic import BaseModel, ValidationError   # BaseModel = form definition, ValidationError = form check failed

MODEL = "gemini-3.5-flash-lite"            # lighter model: faster, less overloaded, enough for extraction
RETRY_CODES = (429, 500, 503)              # temporary errors: too many requests, server error, server overloaded
MAX_ATTEMPTS = 3                           # how many times we try one message before giving up

load_dotenv()                              # load .env so os.getenv can see GEMINI_API_KEY
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))   # connection to Gemini with our key


def ask_llm(prompt: str) -> str:
    """Send a text prompt to the model and return its text answer."""
    response = client.models.generate_content(model=MODEL, contents=prompt)   # call the model over the internet
    return response.text                                                      # only the text of the answer


def ask_llm_json(prompt: str, schema: type[BaseModel]) -> BaseModel | None:
    """Ask the model to fill in the given form (schema) as JSON. Return a checked object, or None if it fails."""
    for attempt in range(1, MAX_ATTEMPTS + 1):              # attempt = 1, 2, 3
        try:                                                # try to call the model
            response = client.models.generate_content(      # call the model over the internet
                model=MODEL,                                # which model
                contents=prompt,                            # our instructions + the message
                config={                                    # extra settings for this call
                    "response_mime_type": "application/json",   # answer must be JSON, not a sentence
                    "response_schema": schema,              # JSON must have exactly the fields of our form
                },
            )
            break                                           # call succeeded -> leave the retry loop
        except errors.APIError as error:                    # the Gemini server returned an error
            if error.code in RETRY_CODES and attempt < MAX_ATTEMPTS:   # temporary error and attempts left
                wait = 20 * attempt                         # wait longer each time: 20 s, 40 s
                print(f"Gemini error {error.code}, attempt {attempt}/{MAX_ATTEMPTS}, waiting {wait} s ...")
                time.sleep(wait)                            # give the server time to recover
            else:                                           # permanent error or no attempts left
                print(f"Gemini error {error.code}, giving up on this message.")
                return None                                 # skip this message, the program goes on
    try:                                                    # check the answer against the form
        return schema.model_validate_json(response.text)    # JSON text -> checked Python object (runs all validators)
    except ValidationError as error:                        # the answer broke a rule of the form
        print(f"Invalid answer from the model: {error}")    # show why, so we can see it in the output
        return None                                         # nothing goes further into the program


if __name__ == "__main__":                 # run only when this file is started directly
    print(ask_llm("Odpovedz jednou vetou po slovensky: čo robí dispečer v logistike?"))   # simple connection test