
import os
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)

try:
    response = client.responses.create(
        model="gpt-4.1-mini",
        input="Say hello to CampusConnect AI in one sentence."
    )

    print("API Connection Successful!")
    print(response.output_text)

except Exception as e:
    print("API Error:", e)
