"""Regras que o código garante, não importa o que a IA responda.

Cada função devolve uma lista de erros. Lista vazia = resposta aprovada.
Os textos dos erros voltam para a IA na nova tentativa, então são escritos para ela.
"""

TAMANHO_MINIMO_DA_CENA = 80
MARGEM_PARA_FINAL_ANTECIPADO = 2  # a IA pode terminar até 2 cenas antes do previsto


def validar_cena(cena, numero_da_cena, total_de_cenas):
    erros = []

    if len(cena.cena.strip()) < TAMANHO_MINIMO_DA_CENA:
        erros.append(f"o texto da cena está curto demais (mínimo de {TAMANHO_MINIMO_DA_CENA} caracteres)")

    e_a_ultima = numero_da_cena >= total_de_cenas
    if e_a_ultima and not cena.fim:
        erros.append(f"esta é a cena {numero_da_cena}, a última: ela precisa ser o final (\"fim\": true)")

    if cena.fim:
        if numero_da_cena < total_de_cenas - MARGEM_PARA_FINAL_ANTECIPADO:
            erros.append(
                f"ainda é cedo para terminar: esta é a cena {numero_da_cena} de cerca de {total_de_cenas} "
                "(\"fim\" deve ser false e a história deve continuar)"
            )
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
