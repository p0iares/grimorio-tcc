"""O motor da história: criar aventura, jogar, escolher e voltar.

O caminho de uma escolha:
  1. confere se a escolha é da cena em que o jogador está;
  2. se a escolha já foi explorada, só move o jogador (não chama a IA);
  3. se não foi, monta as mensagens com o caminho do jogador e pede a cena à IA;
  4. valida a resposta e, se vier errada, pede de novo mandando os erros;
  5. salva a cena nova e liga a escolha a ela, tudo de uma vez (transação).
"""

import logging
from dataclasses import dataclass

from pydantic import ValidationError

from grimorio import config
from grimorio.banco import Aventura, Banco, Cena, Escolha, novo_id
from grimorio.llm import ErroDaIA
from grimorio.regras import CenaDaIA, Ficha, mensagem_de_correcao, montar_mensagens
from grimorio.validacao import validar_cena

registro = logging.getLogger("grimorio")


class ErroDaHistoria(Exception):
    """Pedido inválido do jogador. `status` é o código HTTP devolvido pelo site."""

    status = 400


class NaoEncontrado(ErroDaHistoria):
    status = 404


class AcaoInvalida(ErroDaHistoria):
    status = 409


class FalhaNaGeracao(ErroDaHistoria):
    status = 502


class _OutroJogadorChegouAntes(Exception):
    pass


@dataclass
class Visao:
    """O que a página precisa para mostrar o jogo."""

    aventura: Aventura
    cena: Cena
    caminho: list  # as cenas da primeira até a atual (a atual é a última)
    caminho_escolhas: list  # o texto da escolha feita em cada cena do caminho (None na atual)


