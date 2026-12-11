#!/usr/bin/env python3
"""Executa a bateria de testes nas duas implementações (C++ e Java).

Para cada caso de teste são verificados:
  1. a saída padrão (sem --rastro) é idêntica à saída esperada (testes/esperado/);
  2. o código de saída (0 = tudo certo, 1 = houve erro em algum arquivo);
  3. com --rastro, todo "abriu X" é seguido de "fechando X" ANTES do resultado de X,
     e removendo as linhas de rastro obtém-se a mesma saída esperada;
  4. (se houver `strace`) no nível do sistema operacional, todo descritor aberto com
     openat() sobre um arquivo de testes/ é fechado com close();
  além de T10 (sem argumentos), T11 (estresse de descritores: 400 arquivos com limite
  de 32 descritores abertos) e T12 (controle negativo: versões com vazamento falham
  sob o mesmo limite).

Uso (a partir da raiz, após `make`):  python3 scripts/executar_testes.py [--json saida.json]
Requer Linux/macOS (usa resource.setrlimit nos testes T11/T12). Somente biblioteca padrão.
"""
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
from gerar_entradas import CASOS  # noqa: E402

IMPLEMENTACOES = {
    "C++": ["build/cpp/contador"],
    "Java": ["java", "-cp", "build/java", "Contador"],
}
DESCRICOES = {
    "T1": "Um arquivo válido",
    "T2": "Múltiplos arquivos válidos",
    "T3": "Arquivo inexistente",
    "T4": "Arquivo contendo #ERRO#",
    "T4b": "Marcador seguido de bytes inválidos (prova a interrupção)",
    "T5": "Erro (#ERRO#) em arquivo intermediário",
    "T5b": "Misto: inexistente e UTF-8 inválido entre arquivos válidos",
    "T6": "Arquivo vazio",
    "T7": "UTF-8 inválido (erro de leitura)",
    "T8": "Diretório como entrada (erro de E/S na leitura)",
    "T9": "CRLF, Unicode e última linha sem quebra de linha",
}
LIMITE_FDS = 32
PADRAO_T11 = ["valido_1.txt", "com_erro.txt", "utf8_invalido.txt", "inexistente.txt", "vazio.txt"]
REPETICOES = 80


def executar(cmd, args, limite_fds=None):
    def preparar():
        if limite_fds is not None:
            resource.setrlimit(resource.RLIMIT_NOFILE, (limite_fds, limite_fds))
    r = subprocess.run(cmd + args, cwd=RAIZ, capture_output=True, preexec_fn=preparar, timeout=120)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def auditar_descritores(cmd, args):
    """Roda sob strace e retorna (aberturas, fechamentos, todos_fechados) dos arquivos de testes/."""
    with tempfile.TemporaryDirectory() as tmp:
        log = os.path.join(tmp, "strace.txt")
        subprocess.run(["strace", "-f", "-e", "trace=openat,close", "-o", log] + cmd + args,
                       cwd=RAIZ, capture_output=True, timeout=120)
        with open(log, encoding="utf-8", errors="replace") as f:
            linhas = f.read().splitlines()
    abertos, aberturas, fechamentos, pendente = {}, 0, 0, {}
    for l in linhas:
        m = re.match(r'(\d+)\s+openat\(AT_FDCWD, "([^"]*testes/[^"]*)", [^)]*\) += (\d+)$', l)
        if m:
            abertos[int(m.group(3))] = m.group(2)
            aberturas += 1
            continue
        m = re.match(r'(\d+)\s+openat\(AT_FDCWD, "([^"]*testes/[^"]*)", .*<unfinished \.\.\.>$', l)
        if m:
            pendente[m.group(1)] = m.group(2)
            continue
        m = re.match(r'(\d+)\s+<\.\.\. openat resumed>.*\) += (\d+)$', l)
        if m and m.group(1) in pendente:
            abertos[int(m.group(2))] = pendente.pop(m.group(1))
            aberturas += 1
            continue
        m = re.match(r'\d+\s+close\((\d+)\) += 0$', l)
        if m and int(m.group(1)) in abertos:
            del abertos[int(m.group(1))]
            fechamentos += 1
    return aberturas, fechamentos, not abertos


