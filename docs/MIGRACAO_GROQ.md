# Migração para GroqCloud — 19/12/2026

Referências de continuidade acadêmica fornecidas pela estudante:
- TP1: FastAPI, APIRouter, Pydantic, validação e erros HTTP.
- TP2, Parte 2 Q2: ChatGroq, openai/gpt-oss-20b e GROQ_API_KEY; relatório registra HTTP 200 em tradução e medições de latência.
- TP3: ChatGroq e create_agent, modelo openai/gpt-oss-20b; operações com ferramentas e memória; comprovante GitHub incluído.

O AT adota o mesmo provedor e modelo. Não foi copiada nenhuma chave. A chave pessoal anterior pode ser reaproveitada se ainda válida e associada ao plano gratuito. Os registros de 17/12 em evidencias/ são históricos e podem citar a configuração anterior da OpenAI; não representam validação Groq.

A chamada remota Groq permanece pendente de execução com credencial válida. Os testes locais incluem a configuração/fábrica do ChatGroq, sem chamadas externas ao modelo. O script app.validate_live executa um caso por vez para respeitar a cota gratuita; não grava nem imprime a chave.
