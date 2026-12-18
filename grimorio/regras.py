"""As regras do narrador e a montagem das mensagens enviadas à IA."""

import json

from pydantic import BaseModel


class CenaDaIA(BaseModel):
    """O molde que a resposta da IA precisa seguir."""

    cena: str
    escolhas: list[str] = []
    fim: bool = False


# O mesmo molde, no formato que o Ollama entende (JSON Schema)
FORMATO_DA_CENA = CenaDaIA.model_json_schema()


class Ficha(BaseModel):
    """As respostas do formulário de criação. Só a ideia é obrigatória."""

    ideia: str
    genero: str = ""
    cenario: str = ""
    protagonista: str = ""
    objetivo: str = ""
    conflito: str = ""
    detalhe: str = ""


REGRAS_DO_NARRADOR = """Você é o narrador de um livro-jogo em português do Brasil.
Escreva em segunda pessoa ("você"), em 2 ou 3 parágrafos por cena.
Cada cena termina com exatamente 3 escolhas curtas para o leitor.
Quando o leitor escolher, continue a partir da escolha dele. Se mudar de lugar, mostre a transição.
Crie nomes originais para personagens e lugares, evitando clichês de fantasia.
Siga a FICHA DA HISTÓRIA enviada pelo leitor: gênero, cenário, protagonista, objetivo, conflito e detalhes.
Quando um item da ficha estiver em branco, decida você, de forma original e coerente com o resto.
Dê ritmo à história: cada cena avança um passo, sem pular acontecimentos importantes.
A história NÃO tem número fixo de cenas: você decide quando ela termina, como um autor.
Ela pode acabar em poucas cenas ou passar de cem, conforme o que a trama pedir.
Termine somente quando a história chegar a um desfecho de verdade: o objetivo do protagonista
foi alcançado, perdido para sempre, ou a escolha do leitor levou a um fim sem volta.
Não termine só porque a história está longa, e não enrole quando o desfecho já chegou.
Na cena final, "escolhas" vazio e "fim" verdadeiro.
Responda SEMPRE em JSON neste formato:
{"cena": "texto da cena", "escolhas": ["escolha 1", "escolha 2", "escolha 3"], "fim": false}"""


def montar_ficha(ficha):
    """Transforma as respostas do formulário num texto organizado para a IA."""
    perguntas = [
        ("Gênero e tom", ficha.genero),
        ("Onde e quando", ficha.cenario),
        ("Protagonista (o leitor)", ficha.protagonista),
        ("Objetivo do protagonista", ficha.objetivo),
        ("O que está no caminho", ficha.conflito),
        ("Um detalhe único", ficha.detalhe),
    ]
    linhas = ["FICHA DA HISTÓRIA", f"Ideia: {ficha.ideia.strip()}"]
    for nome, resposta in perguntas:
        resposta = resposta.strip()
        linhas.append(f"{nome}: {resposta if resposta else '(em branco: decida você)'}")
    return "\n".join(linhas)


def andamento(numero_da_cena):
    """Diz à IA em que cena estamos (ela não sabe contar sozinha). Não há limite:
    o número é só uma referência para ela sentir o tamanho da história até aqui."""
    if numero_da_cena == 1:
        return "Esta é a cena 1."
    return f"Esta é a cena {numero_da_cena}. Continue, ou termine se a história chegou ao desfecho."


def montar_mensagens(ficha, caminho, escolha_atual, numero_da_cena):
    """Monta a conversa enviada à IA para gerar a próxima cena.

    MEMÓRIA ATUAL (configuração A do experimento): o caminho inteiro do jogador,
    da primeira cena até a atual. Como a história é uma árvore, o caminho até
    uma cena é sempre o mesmo, então cada ramo só "lembra" do próprio ramo.

    caminho: lista de (texto_da_cena, escolhas_da_cena, escolha_feita_nela),
             da primeira cena até a atual. Na cena atual, escolha_feita = escolha_atual.
    escolha_atual: None quando é a primeira cena.
    """
    mensagens = [
        {"role": "system", "content": REGRAS_DO_NARRADOR},
        {"role": "user", "content": montar_ficha(ficha)},
    ]
    for texto, escolhas, escolha_feita in caminho:
        cena_como_json = json.dumps({"cena": texto, "escolhas": escolhas, "fim": False}, ensure_ascii=False)
        mensagens.append({"role": "assistant", "content": cena_como_json})
        if escolha_feita is not None:
            mensagens.append({"role": "user", "content": f"Escolho: {escolha_feita}"})

    aviso = andamento(numero_da_cena)
    if escolha_atual is None:  # primeira cena: o aviso vai junto da ficha
        mensagens[-1]["content"] += f"\n{aviso}\nEscreva agora a primeira cena."
    else:
        mensagens[-1]["content"] += f"\n{aviso}"
    return mensagens


def mensagem_de_correcao(erros):
    """Quando a resposta vem errada, devolvemos os erros para a IA corrigir."""
    lista = "\n".join(f"- {erro}" for erro in erros)
    return f"Sua resposta anterior foi recusada pelos motivos abaixo. Corrija e responda de novo, só com o JSON:\n{lista}"