def esperado(caso):
    with open(os.path.join(RAIZ, "testes", "esperado", caso + ".txt"), encoding="utf-8") as f:
        return f.read()


def codigo_esperado(saida):
    return 0 if "[ERRO]" not in saida else 1


def verificar_rastro(saida, caminhos_existentes):
    """Retorna (ok, aberturas, fechamentos, saida_sem_rastro)."""
    linhas = saida.splitlines()
    sem_rastro, abriu, fechou, ok = [], 0, 0, True
    i = 0
    while i < len(linhas):
        l = linhas[i]
        if l.startswith("  [rastro] abriu "):
            caminho = l[len("  [rastro] abriu "):]
            abriu += 1
            prox = linhas[i + 1] if i + 1 < len(linhas) else ""
            res = linhas[i + 2] if i + 2 < len(linhas) else ""
            if prox != f"  [rastro] fechando {caminho}":
                ok = False
            else:
                fechou += 1
            if not (res.startswith(f"[OK]   {caminho} |") or res.startswith(f"[ERRO] {caminho} |")):
                ok = False  # o fechamento deve ocorrer ANTES do resultado do arquivo
            i += 2
            continue
        if l.startswith("  [rastro] "):
            ok = False
        sem_rastro.append(l)
        i += 1
    return ok and abriu == fechou == caminhos_existentes, abriu, fechou, "\n".join(sem_rastro) + "\n"


