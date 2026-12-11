#!/usr/bin/env python3
"""Teste de mutação: injeta defeitos conhecidos em CÓPIAS do código, recompila, executa a
bateria de testes e informa quais verificações detectaram cada defeito.

O objetivo é checar que a bateria é capaz de FALHAR: em especial, que ela detecta
vazamentos de arquivo, inclusive o antipadrão de "fechar manualmente apenas no caminho
normal", que o enunciado do trabalho declara insuficiente.

Uso (a partir da raiz, após `make`):  python3 scripts/testar_mutacoes.py [--json saida.json]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MUTACOES = [
    {
        "id": "M1", "linguagem": "C++", "tipo": "lógica",
        "descricao": "não conta o '\\n' como caractere",
        "arquivo": "cpp/contador.cpp",
        "trocas": [("linha.pontos + (linha.terminada ? 1 : 0)", "linha.pontos")],
    },
    {
        "id": "M2", "linguagem": "C++", "tipo": "recurso",
        "descricao": "vazamento total: new ArquivoTexto sem delete",
        "arquivo": "cpp/contador.cpp",
        "trocas": [("ArquivoTexto arquivo(caminho);  // lança ErroDeAbertura; nada a liberar nesse caso",
                    "ArquivoTexto& arquivo = *new ArquivoTexto(caminho);")],
    },
    {
        "id": "M3", "linguagem": "C++", "tipo": "recurso",
        "descricao": "delete manual só no retorno normal (antipadrão)",
        "arquivo": "cpp/contador.cpp",
        "trocas": [("ArquivoTexto arquivo(caminho);  // lança ErroDeAbertura; nada a liberar nesse caso",
                    "ArquivoTexto* p = new ArquivoTexto(caminho);\n    ArquivoTexto& arquivo = *p;"),
                   ('return {true, c, ""};  // retorno normal: o arquivo também é fechado pelo destrutor',
                    'delete p;\n    return {true, c, ""};')],
    },
    {
        "id": "M4", "linguagem": "Java", "tipo": "lógica",
        "descricao": "ignora o marcador #ERRO#",
        "arquivo": "java/Contador.java",
        "trocas": [("linha.texto().contains(MARCADOR_DE_ERRO)", "false")],
    },
    {
        "id": "M5", "linguagem": "Java", "tipo": "recurso",
        "descricao": "vazamento total: sem try-with-resources e sem close()",
        "arquivo": "java/Contador.java",
        "trocas": [("try (ArquivoTexto arquivo = new ArquivoTexto(caminho)) {",
                    "{ ArquivoTexto arquivo = new ArquivoTexto(caminho);")],
    },
    {
        "id": "M6", "linguagem": "Java", "tipo": "recurso",
        "descricao": "close() manual só no retorno normal (antipadrão)",
        "arquivo": "java/Contador.java",
        "trocas": [("try (ArquivoTexto arquivo = new ArquivoTexto(caminho)) {",
                    "{ ArquivoTexto arquivo = new ArquivoTexto(caminho);"),
                   ('return new Resultado(true, new Contagem(linhas, palavras, caracteres), "");',
                    'arquivo.close();\n            return new Resultado(true, new Contagem(linhas, palavras, caracteres), "");')],
    },
]


def falhas_do_json(r):
    f = {"saida": [], "rastro": [], "descritores": [], "strace": []}
    for caso, d in r["casos"].items():
        for impl, v in d["impl"].items():
            if not v["ok_saida"]:
                f["saida"].append(f"{caso}/{impl}")
            if not v["ok_rastro"]:
                f["rastro"].append(f"{caso}/{impl}")
    for impl, v in r["t11"].items():
        if not v["ok"]:
            f["descritores"].append(f"T11/{impl}")
    for caso, d in r.get("strace", {}).items():
        for impl, v in d.items():
            if not (v["ok"] and v["aberturas"] == v["fechamentos"]):
                f["strace"].append(f"{caso}/{impl}")
    return f


def main():
    resumo = []
    for m in MUTACOES:
        with tempfile.TemporaryDirectory() as tmp:
            copia = os.path.join(tmp, "repo")
            shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns("build", "relatorio", "__pycache__", ".git"))
            caminho = os.path.join(copia, m["arquivo"])
            with open(caminho, encoding="utf-8") as f:
                fonte = f.read()
            for antigo, novo in m["trocas"]:
                assert antigo in fonte, f"{m['id']}: trecho não encontrado: {antigo!r}"
                fonte = fonte.replace(antigo, novo, 1)
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(fonte)
            comp = subprocess.run(["make", "all"], cwd=copia, capture_output=True)
            if comp.returncode != 0:
                print(f"{m['id']}: FALHA DE COMPILAÇÃO\n{comp.stderr.decode()[:600]}")
                continue
            saida_json = os.path.join(tmp, "r.json")
            subprocess.run([sys.executable, "scripts/executar_testes.py", "--json", saida_json],
                           cwd=copia, capture_output=True, timeout=900)
            with open(saida_json, encoding="utf-8") as f:
                falhas = falhas_do_json(json.load(f))
        detectada = any(falhas.values())
        resumo.append({**{k: m[k] for k in ("id", "linguagem", "tipo", "descricao")},
                       "detectada": detectada, "falhas": falhas})
        partes = [f"{k}={len(v)}" for k, v in falhas.items() if v]
        print(f"{m['id']} [{m['linguagem']:<4}] {m['descricao']:<58} "
              f"{'DETECTADA' if detectada else 'NÃO DETECTADA':<14} {' '.join(partes)}")
    print(f"\n{sum(r['detectada'] for r in resumo)} de {len(resumo)} defeitos detectados.")
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8") as f:
            json.dump(resumo, f, ensure_ascii=False, indent=1)
    return 0 if all(r["detectada"] for r in resumo) else 1


if __name__ == "__main__":
    sys.exit(main())
