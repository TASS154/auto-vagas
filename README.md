# Vagas Auto

Sistema pessoal para ler um currículo, encontrar vagas compatíveis e preparar a candidatura. A aplicação só avança depois da sua confirmação.

## Como usar

1. Confira se `.env` tem `GEMINI_API_KEY`. Sem a chave, a busca continua com o currículo e as palavras-chave.
2. Rode `.\iniciar.ps1`.
3. Abra `http://127.0.0.1:8765` e entre com a senha. Sem `ADMIN_PASSWORD` no `.env`, a senha local é `vagas-local`.

No app publicado, `GEMINI_API_KEY` e `ADMIN_PASSWORD` entram como segredos do app. A pessoa que for usar escolhe a senha e entra com ela, sem conta Cursor ou Grok. Currículo, preferências e vagas ficam no Postgres. O currículo e o banco locais não vão para a publicação.
4. Envie o currículo em PDF, DOCX ou TXT.
5. Ajuste local, jornada, modalidade, contrato e palavras-chave.
6. Clique em **Buscar vagas compatíveis**.
7. Revise o ranking, gere a carta, abra a vaga e marque quando tiver se candidatado.

## Fontes

Gupy, LinkedIn, InfoJobs, Catho, Vagas.com, CIEE, Sólides e vagas remotas (Remote OK / Remotive).

Alguns sites bloqueiam acesso automatizado. Quando isso acontece, a fonte aparece como falha e as outras continuam.
