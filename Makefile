# Makefile -- compila as duas implementações, os exemplos e executa os testes.
#   make          compila tudo (C++ em build/cpp, Java em build/java, exemplos em build/exemplos)
#   make teste    compila e executa a bateria de testes (scripts/executar_testes.py)
#   make clean    remove build/

CXX      ?= g++
CXXFLAGS ?= -std=c++17 -Wall -Wextra -pedantic -O2
JAVAC    ?= javac
PYTHON   ?= python3

.PHONY: all cpp java exemplos teste clean

all: cpp java exemplos

cpp: build/cpp/contador

build/cpp/contador: cpp/contador.cpp
	mkdir -p build/cpp
	$(CXX) $(CXXFLAGS) -o $@ $<

java:
	mkdir -p build/java
	$(JAVAC) -Xlint:all -d build/java java/Contador.java

exemplos:
	mkdir -p build/exemplos
	$(CXX) $(CXXFLAGS) -o build/exemplos/raii_ordem exemplos/raii_ordem.cpp
	$(CXX) $(CXXFLAGS) -o build/exemplos/vazamento exemplos/vazamento.cpp
	$(JAVAC) -Xlint:all -d build/exemplos exemplos/OrdemTWR.java exemplos/Vazamento.java exemplos/ReadLineDiverge.java

teste: all
	$(PYTHON) scripts/executar_testes.py

clean:
	rm -rf build
