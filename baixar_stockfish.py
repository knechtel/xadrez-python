"""Baixa o Stockfish oficial (GitHub) para a pasta engine/ do projeto.

Uso: python baixar_stockfish.py
Alternativa: instale o Stockfish pelo gerenciador de pacotes, ou aponte
a variável de ambiente STOCKFISH_PATH para o executável.
"""

import io
import platform
import stat
import tarfile
import urllib.request
import zipfile
from pathlib import Path

VERSAO = "sf_19"
BASE = f"https://github.com/official-stockfish/Stockfish/releases/download/{VERSAO}/"
DESTINO = Path(__file__).resolve().parent / "engine"


def nome_arquivo() -> str:
    sistema, maquina = platform.system(), platform.machine().lower()
    if sistema == "Linux":
        arq = {"x86_64": "x86-64", "amd64": "x86-64", "aarch64": "arm64", "arm64": "arm64"}[maquina]
        return f"stockfish-linux-{arq}-universal.tar.gz"
    if sistema == "Windows":
        return "stockfish-windows-x86-64-universal.zip"
    if sistema == "Darwin":
        return "stockfish-macos-m1-apple-silicon.tar" if maquina == "arm64" else "stockfish-macos-x86-64.tar"
    raise SystemExit(f"Sistema não suportado: {sistema} {maquina}")


def main() -> None:
    nome = nome_arquivo()
    print(f"Baixando {BASE + nome} ...")
    dados = urllib.request.urlopen(BASE + nome).read()
    DESTINO.mkdir(exist_ok=True)
    if nome.endswith(".zip"):
        arquivo = zipfile.ZipFile(io.BytesIO(dados))
        membros = [(n, arquivo.read(n)) for n in arquivo.namelist()]
    else:
        arquivo = tarfile.open(fileobj=io.BytesIO(dados))
        membros = [(m.name, arquivo.extractfile(m).read()) for m in arquivo.getmembers() if m.isfile()]
    for caminho, conteudo in membros:
        base = Path(caminho).name
        if base.startswith("stockfish-") and "." not in base.replace(".exe", ""):
            saida = DESTINO / ("stockfish.exe" if base.endswith(".exe") else "stockfish")
            saida.write_bytes(conteudo)
            saida.chmod(saida.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            print(f"Stockfish instalado em {saida}")
            return
    raise SystemExit("Executável do Stockfish não encontrado no pacote baixado.")


if __name__ == "__main__":
    main()
