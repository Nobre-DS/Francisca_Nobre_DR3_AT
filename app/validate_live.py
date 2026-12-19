"""Validação real em casos separados para respeitar a cota gratuita Groq."""
import argparse
import json
from app.data import DEMO_ID, fetch_raw_events
from app.analytics import score
from app.llm import configured, generate_text, STYLES, LLMUnavailable
from app.agent import ask_agent

QUESTIONS = {
    "passes": "Quem deu mais passes na partida?",
    "finalizacoes": "Qual jogador teve mais finalizações no primeiro tempo? Inclua empates.",
    "comparacao": "Compare Lionel Messi e Kylian Mbappé em passes, gols e finalizações.",
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=["resumo", *STYLES, *QUESTIONS], default="resumo")
    case = parser.parse_args().case
    if not configured():
        print("LLM não executado: configure GROQ_API_KEY em .env.")
        raise SystemExit(1)
    events = fetch_raw_events(DEMO_ID)
    print(json.dumps({"eventos": len(events), **score(events)}, ensure_ascii=False))
    try:
        if case == "resumo":
            result = generate_text(events, mode="llm")
        elif case in STYLES:
            result = generate_text(events, case, True, "llm")
        else:
            result = ask_agent(events, QUESTIONS[case])
        print(json.dumps({"caso": case, **result}, ensure_ascii=False, indent=2))
    except LLMUnavailable as exc:
        print(str(exc))
        raise SystemExit(1)

if __name__ == "__main__":
    main()
