// contador.cpp -- Contador de linhas, palavras e caracteres de arquivos textuais.
//
// Estudo de caso de RAII (Resource Acquisition Is Initialization) em C++17.
// O recurso gerenciado é o arquivo aberto: ele é adquirido no construtor de
// ArquivoTexto e liberado no seu destrutor, em qualquer caminho de execução
// (fim normal, retorno antecipado ou exceção). Não há nenhuma chamada a close().
//
// Compilação: g++ -std=c++17 -Wall -Wextra -pedantic -O2 -o contador contador.cpp
// Uso:        contador [--rastro] arquivo1 [arquivo2 ...]

#include <cstddef>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

const std::string MARCADOR_DE_ERRO = "#ERRO#";

// Quando verdadeiro (opção --rastro), o ciclo de vida do recurso é registrado
// na saída padrão. Serve apenas para tornar a liberação observável nos testes.
bool g_rastro = false;

void rastrear(const std::string& mensagem) {
    if (g_rastro) std::cout << "  [rastro] " << mensagem << '\n';
}

// ---------------------------------------------------------------------------
// Erros (a mensagem de cada exceção é apenas um detalhe técnico, enviado a stderr)
// ---------------------------------------------------------------------------
struct ErroDeAbertura : std::runtime_error { using std::runtime_error::runtime_error; };
struct ErroDeLeitura  : std::runtime_error { using std::runtime_error::runtime_error; };

// ---------------------------------------------------------------------------
// Critérios de contagem (idênticos aos da versão Java; ver README e relatório)
// ---------------------------------------------------------------------------
struct Contagem {
    long linhas = 0;
    long palavras = 0;
    long caracteres = 0;
};

// Espaço em branco = ' ', \t, \n, \v, \f, \r (apenas ASCII; independe de locale).
bool eh_espaco(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\v' || c == '\f' || c == '\r';
}

long contar_palavras(const std::string& linha) {
    long palavras = 0;
    bool dentro_de_palavra = false;
    for (unsigned char c : linha) {
        if (eh_espaco(c)) {
            dentro_de_palavra = false;
        } else if (!dentro_de_palavra) {
            dentro_de_palavra = true;
            ++palavras;
        }
    }
    return palavras;
}

// Valida a sequência como UTF-8 (RFC 3629) e conta os pontos de código.
// Retorna false se houver sequência inválida (sobrelonga, substituto, truncada...).
bool contar_pontos_de_codigo(const std::string& s, long& pontos) {
    pontos = 0;
    const std::size_t n = s.size();
    auto byte = [&](std::size_t k) { return static_cast<unsigned char>(s[k]); };
    auto continuacao = [&](std::size_t k, unsigned min = 0x80, unsigned max = 0xBF) {
        return k < n && byte(k) >= min && byte(k) <= max;
    };
    std::size_t i = 0;
    while (i < n) {
        const unsigned char c = byte(i);
        std::size_t tamanho = 0;
        if (c <= 0x7F) {
            tamanho = 1;
        } else if (c >= 0xC2 && c <= 0xDF) {
            if (!continuacao(i + 1)) return false;
            tamanho = 2;
        } else if (c == 0xE0) {
            if (!continuacao(i + 1, 0xA0) || !continuacao(i + 2)) return false;
            tamanho = 3;
        } else if (c == 0xED) {
            if (!continuacao(i + 1, 0x80, 0x9F) || !continuacao(i + 2)) return false;
            tamanho = 3;
        } else if (c >= 0xE1 && c <= 0xEF) {
            if (!continuacao(i + 1) || !continuacao(i + 2)) return false;
            tamanho = 3;
        } else if (c == 0xF0) {
            if (!continuacao(i + 1, 0x90) || !continuacao(i + 2) || !continuacao(i + 3))
                return false;
            tamanho = 4;
        } else if (c >= 0xF1 && c <= 0xF3) {
            if (!continuacao(i + 1) || !continuacao(i + 2) || !continuacao(i + 3)) return false;
            tamanho = 4;
        } else if (c == 0xF4) {
            if (!continuacao(i + 1, 0x80, 0x8F) || !continuacao(i + 2) || !continuacao(i + 3))
                return false;
            tamanho = 4;
        } else {
            return false;
        }
        i += tamanho;
        ++pontos;
    }
    return true;
}

// ---------------------------------------------------------------------------
// Classe RAII: um arquivo texto aberto para leitura.
// ---------------------------------------------------------------------------
struct Linha {
    std::string texto;       // conteúdo, sem o '\n' final
    bool terminada = false;  // true se a linha terminava em '\n' no arquivo
    long pontos = 0;         // número de caracteres (pontos de código) de 'texto'
};

class ArquivoTexto {
public:
    // AQUISIÇÃO = INICIALIZAÇÃO. Se o construtor lançar uma exceção, o objeto nunca
    // chega a existir: o destrutor de ArquivoTexto não é chamado, mas os membros já
    // construídos (caminho_, entrada_) são destruídos automaticamente.
    explicit ArquivoTexto(std::string caminho)
        : caminho_(std::move(caminho)), entrada_(caminho_, std::ios::binary) {
        if (!entrada_.is_open())
            throw ErroDeAbertura("não foi possível abrir '" + caminho_ + "'");
        entrada_.exceptions(std::ios::badbit);  // falhas de E/S passam a lançar exceção
        rastrear("abriu " + caminho_);
    }

