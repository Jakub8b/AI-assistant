from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

if api_key:
    print("GEMINI_API_KEY found.")
    print("key length:", len(api_key))
else:
    print("GEMINI_API_KEY not found - check the .env file.")