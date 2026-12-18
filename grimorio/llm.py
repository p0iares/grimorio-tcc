"""Conversa com a IA.

O resto do sistema só chama `ia.gerar(mensagens)`. Por isso dá para trocar
a IA de verdade (Ollama) por uma IA falsa nos testes, sem mexer no motor.
"""

import json

import requests

from grimorio import config
from grimorio.regras import FORMATO_DA_CENA


class ErroDaIA(Exception):
    """A IA não respondeu, ou respondeu algo que não é JSON."""


class Ollama:
    def gerar(self, mensagens):
        try:
            resposta = requests.post(
                f"{config.ENDERECO_OLLAMA}/api/chat",
                json={
                    "model": config.MODELO,
                    "messages": mensagens,
                    "format": FORMATO_DA_CENA,  # obriga a resposta a seguir o molde
                    "options": {"temperature": config.TEMPERATURA, "num_ctx": config.CONTEXTO},
                    "stream": False,
                },
                timeout=300,
            )
            resposta.raise_for_status()
            texto = resposta.json()["message"]["content"]
            return json.loads(texto)
        except (requests.RequestException, KeyError, ValueError) as erro:
            raise ErroDaIA(f"Falha ao falar com a IA: {erro}") from erro


class IAFalsa:
    """Para testes: devolve respostas prontas e guarda as mensagens recebidas."""

    def __init__(self, responder=None, respostas=None):
        self.responder = responder  # função (mensagens) -> dict
        self.respostas = list(respostas or [])  # fila de respostas prontas
        self.chamadas = []

    def gerar(self, mensagens):
        self.chamadas.append(mensagens)
        if self.respostas:
            return self.respostas.pop(0)
        return self.responder(mensagens)