    // LIBERAÇÃO = DESTRUIÇÃO. Executa ao fim do escopo do objeto, seja qual for o
    // motivo da saída. Logo depois do corpo, o destrutor do membro entrada_
    // (std::ifstream) fecha o descritor do arquivo.
    ~ArquivoTexto() { rastrear("fechando " + caminho_); }

    // Posse exclusiva: copiar duplicaria a responsabilidade de liberar o recurso.
    ArquivoTexto(const ArquivoTexto&) = delete;
    ArquivoTexto& operator=(const ArquivoTexto&) = delete;

    // Lê a próxima linha (terminada em '\n'). Retorna false no fim do arquivo.
    // Lança ErroDeLeitura se a linha não for UTF-8 válido; falhas de E/S lançam
    // std::ios_base::failure (devido a exceptions(badbit)).
    bool ler_linha(Linha& linha) {
        if (!std::getline(entrada_, linha.texto)) return false;
        ++numero_da_linha_;
        linha.terminada = !entrada_.eof();  // eof ao fim da leitura => faltava o '\n'
        if (!contar_pontos_de_codigo(linha.texto, linha.pontos))
            throw ErroDeLeitura("UTF-8 inválido na linha " + std::to_string(numero_da_linha_));
        return true;
    }

private:
    std::string caminho_;
    std::ifstream entrada_;  // o recurso propriamente dito
    long numero_da_linha_ = 0;
};

// ---------------------------------------------------------------------------
// Processamento de um arquivo
// ---------------------------------------------------------------------------
struct Resultado {
    bool sucesso;
    Contagem contagem;   // válida somente se sucesso
    std::string motivo;  // preenchido somente se !sucesso
};

Resultado processar(const std::string& caminho) {
    ArquivoTexto arquivo(caminho);  // lança ErroDeAbertura; nada a liberar nesse caso
    Contagem c;
    Linha linha;
    while (arquivo.ler_linha(linha)) {  // pode lançar exceção: arquivo é fechado
        ++c.linhas;
        if (linha.texto.find(MARCADOR_DE_ERRO) != std::string::npos) {
            // RETORNO ANTECIPADO: o arquivo está aberto e será fechado pelo destrutor.
            return {false, {}, "marcador " + MARCADOR_DE_ERRO + " na linha " +
                                   std::to_string(c.linhas) + "; processamento interrompido"};
        }
        c.palavras += contar_palavras(linha.texto);
        c.caracteres += linha.pontos + (linha.terminada ? 1 : 0);  // '\n' conta como caractere
    }
    return {true, c, ""};  // retorno normal: o arquivo também é fechado pelo destrutor
}

void relatar_erro(const std::string& caminho, const std::string& motivo,
                  const std::string& detalhe) {
    std::cout << "[ERRO] " << caminho << " | " << motivo << '\n';
    if (!detalhe.empty()) std::cerr << "  detalhe: " << detalhe << '\n';
}

}  // namespace

int main(int argc, char* argv[]) {
    std::vector<std::string> arquivos;
    for (int i = 1; i < argc; ++i) {
        const std::string argumento = argv[i];
        if (argumento == "--rastro") g_rastro = true;
        else arquivos.push_back(argumento);
    }
    if (arquivos.empty()) {
        std::cerr << "uso: contador [--rastro] arquivo1 [arquivo2 ...]\n";
        return 2;
    }

    Contagem total;
    int sucessos = 0;
    for (const std::string& caminho : arquivos) {
        try {
            const Resultado r = processar(caminho);
            if (r.sucesso) {
                ++sucessos;
                total.linhas += r.contagem.linhas;
                total.palavras += r.contagem.palavras;
                total.caracteres += r.contagem.caracteres;
                std::cout << "[OK]   " << caminho << " | linhas=" << r.contagem.linhas
                          << " | palavras=" << r.contagem.palavras
                          << " | caracteres=" << r.contagem.caracteres << '\n';
            } else {
                relatar_erro(caminho, r.motivo, "");
            }
        } catch (const ErroDeAbertura& e) {
            relatar_erro(caminho, "falha ao abrir o arquivo", e.what());
        } catch (const ErroDeLeitura& e) {
            relatar_erro(caminho, "falha de leitura", e.what());
        } catch (const std::ios_base::failure& e) {
            relatar_erro(caminho, "falha de leitura", e.what());
        }
        // Aqui o ArquivoTexto de 'processar' já foi destruído, qualquer que seja o desfecho.
    }

    std::cout << "------------------------------------------------------------\n"
              << "Arquivos processados com sucesso: " << sucessos << " de "
              << arquivos.size() << '\n'
              << "TOTAL | linhas=" << total.linhas << " | palavras=" << total.palavras
              << " | caracteres=" << total.caracteres << '\n';
    return sucessos == static_cast<int>(arquivos.size()) ? 0 : 1;
}
