"""Fonte primária StatsBomb Open Data; snapshot real para reprodução offline."""
from functools import lru_cache
from pathlib import Path
import gzip
import json

DEMO_ID = 3869685
SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "3869685.json.gz"


class DataUnavailable(Exception):
    """Partida não encontrada ou serviço remoto indisponível."""


@lru_cache(maxsize=8)
def fetch_raw_events(match_id: int) -> list[dict]:
    """Retorna eventos brutos da API StatsBombPy, ordenados pelo índice."""
    if match_id <= 0:
        raise ValueError("O ID da partida deve ser positivo.")
    from statsbombpy import sb

    try:
        result = sb.events(match_id=match_id, fmt="dict")
        events = list(result.values()) if isinstance(result, dict) else result
        if not events or not isinstance(events, list):
            raise ValueError("Eventos vazios")
        return sorted(events, key=lambda event: event["index"])
    except Exception as exc:
        raise DataUnavailable(
            f"Não foi possível consultar a partida {match_id}. "
            "Verifique o ID e a conexão com StatsBomb."
        ) from exc


@lru_cache(maxsize=8)
def load_match(match_id: int, source: str = "snapshot") -> list[dict]:
    """Snapshot apenas para o ID demonstrativo; outros IDs consultam a API."""
    if source == "snapshot" and match_id == DEMO_ID and SNAPSHOT.exists():
        with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as file:
            return json.load(file)
    return fetch_raw_events(match_id)


def actual_source(match_id: int, source: str) -> str:
    return "snapshot StatsBomb" if source == "snapshot" and match_id == DEMO_ID and SNAPSHOT.exists() else "StatsBombPy (online)"
