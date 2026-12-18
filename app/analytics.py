"""Cálculos determinísticos a partir dos eventos brutos StatsBomb."""
from collections import Counter
from typing import Literal

Metric = Literal["passes", "finalizacoes", "desarmes", "gols", "assistencias"]
EventKind = Literal["todos", "gols", "assistencias", "cartoes", "finalizacoes", "substituicoes", "passes", "desarmes", "defesas", "penaltis"]
PERIODS = {1: (0, 45), 2: (45, 45), 3: (90, 15), 4: (105, 15)}


def name(value):
    return (value or {}).get("name", "")


def kind(e):
    return name(e.get("type"))


def card(e):
    return name((e.get("foul_committed") or {}).get("card")) or name((e.get("bad_behaviour") or {}).get("card"))


def goal(e):
    return (kind(e) == "Shot" and name(e.get("shot", {}).get("outcome")) == "Goal") or kind(e) == "Own Goal For"


def tackle(e):
    return kind(e) == "Duel" and name((e.get("duel") or {}).get("type")) == "Tackle"


def assist(e):
    return kind(e) == "Pass" and e.get("pass", {}).get("goal_assist") is True


def nominal_minute(e):
    """Tempo nominal, sem acréscimos; timestamp reinicia a cada período."""
    start, duration = PERIODS.get(e["period"], (120, 0))
    parts = e.get("timestamp", "00:00:00.000").split(":")
    elapsed = int(parts[0]) * 60 + int(parts[1]) + float(parts[2]) / 60
    return start + min(elapsed, duration)


def roster(events):
    """Jogadores titulares, substitutos utilizados e demais atletas com eventos."""
    players = {}
    for e in events:
        team = name(e.get("team"))
        candidates = []
        if kind(e) == "Starting XI":
            candidates.extend(x["player"] for x in e.get("tactics", {}).get("lineup", []))
        if e.get("player"):
            candidates.append(e["player"])
        if kind(e) == "Substitution" and e.get("substitution", {}).get("replacement"):
            candidates.append(e["substitution"]["replacement"])
        for player in candidates:
            players[player["id"]] = {"player_id": player["id"], "nome": player["name"], "equipe": team}
    return players


def playing_minutes(events):
    """Estimativa nominal por escalação, troca e expulsão; exclui acréscimos/disputa."""
    active = {}
    minutes = Counter()
    end = max((sum(PERIODS[e["period"]]) for e in events if e["period"] in PERIODS), default=0)
    for e in events:
        if e["period"] not in PERIODS:
            continue
        t = nominal_minute(e)
        if kind(e) == "Starting XI":
            for x in e.get("tactics", {}).get("lineup", []):
                active[x["player"]["id"]] = 0
        pid = (e.get("player") or {}).get("id")
        if kind(e) == "Substitution":
            if pid in active:
                minutes[pid] += max(0, t - active.pop(pid))
            replacement = e.get("substitution", {}).get("replacement", {}).get("id")
            if replacement is not None:
                active[replacement] = t
        if card(e) in {"Red Card", "Second Yellow"} and pid in active:
            minutes[pid] += max(0, t - active.pop(pid))
    for pid, entered in active.items():
        minutes[pid] += max(0, end - entered)
    return minutes


def player_profile(events, player_id):
    players = roster(events)
    if player_id not in players:
        raise ValueError("Jogador não encontrado nesta partida.")
    rows = [e for e in events if (e.get("player") or {}).get("id") == player_id and e["period"] != 5]
    passes = [e for e in rows if kind(e) == "Pass"]
    complete = sum(not e.get("pass", {}).get("outcome") for e in passes)
    shots = [e for e in rows if kind(e) == "Shot"]
    return {
        **players[player_id],
        "passes": len(passes),
        "passes_certos": complete,
        "precisao_passes_pct": round(100 * complete / len(passes), 1) if passes else 0.0,
        "finalizacoes": len(shots),
        "desarmes": sum(tackle(e) for e in rows),
        "gols": sum(kind(e) == "Shot" and goal(e) for e in rows),
        "assistencias": sum(assist(e) for e in rows),
        "xg": round(sum(e.get("shot", {}).get("statsbomb_xg", 0) for e in shots), 3),
        "minutos_jogados": round(playing_minutes(events)[player_id], 1),
    }


