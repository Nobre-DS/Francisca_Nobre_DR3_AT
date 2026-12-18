"""Validação manual real. Não gera resultados artificiais ou imprime segredos."""
import json
from app.data import DEMO_ID, fetch_raw_events
from app.analytics import score
from app.llm import configured, generate_text, STYLES, LLMUnavailable
from app.agent import ask_agent


def main():
    events=fetch_raw_events(DEMO_ID)
    print(json.dumps({"eventos":len(events), **score(events)},ensure_ascii=False))
    if not configured():
        print("LLM não executado: configure OPENAI_API_KEY em .env.")
        return
    try:
        summary=generate_text(events, mode="llm")
        assert summary["origem"]=="llm"
        print(json.dumps({"resumo":summary},ensure_ascii=False))
        for style in STYLES:
            print(json.dumps({"estilo":style,**generate_text(events,style,True,"llm")},ensure_ascii=False))
        for question in ["Quem deu mais passes na partida?", "Qual jogador teve mais finalizações no primeiro tempo?",
                         "Compare Lionel Messi e Kylian Mbappé em passes, gols e finalizações."]:
            print(json.dumps({"pergunta":question,**ask_agent(events,question)},ensure_ascii=False))
    except LLMUnavailable as exc:
        print(str(exc))
        raise SystemExit(1)


if __name__=="__main__":
    main()
