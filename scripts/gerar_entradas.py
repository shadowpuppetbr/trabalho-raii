#!/usr/bin/env python3
"""Gera os arquivos de entrada de testes/ e as saídas esperadas de testes/esperado/.

Os valores esperados são calculados por um oráculo INDEPENDENTE das duas
implementações (este script, em Python), que aplica as definições do README:

  * linha     : sequência de bytes terminada por LF; a última linha, sem LF, conta
                se não for vazia; arquivo vazio tem 0 linhas;
  * palavra   : sequência máxima de caracteres fora de {' ', \\t, \\n, \\v, \\f, \\r};
  * caractere : ponto de código Unicode (UTF-8), incluindo '\\n' e '\\r'.

Uso: python3 scripts/gerar_entradas.py   (a partir da raiz do repositório)
"""
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTES = os.path.join(RAIZ, "testes")
ESPERADO = os.path.join(TESTES, "esperado")

# ---------------------------------------------------------------------------
# Conteúdo (em bytes) dos arquivos de entrada
# ---------------------------------------------------------------------------
ARQUIVOS = {
    "valido_1.txt": (
        "Linguagens de programação\n"
        "gerenciam recursos de formas diferentes.\n"
        "RAII em C++ e try-with-resources em Java!\n"
    ).encode("utf-8"),
    "valido_2.txt": (
        "um  dois\ttres\n"
        "\n"
        "   quatro     cinco   \n"
        "      \n"
        "seis\n"
    ).encode("utf-8"),
    "valido_3.txt": "linha unica com oito palavras no total aqui\n".encode("utf-8"),
    "vazio.txt": b"",
    "com_erro.txt": (
        "primeira linha ok\n"
        "segunda linha ok\n"
        "terceira linha com #ERRO# no meio\n"
        "quarta linha nunca deve ser processada\n"
        "quinta linha\n"
    ).encode("utf-8"),
    # O marcador vem ANTES de bytes inválidos: se o processamento não fosse
    # interrompido no marcador, a leitura da linha 3 falharia com erro de UTF-8.
    "marcador_antes_de_invalido.txt": (
        b"linha ok\n"
        b"#ERRO#\n"
        b"linha com bytes invalidos: \xff\xfe\xfd\n"
        b"fim\n"
    ),
    "utf8_invalido.txt": (
        b"linha 1 valida\n"
        b"linha 2 com byte invalido \xff aqui\n"
        b"linha 3 valida\n"
    ),
    "unicode_crlf.txt": (
        "a\u00e7\u00e3o r\u00e1pida\r\n"        # ação rápida
        "\u65e5\u672c\u8a9e \U0001F600 fim\r\n"  # 日本語 😀 fim
    ).encode("utf-8"),
    "sem_newline_final.txt": (
        "primeira\n"
        "segunda linha\n"
        "ultima linha sem quebra"
    ).encode("utf-8"),
}

ESPACOS = r"[ \t\n\v\f\r]+"


def contar(dados: bytes):
    """Oráculo: retorna (linhas, palavras, caracteres) ou levanta UnicodeDecodeError."""
    texto = dados.decode("utf-8")  # estrito: lança exceção em UTF-8 inválido
    linhas = texto.count("\n") + (1 if texto and not texto.endswith("\n") else 0)
    palavras = len([p for p in re.split(ESPACOS, texto) if p])
    return linhas, palavras, len(texto)


def linha_ok(caminho, c):
    return f"[OK]   {caminho} | linhas={c[0]} | palavras={c[1]} | caracteres={c[2]}"


def resumo(caminhos, resultados):
    ok = [r for r in resultados if isinstance(r, tuple)]
    tot = [sum(r[i] for r in ok) for i in range(3)]
    return [
        "-" * 60,
        f"Arquivos processados com sucesso: {len(ok)} de {len(caminhos)}",
        f"TOTAL | linhas={tot[0]} | palavras={tot[1]} | caracteres={tot[2]}",
    ]


def esperado(nomes):
    """Gera a saída padrão esperada para uma lista de nomes de arquivo."""
    saidas, resultados = [], []
    for nome in nomes:
        caminho = f"testes/{nome}"
        if nome == "inexistente.txt":
            saidas.append(f"[ERRO] {caminho} | falha ao abrir o arquivo")
            resultados.append(None)
        elif nome == "diretorio":
            saidas.append(f"[ERRO] {caminho} | falha de leitura")
            resultados.append(None)
        else:
            dados = ARQUIVOS[nome]
            # o marcador só vale para linhas lidas ANTES de qualquer erro de UTF-8
            pos = _primeiro_marcador(dados)
            if pos is not None:
                saidas.append(f"[ERRO] {caminho} | marcador #ERRO# na linha {pos}; "
                              "processamento interrompido")
                resultados.append(None)
                continue
            try:
                c = contar(dados)
            except UnicodeDecodeError:
                saidas.append(f"[ERRO] {caminho} | falha de leitura")
                resultados.append(None)
                continue
            saidas.append(linha_ok(caminho, c))
            resultados.append(c)
    return "\n".join(saidas + resumo(nomes, resultados)) + "\n"


def _primeiro_marcador(dados: bytes):
    """Número da 1ª linha que contém #ERRO#, desde que nenhuma linha anterior
    (nem ela mesma) seja UTF-8 inválido; senão None."""
    partes = dados.split(b"\n")
    if partes and partes[-1] == b"":
        partes.pop()
    for numero, parte in enumerate(partes, start=1):
        try:
            linha = parte.decode("utf-8")
        except UnicodeDecodeError:
            return None
        if "#ERRO#" in linha:
            return numero
    return None


CASOS = {
    "T1": ["valido_1.txt"],
    "T2": ["valido_1.txt", "valido_2.txt", "valido_3.txt"],
    "T3": ["inexistente.txt"],
    "T4": ["com_erro.txt"],
    "T4b": ["marcador_antes_de_invalido.txt"],
    "T5": ["valido_1.txt", "com_erro.txt", "valido_2.txt"],
    "T5b": ["valido_1.txt", "inexistente.txt", "valido_2.txt", "utf8_invalido.txt", "valido_3.txt"],
    "T6": ["vazio.txt"],
    "T7": ["utf8_invalido.txt"],
    "T8": ["diretorio"],
    "T9": ["unicode_crlf.txt", "sem_newline_final.txt"],
}


def main():
    os.makedirs(ESPERADO, exist_ok=True)
    for nome, dados in ARQUIVOS.items():
        with open(os.path.join(TESTES, nome), "wb") as f:
            f.write(dados)
    os.makedirs(os.path.join(TESTES, "diretorio"), exist_ok=True)
    with open(os.path.join(TESTES, "diretorio", ".gitkeep"), "wb"):
        pass
    for caso, nomes in CASOS.items():
        with open(os.path.join(ESPERADO, f"{caso}.txt"), "w", encoding="utf-8") as f:
            f.write(esperado(nomes))
    print(f"{len(ARQUIVOS)} arquivos de entrada e {len(CASOS)} saídas esperadas gerados em testes/")


if __name__ == "__main__":
    main()