def main():
    resultados = {"casos": {}, "t10": {}, "t11": {}, "t12": {}}
    falhas = 0
    cabecalho = f"{'Teste':<5} {'Descrição':<60} {'C++':^6} {'Java':^6} {'Rastro':^8}"
    print(cabecalho)
    print("-" * len(cabecalho))

    for caso, nomes in CASOS.items():
        args = [f"testes/{n}" for n in nomes]
        existentes = sum(1 for n in nomes if n != "inexistente.txt")
        esp = esperado(caso)
        veredito, rastro_ok_geral = {}, True
        resultados["casos"][caso] = {"args": args, "esperado": esp, "impl": {}}
        for nome_impl, cmd in IMPLEMENTACOES.items():
            cod, out, _ = executar(cmd, args)
            ok_saida = out == esp and cod == codigo_esperado(esp)
            cod_r, out_r, _ = executar(cmd, ["--rastro"] + args)
            ok_rastro, abriu, fechou, limpa = verificar_rastro(out_r, existentes)
            ok_rastro = ok_rastro and limpa == esp and cod_r == cod
            veredito[nome_impl] = ok_saida
            rastro_ok_geral = rastro_ok_geral and ok_rastro
            resultados["casos"][caso]["impl"][nome_impl] = {
                "saida": out, "codigo": cod, "saida_rastro": out_r,
                "ok_saida": ok_saida, "ok_rastro": ok_rastro, "abriu": abriu, "fechou": fechou}
        if not (all(veredito.values()) and rastro_ok_geral):
            falhas += 1
        marca = lambda b: "OK" if b else "FALHOU"  # noqa: E731
        print(f"{caso:<5} {DESCRICOES[caso]:<60} {marca(veredito['C++']):^6} "
              f"{marca(veredito['Java']):^6} {marca(rastro_ok_geral):^8}")

    # T10: sem argumentos
    ok10 = {}
    for nome_impl, cmd in IMPLEMENTACOES.items():
        cod, out, err = executar(cmd, [])
        ok10[nome_impl] = cod == 2 and out == "" and "uso:" in err
    resultados["t10"] = ok10
    print(f"{'T10':<5} {'Sem argumentos (uso em stderr, código 2)':<60} "
          f"{'OK' if ok10['C++'] else 'FALHOU':^6} {'OK' if ok10['Java'] else 'FALHOU':^6} {'-':^8}")
    falhas += 0 if all(ok10.values()) else 1

    # T11: estresse de descritores
    args11 = [f"testes/{n}" for n in PADRAO_T11] * REPETICOES
    ok11 = {}
    for nome_impl, cmd in IMPLEMENTACOES.items():
        cod, out, _ = executar(cmd, args11, limite_fds=LIMITE_FDS)
        contagens = {
            "ok": sum(1 for l in out.splitlines() if l.startswith("[OK]")),
            "marcador": sum(1 for l in out.splitlines() if "marcador #ERRO#" in l),
            "leitura": sum(1 for l in out.splitlines() if l.endswith("| falha de leitura")),
            "abertura": sum(1 for l in out.splitlines() if l.endswith("| falha ao abrir o arquivo")),
        }
        esperado11 = {"ok": 2 * REPETICOES, "marcador": REPETICOES,
                      "leitura": REPETICOES, "abertura": REPETICOES}
        ok11[nome_impl] = contagens == esperado11 and cod == 1
        resultados["t11"][nome_impl] = {"contagens": contagens, "esperado": esperado11, "ok": ok11[nome_impl]}
    print(f"{'T11':<5} {f'{len(args11)} arquivos com limite de {LIMITE_FDS} descritores (sem vazamento)':<60} "
          f"{'OK' if ok11['C++'] else 'FALHOU':^6} {'OK' if ok11['Java'] else 'FALHOU':^6} {'-':^8}")
    falhas += 0 if all(ok11.values()) else 1

    # T12: controle negativo
    comandos12 = {
        "C++": (["build/exemplos/vazamento"], "vazar", "raii"),
        "Java": (["java", "-cp", "build/exemplos", "Vazamento"], "vazar", "twr"),
    }
    ok12 = {}
    for nome_impl, (cmd, modo_ruim, modo_bom) in comandos12.items():
        _, out_ruim, _ = executar(cmd, [modo_ruim] + args11, limite_fds=LIMITE_FDS)
        _, out_bom, _ = executar(cmd, [modo_bom] + args11, limite_fds=LIMITE_FDS)
        def extrair(s, campo):
            return int(s.split(f"{campo}=")[1].split()[0])
        ab_ruim, fa_ruim = extrair(out_ruim, "abertos"), extrair(out_ruim, "falhas")
        ab_bom, fa_bom = extrair(out_bom, "abertos"), extrair(out_bom, "falhas")
        # as 80 falhas do modo bom são os arquivos inexistentes (esperadas)
        ok12[nome_impl] = fa_ruim > REPETICOES and fa_bom == REPETICOES
        resultados["t12"][nome_impl] = {
            modo_ruim: {"abertos": ab_ruim, "falhas": fa_ruim},
            modo_bom: {"abertos": ab_bom, "falhas": fa_bom}, "ok": ok12[nome_impl]}
    print(f"{'T12':<5} {'Controle negativo: versão com vazamento esgota os descritores':<60} "
          f"{'OK' if ok12['C++'] else 'FALHOU':^6} {'OK' if ok12['Java'] else 'FALHOU':^6} {'-':^8}")
    falhas += 0 if all(ok12.values()) else 1

    total = len(CASOS) + 3
    print("-" * len(cabecalho))
    print(f"{total - falhas} de {total} testes passaram.")

    # Etapa extra: auditoria dos descritores pelo sistema operacional (strace)
    if shutil.which("strace"):
        print()
        cab2 = f"{'Teste':<5} {'C++ (open/close)':^18} {'Java (open/close)':^19} {'Todos fechados':^15}"
        print("Auditoria no nível do SO (strace): descritores de testes/ abertos x fechados")
        print(cab2)
        print("-" * len(cab2))
        resultados["strace"] = {}
        for caso, nomes in CASOS.items():
            args = [f"testes/{n}" for n in nomes]
            linha, todos = {}, True
            for nome_impl, cmd in IMPLEMENTACOES.items():
                ab, fe, ok = auditar_descritores(cmd, args)
                linha[nome_impl] = {"aberturas": ab, "fechamentos": fe, "ok": ok}
                todos = todos and ok and ab == fe
            resultados["strace"][caso] = linha
            c, j = linha["C++"], linha["Java"]
            print(f"{caso:<5} {str(c['aberturas']) + ' / ' + str(c['fechamentos']):^18} "
                  f"{str(j['aberturas']) + ' / ' + str(j['fechamentos']):^19} {'sim' if todos else 'NÃO':^15}")
            if not todos:
                falhas += 1
        if falhas:
            print("A auditoria strace encontrou descritores não fechados.")
    else:
        print("\n(strace não encontrado: auditoria no nível do SO ignorada)")

    if "--json" in sys.argv:
        destino = sys.argv[sys.argv.index("--json") + 1]
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(resultados, f, ensure_ascii=False, indent=1)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
