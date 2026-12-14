"""Configurações do Grimório. Mude aqui em vez de espalhar números pelo código."""

import os

# Banco de dados (um arquivo SQLite na pasta do projeto)
ARQUIVO_DO_BANCO = os.getenv("GRIMORIO_BANCO", "grimorio.db")

# IA local (Ollama)
ENDERECO_OLLAMA = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODELO = os.getenv("GRIMORIO_MODELO", "llama3.1")
TEMPERATURA = 0.8

# Quantas vezes pedir de novo quando a resposta da IA vem errada
NOVAS_TENTATIVAS = 2

# Duração da história, em número de cenas
CENAS_POR_DURACAO = {"curta": 6, "media": 10, "longa": 16}
