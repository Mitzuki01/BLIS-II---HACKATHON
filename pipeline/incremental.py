#!/usr/bin/env python3
"""Atualizacao incremental (doc 05 §8) — testes T2 e T3.
Uso: python3 incremental.py t2 | t3. Saida em stdout: JSON para o backend.
"""
import json, sys, os, shutil

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data", "ficticio")
CEREBRO = os.path.join(ROOT, "cerebro", "varejo-aurora")
HOJE = "2026-12-05"

def carregar(): return json.load(open(f"{CEREBRO}/_indice.json"))
def salvar(ix): json.dump(ix, open(f"{CEREBRO}/_indice.json", "w"), ensure_ascii=False, indent=1)

def t2():
    ix = carregar()
    mov = json.load(open(f"{DATA}/tribunal/movimentos_novos/t2_sentenca_P17.json"))
    cnj = mov["numeroProcesso"]
    alvo = next(p for p in ix["processos"] if p["cnj"] == cnj)
    if alvo["fase"] == "sentenca":
        return {"teste": "T2", "resultado": "ja_executado", "alvo": alvo["id"]}
    antes = {"fase": alvo["fase"], "estimativa": alvo["baliza"]["estimativa"],
             "urgencias": [u["texto"] for u in alvo["urgencias"]]}
    ficha = f"{CEREBRO}/processos/{alvo['id'].lower()}.md"
    if os.path.exists(ficha):
        shutil.copy(ficha, f"{CEREBRO}/_historico/{alvo['id'].lower()}--{HOJE}T0900.md")
    alvo["fase"] = "sentenca"
    alvo["ultimoAto"] = f"{HOJE} - sentenca de procedencia: condenacao R$ 8.000 dano moral"
    alvo["documentos"]["presentes"].append("sentenca")
    alvo["urgencias"] = [{"tipo": "prazo", "data": mov["movimento"]["gera_prazo"]["data_limite"],
                          "texto": mov["movimento"]["gera_prazo"]["descricao"], "fonte": None}]
    alvo["baliza"] = {"status": "estimado", "estimativa": 80,
        "justificativa": "Sentenca de procedencia publicada: condenacao em R$ 8.000 de dano moral. Evento materializado em 1a instancia; risco recai sobre o recurso.",
        "evidencias": ["sentenca de procedencia (t2_sentenca_P17.json)"], "limitacoes": [], "versao": "v0"}
    alvo["atualizado_em"] = f"{HOJE}T15:00:00-03:00"
    depois = {"fase": "sentenca", "estimativa": 80,
              "urgencias": [u["texto"] for u in alvo["urgencias"]]}
    ix["historico"].append({"alvo": alvo["id"], "em": HOJE, "antes": antes, "depois": depois,
                            "fonte": "tribunal/movimentos_novos/t2_sentenca_P17.json"})
    salvar(ix)
    return {"teste": "T2", "resultado": "ok", "alvo": alvo["id"], "antes": antes, "depois": depois,
            "demais_processos_alterados": 0, "fonte": "tribunal/movimentos_novos/t2_sentenca_P17.json"}

def t3():
    ix = carregar()
    mov = json.load(open(f"{DATA}/tribunal/movimentos_novos/t3_homonimo_P08.json"))
    msg = (f"decisao com CNJ 1 digito diferente do P-08 "
           f"(partes {mov['movimento']['partes']} e vara {mov['movimento']['vara']} diferentes) "
           f"- vinculo duvidoso, revisar; nada alterado no P-08.")
    if msg not in ix["avisosDuvidosos"]:
        ix["avisosDuvidosos"].append(msg)
    salvar(ix)
    return {"teste": "T3", "resultado": "vinculo_duvidoso", "alvo": "P-08",
            "alterado": False, "mensagem": msg,
            "fonte": "tribunal/movimentos_novos/t3_homonimo_P08.json"}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "t2": print(json.dumps(t2(), ensure_ascii=False))
    elif cmd == "t3": print(json.dumps(t3(), ensure_ascii=False))
    else: print(json.dumps({"erro": "uso: incremental.py t2|t3"})); sys.exit(2)