def score(events):
    teams = list(dict.fromkeys(name(e.get("team")) for e in events if kind(e) == "Starting XI"))
    if len(teams) != 2:
        raise ValueError("Partida sem duas escalações iniciais válidas.")
    normal, shootout = dict.fromkeys(teams, 0), dict.fromkeys(teams, 0)
    for e in events:
        team = name(e.get("team"))
        if team in normal and goal(e):
            (shootout if e["period"] == 5 else normal)[team] += 1
    return {"placar": normal, "disputa_penaltis": shootout if any(e["period"] == 5 for e in events) else None}


def event_row(e):
    shot = e.get("shot", {})
    detail = ""
    if kind(e) == "Shot":
        detail = name(shot.get("outcome"))
    elif assist(e):
        detail = "Assistência para " + name(e.get("pass", {}).get("recipient"))
    elif kind(e) == "Substitution":
        detail = "Entrada de " + name(e.get("substitution", {}).get("replacement"))
    elif kind(e) == "Goal Keeper":
        detail = name(e.get("goalkeeper", {}).get("type")) + " / " + name(e.get("goalkeeper", {}).get("outcome"))
    elif kind(e) == "Pass":
        detail = name(e.get("pass", {}).get("outcome")) or "Completo"
    if card(e):
        detail = (detail + " | " if detail else "") + card(e)
    label = "Gol" if goal(e) else "Assistência" if assist(e) else "Cartão" if card(e) else kind(e)
    return {"event_id": e["id"], "periodo": e["period"], "minuto": e["minute"],
            "segundo": e["second"], "equipe": name(e.get("team")),
            "jogador": name(e.get("player")), "evento": label, "detalhe": detail,
            "xg": shot.get("statsbomb_xg")}


def query_events(events, category: EventKind = "todos", period: int | None = None):
    predicates = {
        "todos": lambda e: goal(e) or assist(e) or card(e) or kind(e) in {"Shot", "Substitution"} or
            (kind(e) == "Goal Keeper" and "Save" in name(e.get("goalkeeper", {}).get("type"))),
        "gols": lambda e: goal(e) and e["period"] != 5,
        "assistencias": assist, "cartoes": lambda e: bool(card(e)),
        "finalizacoes": lambda e: kind(e) == "Shot" and e["period"] != 5,
        "substituicoes": lambda e: kind(e) == "Substitution",
        "passes": lambda e: kind(e) == "Pass",
        "desarmes": tackle,
        "defesas": lambda e: kind(e) == "Goal Keeper" and "Save" in name(e.get("goalkeeper", {}).get("type")),
        "penaltis": lambda e: kind(e) == "Shot" and e["period"] == 5,
    }
    if category not in predicates:
        raise ValueError("Categoria inválida.")
    return [event_row(e) for e in events if (period is None or e["period"] == period) and predicates[category](e)]


def facts(events):
    result = score(events)
    result["eventos"] = query_events(events)
    result["estatisticas_equipes"] = {
        team: {"passes": sum(kind(e) == "Pass" for e in events if name(e.get("team")) == team and e["period"] != 5),
               "finalizacoes": sum(kind(e) == "Shot" for e in events if name(e.get("team")) == team and e["period"] != 5),
               "cartoes": sum(bool(card(e)) for e in events if name(e.get("team")) == team)}
        for team in result["placar"]
    }
    return result


def compare_players(events, first, second):
    if first == second:
        raise ValueError("Selecione dois jogadores diferentes.")
    return [player_profile(events, first), player_profile(events, second)]


def leaderboard(events, metric: Metric, period: int | None = None):
    predicates = {"passes": lambda e: kind(e) == "Pass",
                  "finalizacoes": lambda e: kind(e) == "Shot",
                  "desarmes": tackle, "gols": lambda e: kind(e) == "Shot" and goal(e),
                  "assistencias": assist}
    if metric not in predicates:
        raise ValueError("Métrica inválida.")
    players = roster(events)
    totals = Counter((e.get("player") or {}).get("id") for e in events
                     if e["period"] != 5 and (period is None or e["period"] == period) and predicates[metric](e))
    return sorted([{**p, "total": totals[pid]} for pid, p in players.items()],
                  key=lambda p: (-p["total"], p["nome"]))
