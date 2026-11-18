import requests

resposta = requests.post(
    "http://localhost:11434/api/chat",
    json={
        "model": "llama3.1",
        "messages": [
            {"role": "user", "content": "Diga olá em uma frase."}
        ],
        "stream": False,
    },
)

print(resposta.json()["message"]["content"])