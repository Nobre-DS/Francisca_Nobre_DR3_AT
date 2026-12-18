"""Contratos tipados de entrada e saída."""
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from app.analytics import EventKind, Metric
from app.llm import Mode, Style


class MatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    match_id: int = Field(gt=0, examples=[3869685])
    source: Literal["snapshot", "online"] = "snapshot"


class TextInput(MatchInput):
    mode: Mode = "auto"


class NarrativeInput(TextInput):
    style: Style = "formal"


class ProfileInput(MatchInput):
    player_id: int = Field(gt=0, examples=[5503])


class CompareInput(MatchInput):
    player_id: int = Field(gt=0, examples=[5503])
    other_id: int = Field(gt=0, examples=[3009])


class EventsInput(MatchInput):
    category: EventKind = "todos"
    period: int | None = Field(default=None, ge=1, le=5)


class RankInput(MatchInput):
    metric: Metric = "passes"
    period: int | None = Field(default=None, ge=1, le=4)


class AskInput(MatchInput):
    question: str = Field(min_length=3, max_length=500, examples=["Quem deu mais passes na partida?"])


class EventOutput(BaseModel):
    event_id: str
    periodo: int
    minuto: int
    segundo: int
    equipe: str
    jogador: str
    evento: str
    detalhe: str
    xg: float | None = None


class PlayerOutput(BaseModel):
    player_id: int
    nome: str
    equipe: str
    passes: int = Field(ge=0)
    passes_certos: int = Field(ge=0)
    precisao_passes_pct: float = Field(ge=0, le=100)
    finalizacoes: int = Field(ge=0)
    desarmes: int = Field(ge=0)
    gols: int = Field(ge=0)
    assistencias: int = Field(ge=0)
    xg: float = Field(ge=0)
    minutos_jogados: float = Field(ge=0, le=120)


class RankOutput(BaseModel):
    player_id: int
    nome: str
    equipe: str
    total: int = Field(ge=0)


class TextOutput(BaseModel):
    match_id: int
    fonte: str
    placar: dict[str, int]
    disputa_penaltis: dict[str, int] | None
    texto: str
    origem: Literal["llm", "demo_deterministico"]
    modelo: str | None


class AgentOutput(BaseModel):
    resposta: str
    ferramentas: list[str]
