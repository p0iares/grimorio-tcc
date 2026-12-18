"""O servidor do site (FastAPI). Ele só traduz os pedidos da página para o motor.

Para ligar:   uvicorn grimorio.main:app --reload
Página:       http://localhost:8000
Testes:       http://localhost:8000/docs

O jogador é identificado pelo cabeçalho X-Jogador, um código que a página cria
e guarda no navegador (o apelido e o login ficam para depois).
"""

from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from grimorio import config
from grimorio.banco import Banco
from grimorio.llm import Ollama
from grimorio.motor import ErroDaHistoria, Motor, Visao
from grimorio.regras import Ficha

PASTA_DO_PROJETO = Path(__file__).resolve().parent.parent

app = FastAPI(title="Grimório")
_motor = Motor(Banco(config.ARQUIVO_DO_BANCO), Ollama())


def motor():
    return _motor


Jogador = Annotated[str, Header(alias="X-Jogador", min_length=1)]
MotorDep = Annotated[Motor, Depends(motor)]


@app.exception_handler(ErroDaHistoria)
def erro_da_historia(_: Request, erro: ErroDaHistoria):
    return JSONResponse(status_code=erro.status, content={"erro": str(erro)})


class PedidoEscolha(BaseModel):
    escolha_id: str


class PedidoIrPara(BaseModel):
    cena_id: str


def para_json(v: Visao):
    """O que a página recebe."""
    return {
        "aventura_id": v.aventura.id,
        "ideia": v.aventura.ficha.get("ideia", ""),
        "cena": {"id": v.cena.id, "numero": v.cena.numero, "texto": v.cena.texto, "final": v.cena.final},
        "escolhas": [{"id": e.id, "texto": e.texto, "explorada": e.cena_destino_id is not None}
                     for e in v.cena.escolhas],
        # as cenas anteriores, com a escolha feita em cada uma (para mostrar a história e permitir voltar)
        "caminho": [{"cena_id": c.id, "numero": c.numero, "texto": c.texto, "escolha_feita": feita}
                    for c, feita in zip(v.caminho[:-1], v.caminho_escolhas[:-1])],
    }


@app.get("/api/aventuras")
def biblioteca(motor: MotorDep):
    return [
        {
            "aventura_id": item["aventura"].id,
            "ideia": item["aventura"].ficha.get("ideia", ""),
            "genero": item["aventura"].ficha.get("genero", ""),
            "cenas_exploradas": item["cenas_exploradas"],
            "finais": item["finais"],
            "criada_em": item["criada_em"],
        }
        for item in motor.biblioteca()
    ]


@app.get("/api/aventuras/{aventura_id}/mapa")
def mapa(aventura_id: str, motor: MotorDep, jogador: Jogador):
    return motor.mapa(aventura_id, jogador)


@app.post("/api/aventuras")
def criar_aventura(ficha: Ficha, motor: MotorDep, jogador: Jogador):
    return para_json(motor.criar_aventura(ficha, jogador))


@app.get("/api/aventuras/{aventura_id}")
def ver_aventura(aventura_id: str, motor: MotorDep, jogador: Jogador):
    return para_json(motor.ver(aventura_id, jogador))


@app.post("/api/aventuras/{aventura_id}/escolher")
def escolher(aventura_id: str, pedido: PedidoEscolha, motor: MotorDep, jogador: Jogador):
    return para_json(motor.escolher(aventura_id, jogador, pedido.escolha_id))


@app.post("/api/aventuras/{aventura_id}/ir")
def ir_para(aventura_id: str, pedido: PedidoIrPara, motor: MotorDep, jogador: Jogador):
    return para_json(motor.ir_para(aventura_id, jogador, pedido.cena_id))


@app.get("/")
def pagina_inicial():
    return FileResponse(PASTA_DO_PROJETO / "index.html")
