import os
import requests
import json

OPENROUTER_API_KEY = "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"

response = requests.post(
  url="https://openrouter.ai/api/v1/chat/completions",
  headers={
    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
  },
  data=json.dumps({
    "model": "google/gemini-2.0-flash-001",
    "messages": [
      {"role": "user", "content": "Say hello"}
    ]
  })
)

print(response.json())
