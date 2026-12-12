"""Comunicação com o Stockfish pelo protocolo UCI, rodando numa thread separada
para a janela não travar enquanto a engine pensa."""

from __future__ import annotations

import os
import queue
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

PASTA_PROJETO = Path(__file__).resolve().parent.parent


def encontrar_stockfish() -> str | None:
    """Procura o executável: variável STOCKFISH_PATH, pasta engine/ do projeto, ou o PATH."""
    candidatos = [
        os.environ.get("STOCKFISH_PATH"),
        str(PASTA_PROJETO / "engine" / "stockfish"),
        str(PASTA_PROJETO / "engine" / "stockfish.exe"),
        shutil.which("stockfish"),
    ]
    for c in candidatos:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


@dataclass
class Pedido:
    versao: int  # identifica a posição; resultados de posições antigas são descartados
    posicao: str  # comando "position ..."
    vez_brancas: bool
    jogar: bool  # True = a engine vai fazer o lance; False = só analisar
    nivel: int = 20
    tempo_ms: int = 500


@dataclass
class Resultado:
    versao: int
    jogar: bool
    melhor: str | None  # lance UCI, ex.: "e2e4"
    cp: int | None  # avaliação em centipeões, do ponto de vista das brancas
    mate: int | None  # mate em N (positivo = brancas dão mate)


class MotorUCI:
    def __init__(self, caminho: str) -> None:
        self.proc = subprocess.Popen(
            [caminho], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        self._enviar("uci")
        self._ler_ate("uciok")
        self._enviar("setoption name Threads value 2")
        self._enviar("setoption name Hash value 64")
        self.pronto()

    def _enviar(self, cmd: str) -> None:
        assert self.proc.stdin
        self.proc.stdin.write(cmd + "\n")
        self.proc.stdin.flush()

    def _ler_ate(self, prefixo: str) -> list[str]:
        assert self.proc.stdout
        linhas = []
        while True:
            linha = self.proc.stdout.readline()
            if not linha:
                raise RuntimeError("o Stockfish fechou inesperadamente")
            linha = linha.strip()
            linhas.append(linha)
            if linha.startswith(prefixo):
                return linhas

    def pronto(self) -> None:
        self._enviar("isready")
        self._ler_ate("readyok")

    def buscar(self, p: Pedido) -> Resultado:
        self._enviar(f"setoption name Skill Level value {p.nivel}")
        self._enviar(p.posicao)
        self._enviar(f"go movetime {p.tempo_ms}")
        linhas = self._ler_ate("bestmove")
        cp = mate = None
        for linha in linhas:
            partes = linha.split()
            if partes[:1] == ["info"] and "score" in partes:
                i = partes.index("score")
                tipo, valor = partes[i + 1], int(partes[i + 2])
                if tipo == "cp":
                    cp, mate = valor, None
                elif tipo == "mate":
                    cp, mate = None, valor
        # o Stockfish dá a nota do ponto de vista de quem joga; convertemos para as brancas
        sinal = 1 if p.vez_brancas else -1
        cp = cp * sinal if cp is not None else None
        mate = mate * sinal if mate is not None else None
        melhor = linhas[-1].split()[1]
        return Resultado(p.versao, p.jogar, None if melhor == "(none)" else melhor, cp, mate)

    def fechar(self) -> None:
        try:
            self._enviar("quit")
            self.proc.wait(timeout=2)
        except Exception:
            self.proc.kill()


class Stockfish:
    """Fila de pedidos atendida por uma thread; a interface consulta `resultado()` a cada quadro."""

    def __init__(self, caminho: str) -> None:
        self.motor = MotorUCI(caminho)
        self._pedidos: queue.Queue[Pedido | None] = queue.Queue()
        self._resultados: queue.Queue[Resultado] = queue.Queue()
        self.ocupado = False
        self.erro: str | None = None
        self._thread = threading.Thread(target=self._trabalhar, daemon=True)
        self._thread.start()

    def pedir(self, pedido: Pedido) -> None:
        self._pedidos.put(pedido)

    def resultado(self) -> Resultado | None:
        try:
            return self._resultados.get_nowait()
        except queue.Empty:
            return None

    def _trabalhar(self) -> None:
        while True:
            pedido = self._pedidos.get()
            # se chegaram vários pedidos, só o mais recente importa
            while not self._pedidos.empty():
                pedido = self._pedidos.get()
            if pedido is None:
                break
            self.ocupado = True
            try:
                self._resultados.put(self.motor.buscar(pedido))
            except Exception as e:  # noqa: BLE001
                self.erro = str(e)
                break
            finally:
                self.ocupado = False
        self.motor.fechar()

    def fechar(self) -> None:
        self._pedidos.put(None)
        self._thread.join(timeout=3)
