// Contador.java -- Contador de linhas, palavras e caracteres de arquivos textuais.
//
// Estudo de caso de gerenciamento determinístico de recursos em Java (17+).
// O recurso gerenciado é o arquivo aberto: ArquivoTexto implementa AutoCloseable e
// é declarado no cabeçalho de um try-with-resources, que chama close() em qualquer
// caminho de execução (fim normal, retorno antecipado ou exceção). Nenhum close()
// é escrito explicitamente nos caminhos de execução.
//
// Compilação: javac -d build/java java/Contador.java
// Uso:        java -cp build/java Contador [--rastro] arquivo1 [arquivo2 ...]

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.PrintStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public final class Contador {

    static final String MARCADOR_DE_ERRO = "#ERRO#";

    // Quando verdadeiro (opção --rastro), o ciclo de vida do recurso é registrado
    // na saída padrão. Serve apenas para tornar a liberação observável nos testes.
    static boolean rastroAtivo = false;

    static void rastrear(String mensagem) {
        if (rastroAtivo) System.out.println("  [rastro] " + mensagem);
    }

    // -----------------------------------------------------------------------
    // Erros (a mensagem de cada exceção é apenas um detalhe técnico, enviado a stderr)
    // -----------------------------------------------------------------------
    static final class ErroDeAbertura extends IOException {
        private static final long serialVersionUID = 1L;

        ErroDeAbertura(String mensagem, Throwable causa) { super(mensagem, causa); }
    }

    static final class ErroDeLeitura extends IOException {
        private static final long serialVersionUID = 1L;

        ErroDeLeitura(String mensagem, Throwable causa) { super(mensagem, causa); }
    }

    // -----------------------------------------------------------------------
    // Critérios de contagem (idênticos aos da versão C++; ver README e relatório)
    // -----------------------------------------------------------------------
    record Contagem(long linhas, long palavras, long caracteres) {}

    // Espaço em branco = ' ', \t, \n, \u000B (\v), \f, \r (apenas ASCII). Não se usa
    // Character.isWhitespace, que também aceita espaços Unicode e mudaria o resultado.
    static boolean ehEspaco(char c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\u000B' || c == '\f' || c == '\r';
    }

    static long contarPalavras(String linha) {
        long palavras = 0;
        boolean dentroDePalavra = false;
        for (int i = 0; i < linha.length(); i++) {
            if (ehEspaco(linha.charAt(i))) {
                dentroDePalavra = false;
            } else if (!dentroDePalavra) {
                dentroDePalavra = true;
                palavras++;
            }
        }
        return palavras;
    }

    // -----------------------------------------------------------------------
    // Classe AutoCloseable: um arquivo texto aberto para leitura.
    // -----------------------------------------------------------------------
    record Linha(String texto, boolean terminada, long pontos) {}

    static final class ArquivoTexto implements AutoCloseable {
        private final String caminho;
        private final InputStream entrada;  // o recurso propriamente dito
        private final ByteArrayOutputStream bytesDaLinha = new ByteArrayOutputStream();
        private long numeroDaLinha = 0;

        // AQUISIÇÃO: o recurso é adquirido ao construir o objeto. Se o construtor lançar
        // exceção, o objeto não existe e close() nunca será chamado: por isso o construtor
        // deve cuidar sozinho de qualquer recurso já adquirido (aqui há um só).
        ArquivoTexto(String caminho) throws ErroDeAbertura {
            this.caminho = caminho;
            try {
                this.entrada = new BufferedInputStream(Files.newInputStream(Path.of(caminho)));
            } catch (IOException | InvalidPathException e) {
                throw new ErroDeAbertura("não foi possível abrir '" + caminho + "': " + e, e);
            }
            rastrear("abriu " + caminho);
        }

        // Lê a próxima linha (terminada em '\n'). Retorna null no fim do arquivo.
        // Lança ErroDeLeitura se a linha não for UTF-8 válido e IOException em falhas de E/S.
        // Não se usa readLine(): ele também trata '\r' como fim de linha (divergiria do C++).
        Linha lerLinha() throws IOException {
            bytesDaLinha.reset();
            boolean leuAlgo = false;
            int b;
            while ((b = entrada.read()) != -1) {
                if (b == '\n') return decodificar(true);
                bytesDaLinha.write(b);
                leuAlgo = true;
            }
            return leuAlgo ? decodificar(false) : null;
        }

        private Linha decodificar(boolean terminada) throws ErroDeLeitura {
            numeroDaLinha++;
            try {
                String texto = StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(bytesDaLinha.toByteArray()))
                        .toString();
                return new Linha(texto, terminada, texto.codePointCount(0, texto.length()));
            } catch (CharacterCodingException e) {
                throw new ErroDeLeitura("UTF-8 inválido na linha " + numeroDaLinha, e);
            }
        }

        // LIBERAÇÃO: chamado automaticamente pelo try-with-resources.
        @Override
        public void close() throws IOException {
            rastrear("fechando " + caminho);
            entrada.close();
        }
    }

    // -----------------------------------------------------------------------
    // Processamento de um arquivo
    // -----------------------------------------------------------------------
    record Resultado(boolean sucesso, Contagem contagem, String motivo) {}

    static Resultado processar(String caminho) throws IOException {
        // O arquivo é fechado ao sair deste bloco, por qualquer caminho.
        try (ArquivoTexto arquivo = new ArquivoTexto(caminho)) {  // lança ErroDeAbertura
            long linhas = 0, palavras = 0, caracteres = 0;
            Linha linha;
            while ((linha = arquivo.lerLinha()) != null) {  // pode lançar: arquivo é fechado
                linhas++;
                if (linha.texto().contains(MARCADOR_DE_ERRO)) {
                    // RETORNO ANTECIPADO: close() é chamado antes de o método retornar.
                    return new Resultado(false, null, "marcador " + MARCADOR_DE_ERRO
                            + " na linha " + linhas + "; processamento interrompido");
                }
                palavras += contarPalavras(linha.texto());
                caracteres += linha.pontos() + (linha.terminada() ? 1 : 0);  // o '\n' conta
            }
            return new Resultado(true, new Contagem(linhas, palavras, caracteres), "");
        }  // retorno normal: close() também é chamado aqui
    }

    static void relatarErro(String caminho, String motivo, Throwable detalhe) {
        System.out.println("[ERRO] " + caminho + " | " + motivo);
        if (detalhe != null) System.err.println("  detalhe: " + detalhe.getMessage());
    }

    public static void main(String[] args) {
        // Saída sempre em UTF-8, independentemente do locale do sistema.
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        System.setErr(new PrintStream(System.err, true, StandardCharsets.UTF_8));

        List<String> arquivos = new ArrayList<>();
        for (String argumento : args) {
            if (argumento.equals("--rastro")) rastroAtivo = true;
            else arquivos.add(argumento);
        }
        if (arquivos.isEmpty()) {
            System.err.println("uso: Contador [--rastro] arquivo1 [arquivo2 ...]");
            System.exit(2);
        }

        long totalLinhas = 0, totalPalavras = 0, totalCaracteres = 0;
        int sucessos = 0;
        for (String caminho : arquivos) {
            try {
                Resultado r = processar(caminho);
                if (r.sucesso()) {
                    sucessos++;
                    totalLinhas += r.contagem().linhas();
                    totalPalavras += r.contagem().palavras();
                    totalCaracteres += r.contagem().caracteres();
                    System.out.println("[OK]   " + caminho + " | linhas=" + r.contagem().linhas()
                            + " | palavras=" + r.contagem().palavras()
                            + " | caracteres=" + r.contagem().caracteres());
                } else {
                    relatarErro(caminho, r.motivo(), null);
                }
            } catch (ErroDeAbertura e) {
                relatarErro(caminho, "falha ao abrir o arquivo", e);
            } catch (IOException e) {  // inclui ErroDeLeitura
                relatarErro(caminho, "falha de leitura", e);
            }
            // Aqui o ArquivoTexto de 'processar' já foi fechado, qualquer que seja o desfecho.
        }

        System.out.println("------------------------------------------------------------");
        System.out.println("Arquivos processados com sucesso: " + sucessos + " de "
                + arquivos.size());
        System.out.println("TOTAL | linhas=" + totalLinhas + " | palavras=" + totalPalavras
                + " | caracteres=" + totalCaracteres);
        System.exit(sucessos == arquivos.size() ? 0 : 1);
    }
}
