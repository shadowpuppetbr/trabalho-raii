// vazamento.cpp -- CONTROLE NEGATIVO: mostra o que acontece sem RAII.
// Abre cada arquivo recebido e conta aberturas bem-sucedidas e falhas.
//   modo "vazar": posse manual com new, sem delete (os descritores nunca são liberados);
//   modo "raii" : objeto automático, fechado pelo destrutor ao fim de cada iteração.
// Compilação: g++ -std=c++17 -Wall -Wextra -o vazamento vazamento.cpp
// Uso: vazamento vazar|raii arquivo...

#include <fstream>
#include <iostream>
#include <string>

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "uso: vazamento vazar|raii arquivo...\n";
        return 2;
    }
    const std::string modo = argv[1];
    int abertos = 0, falhas = 0;
    for (int i = 2; i < argc; ++i) {
        if (modo == "vazar") {
            auto* f = new std::ifstream(argv[i]);  // quem chama delete? ninguém: vazamento
            if (f->is_open()) ++abertos; else ++falhas;
        } else {
            std::ifstream f(argv[i]);              // RAII: fechado no fim da iteração
            if (f.is_open()) ++abertos; else ++falhas;
        }
    }
    std::cout << "modo=" << modo << " abertos=" << abertos << " falhas=" << falhas << '\n';
    return 0;
}
