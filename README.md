# RAII em C++ × gerenciamento determinístico de recursos em Java

Trabalho de implementação da disciplina **Conceitos de Linguagens de Programação**.
Estuda o princípio *Resource Acquisition Is Initialization* (RAII) de C++ e o compara a
`AutoCloseable` + *try-with-resources* de Java, por meio de um mesmo programa escrito nas duas
linguagens: um contador de linhas, palavras e caracteres de arquivos textuais.

**Integrantes:** _(preencher: nome completo de cada integrante, no máximo quatro)_
**Relatório:** [`relatorio/relatorio.pdf`](relatorio/relatorio.pdf)

## Requisitos

| Ferramenta | Versão testada | Observação |
|---|---|---|
| g++ | 13.3 (C++17) | qualquer compilador com suporte a C++17 |
| JDK | 21 (`javac` + `java`) | funciona com Java 17 ou superior (usa `record`) |
| make | opcional | os comandos manuais estão abaixo |
| Python 3 | 3.12 | apenas para os testes (`scripts/`), somente biblioteca padrão |
| strace | opcional | habilita a auditoria de descritores no nível do SO |

Os programas usam **somente as bibliotecas padrão** das respectivas linguagens. Os testes de
descritores (T11/T12) e a auditoria `strace` pressupõem Linux (ou outro Unix com `setrlimit`).

## Compilação

Com `make` (a partir da raiz do repositório):

```bash
make            # compila C++, Java e exemplos em build/
```

Ou manualmente:

```bash
mkdir -p build/cpp build/java build/exemplos
g++ -std=c++17 -Wall -Wextra -pedantic -O2 -o build/cpp/contador cpp/contador.cpp
javac -Xlint:all -d build/java java/Contador.java
g++ -std=c++17 -O2 -o build/exemplos/raii_ordem   exemplos/raii_ordem.cpp
g++ -std=c++17 -O2 -o build/exemplos/vazamento    exemplos/vazamento.cpp
javac -d build/exemplos exemplos/OrdemTWR.java exemplos/Vazamento.java exemplos/ReadLineDiverge.java
```

## Execução

```bash
build/cpp/contador [--rastro] arquivo1 [arquivo2 ...]
java -cp build/java Contador [--rastro] arquivo1 [arquivo2 ...]
```

Exemplo:

```text
$ build/cpp/contador testes/valido_1.txt testes/inexistente.txt testes/com_erro.txt
[OK]   testes/valido_1.txt | linhas=3 | palavras=15 | caracteres=109
[ERRO] testes/inexistente.txt | falha ao abrir o arquivo
[ERRO] testes/com_erro.txt | marcador #ERRO# na linha 3; processamento interrompido
------------------------------------------------------------
Arquivos processados com sucesso: 1 de 3
TOTAL | linhas=3 | palavras=15 | caracteres=109
```

* A saída padrão é **idêntica** nas duas linguagens. Detalhes técnicos dos erros (mensagens das
  exceções) vão para a saída de erro (`stderr`).
* `--rastro` registra, na saída padrão, `abriu X` e `fechando X` (ciclo de vida do recurso). Em C++
  o registro é feito pelo destrutor de `ArquivoTexto`; em Java, pelo método `close()`.
* Código de saída: `0` se todos os arquivos foram processados; `1` se houve erro em algum; `2` se
  nenhum arquivo foi informado.

## Critérios de contagem (iguais nas duas linguagens)

| Grandeza | Definição |
|---|---|
| **Linha** | Sequência de bytes terminada por `LF` (`\n`). A última linha, se não terminar em `\n`, conta desde que não seja vazia. Arquivo vazio tem 0 linhas. `\r` **não** é terminador (em arquivos CRLF faz parte do conteúdo). |
| **Palavra** | Sequência máxima de caracteres que não são espaço em branco. Espaço em branco = `' '`, `\t`, `\n`, `\v`, `\f`, `\r` (somente ASCII; independente de *locale*). |
| **Caractere** | Ponto de código Unicode, lendo o arquivo como UTF-8, **incluindo** os terminadores de linha (`\n`, e também o `\r` de arquivos CRLF). Equivale a `wc -m` em *locale* UTF-8. |
| **UTF-8 inválido** | Sequência inválida (RFC 3629: byte solto, truncada, sobrelonga, substituto, acima de U+10FFFF) em uma linha é um **erro de leitura**; o arquivo é abandonado. |
| **Marcador** | Linha que **contém** `#ERRO#` (em qualquer posição). O arquivo é interrompido; as contagens dele não entram nos totais. A numeração das linhas começa em 1. |
| **Totais** | Soma apenas dos arquivos processados com sucesso. |

