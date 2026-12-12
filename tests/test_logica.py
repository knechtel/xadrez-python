"""Valida o gerador de lances com contagens perft conhecidas."""

from xadrez.logica import Jogo


def perft(jogo: Jogo, profundidade: int) -> int:
    if profundidade == 0:
        return 1
    total = 0
    for lance in jogo.todos_lances_legais():
        jogo.jogar(lance)
        total += perft(jogo, profundidade - 1)
        jogo.desfazer()
    return total


def test_perft_posicao_inicial():
    jogo = Jogo()
    assert [perft(jogo, d) for d in (1, 2, 3)] == [20, 400, 8902]


def test_mate_do_pastor():
    jogo = Jogo()
    for de, para in [((6, 4), (4, 4)), ((1, 4), (3, 4)), ((7, 5), (4, 2)), ((0, 1), (2, 2)),
                     ((7, 3), (3, 7)), ((0, 6), (2, 5)), ((3, 7), (1, 5))]:
        lance = next(m for m in jogo.lances_legais(*de) if m.para == para)
        jogo.jogar(lance)
    assert jogo.status() == "Xeque-mate! Brancas vencem."
    assert jogo.notacao[-1] == "Qxf7#"


def carregar_fen(fen: str) -> Jogo:
    jogo = Jogo()
    pos, vez, roques, ep = fen.split()[:4]
    jogo.tabuleiro = [[None] * 8 for _ in range(8)]
    for l, linha in enumerate(pos.split("/")):
        c = 0
        for ch in linha:
            if ch.isdigit():
                c += int(ch)
            else:
                jogo.tabuleiro[l][c] = ("w" if ch.isupper() else "b") + ch.upper()
                c += 1
    jogo.vez = vez
    jogo.roques = {"w": {"K": "K" in roques, "Q": "Q" in roques},
                   "b": {"K": "k" in roques, "Q": "q" in roques}}
    jogo.casa_en_passant = None if ep == "-" else (8 - int(ep[1]), "abcdefgh".index(ep[0]))
    return jogo


def test_perft_kiwipete_roque_en_passant_promocao():
    jogo = carregar_fen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -")
    assert [perft(jogo, d) for d in (1, 2, 3)] == [48, 2039, 97862]


def test_perft_posicao_3():
    jogo = carregar_fen("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -")
    assert [perft(jogo, d) for d in (1, 2, 3, 4)] == [14, 191, 2812, 43238]


def test_fen_e_uci():
    jogo = Jogo()
    assert jogo.fen() == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    jogo.jogar(jogo.lance_de_uci("e2e4"))
    assert jogo.fen() == "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
    assert jogo.comando_posicao_uci().endswith("moves e2e4")
    jogo.desfazer()
    assert jogo.lances == [] and "moves" not in jogo.comando_posicao_uci()
