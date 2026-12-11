// raii_ordem.cpp -- Demonstra, com um recurso fictício, o comportamento de RAII em C++:
// ordem de destruição, retorno antecipado, exceção, construtor que falha e
// transferência de posse. Compilação: g++ -std=c++17 -Wall -Wextra -o raii_ordem raii_ordem.cpp

#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>

class Recurso {
public:
    explicit Recurso(std::string nome, bool falha = false) : nome_(std::move(nome)) {
        if (falha) throw std::runtime_error("falha ao adquirir " + nome_);
        std::cout << "  adquire " << nome_ << '\n';
    }
    ~Recurso() { std::cout << "  libera  " << nome_ << '\n'; }
    Recurso(const Recurso&) = delete;
    Recurso& operator=(const Recurso&) = delete;

private:
    std::string nome_;
};

// Dois membros: destruídos em ordem inversa à da declaração.
class Composto {
public:
    Composto() : x_("X"), y_("Y") { throw std::runtime_error("falha no corpo do construtor"); }
    ~Composto() { std::cout << "  ~Composto (nunca executa: o objeto não chegou a existir)\n"; }

private:
    Recurso x_;
    Recurso y_;
};

void escopo_normal() {
    std::cout << "1) escopo normal\n";
    Recurso a("A");
    Recurso b("B");
    std::cout << "  usando A e B\n";
}  // libera B, depois A

int retorno_antecipado(bool cedo) {
    std::cout << "2) retorno antecipado (cedo=" << std::boolalpha << cedo << ")\n";
    Recurso r("R");
    if (cedo) return 1;  // r é liberado aqui
    std::cout << "  fim normal\n";
    return 0;
}

void com_excecao() {
    std::cout << "3) exceção lançada com A e B vivos\n";
    Recurso a("A");
    Recurso b("B");
    throw std::runtime_error("falha qualquer");
}

void construtor_que_falha() {
    std::cout << "4) segundo recurso falha ao ser adquirido\n";
    Recurso a("A");
    Recurso b("B", /*falha=*/true);  // lança: A é liberado; B nunca existiu
}

Recurso criar() { return Recurso("M"); }  // C++17: elisão garantida, sem cópia nem move

int main() {
    escopo_normal();
    retorno_antecipado(true);
    retorno_antecipado(false);
    try { com_excecao(); } catch (const std::exception& e) { std::cout << "  capturada: " << e.what() << '\n'; }
    try { construtor_que_falha(); } catch (const std::exception& e) { std::cout << "  capturada: " << e.what() << '\n'; }
    try {
        std::cout << "5) construtor de objeto composto falha\n";
        Composto c;
    } catch (const std::exception& e) { std::cout << "  capturada: " << e.what() << '\n'; }
    {
        std::cout << "6) posse transferida de criar() para o chamador\n";
        Recurso m = criar();
        std::cout << "  m em uso fora de criar()\n";
    }
    return 0;
}
