// OrdemTWR.java -- Demonstra, com um recurso fictício, o comportamento de AutoCloseable
// e try-with-resources: ordem de fechamento, retorno antecipado, exceção, exceção suprimida,
// falha de aquisição e o que acontece quando o try-with-resources é "esquecido".
// Compilação: javac -d build/exemplos exemplos/OrdemTWR.java

import java.io.PrintStream;
import java.nio.charset.StandardCharsets;

@SuppressWarnings("try")  // os recursos de demonstração não são referenciados no corpo
public class OrdemTWR {

    static class Recurso implements AutoCloseable {
        private final String nome;
        private final boolean falhaAoFechar;

        Recurso(String nome) { this(nome, false, false); }

        Recurso(String nome, boolean falhaAoAdquirir, boolean falhaAoFechar) {
            if (falhaAoAdquirir) throw new IllegalStateException("falha ao adquirir " + nome);
            this.nome = nome;
            this.falhaAoFechar = falhaAoFechar;
            System.out.println("  adquire " + nome);
        }

        @Override
        public void close() {
            System.out.println("  libera  " + nome);
            if (falhaAoFechar) throw new IllegalStateException("falha ao fechar " + nome);
        }
    }

    static void escopoNormal() {
        System.out.println("1) bloco normal");
        try (Recurso a = new Recurso("A"); Recurso b = new Recurso("B")) {
            System.out.println("  usando A e B");
        }  // fecha B, depois A
    }

    static int retornoAntecipado(boolean cedo) {
        System.out.println("2) retorno antecipado (cedo=" + cedo + ")");
        try (Recurso r = new Recurso("R")) {
            if (cedo) return 1;  // close() é chamado antes de retornar
            System.out.println("  fim normal");
            return 0;
        }
    }

    static void comExcecao() {
        System.out.println("3) exceção no corpo e falha ao fechar B");
        try (Recurso a = new Recurso("A"); Recurso b = new Recurso("B", false, true)) {
            throw new RuntimeException("falha no corpo");
        }
    }

    static void aquisicaoFalha() {
        System.out.println("4) segundo recurso falha ao ser adquirido");
        try (Recurso a = new Recurso("A"); Recurso b = new Recurso("B", true, false)) {
            System.out.println("  (o corpo nem chega a executar)");
        }
    }

    static void esquecido() {
        System.out.println("5) recurso criado SEM try-with-resources");
        Recurso e = new Recurso("E");  // nada obriga a fechar; o compilador não reclama
        e = null;                      // o objeto passa a ser inalcançável...
        System.gc();                   // ...e o coletor de lixo pode recolher a memória
        System.out.println("  (\"libera E\" nunca será impresso: close() não é chamado pela coleta)");
    }

    public static void main(String[] args) {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        escopoNormal();
        retornoAntecipado(true);
        retornoAntecipado(false);
        try {
            comExcecao();
        } catch (RuntimeException e) {
            System.out.println("  capturada: " + e.getMessage());
            for (Throwable s : e.getSuppressed()) System.out.println("  suprimida: " + s.getMessage());
        }
        try {
            aquisicaoFalha();
        } catch (RuntimeException e) {
            System.out.println("  capturada: " + e.getMessage());
        }
        esquecido();
    }
}
