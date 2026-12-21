import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))  

FAST_MODEL = "openai/gpt-oss-20b"
SMART_MODEL = "openai/gpt-oss-120b"

def ask(model, question):
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": question}],
    )
    return response.choices[0].message.content

question = "What is a Bill of Quantities? Answer in 2 lines."

print("FAST MODEL SAYS:")
print(ask(FAST_MODEL, question))
print()
print("SMART MODEL SAYS:")
print(ask(SMART_MODEL, question))