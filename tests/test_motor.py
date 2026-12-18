"""Testes do motor com uma IA falsa (não precisa do Ollama ligado).

Rodar:  pytest
"""

import re
import sqlite3

import pytest

from grimorio.banco import Banco
from grimorio.llm import IAFalsa
from grimorio.motor import AcaoInvalida, FalhaNaGeracao, Motor
from grimorio.regras import Ficha

TEXTO = "Você atravessa a névoa do porto, ouvindo o ranger das cordas e o grito distante das gaivotas. "


def numero_da_cena(mensagens):
    """O aviso "Esta é a cena N" está na última mensagem do jogador que o contém
    (numa nova tentativa, a última mensagem é a de correção)."""
    ultima = next(m["content"] for m in reversed(mensagens) if "Esta é a cena" in m["content"])
    return int(re.search(r"Esta é a cena (\d+)", ultima).group(1))


def ia_que_termina_na_cena(fim):
    """Uma IA falsa que 'decide' terminar a história na cena `fim` (None = nunca termina)."""
    def responder(mensagens):
        numero = numero_da_cena(mensagens)
        if numero == fim:
            return {"cena": TEXTO * 2 + f"[final na cena {numero}]", "escolhas": [], "fim": True}
        return ia_previsivel(mensagens)
    return responder


def ia_previsivel(mensagens):
    """Responde sempre uma cena válida, que continua a história."""
    numero = numero_da_cena(mensagens)
    return {
        "cena": TEXTO * 2 + f"[cena {numero}]",
        "escolhas": [f"Subir ao farol ({numero})", f"Ir ao cais ({numero})", f"Esperar ({numero})"],
        "fim": False,
    }


@pytest.fixture
def jogo():
    ia = IAFalsa(responder=ia_previsivel)
    motor = Motor(Banco(":memory:"), ia)
    visao = motor.criar_aventura(Ficha(ideia="Um farol que acende sozinho"), "ana")
    return motor, ia, visao


def test_criar_aventura_gera_e_salva_a_primeira_cena(jogo):
    motor, ia, visao = jogo
    assert visao.cena.numero == 1
    assert len(visao.cena.escolhas) == 3
    assert "NÃO tem número fixo de cenas" in ia.chamadas[0][0]["content"]
    assert "FICHA DA HISTÓRIA" in ia.chamadas[0][1]["content"]
    assert "(em branco: decida você)" in ia.chamadas[0][1]["content"]


def test_escolha_gera_proxima_cena_e_liga_a_aresta(jogo):
    motor, ia, visao = jogo
    escolha = visao.cena.escolhas[0]
    nova = motor.escolher(visao.aventura.id, "ana", escolha.id)
    assert nova.cena.numero == 2
    assert motor.banco.buscar_escolha(escolha.id).cena_destino_id == nova.cena.id
    assert [c.numero for c in nova.caminho] == [1, 2]


def test_escolha_ja_explorada_reaproveita_sem_chamar_a_ia(jogo):
    motor, ia, visao = jogo
    escolha = visao.cena.escolhas[0]
    a = motor.escolher(visao.aventura.id, "ana", escolha.id)
    chamadas = len(ia.chamadas)
    b = motor.escolher(visao.aventura.id, "bia", motor.ver(visao.aventura.id, "bia").cena.escolhas[0].id)
    assert b.cena.id == a.cena.id
    assert len(ia.chamadas) == chamadas


def test_retomar_volta_para_a_mesma_cena(jogo):
    motor, ia, visao = jogo
    nova = motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id)
    assert motor.ver(visao.aventura.id, "ana").cena.id == nova.cena.id


def test_escolha_de_outra_cena_e_recusada(jogo):
    motor, ia, visao = jogo
    motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id)
    with pytest.raises(AcaoInvalida):
        motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[1].id)


