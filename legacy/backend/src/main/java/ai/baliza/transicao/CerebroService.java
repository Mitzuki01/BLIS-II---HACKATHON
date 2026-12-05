package ai.baliza.transicao;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.stereotype.Service;

import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

/**
 * Le o cerebro (_indice.json) produzido pelo pipeline Python e expoe os
 * endpoints da demo. A ingestao de movimentos (T2/T3) delega ao pipeline
 * Python (doc 05 §8): integracao Java -> Python real.
 */
@Service
public class CerebroService {

    private final ObjectMapper om = new ObjectMapper();
    private static final File INDICE = new File("../cerebro/varejo-aurora/_indice.json");
    private static final File PIPELINE = new File("../pipeline/incremental.py");

    private JsonNode indice() {
        try {
            return om.readTree(INDICE);
        } catch (IOException e) {
            return om.createObjectNode().put("erro",
                "cerebro nao encontrado — rode: python3 pipeline/run_all.py");
        }
    }

    public JsonNode resumo() {
        JsonNode ix = indice();
        ObjectNode out = om.createObjectNode();
        List<JsonNode> ps = lista(ix, "processos");
        long casados = ps.stream().filter(p -> p.path("statusConciliacao").asText().equals("casado")).count();
        out.put("cliente", ix.path("cliente").asText());
        out.put("escritorioAnterior", ix.path("escritorio_anterior").asText());
        out.put("execucaoId", ix.path("execucao_id").asText());
        out.put("geradoEm", ix.path("gerado_em").asText());
        out.put("totalProcessos", ps.size());
        out.put("casados", casados);
        out.put("paraRevisar", ps.size() - casados);
        out.put("urgencias", lista(ix, "urgencias").size());
        out.put("lacunas", lista(ix, "lacunas").size());
        double media = ps.stream()
                .filter(p -> !p.path("baliza").path("estimativa").isNull())
                .mapToDouble(p -> p.path("baliza").path("estimativa").asDouble())
                .average().orElse(Double.NaN);
        if (Double.isNaN(media)) out.putNull("estimativaMedia");
        else out.put("estimativaMedia", Math.round(media));
        out.putArray("avisosDuvidosos").addAll(arrayOf(ix, "avisosDuvidosos"));
        out.putArray("avisosConciliacao").addAll(arrayOf(ix, "avisosConciliacao"));
        return out;
    }

    public JsonNode processos() { return arrayOf(indice(), "processos"); }

    public JsonNode processo(String id) {
        return lista(indice(), "processos").stream()
                .filter(p -> p.path("id").asText().equalsIgnoreCase(id))
                .findFirst()
                .map(p -> (JsonNode) p)
                .orElseGet(() -> om.createObjectNode().put("erro", "processo nao encontrado"));
    }

    public JsonNode conciliacao() {
        JsonNode ix = indice();
        ObjectNode out = om.createObjectNode();
        out.putPOJO("regra", List.of(
            Map.of("regra", "CNJ normalizado igual em >=2 fontes", "resultado", "casado"),
            Map.of("regra", "CNJ difere em <=1 digito + mesma vara + mesma parte principal", "resultado", "provavel"),
            Map.of("regra", "partes e vara iguais, sem numero", "resultado", "provavel"),
            Map.of("regra", "nenhuma das anteriores", "resultado", "sem_par"),
            Map.of("regra", "estado diferente entre fontes (ativo x arquivado)", "resultado", "conflito")));
        out.putArray("itens").addAll(lista(ix, "processos").stream().map(p -> {
            ObjectNode n = om.createObjectNode();
            n.put("id", p.path("id").asText());
            n.put("cnj", p.path("cnj").asText());
            n.put("autor", p.path("autor").asText());
            n.put("reu", p.path("reu").asText());
            n.put("status", p.path("statusConciliacao").asText());
            n.put("motivo", p.path("conciliacaoMotivo").asText());
            n.putArray("fontes").addAll(arrayOf(p, "conciliacaoFontes"));
            return (JsonNode) n;
        }).collect(Collectors.toList()));
        return out;
    }

    public JsonNode urgencias() { return arrayOf(indice(), "urgencias"); }
    public JsonNode lacunas()   { return arrayOf(indice(), "lacunas"); }
    public JsonNode teses()     { return indice().path("teses"); }
    public JsonNode historico() { return arrayOf(indice(), "historico"); }

    public JsonNode plano() {
        List<JsonNode> abertos = lista(indice(), "processos").stream()
                .filter(p -> !p.path("fase").asText().equals("encerrado"))
                .sorted((a, b) -> {
                    int da = diasUrgencia(a), db = diasUrgencia(b);
                    if (da != db) return da - db;
                    int ra = a.path("baliza").path("estimativa").isNull() ? -1 : a.path("baliza").path("estimativa").asInt();
                    int rb = b.path("baliza").path("estimativa").isNull() ? -1 : b.path("baliza").path("estimativa").asInt();
                    if (ra != rb) return rb - ra;
                    return Long.compare(b.path("valorCausa").asLong(), a.path("valorCausa").asLong());
                }).collect(Collectors.toList());
        return om.valueToTree(abertos);
    }

    private int diasUrgencia(JsonNode p) {
        JsonNode u = p.path("urgencias");
        if (u.isArray() && u.size() > 0 && !u.get(0).path("data").isNull()) {
            return (int) (java.time.LocalDate.parse(u.get(0).path("data").asText()).toEpochDay()
                    - java.time.LocalDate.parse("2026-12-05").toEpochDay());
        }
        return 999;
    }

    /** Ingestao incremental via pipeline Python (integracao Java -> Python). */
    public JsonNode ingerir(String teste) {
        try {
            Process pb = new ProcessBuilder("python3", PIPELINE.getPath(), teste)
                    .redirectErrorStream(true).start();
            String saida = new String(pb.getInputStream().readAllBytes());
            pb.waitFor();
            String ultimaLinha = saida.lines().reduce((a, b) -> b).orElse("{}");
            return om.readTree(ultimaLinha);
        } catch (Exception e) {
            return om.createObjectNode().put("erro", "falha ao chamar pipeline Python: " + e.getMessage());
        }
    }

    private List<JsonNode> lista(JsonNode raiz, String campo) {
        JsonNode n = raiz.path(campo);
        if (!n.isArray()) return List.of();
        return StreamSupport.stream(n.spliterator(), false).collect(Collectors.toList());
    }

    private com.fasterxml.jackson.databind.node.ArrayNode arrayOf(JsonNode raiz, String campo) {
        com.fasterxml.jackson.databind.node.ArrayNode a = om.createArrayNode();
        JsonNode n = raiz.path(campo);
        if (n.isArray()) n.forEach(a::add);
        return a;
    }
}
