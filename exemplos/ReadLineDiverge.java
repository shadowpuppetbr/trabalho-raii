// ReadLineDiverge.java -- Mostra por que a versão Java do contador NÃO usa BufferedReader.readLine().
//  1) readLine() decodifica o arquivo em blocos: bytes inválidos que apareçam depois de um marcador
//     #ERRO# fazem a leitura falhar antes de a primeira linha ser entregue (C++ só falharia na linha 3).
//  2) readLine() trata '\r' isolado como fim de linha; a regra adotada (só '\n') dá outro resultado.
// Compilação: javac -d build/exemplos exemplos/ReadLineDiverge.java
// Uso: java -cp build/exemplos ReadLineDiverge testes/marcador_antes_de_invalido.txt

import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadLineDiverge {
    public static void main(String[] args) throws IOException {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        try (BufferedReader r = Files.newBufferedReader(Path.of(args[0]))) {
            String l;
            int n = 0;
            while ((l = r.readLine()) != null) System.out.println("linha " + (++n) + ": " + l);
        } catch (IOException e) {
            System.out.println("1) readLine falhou antes de entregar a linha 1: " + e);
        }
        Path tmp = Files.createTempFile("cr", ".txt");
        try {
            Files.write(tmp, "a\rb\r\nc\n".getBytes(StandardCharsets.UTF_8));
            try (BufferedReader r = Files.newBufferedReader(tmp)) {
                int n = 0;
                while (r.readLine() != null) n++;
                System.out.println("2) readLine em \"a\\rb\\r\\nc\\n\": " + n + " linhas (pela regra só-LF seriam 2)");
            }
        } finally {
            Files.deleteIfExists(tmp);
        }
    }
}
