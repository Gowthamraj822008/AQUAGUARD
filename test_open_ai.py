
import os
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise ValueError("OpenRouter API key not found!")

url = "https://openrouter.ai/api/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {api_key.strip()}",
    "HTTP-Referer": "http://localhost:8501",
    "X-Title": "AquaGuard",
    "Content-Type": "application/json"
}

payload = {
    "model": "openai/gpt-4o",
    "messages": [
        {
            "role": "system",
            "content": "You are AquaGuard AI, a water network analysis assistant."
        },
        {
            "role": "user",
            "content": "Introduce yourself as AquaGuard AI in two sentences."
        }
    ],
    "max_tokens": 300
}

response = requests.post(
    url,
    headers=headers,
    json=payload,
    timeout=60
)

print("Status:", response.status_code)

if response.status_code == 200:
    result = response.json()
    print("\nAquaGuard AI:")
    print(result["choices"][0]["message"]["content"])
else:
    print("\nAPI Error:")
    print(response.text)
