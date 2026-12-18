"""Banco de dados (SQLite): onde o grafo de cenas fica guardado.

O GRAFO DE CENAS
- cada linha de `cenas` é um NÓ;
- cada linha de `escolhas` é uma ARESTA: sai de uma cena (`cena_id`)
  e leva a outra (`cena_destino_id`), que fica vazia até alguém escolher;
- cada cena guarda de onde veio (`cena_pai_id`, `escolha_origem_id`).

Como cada cena tem um pai só, a história é uma ÁRVORE: o caminho da primeira
cena até qualquer outra é único. Por isso o estado do jogador é só "em que cena
ele está": o caminho, e depois o inventário, dá para recalcular a qualquer hora.
Voltar para uma cena = mudar a cena atual.
"""

import json
import sqlite3
import uuid
from dataclasses import dataclass, field

ESQUEMA = """
CREATE TABLE IF NOT EXISTS aventuras (
    id TEXT PRIMARY KEY,
    ficha TEXT NOT NULL,              -- as respostas do formulário, em JSON
    criada_por TEXT NOT NULL,
    cena_inicial_id TEXT,
    criada_em TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS cenas (
    id TEXT PRIMARY KEY,
    aventura_id TEXT NOT NULL REFERENCES aventuras(id),
    texto TEXT NOT NULL,
    numero INTEGER NOT NULL,          -- 1 = primeira cena
    final INTEGER NOT NULL DEFAULT 0,
    cena_pai_id TEXT REFERENCES cenas(id),
    escolha_origem_id TEXT,           -- a escolha (aresta) que levou até aqui
    criada_em TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS escolhas (
    id TEXT PRIMARY KEY,
    cena_id TEXT NOT NULL REFERENCES cenas(id),
    ordem INTEGER NOT NULL,
    texto TEXT NOT NULL,
    cena_destino_id TEXT REFERENCES cenas(id)  -- vazia = ainda não explorada
);
CREATE TABLE IF NOT EXISTS estados (
    aventura_id TEXT NOT NULL REFERENCES aventuras(id),
    jogador_id TEXT NOT NULL,
    cena_atual_id TEXT NOT NULL REFERENCES cenas(id),
    PRIMARY KEY (aventura_id, jogador_id)
);
CREATE INDEX IF NOT EXISTS idx_cenas_aventura ON cenas(aventura_id);
CREATE INDEX IF NOT EXISTS idx_escolhas_cena ON escolhas(cena_id);
"""


def novo_id():
    return uuid.uuid4().hex


@dataclass
class Escolha:
    id: str
    cena_id: str
    ordem: int
    texto: str
    cena_destino_id: str | None = None


@dataclass
class Cena:
    id: str
    aventura_id: str
    texto: str
    numero: int
    final: bool = False
    cena_pai_id: str | None = None
    escolha_origem_id: str | None = None
    escolhas: list[Escolha] = field(default_factory=list)


@dataclass
class Aventura:
    id: str
    ficha: dict
    criada_por: str
    cena_inicial_id: str | None = None


