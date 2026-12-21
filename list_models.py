import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

models = client.models.list()     # ask Groq for all available models
for m in models.data:             # loop through each one
    print(m.id)                   # print its name