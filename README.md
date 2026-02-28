# HUB de Logística Inteligente V2 para Micro-Distribuição

Sistema completo de otimização de rotas de entrega (CVRPTW) com dashboard para dispatchers e interface mobile-first para motoristas.

## 🎯 Visão Geral

Este sistema resolve o problema de **Vehicle Routing Problem with Time Windows and Capacity Constraints (CVRPTW)** para operações de micro-distribuição urbana.

### Funcionalidades Principais (V2)

- **Otimização de Rotas**: Motor heurístico (padrão) + OR-Tools (opcional)
- **Orquestração Automática**: Scheduler para reotimização periódica
- **Distância Real (OSRM)**: Rotas baseadas em estradas reais
- **Multi-Canal de Ingestão**: CSV, JSON, API com deduplicação
- **Permissões por Role**: Driver só vê sua rota/veículo
- **KPIs Logística Real**: SLA por janela, custo, produtividade
- **Visualização em Mapa**: Dashboard interativo
- **Driver Mobile-First**: App otimizado para motoristas

## 📁 Estrutura do Projeto

```
logistics-hub/
├── backend/                 # FastAPI + Python 3.11+
│   ├── app/
│   │   ├── api/v1/         # Endpoints REST
│   │   ├── core/           # Config, segurança, database
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── services/       # Lógica de negócio
│   │   ├── optimizers/     # Motor de otimização (heurístico + OR-Tools)
│   │   ├── routing/        # Providers de distância (Haversine + OSRM)
│   │   ├── simulation/     # Simulação end-to-end
│   │   └── utils/          # Helpers + Invariants
│   ├── alembic/            # Migrações
│   └── tests/              # Pytest
├── frontend/               # React + Vite + TypeScript
│   └── src/
│       ├── components/     # UI components
│       ├── pages/          # Páginas
│       └── services/       # API client
├── docker-compose.yml
└── README.md
```

## 🚀 Demo Rápida (5 min)

```bash
# 1. Clonar e entrar no diretório
cd logistics-hub

# 2. Subir serviços
docker compose up --build -d

# 3. Aguardar saúde dos serviços (30s)
docker compose ps

# 4. Rodar migrações
docker compose exec api alembic upgrade head

# 5. Seed inicial (usuários + dados)
docker compose exec api python -m app.utils.seed

# 6. Executar simulação completa
docker compose exec api python -m app.simulation.run_simulation

# 7. Acessar Dashboard
open http://localhost:3000
```

### Usuários Padrão

| Email | Senha | Role | Veículo |
|-------|-------|------|---------|
| dispatcher@example.com | dispatcher123 | dispatcher | - |
| driver1@example.com | driver123 | driver | MOT-1234 |
| driver2@example.com | driver123 | driver | MOT-5678 |
| driver3@example.com | driver123 | driver | VAN-1111 |
| driver4@example.com | driver123 | driver | VAN-2222 |

### Acessos

| Serviço | URL |
|---------|-----|
| Frontend (Dashboard) | http://localhost:3000 |
| API Documentation | http://localhost:8000/docs |
| API ReDoc | http://localhost:8000/redoc |
| Health Check | http://localhost:8000/health |
| PostgreSQL | localhost:5432 |

## 🔧 Configuração

### Variáveis de Ambiente Principais

```env
# Orchestration
ORCHESTRATION_ENABLED=true        # Habilita scheduler
ORCHESTRATION_INTERVAL_SEC=120    # Intervalo em segundos
REOPT_MIN_GAIN_PCT=5.0            # Ganho mínimo para reotimizar

# Routing
OSRM_ENABLED=false                # Habilita OSRM para distâncias reais
OSRM_URL=http://osrm:5000         # URL do serviço OSRM

# Optimization
ENABLE_ORTOOLS=false              # Habilita OR-Tools
AVG_SPEED_KMH=25.0                # Velocidade média padrão

# Cost Calculation
LATE_PENALTY_PER_MIN=1.0          # Custo por minuto de atraso

# Ingestion
DEDUP_WINDOW_MINUTES=10           # Janela para deduplicação
```

### Habilitando OSRM (Rotas Reais)

```bash
# Subir com OSRM (precisa baixar dados de mapa primeiro)
docker compose --profile osrm up -d

# OU usar imagem pré-configurada
docker run -t -v "${PWD}/osrm-data":/data osrm/osrm-backend osrm-extract -p /opt/car.lua /data/brazil-latest.osm.pbf
```