class Banco:
    def __init__(self, arquivo=":memory:"):
        self.conexao = sqlite3.connect(arquivo, check_same_thread=False)
        self.conexao.row_factory = sqlite3.Row
        self.conexao.execute("PRAGMA foreign_keys = ON")
        self.conexao.executescript(ESQUEMA)
        self._atualizar_banco_antigo()

    def _atualizar_banco_antigo(self):
        """Bancos criados antes do fim por demanda têm a coluna total_de_cenas. Ela sai."""
        colunas = {linha["name"] for linha in self.conexao.execute("PRAGMA table_info(aventuras)")}
        if "total_de_cenas" in colunas:
            self.conexao.execute("ALTER TABLE aventuras DROP COLUMN total_de_cenas")
            self.conexao.commit()

    def transacao(self):
        """Use com `with`: grava tudo no final, ou desfaz tudo se der erro."""
        return self.conexao

    # ── Aventuras ──

    def salvar_aventura(self, a):
        self.conexao.execute(
            "INSERT INTO aventuras (id, ficha, criada_por, cena_inicial_id) VALUES (?,?,?,?)",
            (a.id, json.dumps(a.ficha, ensure_ascii=False), a.criada_por, a.cena_inicial_id),
        )

    def buscar_aventura(self, aventura_id):
        linha = self.conexao.execute("SELECT * FROM aventuras WHERE id = ?", (aventura_id,)).fetchone()
        if not linha:
            return None
        return Aventura(linha["id"], json.loads(linha["ficha"]), linha["criada_por"],
                        linha["cena_inicial_id"])

    # ── Cenas (nós) e escolhas (arestas) ──

    def salvar_cena(self, c):
        self.conexao.execute(
            "INSERT INTO cenas (id, aventura_id, texto, numero, final, cena_pai_id, escolha_origem_id)"
            " VALUES (?,?,?,?,?,?,?)",
            (c.id, c.aventura_id, c.texto, c.numero, int(c.final), c.cena_pai_id, c.escolha_origem_id),
        )
        for e in c.escolhas:
            self.conexao.execute(
                "INSERT INTO escolhas (id, cena_id, ordem, texto, cena_destino_id) VALUES (?,?,?,?,?)",
                (e.id, c.id, e.ordem, e.texto, e.cena_destino_id),
            )

    def buscar_cena(self, cena_id):
        linha = self.conexao.execute("SELECT * FROM cenas WHERE id = ?", (cena_id,)).fetchone()
        if not linha:
            return None
        escolhas = [
            Escolha(e["id"], e["cena_id"], e["ordem"], e["texto"], e["cena_destino_id"])
            for e in self.conexao.execute("SELECT * FROM escolhas WHERE cena_id = ? ORDER BY ordem", (cena_id,))
        ]
        return Cena(linha["id"], linha["aventura_id"], linha["texto"], linha["numero"], bool(linha["final"]),
                    linha["cena_pai_id"], linha["escolha_origem_id"], escolhas)

    def buscar_escolha(self, escolha_id):
        e = self.conexao.execute("SELECT * FROM escolhas WHERE id = ?", (escolha_id,)).fetchone()
        return Escolha(e["id"], e["cena_id"], e["ordem"], e["texto"], e["cena_destino_id"]) if e else None

    def ligar_escolha(self, escolha_id, cena_destino_id):
        """Grava a aresta, mas só se ela ainda estiver vazia.

        Devolve False se outro jogador ligou essa escolha antes (os dois clicaram
        ao mesmo tempo): aí quem chegou depois usa a cena de quem chegou antes.
        """
        cursor = self.conexao.execute(
            "UPDATE escolhas SET cena_destino_id = ? WHERE id = ? AND cena_destino_id IS NULL",
            (cena_destino_id, escolha_id),
        )
        return cursor.rowcount == 1

    def caminho_ate(self, cena_id):
        """As cenas da primeira até `cena_id`, subindo pelos pais (a árvore garante um caminho só)."""
        caminho = []
        atual = self.buscar_cena(cena_id)
        while atual:
            caminho.append(atual)
            atual = self.buscar_cena(atual.cena_pai_id) if atual.cena_pai_id else None
        return list(reversed(caminho))

    def todas_as_cenas(self, aventura_id):
        """Todos os nós da aventura (vai servir para desenhar o mapa da história)."""
        ids = self.conexao.execute("SELECT id FROM cenas WHERE aventura_id = ? ORDER BY numero, criada_em",
                                   (aventura_id,))
        return [self.buscar_cena(linha["id"]) for linha in ids]

    def listar_aventuras(self):
        """Todas as aventuras, das mais novas para as mais antigas, com alguns números."""
        linhas = self.conexao.execute(
            """SELECT a.*,
                      (SELECT COUNT(*) FROM cenas c WHERE c.aventura_id = a.id) AS cenas_exploradas,
                      (SELECT COUNT(*) FROM cenas c WHERE c.aventura_id = a.id AND c.final = 1) AS finais
               FROM aventuras a ORDER BY a.criada_em DESC, a.rowid DESC"""
        )
        return [
            {
                "aventura": Aventura(l["id"], json.loads(l["ficha"]), l["criada_por"],
                                     l["cena_inicial_id"]),
                "criada_em": l["criada_em"],
                "cenas_exploradas": l["cenas_exploradas"],
                "finais": l["finais"],
            }
            for l in linhas
        ]

    # ── Estado do jogador ──

    def cena_atual(self, aventura_id, jogador_id):
        linha = self.conexao.execute(
            "SELECT cena_atual_id FROM estados WHERE aventura_id = ? AND jogador_id = ?", (aventura_id, jogador_id)
        ).fetchone()
        return linha["cena_atual_id"] if linha else None

    def mover_jogador(self, aventura_id, jogador_id, cena_id):
        self.conexao.execute(
            "INSERT INTO estados (aventura_id, jogador_id, cena_atual_id) VALUES (?,?,?)"
            " ON CONFLICT(aventura_id, jogador_id) DO UPDATE SET cena_atual_id = excluded.cena_atual_id",
            (aventura_id, jogador_id, cena_id),
        )