def test_voltar_e_escolher_outro_ramo(jogo):
    """RF19 + RN11: ao voltar, o ramo novo não 'lembra' do ramo abandonado."""
    motor, ia, visao = jogo
    aid = visao.aventura.id
    ramo_a = motor.escolher(aid, "ana", visao.cena.escolhas[0].id)  # cena 2 do ramo A
    motor.escolher(aid, "ana", ramo_a.cena.escolhas[0].id)  # cena 3 do ramo A

    voltou = motor.ir_para(aid, "ana", visao.cena.id)
    assert voltou.cena.id == visao.cena.id and len(voltou.caminho) == 1

    ramo_b = motor.escolher(aid, "ana", visao.cena.escolhas[1].id)
    assert ramo_b.cena.id != ramo_a.cena.id
    mensagens_do_ramo_b = " ".join(m["content"] for m in ia.chamadas[-1])
    assert "Subir ao farol (1)" in mensagens_do_ramo_b  # a escolha do ramo A aparece só como opção da cena 1...
    assert "Escolho: Subir ao farol (1)" not in mensagens_do_ramo_b  # ...mas não como escolha feita
    assert "[cena 2]" not in mensagens_do_ramo_b  # a cena do ramo abandonado não vaza


def test_jogar_de_novo_a_partir_de_qualquer_cena(jogo):
    """RF20: outro jogador pode começar de uma cena já explorada."""
    motor, ia, visao = jogo
    cena2 = motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id).cena
    bia = motor.ir_para(visao.aventura.id, "bia", cena2.id)
    assert bia.cena.id == cena2.id and [c.numero for c in bia.caminho] == [1, 2]


def jogar_ate_o_fim(motor, v, limite=500):
    while not v.cena.final and v.cena.numero < limite:
        v = motor.escolher(v.aventura.id, "ana", v.cena.escolhas[0].id)
    return v


def test_historia_termina_quando_a_ia_decide(jogo):
    """Fim por demanda: a IA termina cedo e o sistema aceita."""
    motor, ia, visao = jogo
    ia.responder = ia_que_termina_na_cena(5)
    v = jogar_ate_o_fim(motor, visao)
    assert v.cena.final and v.cena.numero == 5
    with pytest.raises(AcaoInvalida):
        motor.escolher(v.aventura.id, "ana", "qualquer")


def test_historia_pode_ser_bem_longa(jogo):
    """Não há teto: enquanto a IA não decidir terminar, a história continua."""
    motor, ia, visao = jogo
    ia.responder = ia_que_termina_na_cena(60)
    v = jogar_ate_o_fim(motor, visao)
    assert v.cena.final and v.cena.numero == 60
    assert len(v.caminho) == 60


def test_aviso_de_andamento_nao_tem_limite(jogo):
    motor, ia, visao = jogo
    v = motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id)
    aviso = ia.chamadas[-1][-1]["content"]
    assert "Esta é a cena 2." in aviso
    assert "cerca de" not in aviso and "ÚLTIMA" not in aviso


def test_resposta_errada_e_corrigida_na_nova_tentativa(jogo):
    motor, ia, visao = jogo
    ia.respostas.append({"cena": "curta", "escolhas": ["a"], "fim": False})  # errada
    nova = motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id)
    assert nova.cena.numero == 2
    assert "recusada" in ia.chamadas[-1][-1]["content"]


def test_final_na_cena_2_e_aceito(jogo):
    motor, ia, visao = jogo
    ia.respostas.append({"cena": TEXTO * 2, "escolhas": [], "fim": True})
    nova = motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id)
    assert nova.cena.final and nova.cena.numero == 2


def test_primeira_cena_nao_pode_ser_o_final():
    ia = IAFalsa(responder=ia_previsivel)
    ia.respostas.append({"cena": TEXTO * 2, "escolhas": [], "fim": True})  # tenta acabar antes de começar
    motor = Motor(Banco(":memory:"), ia)
    visao = motor.criar_aventura(Ficha(ideia="Um farol que acende sozinho"), "ana")
    assert not visao.cena.final and len(visao.cena.escolhas) == 3
    assert "primeira cena não pode ser o final" in ia.chamadas[-1][-1]["content"]


