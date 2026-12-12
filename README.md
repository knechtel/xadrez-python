# Xadrez em Python

Xadrez para dois jogadores no mesmo computador (brancas e pretas), feito com pygame.

## Como rodar

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

## Controles

- Clique numa peça (ou arraste) para ver e fazer os lances; passar o mouse mostra os lances possíveis.
- `T` desenha setas com todos os lances do lado que joga.
- `U`, `Backspace` ou `Ctrl+Z` desfaz o último lance.
- `F` gira o tabuleiro, `R` começa uma nova partida, `Esc` cancela a seleção.

## Testes

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests
```

<p align="center">
  <img src="https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEgVJ0tLiaDBhh0vOx3h8dZdrj8WOvpDpLKES7SoTr6uoXSiRyHgzPsZYmUt7I1f9fdsnoK7GtWUdqCp03RUXwPBKF5Z4dGCmN_jLr_kkaq3_ctSt4_YEAeYioVThxZxpCjCnN0wOY1vwHFYjadaC1z3cyi3cShoVvpB7gR8WQhW6QBCsRaQZI3UNCt7tVtK/s1884/screenshot-2026-12-11_22-08-28.png" alt="Captura de tela do maiOs" width="800">
</p>
