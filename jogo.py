import requests

MODELO = "llama3.1"

REGRAS_DO_NARRADOR = """Você é o narrador de um livro-jogo em português do Brasil.
Escreva em segunda pessoa ("você"), em 2 ou 3 parágrafos por cena.
No fim de cada cena, ofereça exatamente 3 escolhas numeradas (1, 2 e 3).
Quando o leitor responder com um número, continue a história a partir da escolha dele.
Crie nomes originais para os personagens e lugares.
Depois de umas 8 cenas, conduza a história a um final e termine com a palavra FIM."""


def perguntar(mensagens, temperatura=0.8):
    resposta = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": MODELO,
            "messages": mensagens,
            "options": {"temperature": temperatura},
            "stream": False,
        },
    )
    return resposta.json()["message"]["content"]


ideia = input("Descreva a ideia da sua história: ")

mensagens = [
    {"role": "system", "content": REGRAS_DO_NARRADOR},
    {"role": "user", "content": ideia},
]

while True:
    cena = perguntar(mensagens)
    print("\n" + cena + "\n")
    mensagens.append({"role": "assistant", "content": cena})

    if "FIM" in cena:
        print("--- Fim da aventura ---")
        break

    escolha = input("Sua escolha (1, 2 ou 3, ou 'sair'): ")
    if escolha == "sair":
        break
    mensagens.append({"role": "user", "content": f"Escolho a opção {escolha}."})