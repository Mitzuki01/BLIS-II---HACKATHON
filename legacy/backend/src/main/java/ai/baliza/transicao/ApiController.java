package ai.baliza.transicao;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
@CrossOrigin
public class ApiController {

    private final CerebroService cerebro;

    public ApiController(CerebroService cerebro) { this.cerebro = cerebro; }

    @GetMapping("/resumo")                public JsonNode resumo()                  { return cerebro.resumo(); }
    @GetMapping("/processos")             public JsonNode processos()               { return cerebro.processos(); }
    @GetMapping("/processos/{id}")        public JsonNode processo(@PathVariable String id) { return cerebro.processo(id); }
    @GetMapping("/conciliacao")           public JsonNode conciliacao()             { return cerebro.conciliacao(); }
    @GetMapping("/urgencias")             public JsonNode urgencias()               { return cerebro.urgencias(); }
    @GetMapping("/lacunas")               public JsonNode lacunas()                 { return cerebro.lacunas(); }
    @GetMapping("/teses")                 public JsonNode teses()                   { return cerebro.teses(); }
    @GetMapping("/plano")                 public JsonNode plano()                   { return cerebro.plano(); }
    @GetMapping("/historico")             public JsonNode historico()               { return cerebro.historico(); }

    @PostMapping("/demo/t2")              public JsonNode t2()                      { return cerebro.ingerir("t2"); }
    @PostMapping("/demo/t3")              public JsonNode t3()                      { return cerebro.ingerir("t3"); }
}
