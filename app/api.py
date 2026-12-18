"""FastAPI independente da interface gráfica."""
from fastapi import FastAPI, HTTPException, Query
from typing import Annotated
from app import analytics as a
from app import schemas as s
from app.data import load_match, actual_source, DataUnavailable
from app.llm import generate_text, LLMUnavailable
from app.agent import ask_agent

app = FastAPI(title="Futebol Data-Driven", version="1.0.0",
              description="Análise de eventos Sports Data: StatsBomb Open Data; perfis calculados, textos LLM e agente ReAct.")


def get_events(q):
    try:
        return load_match(q.match_id, q.source)
    except DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


def run(action):
    try:
        return action()
    except LLMUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/")
def home():
    return {"aplicacao": "Futebol Data-Driven", "documentacao": "/docs", "fonte": "StatsBomb Open Data"}


def text_result(q, narrative=False):
    events = get_events(q)
    return run(lambda: {"match_id": q.match_id, "fonte": actual_source(q.match_id, q.source),
                        **a.score(events), **generate_text(events, getattr(q, "style", "formal"), narrative, q.mode)})


@app.get("/match_summary", response_model=s.TextOutput, summary="Sumariza os eventos da partida")
def match_summary(q: Annotated[s.TextInput, Query()]):
    return text_result(q)


@app.get("/player_profile", response_model=s.PlayerOutput, summary="Calcula estatísticas do jogador")
def player_profile(q: Annotated[s.ProfileInput, Query()]):
    events = get_events(q)
    try:
        return a.player_profile(events, q.player_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/match_narrative", response_model=s.TextOutput, summary="Gera narrativa personalizada")
def match_narrative(q: Annotated[s.NarrativeInput, Query()]):
    return text_result(q, True)


@app.get("/events", response_model=list[s.EventOutput])
def events(q: Annotated[s.EventsInput, Query()]):
    rows = get_events(q)
    return run(lambda: a.query_events(rows, q.category, q.period))


@app.get("/compare", response_model=list[s.PlayerOutput])
def compare(q: Annotated[s.CompareInput, Query()]):
    rows = get_events(q)
    return run(lambda: a.compare_players(rows, q.player_id, q.other_id))


@app.get("/leaderboard", response_model=list[s.RankOutput])
def leaderboard(q: Annotated[s.RankInput, Query()]):
    rows = get_events(q)
    return run(lambda: a.leaderboard(rows, q.metric, q.period))


@app.post("/ask", response_model=s.AgentOutput)
def ask(q: s.AskInput):
    rows = get_events(q)
    return run(lambda: ask_agent(rows, q.question))
