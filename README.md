# Xadrez em Python

Xadrez feito com pygame: dois jogadores no mesmo computador ou contra o Stockfish.

## Como rodar

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python baixar_stockfish.py   # baixa o Stockfish oficial para engine/
.venv/bin/python main.py
```

O jogo procura o Stockfish em `STOCKFISH_PATH`, depois em `engine/stockfish` e por
fim no `PATH`. Sem ele, o jogo funciona normalmente, só sem as funções da engine.

## Controles

- Clique numa peça (ou arraste) para ver e fazer os lances; passar o mouse mostra os lances possíveis.
- `T` desenha setas com todos os lances do lado que joga.
- `U`, `Backspace` ou `Ctrl+Z` desfaz o último lance.
- `S` escolhe o lado do Stockfish: ninguém → pretas → brancas.
- `+` / `-` muda o nível do Stockfish (0 a 20).
- `D` mostra a dica: uma seta verde com o melhor lance segundo o Stockfish.
- O painel mostra a avaliação da posição (positivo = vantagem das brancas).
- `F` gira o tabuleiro, `R` começa uma nova partida, `Esc` cancela a seleção.

## Testes

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests
```

<p align="center">
  <img src="https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEgVJ0tLiaDBhh0vOx3h8dZdrj8WOvpDpLKES7SoTr6uoXSiRyHgzPsZYmUt7I1f9fdsnoK7GtWUdqCp03RUXwPBKF5Z4dGCmN_jLr_kkaq3_ctSt4_YEAeYioVThxZxpCjCnN0wOY1vwHFYjadaC1z3cyi3cShoVvpB7gR8WQhW6QBCsRaQZI3UNCt7tVtK/s1884/screenshot-2026-12-11_22-08-28.png" alt="Captura de tela do maiOs" width="800">
</p>
