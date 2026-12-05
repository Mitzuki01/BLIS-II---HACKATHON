#!/usr/bin/env python3
"""Roda o pipeline inteiro: gerar dados -> normalizar -> conciliar -> extrair -> risco -> cerebro."""
import gerar_ficticio, pipeline

if __name__ == "__main__":
    gerar_ficticio.main()
    pipeline.run_all()
    print("[ok] pipeline completo.")
