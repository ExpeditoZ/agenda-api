# Agenda API

[![CI](https://github.com/ExpeditoZ/agenda-api/actions/workflows/ci.yml/badge.svg)](https://github.com/ExpeditoZ/agenda-api/actions/workflows/ci.yml)

API REST de agendamentos para pequenos negócios (salão, barbearia, clínica).
Clientes consultam horários livres e marcam atendimentos; administradores cadastram
serviços, profissionais e o horário de funcionamento.

**Stack:** Python 3.12 · FastAPI · PostgreSQL · SQLAlchemy 2 · Alembic · JWT · Docker · pytest · GitHub Actions

## O que ela resolve

- **Nunca marca dois clientes no mesmo horário.** Antes de gravar, a API trava a
  linha do profissional no banco (`SELECT ... FOR UPDATE`). Duas requisições
  simultâneas para o mesmo profissional são atendidas uma de cada vez. Há um teste
  que dispara 8 tentativas em paralelo para o mesmo horário e confere que só 1 passa.
- **Calcula a disponibilidade.** Junta o horário de funcionamento do dia, a duração
  do serviço e os atendimentos já marcados, e devolve os horários livres em grade de
  15 minutos.
- **Lida com fuso horário.** Datas são gravadas com fuso (`timestamptz`); a entrada
  exige offset (`2027-01-11T10:00:00-03:00`), e a resposta sai no fuso do negócio.
- **Regras de negócio:** só horários futuros, dentro do expediente e alinhados à
  grade. O cliente cancela com até 2 h de antecedência; o administrador, a qualquer
  momento. Um serviço desativado não pode ser agendado.
- **Permissões:** o cliente só vê e cancela os próprios agendamentos. Para o
  agendamento de outra pessoa, recebe 404 em vez de 403, para não revelar que ele
  existe.

## Endpoints

| Método | Rota | Acesso |
|---|---|---|
| POST | `/auth/register` | público (cria cliente) |
| POST | `/auth/login` | público (devolve JWT) |
| GET | `/auth/me` | logado |
| GET | `/services`, `/professionals`, `/business-hours` | público |
| POST/PATCH | `/services`, `/professionals` | admin |
| PUT | `/business-hours` | admin |
| GET | `/availability?service_id=&professional_id=&day=` | público |
| POST | `/appointments` | logado |
| GET | `/appointments?day=&status=&limit=&offset=` | logado (cliente vê só os seus) |
| POST | `/appointments/{id}/cancel` | dono ou admin |

A documentação interativa (Swagger) fica em `http://localhost:8000/docs`.

## Como rodar

Com Docker:

```bash
docker compose up --build
# em outro terminal, crie o primeiro administrador:
docker compose exec api python -m app.cli create-admin --name "Ana" --email ana@exemplo.com
```

Sem Docker (Python 3.12 e um PostgreSQL rodando):

```bash
python -m venv .venv && source .venv/bin/activate   # no Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env        # ajuste DATABASE_URL e JWT_SECRET
alembic upgrade head
uvicorn app.main:app --reload
```

## Testes

Os testes rodam contra um PostgreSQL de verdade, porque o travamento de linha e os
tipos com fuso não se comportam igual no SQLite.

```bash
# usando o banco do docker compose
DATABASE_URL=postgresql+psycopg://agenda:agenda@localhost:5432/agenda pytest

# ou sem Docker: o pacote opcional pgserver sobe um Postgres temporário
pip install -e ".[dev,local-db]"
pytest
```

No GitHub Actions, o CI roda lint (ruff), os 30 testes contra um serviço Postgres,
e sobe a API com `docker compose` para conferir o `/health`.

## Estrutura

```
app/
  main.py          # cria o FastAPI e registra as rotas
  config.py        # configuração por variáveis de ambiente
  models.py        # tabelas (SQLAlchemy)
  schemas.py       # validação de entrada e saída (Pydantic)
  security.py      # hash de senha (bcrypt) e JWT
  deps.py          # dependências: sessão do banco, usuário logado, admin
  scheduling.py    # regras puras de agenda (sem banco), testadas isoladamente
  booking.py       # casos de uso: disponibilidade, agendar, cancelar
  routers/         # rotas HTTP
  cli.py           # comando para criar administrador
migrations/        # migrações do Alembic
tests/             # pytest
```

## Decisões

- **Regras puras separadas do banco** (`scheduling.py`). Conflito de horário,
  grade e expediente são funções simples, testadas sem banco nem HTTP.
- **Intervalos semiabertos `[início, fim)`.** Um atendimento das 9h às 10h não
  conflita com outro que começa às 10h.
- **Trava pessimista em vez de constraint de exclusão.** Uma `EXCLUDE USING gist`
  também resolveria, mas exige a extensão `btree_gist`. A trava na linha do
  profissional funciona em qualquer Postgres e deixa a regra visível no código.
- **Cadastro público sempre cria cliente.** Administrador só pelo comando
  `app.cli`, que pede a senha no terminal para ela não ficar no histórico do shell.
- **Mesma mensagem para e-mail inexistente e senha errada** no login, para não
  revelar quais e-mails estão cadastrados.

## Próximos passos

- Lembrete por e-mail ou WhatsApp um dia antes
- Folgas e bloqueios de agenda por profissional
- Refresh token e limite de tentativas de login