### Habilitando OR-Tools

```bash
# Adicionar ao requirements.txt
echo "ortools==9.8.3296" >> backend/requirements.txt

# Rebuild
docker compose up --build
```

## 📊 API Endpoints (V2)

### Autenticação
- `POST /api/v1/auth/login` - Login (JWT)
- `POST /api/v1/auth/register` - Registrar usuário (dispatcher only)
- `GET /api/v1/auth/me` - Dados do usuário logado

### Pedidos
- `GET /api/v1/orders` - Listar pedidos
- `POST /api/v1/orders` - Criar pedido
- `POST /api/v1/orders/upload` - Upload CSV

### Ingestão (V2)
- `POST /api/v1/ingest/{channel}` - Ingerir pedido (ECOM, B2B, MARKETPLACE)
- `POST /api/v1/ingest/batch` - Lote de pedidos
- `GET /api/v1/ingest/status` - Status de ingestão

### Veículos
- `GET /api/v1/vehicles` - Listar
- `POST /api/v1/vehicles` - Criar

### Rotas e Otimização
- `POST /api/v1/routes/optimize/run` - Executar otimização
- `GET /api/v1/routes/active` - Plano ativo atual
- `POST /api/v1/routes/{id}/activate` - Ativar plano

### Driver (V2 - Scope por Veículo)
- `GET /api/v1/driver/me/route` - Rota do motorista logado
- `POST /api/v1/driver/me/events` - Eventos de execução
- `POST /api/v1/driver/me/gps` - Pings GPS
- `POST /api/v1/driver/me/start-route` - Iniciar rota
- `POST /api/v1/driver/me/complete-stop` - Completar parada

### KPIs (V2)
- `GET /api/v1/kpis/dashboard` - Dashboard stats
- `GET /api/v1/kpis` - Métricas do período

## 🔄 Orchestration V2

### Comportamento do Scheduler

1. **Tick periódico** (configurável, default 2 min)
2. **Avaliação de threshold**:
   - Novos pedidos PENDING
   - Pedidos urgentes (janela curta)
   - Ganho estimado > threshold
3. **Reotimização automática** respeitando frozen stops
4. **Verificação de invariantes** após cada otimização

### Gatilhos por Evento

- Novo pedido injetado → avaliação assíncrona
- Se urgente → reotimização imediata
- Se normal → aguarda próximo tick do scheduler

## 📈 KPIs V2 (Logística Real)

| Métrica | Descrição |
|---------|-----------|
| `on_time_rate` | % entregas dentro da janela do cliente (SLA) |
| `avg_late_minutes` | Atraso médio quando atrasado |
| `failures_by_reason` | Falhas por motivo (ABSENT, REFUSED, etc) |
| `avg_capacity_utilization` | % uso da capacidade |
| `estimated_cost` | Custo km × custo/km |
| `late_penalty_cost` | Penalidade por atraso |
| `productivity_deliveries_per_hour` | Entregas/hora |

## 🧪 Testes

```bash
# Backend tests
docker compose exec api pytest -v

# Com cobertura
docker compose exec api pytest -v --cov=app --cov-report=xml

# Testes específicos
docker compose exec api pytest -v tests/test_optimizer.py
docker compose exec api pytest -v tests/test_invariants.py
```

## 🔐 Invariantes do Sistema

O sistema garante estas invariantes:

1. **A**: Não existe Order ASSIGNED sem RouteStop no plano ativo
2. **B**: Stops DELIVERED/FAILED/IN_PROGRESS são frozen e nunca realocados
3. **C**: Capacidade do veículo nunca é excedida

Verificação após cada otimização e no final da simulação.

## 📝 Definition of Done V2

### ✅ Completo
- [x] Scheduler de orquestração com feature flag
- [x] OSRM opcional com fallback Haversine
- [x] Cache de distâncias no banco
- [x] Multi-canal de ingestão com deduplicação
- [x] Driver endpoints com scope por veículo
- [x] KPIs logística real (SLA por janela)
- [x] Invariantes verificáveis
- [x] CI com lint e testes
- [x] README com demo em 5 min
- [x] Simulação com output JSON

## 📄 Licença

MIT License
