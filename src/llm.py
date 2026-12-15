import os                                  # built-in module for reading environment variables

from dotenv import load_dotenv             # reads key=value pairs from the .env file
from google import genai                   # official Google library for the Gemini API

MODEL = "gemini-3.5-flash"                 # model name in one place, easy to change later

load_dotenv()                              # load .env so os.getenv can see GEMINI_API_KEY
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))   # connection to Gemini with our key


def ask_llm(prompt: str) -> str:
    """Send a text prompt to the model and return its text answer."""
    response = client.models.generate_content(model=MODEL, contents=prompt)   # call the model over the internet
    return response.text                                                      # only the text of the answer


if __name__ == "__main__":                 # run only when this file is started directly
    print(ask_llm("Odpovedz jednou vetou po slovensky: čo robí dispečer v logistike?"))   # first test call