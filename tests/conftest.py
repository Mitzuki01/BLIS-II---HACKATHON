"""Testes usam sempre a seed completa, mesmo com BALIZA_SEED_VAZIO=1 no .env da demo."""
import os

import baliza.config  # noqa: F401  (carrega o .env antes)

os.environ.pop("BALIZA_SEED_VAZIO", None)
