# Grimório: uma plataforma web para geração de livros-jogo com LLMs guiada por grafos de entidades

> 🚧 **Em desenvolvimento.** Trabalho de Conclusão de Curso, minha entrega está prevista para maio de 2027.

## Sobre o projeto

Livros-jogo são histórias em que o leitor decide o rumo da narrativa: a cada página ele escolhe uma opção e é levado a uma continuação diferente, até chegar a um dos finais possíveis.

O **Grimório** é uma plataforma web em que essas histórias **são do próprio usuário**. O usuário descreve uma ideia em texto livre, e um modelo de linguagem de grande escala (LLM) cria a aventura **cena a cena**, à medida que o jogador faz suas escolhas.

O desafio é que LLMs, sozinhos, tendem a **se perder** em histórias longas e interativas: esquecem personagens, contradizem acontecimentos anteriores e não sabem a hora de terminar. Este trabalho investiga como dar **estrutura** à geração para manter a história **coerente** e **finita**.

## Como vai funcionar

1. **Criação:** o usuário escreve uma ideia, e o LLM gera a premissa, o arco da história, os finais possíveis e a cena de abertura.
2. **Jogo:** a cada escolha do jogador, o LLM escreve a próxima cena.
3. **Grafo de cenas:** cada cena é um nó e cada escolha é uma aresta. Cenas já geradas são reaproveitadas quando outro jogador faz a mesma escolha.
4. **Grafo de entidades:** personagens, locais, organizações e itens são registrados com suas relações (ex.: *Elara mora na Aldeia de Brumas*). Antes de cada cena, o LLM recebe apenas as entidades relevantes, como uma memória estruturada da história.
5. **Regras garantidas pelo código:** o sistema confere tudo o que o LLM devolve (formato, itens, finais) e pede uma correção quando algo está errado.
6. **Fim da história:** a aventura progride pelos marcos do arco até chegar a um dos finais planejados.

## Objetivos

**Geral:** desenvolver uma plataforma web que gere livros-jogo com LLMs, usando grafos de cenas e de entidades para manter a coerência narrativa.

**Específicos:**
- Modelar a história interativa como um grafo de cenas e escolhas.
- Garantir no código as regras do livro-jogo (itens, escolhas válidas, finais).
- Implementar um grafo de entidades como memória estruturada para o LLM.
- Avaliar o impacto do grafo de entidades na coerência das histórias geradas.

## Tecnologias

| Parte | Tecnologia |
|---|---|
| Linguagem | Python 3.11+ |
| API | FastAPI |
| Banco de dados | SQLite |
| LLM | [Ollama](https://ollama.com) (modelo local), com interface para trocar de provedor |
| Validação | Pydantic |
| Testes | pytest |

## Como rodar

*Em breve.* As instruções serão adicionadas conforme o projeto avançar.

## Contexto acadêmico

Trabalho de Conclusão de Curso em **Ciência da Computação**, **cursada na Universidade Federal Rural do Rio de Janeiro (UFRRJ)**.

- **Autor:** Pedro Poiares Barros
- **Orientador:** Prof. Filipe Braida

## Licença

Distribuído sob a licença MIT. Veja [LICENSE](LICENSE).
