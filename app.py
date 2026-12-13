import json
import uuid

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.responses import FileResponse

MODELO = "llama3.1"

REGRAS_DO_NARRADOR = """Você é o narrador de um livro-jogo em português do Brasil.
Escreva em segunda pessoa ("você"), em 2 ou 3 parágrafos por cena.
Cada cena termina com exatamente 3 escolhas para o leitor.
Quando o leitor escolher, continue a partir da escolha dele. Se mudar de lugar, mostre a transição.
Crie nomes originais para personagens e lugares, evitando clichês de fantasia.
Siga a FICHA DA HISTÓRIA enviada pelo leitor: gênero, cenário, protagonista, objetivo, conflito e detalhes.
Quando um item da ficha estiver em branco, decida você, de forma original e coerente com o resto.
Dê ritmo à história: cada cena avança um passo, sem pular acontecimentos importantes.
Termine a história por volta do número de cenas indicado na ficha: na cena final, "escolhas" vazio e "fim" verdadeiro.
Responda SEMPRE em JSON neste formato:
{"cena": "texto da cena", "escolhas": ["escolha 1", "escolha 2", "escolha 3"], "fim": false}"""

# O "molde" que a resposta da IA tem que seguir
FORMATO = {
    "type": "object",
    "properties": {
        "cena": {"type": "string"},
        "escolhas": {"type": "array", "items": {"type": "string"}},
        "fim": {"type": "boolean"},
    },
    "required": ["cena", "escolhas", "fim"],
}

# Os jogos em andamento ficam só na memória: se o servidor desligar, somem.
# Cada jogo guarda a conversa, o número da cena atual e o total planejado.
jogos = {}


def perguntar(mensagens):
    resposta = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": MODELO,
            "messages": mensagens,
            "format": FORMATO,
            "options": {"temperature": 0.8},
            "stream": False,
        },
    )
    texto = resposta.json()["message"]["content"]
    return json.loads(texto)  # transforma o texto JSON em dicionário do Python


app = FastAPI()


class NovoJogo(BaseModel):
    ideia: str
    # Perguntas opcionais da ficha: em branco, a IA decide
    genero: str = ""
    cenario: str = ""
    protagonista: str = ""
    objetivo: str = ""
    conflito: str = ""
    detalhe: str = ""
    duracao: str = "media"  # curta, media ou longa


CENAS_POR_DURACAO = {"curta": 6, "media": 10, "longa": 16}


def montar_ficha(dados):
    """Transforma as respostas do leitor num texto organizado para a IA."""
    perguntas = [
        ("Gênero e tom", dados.genero),
        ("Onde e quando", dados.cenario),
        ("Protagonista (o leitor)", dados.protagonista),
        ("Objetivo do protagonista", dados.objetivo),
        ("O que está no caminho", dados.conflito),
        ("Um detalhe único", dados.detalhe),
    ]
    linhas = ["FICHA DA HISTÓRIA", f"Ideia: {dados.ideia.strip()}"]
    for nome, resposta in perguntas:
        resposta = resposta.strip()
        linhas.append(f"{nome}: {resposta if resposta else '(em branco: decida você)'}")
    cenas = CENAS_POR_DURACAO.get(dados.duracao, 10)
    linhas.append(f"Duração: a história deve terminar por volta da cena {cenas}.")
    linhas.append("Escreva agora a primeira cena.")
    return "\n".join(linhas)


class Escolha(BaseModel):
    jogo_id: str
    escolha: str


@app.post("/novo")
def novo_jogo(dados: NovoJogo):
    jogo_id = uuid.uuid4().hex  # um código único para este jogo
    mensagens = [
        {"role": "system", "content": REGRAS_DO_NARRADOR},
        {"role": "user", "content": montar_ficha(dados)},
    ]
    resposta = perguntar(mensagens)
    mensagens.append({"role": "assistant", "content": json.dumps(resposta, ensure_ascii=False)})
    jogos[jogo_id] = {
        "mensagens": mensagens,
        "cena": 1,
        "total": CENAS_POR_DURACAO.get(dados.duracao, 10),
    }
    return {"jogo_id": jogo_id, **resposta}


@app.post("/escolher")
def escolher(dados: Escolha):
    if dados.jogo_id not in jogos:
        raise HTTPException(status_code=404, detail="Jogo não encontrado")
    jogo = jogos[dados.jogo_id]
    jogo["cena"] += 1
    mensagens = jogo["mensagens"]
    # Avisa a IA em que ponto da história estamos, para ela controlar o ritmo
    if jogo["cena"] >= jogo["total"]:
        andamento = f"Esta é a cena {jogo['cena']}, a ÚLTIMA: escreva o final da história."
    else:
        andamento = f"Esta é a cena {jogo['cena']} de cerca de {jogo['total']}."
    mensagens.append({"role": "user", "content": f"Escolho: {dados.escolha}\n{andamento}"})
    resposta = perguntar(mensagens)
    mensagens.append({"role": "assistant", "content": json.dumps(resposta, ensure_ascii=False)})
    return resposta

@app.get("/")
def pagina_inicial():
    return FileResponse("index.html")