class Motor:
    def __init__(self, banco: Banco, ia):
        self.banco = banco
        self.ia = ia

    # ── Criar ──

    def criar_aventura(self, ficha: Ficha, jogador_id):
        if len(ficha.ideia.strip()) < 10:
            raise ErroDaHistoria("Descreva a ideia com um pouco mais de detalhe.")
        aventura = Aventura(novo_id(), ficha.model_dump(), jogador_id)

        mensagens = montar_mensagens(ficha, caminho=[], escolha_atual=None, numero_da_cena=1)
        resposta = self._gerar(mensagens, numero_da_cena=1)

        cena = self._nova_cena(resposta, aventura.id, numero=1)
        aventura.cena_inicial_id = cena.id
        with self.banco.transacao():
            self.banco.salvar_aventura(aventura)
            self.banco.salvar_cena(cena)
            self.banco.mover_jogador(aventura.id, jogador_id, cena.id)
        return self.ver(aventura.id, jogador_id)

    # ── Ver ──

    def ver(self, aventura_id, jogador_id):
        aventura = self.banco.buscar_aventura(aventura_id)
        if not aventura:
            raise NaoEncontrado("Aventura não encontrada.")
        cena_id = self.banco.cena_atual(aventura_id, jogador_id)
        if not cena_id:  # primeira vez deste jogador nesta aventura: começa do início
            cena_id = aventura.cena_inicial_id
            with self.banco.transacao():
                self.banco.mover_jogador(aventura_id, jogador_id, cena_id)
        caminho = self.banco.caminho_ate(cena_id)
        # a escolha feita em cada cena é a que levou à cena seguinte do caminho
        feitas = [self.banco.buscar_escolha(prox.escolha_origem_id).texto for prox in caminho[1:]] + [None]
        return Visao(aventura, caminho[-1], caminho, feitas)

    # ── Escolher ──

    def escolher(self, aventura_id, jogador_id, escolha_id):
        visao = self.ver(aventura_id, jogador_id)
        if visao.cena.final:
            raise AcaoInvalida("Esta história já chegou ao fim. Volte a uma cena anterior para seguir outro caminho.")
        escolha = self.banco.buscar_escolha(escolha_id)
        if not escolha or escolha.cena_id != visao.cena.id:
            raise AcaoInvalida("Essa escolha não pertence à cena atual.")

        destino = escolha.cena_destino_id or self._gerar_proxima(visao, escolha)
        with self.banco.transacao():
            self.banco.mover_jogador(aventura_id, jogador_id, destino)
        return self.ver(aventura_id, jogador_id)

    # ── Voltar / jogar de novo a partir de uma cena ──

    def ir_para(self, aventura_id, jogador_id, cena_id):
        """Leva o jogador a qualquer cena já explorada da aventura (RF19, RF20).

        Como o estado é só "em que cena estou", o caminho (e tudo que depende dele)
        passa a ser o caminho até essa cena: nada do ramo abandonado vale (RN11).
        """
        cena = self.banco.buscar_cena(cena_id)
        if not cena or cena.aventura_id != aventura_id:
            raise NaoEncontrado("Cena não encontrada nesta aventura.")
        with self.banco.transacao():
            self.banco.mover_jogador(aventura_id, jogador_id, cena_id)
        return self.ver(aventura_id, jogador_id)

    # ── Mapa da história (o grafo de cenas inteiro) ──

    def mapa(self, aventura_id, jogador_id):
        """Todos os nós (cenas) e arestas (escolhas) da aventura, e o caminho do jogador.

        Arestas sem destino são escolhas que ninguém explorou ainda: o mapa mostra
        esses "ramos possíveis" para o jogador saber onde ainda há história a descobrir.
        """
        visao = self.ver(aventura_id, jogador_id)
        cenas = self.banco.todas_as_cenas(aventura_id)
        return {
            "cenas": [
                {"id": c.id, "numero": c.numero, "final": c.final, "pai": c.cena_pai_id, "texto": c.texto}
                for c in cenas
            ],
            "escolhas": [
                {"id": e.id, "de": c.id, "para": e.cena_destino_id, "texto": e.texto}
                for c in cenas for e in c.escolhas
            ],
            "caminho": [c.id for c in visao.caminho],
            "atual": visao.cena.id,
        }

    # ── Biblioteca ──

    def biblioteca(self):
        return self.banco.listar_aventuras()

    # ── Por dentro ──

    def _gerar_proxima(self, visao, escolha):
        ficha = Ficha(**visao.aventura.ficha)
        numero = visao.cena.numero + 1
        caminho = [
            (c.texto, [e.texto for e in c.escolhas], feita if feita is not None else escolha.texto)
            for c, feita in zip(visao.caminho, visao.caminho_escolhas)
        ]
        mensagens = montar_mensagens(ficha, caminho, escolha.texto, numero)
        resposta = self._gerar(mensagens, numero)

        nova = self._nova_cena(resposta, visao.aventura.id, numero, pai=visao.cena.id, origem=escolha.id)
        try:
            with self.banco.transacao():
                self.banco.salvar_cena(nova)
                if not self.banco.ligar_escolha(escolha.id, nova.id):
                    raise _OutroJogadorChegouAntes()  # desfaz a cena nova
        except _OutroJogadorChegouAntes:
            return self.banco.buscar_escolha(escolha.id).cena_destino_id
        return nova.id

    def _gerar(self, mensagens, numero_da_cena):
        """Pede a cena à IA e valida. Se vier errada, pede de novo mandando os erros."""
        conversa = list(mensagens)
        erros = []
        for tentativa in range(config.NOVAS_TENTATIVAS + 1):
            try:
                resposta = CenaDaIA.model_validate(self.ia.gerar(conversa))
                erros = validar_cena(resposta, numero_da_cena)
            except ErroDaIA as erro:
                erros = [str(erro)]
            except ValidationError as erro:
                erros = [f"formato inválido: {e['msg']} em {'.'.join(map(str, e['loc']))}" for e in erro.errors()[:5]]
            if not erros:
                if tentativa:
                    registro.info("cena aprovada na tentativa %d", tentativa + 1)
                return resposta
            registro.warning("tentativa %d recusada: %s", tentativa + 1, erros)
            conversa = list(mensagens) + [{"role": "user", "content": mensagem_de_correcao(erros)}]
        raise FalhaNaGeracao("A IA não conseguiu escrever uma cena válida: " + "; ".join(erros))

    @staticmethod
    def _nova_cena(resposta, aventura_id, numero, pai=None, origem=None):
        cena_id = novo_id()
        escolhas = [] if resposta.fim else [
            Escolha(novo_id(), cena_id, i, texto.strip()) for i, texto in enumerate(resposta.escolhas)
        ]
        return Cena(cena_id, aventura_id, resposta.cena.strip(), numero, resposta.fim, pai, origem, escolhas)
