"""ReAct: modelo decide, chama ferramentas de leitura e observa o retorno."""
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_core.messages import ToolMessage
from app import analytics as a
from app.llm import chat_model, LLMUnavailable


def make_tools(events):
    @tool
    def listar_jogadores() -> list[dict]:
        """Lista ID, nome completo e equipe dos jogadores desta partida."""
        return list(a.roster(events).values())

    @tool
    def consultar_eventos(categoria: a.EventKind = "todos", periodo: int | None = None, limite: int = 80, offset: int = 0) -> dict:
        """Consulta eventos por categoria e período 1 a 5, com paginação. 1=primeiro tempo, 5=disputa de pênaltis."""
        if periodo is not None and not 1 <= periodo <= 5:
            raise ValueError("Período deve ser 1 a 5.")
        if not 1 <= limite <= 200 or offset < 0:
            raise ValueError("Limite deve ser 1 a 200 e offset não negativo.")
        rows = a.query_events(events, categoria, periodo)
        return {"total": len(rows), "offset": offset, "eventos": rows[offset:offset + limite]}

    @tool
    def comparar_jogadores(jogador_1: int, jogador_2: int) -> list[dict]:
        """Compara perfis dos dois IDs, incluindo passes, finalizações, desarmes, gols e minutos."""
        return a.compare_players(events, jogador_1, jogador_2)

    @tool
    def ranking_jogadores(metrica: a.Metric, periodo: int | None = None) -> list[dict]:
        """Ordena jogadores pela métrica solicitada. Período 1=primeiro tempo; None=partida inteira sem disputa."""
        if periodo is not None and not 1 <= periodo <= 4:
            raise ValueError("Período deve ser 1 a 4.")
        return a.leaderboard(events, metrica, periodo)

    @tool
    def consultar_placar() -> dict:
        """Retorna o placar e resultado separado da disputa de pênaltis."""
        return a.score(events)

    return [listar_jogadores, consultar_eventos, comparar_jogadores, ranking_jogadores, consultar_placar]


def ask_agent(events, question, history=None, model=None):
    if not question.strip():
        raise ValueError("Informe uma pergunta.")
    try:
        agent = create_agent(
            model=model if model is not None else chat_model(),
            tools=make_tools(events),
            system_prompt=(
                "Você é um analista de futebol da partida selecionada. Responda em português. "
                "Para fatos e números use obrigatoriamente as ferramentas disponíveis; não invente. "
                "Use ranking para máximos; liste todos os primeiros empatados. "
                "Para jogadores, resolva os IDs com listar_jogadores antes de comparar. "
                "Diferencie disputa de pênaltis e jogo. Cite métrica, período e valores obtidos. "
                "Se não puder responder com os dados, informe a limitação."
            ),
        )
        result = agent.invoke({"messages": [*(history or []), {"role": "user", "content": question}]},
                              config={"recursion_limit": 16})
        messages = result["messages"]
        calls = [m.name for m in messages if isinstance(m, ToolMessage)]
        answer = messages[-1].content
        if not calls or not isinstance(answer, str) or not answer.strip():
            raise ValueError("Sem evidências de execução de ferramentas ou resposta vazia.")
        return {"resposta": answer, "ferramentas": calls}
    except LLMUnavailable:
        raise
    except Exception as exc:
        raise LLMUnavailable("O agente não conseguiu concluir a consulta. Verifique a configuração ou reformule a pergunta.") from exc