Ordem de verificação em cada linha: (1) leitura, (2) validação UTF-8, (3) busca do marcador,
(4) contagem. Assim, uma linha com UTF-8 inválido é erro de leitura mesmo que contenha o marcador,
e um marcador impede que linhas posteriores sejam sequer examinadas.

Por que não `getline`/`readLine` direto? Em Java, `BufferedReader.readLine()` também trata `\r`
como fim de linha e decodifica o arquivo em blocos, o que divergiria do C++ em arquivos CRLF e em
arquivos com bytes inválidos. Por isso a versão Java lê bytes até `\n` e decodifica **linha a linha**
com um decodificador UTF-8 estrito.

## Testes

```bash
python3 scripts/gerar_entradas.py     # (re)gera testes/*.txt e testes/esperado/*.txt
python3 scripts/executar_testes.py    # ou: make teste
python3 scripts/testar_mutacoes.py    # opcional: injeta 6 defeitos e confere que os testes os detectam
```

Os valores esperados vêm de um oráculo independente em Python (conferido com `wc`). Para cada caso o
executor verifica, nas duas implementações: (1) a saída padrão e o código de saída; (2) com `--rastro`,
que todo `abriu X` é seguido de `fechando X` antes do resultado de `X`; e, se houver `strace`,
(3) que todo descritor aberto sobre `testes/` foi fechado.

| Teste | Situação | Resultado esperado |
|---|---|---|
| T1 | Um arquivo válido | Contagens corretas |
| T2 | Múltiplos arquivos válidos | Resultados individuais e totais corretos |
| T3 | Arquivo inexistente | Erro informado |
| T4 | Arquivo contendo `#ERRO#` | Processamento do arquivo interrompido |
| T4b | `#ERRO#` seguido de bytes inválidos | Interrupção no marcador (a leitura posterior nem ocorre) |
| T5 | Erro em arquivo intermediário | Arquivos seguintes processados |
| T5b | Inexistente e UTF-8 inválido entre válidos | Falhas isoladas; válidos processados |
| T6 | Arquivo vazio | Contagens iguais a zero |
| T7 | UTF-8 inválido | Erro de leitura informado |
| T8 | Diretório como entrada | Erro de leitura informado |
| T9 | CRLF, Unicode, última linha sem `\n` | Contagens corretas (compatíveis com `wc -m`) |
| T10 | Sem argumentos | Uso em `stderr`, código 2 |
| T11 | 400 arquivos com limite de 32 descritores | Nenhum vazamento (todos processados) |
| T12 | Controle negativo (`exemplos/vazamento*`) | Versão com vazamento esgota os descritores |

## Organização do repositório

```text
.
├── README.md
├── Makefile
├── cpp/contador.cpp               # implementação C++ (RAII)
├── java/Contador.java             # implementação Java (AutoCloseable + try-with-resources)
├── exemplos/
│   ├── raii_ordem.cpp             # ordem de destruição, exceções, construtor que falha
│   ├── OrdemTWR.java              # ordem de fechamento, exceção suprimida, recurso esquecido
│   ├── vazamento.cpp              # controle negativo (C++)
│   ├── Vazamento.java             # controle negativo (Java)
│   └── ReadLineDiverge.java       # por que a versão Java não usa BufferedReader.readLine()
├── testes/                        # arquivos de entrada
│   └── esperado/                  # saídas esperadas (T1 ... T9)
├── scripts/
│   ├── gerar_entradas.py          # gera entradas e saídas esperadas (oráculo independente)
│   ├── executar_testes.py         # executa e valida todos os testes
│   └── testar_mutacoes.py         # teste de mutação: injeta defeitos e confere a detecção
└── relatorio/
    ├── relatorio.pdf              # relatório final
    ├── gerar_relatorio.py         # gerador do PDF (reportlab)
    └── dados/                     # saídas reais dos testes usadas no relatório
```

## Regenerar o relatório (opcional)

```bash
pip install reportlab
python3 relatorio/gerar_relatorio.py --repo https://github.com/USUARIO/REPOSITORIO \
    --integrantes "Nome Completo 1" "Nome Completo 2" "Nome Completo 3" "Nome Completo 4"
```
