"""Regras do xadrez: geração de lances legais, xeque, mate, roque, en passant e promoção."""

from __future__ import annotations

import copy
from dataclasses import dataclass

BRANCO, PRETO = "w", "b"
COLUNAS = "abcdefgh"

DIR_TORRE = [(1, 0), (-1, 0), (0, 1), (0, -1)]
DIR_BISPO = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
SALTOS_CAVALO = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]
DIR_REI = DIR_TORRE + DIR_BISPO


def oponente(cor: str) -> str:
    return PRETO if cor == BRANCO else BRANCO


def dentro(l: int, c: int) -> bool:
    return 0 <= l < 8 and 0 <= c < 8


def nome_casa(l: int, c: int) -> str:
    return f"{COLUNAS[c]}{8 - l}"


@dataclass(frozen=True)
class Lance:
    de: tuple[int, int]
    para: tuple[int, int]
    promocao: str | None = None  # "Q", "R", "B", "N"
    roque: bool = False
    en_passant: bool = False

    def uci(self) -> str:
        """Lance no formato UCI usado pelo Stockfish, ex.: e2e4, e7e8q."""
        return nome_casa(*self.de) + nome_casa(*self.para) + (self.promocao or "").lower()


class Jogo:
    """Estado da partida. Linha 0 = oitava fileira (lado das pretas)."""

    def __init__(self) -> None:
        self.tabuleiro: list[list[str | None]] = [[None] * 8 for _ in range(8)]
        ordem = ["R", "N", "B", "Q", "K", "B", "N", "R"]
        for c, p in enumerate(ordem):
            self.tabuleiro[0][c] = PRETO + p
            self.tabuleiro[7][c] = BRANCO + p
            self.tabuleiro[1][c] = PRETO + "P"
            self.tabuleiro[6][c] = BRANCO + "P"
        self.vez = BRANCO
        # direitos de roque: K = lado do rei, Q = lado da dama
        self.roques = {BRANCO: {"K": True, "Q": True}, PRETO: {"K": True, "Q": True}}
        self.casa_en_passant: tuple[int, int] | None = None
        self.meio_lances = 0  # para a regra dos 50 lances
        self.historico: list[dict] = []  # estados anteriores (para desfazer)
        self.notacao: list[str] = []
        self.lances: list[Lance] = []  # lances jogados, em ordem
        self.ultimo_lance: Lance | None = None
        self.posicoes: dict[str, int] = {}
        self._registrar_posicao()
        self.fen_inicial = self.fen()

    # --------------------------------------------------------------------- FEN
    def fen(self) -> str:
        linhas = []
        for linha in self.tabuleiro:
            s, vazias = "", 0
            for p in linha:
                if p is None:
                    vazias += 1
                    continue
                if vazias:
                    s, vazias = s + str(vazias), 0
                s += p[1] if p[0] == BRANCO else p[1].lower()
            linhas.append(s + (str(vazias) if vazias else ""))
        roques = "".join(
            letra for cor, lado, letra in ((BRANCO, "K", "K"), (BRANCO, "Q", "Q"), (PRETO, "K", "k"), (PRETO, "Q", "q"))
            if self.roques[cor][lado]
        ) or "-"
        ep = nome_casa(*self.casa_en_passant) if self.casa_en_passant else "-"
        return f"{'/'.join(linhas)} {self.vez} {roques} {ep} {self.meio_lances} {len(self.lances) // 2 + 1}"

    def comando_posicao_uci(self) -> str:
        """Comando 'position' com o histórico completo (o Stockfish vê repetições)."""
        cmd = f"position fen {self.fen_inicial}"
        if self.lances:
            cmd += " moves " + " ".join(m.uci() for m in self.lances)
        return cmd

    def lance_de_uci(self, texto: str) -> Lance | None:
        for m in self.todos_lances_legais():
            if m.uci() == texto:
                return m
        return None

    # ------------------------------------------------------------------ ataques
    def casa_atacada(self, l: int, c: int, por: str, tab=None) -> bool:
        tab = tab or self.tabuleiro
        # peões
        dl = 1 if por == BRANCO else -1  # peão branco ataca "para cima" (linha menor)
        for dc in (-1, 1):
            ll, cc = l + dl, c + dc
            if dentro(ll, cc) and tab[ll][cc] == por + "P":
                return True
        # cavalos
        for dl2, dc2 in SALTOS_CAVALO:
            ll, cc = l + dl2, c + dc2
            if dentro(ll, cc) and tab[ll][cc] == por + "N":
                return True
        # rei
        for dl2, dc2 in DIR_REI:
            ll, cc = l + dl2, c + dc2
            if dentro(ll, cc) and tab[ll][cc] == por + "K":
                return True
        # peças deslizantes
        for dirs, tipos in ((DIR_TORRE, "RQ"), (DIR_BISPO, "BQ")):
            for dl2, dc2 in dirs:
                ll, cc = l + dl2, c + dc2
                while dentro(ll, cc):
                    p = tab[ll][cc]
                    if p:
                        if p[0] == por and p[1] in tipos:
                            return True
                        break
                    ll += dl2
                    cc += dc2
        return False

    def posicao_rei(self, cor: str, tab=None) -> tuple[int, int]:
        tab = tab or self.tabuleiro
        for l in range(8):
            for c in range(8):
                if tab[l][c] == cor + "K":
                    return l, c
        raise ValueError("rei não encontrado")

    def em_xeque(self, cor: str | None = None) -> bool:
        cor = cor or self.vez
        l, c = self.posicao_rei(cor)
        return self.casa_atacada(l, c, oponente(cor))

    # ------------------------------------------------------------ pseudo-lances
    def _pseudo_lances(self, l: int, c: int) -> list[Lance]:
        peca = self.tabuleiro[l][c]
        if not peca:
            return []
        cor, tipo = peca[0], peca[1]
        tab = self.tabuleiro
        lances: list[Lance] = []

        def add(ll, cc, **kw):
            lances.append(Lance((l, c), (ll, cc), **kw))

        if tipo == "P":
            passo = -1 if cor == BRANCO else 1
            inicio = 6 if cor == BRANCO else 1
            ultima = 0 if cor == BRANCO else 7

            def add_peao(ll, cc, **kw):
                if ll == ultima:
                    for prom in "QRBN":
                        add(ll, cc, promocao=prom, **kw)
                else:
                    add(ll, cc, **kw)

            ll = l + passo
            if dentro(ll, c) and tab[ll][c] is None:
                add_peao(ll, c)
                ll2 = l + 2 * passo
                if l == inicio and tab[ll2][c] is None:
                    add(ll2, c)
            for dc in (-1, 1):
                cc = c + dc
                if not dentro(ll, cc):
                    continue
                alvo = tab[ll][cc]
                if alvo and alvo[0] != cor:
                    add_peao(ll, cc)
                elif self.casa_en_passant == (ll, cc):
                    add(ll, cc, en_passant=True)

        elif tipo == "N" or tipo == "K":
            for dl, dc in SALTOS_CAVALO if tipo == "N" else DIR_REI:
                ll, cc = l + dl, c + dc
                if dentro(ll, cc) and (tab[ll][cc] is None or tab[ll][cc][0] != cor):
                    add(ll, cc)
            if tipo == "K":
                lances.extend(self._roques(cor, l, c))

        else:
            dirs = {"R": DIR_TORRE, "B": DIR_BISPO, "Q": DIR_REI}[tipo]
            for dl, dc in dirs:
                ll, cc = l + dl, c + dc
                while dentro(ll, cc):
                    alvo = tab[ll][cc]
                    if alvo is None:
                        add(ll, cc)
                    else:
                        if alvo[0] != cor:
                            add(ll, cc)
                        break
                    ll += dl
                    cc += dc
        return lances

    def _roques(self, cor: str, l: int, c: int) -> list[Lance]:
        fileira = 7 if cor == BRANCO else 0
        if (l, c) != (fileira, 4):
            return []
        inimigo = oponente(cor)
        if self.casa_atacada(l, c, inimigo):
            return []
        tab = self.tabuleiro
        res = []
        if (self.roques[cor]["K"] and tab[fileira][7] == cor + "R"
                and tab[fileira][5] is None and tab[fileira][6] is None
                and not self.casa_atacada(fileira, 5, inimigo)
                and not self.casa_atacada(fileira, 6, inimigo)):
            res.append(Lance((l, c), (fileira, 6), roque=True))
        if (self.roques[cor]["Q"] and tab[fileira][0] == cor + "R"
                and tab[fileira][1] is None and tab[fileira][2] is None and tab[fileira][3] is None
                and not self.casa_atacada(fileira, 3, inimigo)
                and not self.casa_atacada(fileira, 2, inimigo)):
            res.append(Lance((l, c), (fileira, 2), roque=True))
        return res

    # ------------------------------------------------------------ lances legais
    def _tabuleiro_apos(self, lance: Lance) -> list[list[str | None]]:
        tab = [linha[:] for linha in self.tabuleiro]
        (l1, c1), (l2, c2) = lance.de, lance.para
        peca = tab[l1][c1]
        tab[l1][c1] = None
        if lance.en_passant:
            tab[l1][c2] = None
        if lance.roque:
            if c2 == 6:
                tab[l2][5], tab[l2][7] = tab[l2][7], None
            else:
                tab[l2][3], tab[l2][0] = tab[l2][0], None
        tab[l2][c2] = peca[0] + lance.promocao if lance.promocao else peca
        return tab

    def lances_legais(self, l: int, c: int) -> list[Lance]:
        peca = self.tabuleiro[l][c]
        if not peca or peca[0] != self.vez:
            return []
        cor = peca[0]
        legais = []
        for lance in self._pseudo_lances(l, c):
            tab = self._tabuleiro_apos(lance)
            rl, rc = self.posicao_rei(cor, tab)
            if not self.casa_atacada(rl, rc, oponente(cor), tab):
                legais.append(lance)
        return legais

    def todos_lances_legais(self) -> list[Lance]:
        res = []
        for l in range(8):
            for c in range(8):
                p = self.tabuleiro[l][c]
                if p and p[0] == self.vez:
                    res.extend(self.lances_legais(l, c))
        return res

    # ---------------------------------------------------------------- executar
    def _snapshot(self) -> dict:
        return {
            "tabuleiro": [linha[:] for linha in self.tabuleiro],
            "vez": self.vez,
            "roques": copy.deepcopy(self.roques),
            "casa_en_passant": self.casa_en_passant,
            "meio_lances": self.meio_lances,
            "ultimo_lance": self.ultimo_lance,
            "posicoes": dict(self.posicoes),
        }

    def desfazer(self) -> bool:
        if not self.historico:
            return False
        estado = self.historico.pop()
        for k, v in estado.items():
            setattr(self, k, v)
        self.notacao.pop()
        self.lances.pop()
        return True

    def jogar(self, lance: Lance) -> None:
        san = self._san(lance)
        self.historico.append(self._snapshot())

        (l1, c1), (l2, c2) = lance.de, lance.para
        peca = self.tabuleiro[l1][c1]
        cor, tipo = peca[0], peca[1]
        captura = self.tabuleiro[l2][c2] is not None or lance.en_passant
        self.tabuleiro = self._tabuleiro_apos(lance)

        # direitos de roque
        if tipo == "K":
            self.roques[cor] = {"K": False, "Q": False}
        for (ll, cc), cor_t, lado in (((7, 0), BRANCO, "Q"), ((7, 7), BRANCO, "K"),
                                      ((0, 0), PRETO, "Q"), ((0, 7), PRETO, "K")):
            if (l1, c1) == (ll, cc) or (l2, c2) == (ll, cc):
                self.roques[cor_t][lado] = False

        # en passant
        if tipo == "P" and abs(l2 - l1) == 2:
            self.casa_en_passant = ((l1 + l2) // 2, c1)
        else:
            self.casa_en_passant = None

        self.meio_lances = 0 if (tipo == "P" or captura) else self.meio_lances + 1
        self.vez = oponente(cor)
        self.ultimo_lance = lance
        self._registrar_posicao()

        # sufixo de xeque / mate
        if self.em_xeque():
            san += "#" if not self.todos_lances_legais() else "+"
        self.notacao.append(san)
        self.lances.append(lance)

    def _registrar_posicao(self) -> None:
        chave = str(self.tabuleiro) + self.vez + str(self.roques) + str(self.casa_en_passant)
        self.posicoes[chave] = self.posicoes.get(chave, 0) + 1

    # ---------------------------------------------------------------- notação
    def _san(self, lance: Lance) -> str:
        (l1, c1), (l2, c2) = lance.de, lance.para
        peca = self.tabuleiro[l1][c1]
        tipo = peca[1]
        if lance.roque:
            return "O-O" if c2 == 6 else "O-O-O"
        captura = self.tabuleiro[l2][c2] is not None or lance.en_passant
        destino = nome_casa(l2, c2)
        if tipo == "P":
            s = (COLUNAS[c1] + "x" if captura else "") + destino
            if lance.promocao:
                s += "=" + lance.promocao
            return s
        # desambiguação
        outros = [
            m.de for m in self.todos_lances_legais()
            if m.para == (l2, c2) and m.de != (l1, c1) and self.tabuleiro[m.de[0]][m.de[1]] == peca
        ]
        desamb = ""
        if outros:
            if all(o[1] != c1 for o in outros):
                desamb = COLUNAS[c1]
            elif all(o[0] != l1 for o in outros):
                desamb = str(8 - l1)
            else:
                desamb = nome_casa(l1, c1)
        return tipo + desamb + ("x" if captura else "") + destino

    # ---------------------------------------------------------------- status
    def material_insuficiente(self) -> bool:
        pecas = [p for linha in self.tabuleiro for p in linha if p and p[1] != "K"]
        if not pecas:
            return True
        if len(pecas) == 1 and pecas[0][1] in "NB":
            return True
        return False

    def status(self) -> str | None:
        """Retorna uma mensagem de fim de jogo, ou None se a partida continua."""
        if not self.todos_lances_legais():
            if self.em_xeque():
                vencedor = "Brancas" if self.vez == PRETO else "Pretas"
                return f"Xeque-mate! {vencedor} vencem."
            return "Empate por afogamento."
        if self.material_insuficiente():
            return "Empate por material insuficiente."
        if self.meio_lances >= 100:
            return "Empate pela regra dos 50 lances."
        if max(self.posicoes.values()) >= 3:
            return "Empate por repetição tripla."
        return None
