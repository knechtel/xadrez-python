"""Interface gráfica (pygame) do jogo de xadrez para dois jogadores no mesmo computador."""

from __future__ import annotations

import math

import pygame

from .logica import BRANCO, COLUNAS, PRETO, Jogo, Lance
from .stockfish import Pedido, Stockfish, encontrar_stockfish

CASA = 80
TAB = CASA * 8
PAINEL = 280
LARGURA, ALTURA = TAB + PAINEL, TAB

COR_CLARA = (240, 217, 181)
COR_ESCURA = (181, 136, 99)
COR_PAINEL = (38, 36, 33)
COR_TEXTO = (230, 230, 230)
COR_TEXTO_FRACO = (150, 150, 150)

SELECIONADA = (246, 246, 105, 150)
ULTIMO_LANCE = (205, 210, 106, 110)
XEQUE = (235, 60, 60)
MARCA_LANCE = (20, 85, 30, 120)
MARCA_HOVER = (20, 85, 30, 60)
SETA_BRANCAS = (40, 110, 220, 110)
SETA_PRETAS = (220, 80, 40, 110)
SETA_DICA = (30, 160, 60, 190)

SIMBOLO_CHEIO = {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟"}
SIMBOLO_CONTORNO = {"K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘", "P": "♙"}

FONTES_PECAS = ["dejavusans", "notosanssymbols2", "freeserif", "segoeuisymbol", "arialunicodems"]


def carregar_fonte(nomes: list[str], tamanho: int) -> pygame.font.Font:
    for nome in nomes:
        caminho = pygame.font.match_font(nome)
        if caminho:
            return pygame.font.Font(caminho, tamanho)
    return pygame.font.Font(None, tamanho)


class Interface:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Xadrez")
        self.tela = pygame.display.set_mode((LARGURA, ALTURA))
        self.relogio = pygame.time.Clock()
        self.fonte_peca = carregar_fonte(FONTES_PECAS, int(CASA * 0.8))
        self.fonte_coord = carregar_fonte(["dejavusans"], 13)
        self.fonte = carregar_fonte(["dejavusans"], 18)
        self.fonte_titulo = carregar_fonte(["dejavusans"], 24)
        self.fonte_pequena = carregar_fonte(["dejavusans"], 14)
        self.sprites = self._criar_sprites(CASA)
        self.sprites_promo = self._criar_sprites(int(CASA * 0.9))
        self.invertido = False
        self.mostrar_todos = False

        # Stockfish
        self.engine: Stockfish | None = None
        self.erro_engine: str | None = None
        caminho = encontrar_stockfish()
        if caminho:
            try:
                self.engine = Stockfish(caminho)
            except Exception as e:  # noqa: BLE001
                self.erro_engine = f"Erro ao iniciar: {e}"
        else:
            self.erro_engine = "Stockfish não encontrado"
        self.lado_engine: str | None = None  # cor que o Stockfish joga (None = ninguém)
        self.nivel = 10  # Skill Level 0-20
        self.mostrar_dica = False
        self.id_pedido = 0
        self.chave_pedida = None
        self.versao = 0
        self.reiniciar()

    # ------------------------------------------------------------------ setup
    def reiniciar(self) -> None:
        self.jogo = Jogo()
        self.selecionada: tuple[int, int] | None = None
        self.lances_sel: list[Lance] = []
        self.arrastando = False
        self.pos_mouse = (0, 0)
        self.promocao_pendente: list[Lance] | None = None
        self.fim: str | None = None
        self.avaliacao: tuple[int | None, int | None] | None = None  # (centipeões, mate)
        self.posicao_mudou()

    def posicao_mudou(self) -> None:
        self.versao += 1
        self.melhor_lance: Lance | None = None

    def _criar_sprites(self, tam: int) -> dict[str, pygame.Surface]:
        fonte = carregar_fonte(FONTES_PECAS, int(tam * 0.8))
        sprites = {}
        for cor in (BRANCO, PRETO):
            preenchimento = (255, 255, 255) if cor == BRANCO else (40, 40, 40)
            for tipo in SIMBOLO_CHEIO:
                surf = pygame.Surface((tam, tam), pygame.SRCALPHA)
                centro = (tam // 2, tam // 2)
                cheio = fonte.render(SIMBOLO_CHEIO[tipo], True, preenchimento)
                contorno = fonte.render(SIMBOLO_CONTORNO[tipo], True, (0, 0, 0))
                # sombra suave
                sombra = fonte.render(SIMBOLO_CHEIO[tipo], True, (0, 0, 0))
                sombra.set_alpha(60)
                surf.blit(sombra, sombra.get_rect(center=(centro[0] + 2, centro[1] + 3)))
                surf.blit(cheio, cheio.get_rect(center=centro))
                surf.blit(contorno, contorno.get_rect(center=centro))
                sprites[cor + tipo] = surf
        return sprites

    # ------------------------------------------------------------ coordenadas
    def casa_para_tela(self, l: int, c: int) -> tuple[int, int]:
        if self.invertido:
            l, c = 7 - l, 7 - c
        return c * CASA, l * CASA

    def tela_para_casa(self, x: int, y: int) -> tuple[int, int] | None:
        if not (0 <= x < TAB and 0 <= y < TAB):
            return None
        l, c = y // CASA, x // CASA
        if self.invertido:
            l, c = 7 - l, 7 - c
        return l, c

    def centro(self, l: int, c: int) -> tuple[int, int]:
        x, y = self.casa_para_tela(l, c)
        return x + CASA // 2, y + CASA // 2

    # ---------------------------------------------------------------- eventos
    def selecionar(self, casa: tuple[int, int]) -> None:
        self.selecionada = casa
        self.lances_sel = self.jogo.lances_legais(*casa)

    def limpar_selecao(self) -> None:
        self.selecionada = None
        self.lances_sel = []
        self.arrastando = False

    def tentar_mover(self, destino: tuple[int, int]) -> bool:
        candidatos = [m for m in self.lances_sel if m.para == destino]
        if not candidatos:
            return False
        if len(candidatos) > 1:  # promoção: deixa o jogador escolher a peça
            self.promocao_pendente = candidatos
        else:
            self.executar(candidatos[0])
        self.limpar_selecao()
        return True

    def executar(self, lance: Lance) -> None:
        self.jogo.jogar(lance)
        self.fim = self.jogo.status()
        self.posicao_mudou()

    def desfazer(self) -> None:
        self.promocao_pendente = None
        self.limpar_selecao()
        if self.jogo.desfazer():
            # contra o Stockfish, volta até ser a vez do jogador humano
            if self.lado_engine == self.jogo.vez and self.jogo.lances:
                self.jogo.desfazer()
            self.fim = self.jogo.status()
            self.posicao_mudou()

    # ---------------------------------------------------------------- engine
    def vez_da_engine(self) -> bool:
        return self.engine is not None and self.lado_engine == self.jogo.vez and not self.fim

    def atualizar_engine(self) -> None:
        if not self.engine:
            return
        if self.engine.erro:
            self.erro_engine = self.engine.erro
            self.engine = None
            self.lado_engine = None
            return
        while (res := self.engine.resultado()) is not None:
            if res.versao != self.id_pedido:
                continue  # resposta para uma posição/configuração antiga
            if res.cp is not None or res.mate is not None:
                self.avaliacao = (res.cp, res.mate)
            lance = self.jogo.lance_de_uci(res.melhor) if res.melhor else None
            if res.jogar and lance and self.vez_da_engine():
                self.executar(lance)
            else:
                self.melhor_lance = lance
        if self.fim:
            return
        jogar = self.vez_da_engine()
        chave = (self.versao, jogar, self.nivel if jogar else 20)
        if chave != self.chave_pedida and not self.promocao_pendente:
            self.chave_pedida = chave
            self.id_pedido += 1
            self.engine.pedir(Pedido(
                versao=self.id_pedido,
                posicao=self.jogo.comando_posicao_uci(),
                vez_brancas=self.jogo.vez == BRANCO,
                jogar=jogar,
                nivel=self.nivel if jogar else 20,
                tempo_ms=200 + 40 * self.nivel if jogar else 600,
            ))

    def retangulos_promocao(self) -> list[tuple[pygame.Rect, Lance]]:
        lances = self.promocao_pendente or []
        if not lances:
            return []
        l, c = lances[0].para
        x, y = self.casa_para_tela(l, c)
        para_baixo = y == 0
        res = []
        for i, lance in enumerate(sorted(lances, key=lambda m: "QRBN".index(m.promocao))):
            yy = y + i * CASA if para_baixo else y - i * CASA
            res.append((pygame.Rect(x, yy, CASA, CASA), lance))
        return res

    def clique_down(self, pos: tuple[int, int]) -> None:
        if self.promocao_pendente:
            for rect, lance in self.retangulos_promocao():
                if rect.collidepoint(pos):
                    self.executar(lance)
                    break
            self.promocao_pendente = None
            return
        if self.fim or self.vez_da_engine():
            return
        casa = self.tela_para_casa(*pos)
        if casa is None:
            self.limpar_selecao()
            return
        if self.selecionada and self.tentar_mover(casa):
            return
        peca = self.jogo.tabuleiro[casa[0]][casa[1]]
        if peca and peca[0] == self.jogo.vez:
            if casa == self.selecionada:
                self.arrastando = True
                self._soltar_deseleciona = True
            else:
                self.selecionar(casa)
                self.arrastando = True
                self._soltar_deseleciona = False
        else:
            self.limpar_selecao()

    def clique_up(self, pos: tuple[int, int]) -> None:
        if not self.arrastando:
            return
        self.arrastando = False
        casa = self.tela_para_casa(*pos)
        if casa is None:
            return
        if casa == self.selecionada:
            # clique simples: mantém a seleção (ou desfaz, se já estava selecionada)
            if self._soltar_deseleciona:
                self.limpar_selecao()
            return
        self.tentar_mover(casa)

    def tecla(self, evento: pygame.event.Event) -> None:
        if evento.key in (pygame.K_u, pygame.K_BACKSPACE) or (
            evento.key == pygame.K_z and evento.mod & pygame.KMOD_CTRL
        ):
            self.desfazer()
        elif evento.key == pygame.K_r:
            self.reiniciar()
        elif evento.key == pygame.K_f:
            self.invertido = not self.invertido
        elif evento.key == pygame.K_t:
            self.mostrar_todos = not self.mostrar_todos
        elif evento.key == pygame.K_s and self.engine:
            ordem = [None, PRETO, BRANCO]
            self.lado_engine = ordem[(ordem.index(self.lado_engine) + 1) % 3]
            self.limpar_selecao()
        elif evento.key == pygame.K_d:
            self.mostrar_dica = not self.mostrar_dica
        elif evento.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.nivel = min(20, self.nivel + 1)
        elif evento.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.nivel = max(0, self.nivel - 1)
        elif evento.key == pygame.K_ESCAPE:
            self.promocao_pendente = None
            self.limpar_selecao()

    # ---------------------------------------------------------------- desenho
    def desenhar_tabuleiro(self) -> None:
        for l in range(8):
            for c in range(8):
                x, y = self.casa_para_tela(l, c)
                cor = COR_CLARA if (l + c) % 2 == 0 else COR_ESCURA
                pygame.draw.rect(self.tela, cor, (x, y, CASA, CASA))
        # coordenadas
        for i in range(8):
            l = 7 - i if self.invertido else i
            c = 7 - i if self.invertido else i
            cor_num = COR_ESCURA if i % 2 == 0 else COR_CLARA
            txt = self.fonte_coord.render(str(8 - l), True, cor_num)
            self.tela.blit(txt, (3, i * CASA + 2))
            cor_letra = COR_CLARA if i % 2 == 0 else COR_ESCURA
            txt = self.fonte_coord.render(COLUNAS[c], True, cor_letra)
            self.tela.blit(txt, (i * CASA + CASA - txt.get_width() - 3, TAB - txt.get_height() - 1))

    def desenhar_destaques(self, camada: pygame.Surface) -> None:
        ult = self.jogo.ultimo_lance
        if ult:
            for l, c in (ult.de, ult.para):
                x, y = self.casa_para_tela(l, c)
                camada.fill(ULTIMO_LANCE, (x, y, CASA, CASA))
        if self.selecionada:
            x, y = self.casa_para_tela(*self.selecionada)
            camada.fill(SELECIONADA, (x, y, CASA, CASA))
        if self.jogo.em_xeque():
            l, c = self.jogo.posicao_rei(self.jogo.vez)
            cx, cy = self.centro(l, c)
            for r in range(CASA // 2, 0, -2):  # brilho radial vermelho
                alfa = int(200 * (1 - r / (CASA / 2)) ** 0.6)
                pygame.draw.circle(camada, (*XEQUE, alfa), (cx, cy), r)

    def desenhar_marcas(self, camada: pygame.Surface, lances: list[Lance], cor) -> None:
        vistos = set()
        for m in lances:
            if m.para in vistos:
                continue
            vistos.add(m.para)
            l, c = m.para
            cx, cy = self.centro(l, c)
            captura = self.jogo.tabuleiro[l][c] is not None or m.en_passant
            if captura:
                pygame.draw.circle(camada, cor, (cx, cy), CASA // 2 - 2, 7)
            else:
                pygame.draw.circle(camada, cor, (cx, cy), CASA // 7)

    def desenhar_seta(self, camada, ini, fim, cor, largura=5) -> None:
        (x1, y1), (x2, y2) = ini, fim
        ang = math.atan2(y2 - y1, x2 - x1)
        ponta = 16
        base = (x2 - ponta * math.cos(ang), y2 - ponta * math.sin(ang))
        pygame.draw.line(camada, cor, (x1, y1), base, largura)
        esq = (base[0] + ponta * 0.6 * math.cos(ang + math.pi / 2),
               base[1] + ponta * 0.6 * math.sin(ang + math.pi / 2))
        dir_ = (base[0] + ponta * 0.6 * math.cos(ang - math.pi / 2),
                base[1] + ponta * 0.6 * math.sin(ang - math.pi / 2))
        pygame.draw.polygon(camada, cor, [(x2, y2), esq, dir_])

    def desenhar_todos_lances(self, camada: pygame.Surface) -> None:
        cor = SETA_BRANCAS if self.jogo.vez == BRANCO else SETA_PRETAS
        vistos = set()
        for m in self.jogo.todos_lances_legais():
            if (m.de, m.para) in vistos:
                continue
            vistos.add((m.de, m.para))
            self.desenhar_seta(camada, self.centro(*m.de), self.centro(*m.para), cor, 3)

    def desenhar_pecas(self) -> None:
        for l in range(8):
            for c in range(8):
                peca = self.jogo.tabuleiro[l][c]
                if not peca:
                    continue
                if self.arrastando and (l, c) == self.selecionada:
                    continue
                x, y = self.casa_para_tela(l, c)
                self.tela.blit(self.sprites[peca], (x, y))
        if self.arrastando and self.selecionada:
            l, c = self.selecionada
            sprite = self.sprites[self.jogo.tabuleiro[l][c]]
            self.tela.blit(sprite, sprite.get_rect(center=self.pos_mouse))

    def desenhar_promocao(self) -> None:
        if not self.promocao_pendente:
            return
        escurecer = pygame.Surface((TAB, TAB), pygame.SRCALPHA)
        escurecer.fill((0, 0, 0, 140))
        self.tela.blit(escurecer, (0, 0))
        cor = self.jogo.vez
        for rect, lance in self.retangulos_promocao():
            hover = rect.collidepoint(self.pos_mouse)
            pygame.draw.rect(self.tela, (255, 255, 255) if hover else (225, 225, 225), rect)
            pygame.draw.rect(self.tela, (90, 90, 90), rect, 2)
            sprite = self.sprites_promo[cor + lance.promocao]
            self.tela.blit(sprite, sprite.get_rect(center=rect.center))

    def texto_avaliacao(self) -> str:
        if not self.avaliacao:
            return "..."
        cp, mate = self.avaliacao
        if mate is not None:
            return f"M{mate}" if mate > 0 else f"-M{-mate}"
        return f"{cp / 100:+.2f}"

    def desenhar_barra_avaliacao(self, x: int, y: int, larg: int, alt: int) -> None:
        """Barra horizontal: parte branca = vantagem das brancas."""
        frac = 0.5
        if self.avaliacao:
            cp, mate = self.avaliacao
            if mate is not None:
                frac = 1.0 if mate > 0 else 0.0
            else:
                frac = 1 / (1 + math.exp(-cp / 250))
        pygame.draw.rect(self.tela, (25, 25, 25), (x, y, larg, alt), border_radius=4)
        pygame.draw.rect(self.tela, (240, 240, 240), (x, y, int(larg * frac), alt),
                         border_radius=4)
        pygame.draw.line(self.tela, (200, 60, 60), (x + larg // 2, y), (x + larg // 2, y + alt - 1))
        pygame.draw.rect(self.tela, (90, 90, 90), (x, y, larg, alt), 1, border_radius=4)

    def desenhar_painel(self) -> None:
        x0 = TAB
        pygame.draw.rect(self.tela, COR_PAINEL, (x0, 0, PAINEL, ALTURA))
        y = 18
        vez = "Brancas" if self.jogo.vez == BRANCO else "Pretas"
        pygame.draw.circle(self.tela, (255, 255, 255) if self.jogo.vez == BRANCO else (20, 20, 20),
                           (x0 + 30, y + 14), 11)
        pygame.draw.circle(self.tela, (160, 160, 160), (x0 + 30, y + 14), 11, 2)
        self.tela.blit(self.fonte_titulo.render(f"Vez das {vez}", True, COR_TEXTO), (x0 + 50, y))
        y += 40
        if self.fim:
            msg, cor = self.fim, (255, 205, 90)
        elif self.jogo.em_xeque():
            msg, cor = "Xeque!", (255, 110, 110)
        else:
            msg, cor = "", COR_TEXTO
        if msg:
            for linha in self._quebrar(msg, self.fonte, PAINEL - 40):
                self.tela.blit(self.fonte.render(linha, True, cor), (x0 + 20, y))
                y += 24

        # --- Stockfish
        y += 6
        pygame.draw.line(self.tela, (70, 70, 70), (x0 + 15, y), (x0 + PAINEL - 15, y))
        y += 10
        if not self.engine:
            self.tela.blit(self.fonte_pequena.render(self.erro_engine or "", True, (255, 130, 130)),
                           (x0 + 20, y))
            y += 22
        else:
            if self.lado_engine is None:
                modo = "Stockfish: desligado"
            else:
                lado = "Brancas" if self.lado_engine == BRANCO else "Pretas"
                modo = f"Stockfish joga de {lado}"
            self.tela.blit(self.fonte_pequena.render(modo, True, COR_TEXTO), (x0 + 20, y))
            y += 20
            info = f"Nível {self.nivel}/20"
            if self.vez_da_engine():
                info += "  ·  pensando..."
            self.tela.blit(self.fonte_pequena.render(info, True, COR_TEXTO_FRACO), (x0 + 20, y))
            y += 24
            txt = self.fonte.render(self.texto_avaliacao(), True, COR_TEXTO)
            self.desenhar_barra_avaliacao(x0 + 20, y + 4, PAINEL - 110, 14)
            self.tela.blit(txt, (x0 + PAINEL - 80, y))
            y += 28
        pygame.draw.line(self.tela, (70, 70, 70), (x0 + 15, y), (x0 + PAINEL - 15, y))
        y += 10

        # lista de lances (mostra os mais recentes que couberem)
        ajuda = [
            "Clique ou arraste para mover",
            f"T  todos os lances: {'ligado' if self.mostrar_todos else 'desligado'}",
            f"D  dica do Stockfish: {'ligada' if self.mostrar_dica else 'desligada'}",
            "S  escolher o lado do Stockfish",
            "+/-  nível do Stockfish",
            "U  desfazer   F  girar tabuleiro",
            "R  nova partida",
        ]
        passo_ajuda = 21
        ajuda_y = ALTURA - len(ajuda) * passo_ajuda - 6
        altura_linha = 22
        cabem = max(1, (ajuda_y - y - 16) // altura_linha)
        notacao = self.jogo.notacao
        pares = [(i // 2 + 1, notacao[i], notacao[i + 1] if i + 1 < len(notacao) else "")
                 for i in range(0, len(notacao), 2)]
        for n, b, p in pares[-cabem:]:
            self.tela.blit(self.fonte.render(f"{n}.", True, COR_TEXTO_FRACO), (x0 + 20, y))
            self.tela.blit(self.fonte.render(b, True, COR_TEXTO), (x0 + 70, y))
            self.tela.blit(self.fonte.render(p, True, COR_TEXTO), (x0 + 160, y))
            y += altura_linha

        y = ajuda_y
        pygame.draw.line(self.tela, (70, 70, 70), (x0 + 15, y - 8), (x0 + PAINEL - 15, y - 8))
        for linha in ajuda:
            self.tela.blit(self.fonte_pequena.render(linha, True, COR_TEXTO_FRACO), (x0 + 20, y))
            y += passo_ajuda

    @staticmethod
    def _quebrar(texto: str, fonte: pygame.font.Font, largura: int) -> list[str]:
        linhas, atual = [], ""
        for palavra in texto.split():
            teste = (atual + " " + palavra).strip()
            if fonte.size(teste)[0] <= largura:
                atual = teste
            else:
                linhas.append(atual)
                atual = palavra
        if atual:
            linhas.append(atual)
        return linhas

    def desenhar(self) -> None:
        self.desenhar_tabuleiro()
        camada = pygame.Surface((TAB, TAB), pygame.SRCALPHA)
        self.desenhar_destaques(camada)
        self.tela.blit(camada, (0, 0))

        camada = pygame.Surface((TAB, TAB), pygame.SRCALPHA)
        if self.selecionada:
            self.desenhar_marcas(camada, self.lances_sel, MARCA_LANCE)
        elif not self.fim and not self.promocao_pendente and not self.vez_da_engine():
            # passar o mouse sobre uma peça mostra os lances dela
            casa = self.tela_para_casa(*self.pos_mouse)
            if casa:
                self.desenhar_marcas(camada, self.jogo.lances_legais(*casa), MARCA_HOVER)
        self.tela.blit(camada, (0, 0))

        self.desenhar_pecas()

        if self.mostrar_todos and not self.fim:
            camada = pygame.Surface((TAB, TAB), pygame.SRCALPHA)
            self.desenhar_todos_lances(camada)
            self.tela.blit(camada, (0, 0))

        if self.mostrar_dica and self.melhor_lance and not self.fim and not self.vez_da_engine():
            camada = pygame.Surface((TAB, TAB), pygame.SRCALPHA)
            m = self.melhor_lance
            self.desenhar_seta(camada, self.centro(*m.de), self.centro(*m.para), SETA_DICA, 9)
            self.tela.blit(camada, (0, 0))

        self.desenhar_promocao()
        self.desenhar_painel()

    # ------------------------------------------------------------------ loop
    def rodar(self) -> None:
        while True:
            for evento in pygame.event.get():
                if evento.type == pygame.QUIT:
                    if self.engine:
                        self.engine.fechar()
                    pygame.quit()
                    return
                if evento.type == pygame.MOUSEMOTION:
                    self.pos_mouse = evento.pos
                elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                    self.pos_mouse = evento.pos
                    self.clique_down(evento.pos)
                elif evento.type == pygame.MOUSEBUTTONUP and evento.button == 1:
                    self.clique_up(evento.pos)
                elif evento.type == pygame.KEYDOWN:
                    self.tecla(evento)
            self.atualizar_engine()
            self.desenhar()
            pygame.display.flip()
            self.relogio.tick(60)
