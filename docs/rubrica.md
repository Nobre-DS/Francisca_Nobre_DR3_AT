# Matriz de rastreabilidade da rubrica (16 critérios)

Legenda: **V** = implementado e validado localmente; **P** = implementado, com validação parcial (modelo controlado ou teste automatizado; falta a execução do provedor externo). Esta autoavaliação não representa a nota docente.

| Item | Evidência | Situação |
|---|---|---|
| 1.1 Endpoints completos | app/api.py; GET /match_summary, /player_profile, /match_narrative e demais; resultados.json | V |
| 1.2 Pydantic | app/schemas.py; validação entrada e saída; 422/404 nos testes | V |
| 1.3 Documentação API | README, Swagger /docs e openapi.json | V |
| 1.4 Modularidade | app/data.py, analytics.py, llm.py, schemas.py, agent.py, api.py | V |
| 2.1 Integração contextual LLM | app/llm.py; prompt com JSON de 71 eventos principais; modelo controlado | P |
| 2.2 Engenharia de prompt | prompt_for; grounded, papel, escopo, estilo, não invenção; teste verifica entrada real | V (estrutura) |
| 2.3 Narrativa em três estilos | STYLES, /match_narrative, UI; testes com três instruções, modo demo distinto | P |
| 2.4 Robustez LLM | .env.example, timeout, retries, exceções, 503, teste de falha | V (simulação) |
| 3.1 Agente ReAct | create_agent, make_tools, chamadas reais às ferramentas com modelo controlado | P |
| 3.2 Perguntas complexas | ranking de passes, máximo de finalizações no 1T com empate, comparação; testes controlados | P |
| 3.3 Ferramentas | consultar_eventos, comparar_jogadores, listar_jogadores, ranking_jogadores, consultar_placar | V |
| 3.4 Raciocínio interativo | modelo→tool→observação→modelo; limite de recursão; testes com ToolMessage | P |
| 4.1 Interface Streamlit | streamlit_app.py; AppTest sem exceções | V |
| 4.2 Filtros e gráficos | abas Eventos, Perfil, Comparação; AppTest filtro e seleção | V |
| 4.3 Eventos e perfis | 6 gols filtrados, Messi 60 passes; streamlit_apptest.json | V |
| 4.4 Integração coesa | duas aplicações independentes; AppTest e FastAPI; chat e geração externa dependem de chave | P |

**Pendências:** executar `python -m app.validate_live` com chave válida e registrar a saída real; publicar o repositório e inserir URL confirmada no PDF. Não há evidências inventadas de execução LLM ou publicação.