def test_falha_depois_das_tentativas_nao_muda_o_estado(jogo):
    motor, ia, visao = jogo
    ia.respostas += [{"cena": "x", "escolhas": [], "fim": False}] * 3
    with pytest.raises(FalhaNaGeracao):
        motor.escolher(visao.aventura.id, "ana", visao.cena.escolhas[0].id)
    assert motor.ver(visao.aventura.id, "ana").cena.id == visao.cena.id


def test_dois_jogadores_na_mesma_escolha_ao_mesmo_tempo(jogo):
    """Enquanto a IA escreve para a Ana, a Bia faz a mesma escolha e termina antes."""
    motor, ia, visao = jogo
    escolha = visao.cena.escolhas[0]
    motor.ver(visao.aventura.id, "bia")

    def responder_com_corrida(mensagens):
        ia.responder = ia_previsivel
        motor.escolher(visao.aventura.id, "bia", escolha.id)  # Bia grava primeiro
        return ia_previsivel(mensagens)

    ia.responder = responder_com_corrida
    ana = motor.escolher(visao.aventura.id, "ana", escolha.id)
    bia = motor.ver(visao.aventura.id, "bia")
    assert ana.cena.id == bia.cena.id
    total = motor.banco.conexao.execute("SELECT COUNT(*) FROM cenas WHERE numero = 2").fetchone()[0]
    assert total == 1


def test_mapa_mostra_o_grafo_inteiro_e_o_caminho(jogo):
    motor, ia, visao = jogo
    aid = visao.aventura.id
    ramo_a = motor.escolher(aid, "ana", visao.cena.escolhas[0].id)
    motor.ir_para(aid, "ana", visao.cena.id)
    ramo_b = motor.escolher(aid, "ana", visao.cena.escolhas[1].id)

    mapa = motor.mapa(aid, "ana")
    assert len(mapa["cenas"]) == 3  # cena 1 + um nó em cada ramo
    exploradas = [e for e in mapa["escolhas"] if e["para"]]
    assert {e["para"] for e in exploradas} == {ramo_a.cena.id, ramo_b.cena.id}
    assert len(mapa["escolhas"]) == 9  # 3 escolhas em cada uma das 3 cenas
    assert mapa["caminho"] == [visao.cena.id, ramo_b.cena.id]
    assert mapa["atual"] == ramo_b.cena.id


def test_biblioteca_lista_as_aventuras(jogo):
    motor, ia, visao = jogo
    motor.criar_aventura(Ficha(ideia="Uma estação espacial em silêncio"), "bia")
    itens = motor.biblioteca()
    assert len(itens) == 2
    assert itens[0]["aventura"].ficha["ideia"] == "Uma estação espacial em silêncio"  # a mais nova primeiro
    assert itens[1]["cenas_exploradas"] == 1


def test_banco_antigo_perde_a_coluna_de_duracao(tmp_path):
    """Um grimorio.db criado com a duração fixa continua funcionando."""
    arquivo = tmp_path / "antigo.db"
    antigo = sqlite3.connect(arquivo)
    antigo.executescript("""
        CREATE TABLE aventuras (id TEXT PRIMARY KEY, ficha TEXT NOT NULL, total_de_cenas INTEGER NOT NULL,
            criada_por TEXT NOT NULL, cena_inicial_id TEXT, criada_em TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO aventuras (id, ficha, total_de_cenas, criada_por)
            VALUES ('a1', '{"ideia": "Um farol antigo", "duracao": "curta"}', 6, 'ana');
    """)
    antigo.commit()
    antigo.close()

    banco = Banco(str(arquivo))
    colunas = {l["name"] for l in banco.conexao.execute("PRAGMA table_info(aventuras)")}
    assert "total_de_cenas" not in colunas
    assert banco.buscar_aventura("a1").ficha["ideia"] == "Um farol antigo"
