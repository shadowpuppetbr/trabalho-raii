// Vazamento.java -- CONTROLE NEGATIVO: mostra o que acontece sem try-with-resources.
// Abre cada arquivo recebido e conta aberturas bem-sucedidas e falhas.
//   modo "vazar": fluxo aberto e nunca fechado (só o coletor de lixo poderia, algum dia, liberá-lo);
//   modo "twr"  : try-with-resources, que fecha o fluxo ao fim de cada iteração.
// Compilação: javac -d build/exemplos exemplos/Vazamento.java
// Uso: java -cp build/exemplos Vazamento vazar|twr arquivo...

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

@SuppressWarnings("try")  // o fluxo do try-with-resources não é usado no corpo
public class Vazamento {
    public static void main(String[] args) {
        if (args.length < 2) {
            System.err.println("uso: Vazamento vazar|twr arquivo...");
            System.exit(2);
        }
        String modo = args[0];
        int abertos = 0, falhas = 0;
        for (int i = 1; i < args.length; i++) {
            try {
                if (modo.equals("vazar")) {
                    InputStream in = Files.newInputStream(Path.of(args[i]));  // ninguém chama close()
                    abertos++;
                } else {
                    try (InputStream in = Files.newInputStream(Path.of(args[i]))) {
                        abertos++;
                    }
                }
            } catch (IOException e) {
                falhas++;
            }
        }
        System.out.println("modo=" + modo + " abertos=" + abertos + " falhas=" + falhas);
    }
}
