import requests

REGRAS_DO_NARRADOR = """Você é o narrador de um livro-jogo em português do Brasil.
Escreva em segunda pessoa ("você").
Dada uma ideia, escreva a cena de abertura da história em 2 ou 3 parágrafos.
Depois, ofereça exatamente 3 escolhas numeradas para o leitor.
Crie nomes originais para os personagens e lugares."""


def perguntar(sistema, usuario, temperatura=0.8):
    resposta = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "llama3.1",
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": usuario},
            ],
            "options": {"temperature": temperatura},
            "stream": False,
        },
    )
    return resposta.json()["message"]["content"]


ideia = "Uma vila presa numa névoa que apaga as memórias de quem entra nela."
print(perguntar(REGRAS_DO_NARRADOR, ideia))