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
