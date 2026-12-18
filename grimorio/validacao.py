"""Regras que o código garante, não importa o que a IA responda.

Cada função devolve uma lista de erros. Lista vazia = resposta aprovada.
Os textos dos erros voltam para a IA na nova tentativa, então são escritos para ela.

Quando a história termina é decisão da IA (não há número fixo de cenas).
A única trava é que a primeira cena não pode ser o final: sem nenhuma escolha
do leitor, não haveria jogo.
"""

TAMANHO_MINIMO_DA_CENA = 80


def validar_cena(cena, numero_da_cena):
    erros = []

    if len(cena.cena.strip()) < TAMANHO_MINIMO_DA_CENA:
        erros.append(f"o texto da cena está curto demais (mínimo de {TAMANHO_MINIMO_DA_CENA} caracteres)")

    if cena.fim:
        if numero_da_cena == 1:
            erros.append("a primeira cena não pode ser o final: o leitor ainda não fez nenhuma escolha "
                         "(\"fim\" deve ser false)")
        if cena.escolhas:
            erros.append("a cena final não pode ter escolhas (\"escolhas\": [])")
        return erros

    escolhas = [e.strip() for e in cena.escolhas]
    if not 2 <= len(escolhas) <= 3:
        erros.append("a cena precisa ter 2 ou 3 escolhas")
    if any(not e for e in escolhas):
        erros.append("há uma escolha vazia")
    if len({e.lower() for e in escolhas}) != len(escolhas):
        erros.append("há escolhas repetidas")
    return erros
