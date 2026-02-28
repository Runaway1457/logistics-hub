#!/bin/bash
# Quick start script for Logistics Hub

echo "=================================================="
echo "  HUB de Logística Inteligente - Quick Start"
echo "=================================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker não encontrado. Por favor, instale o Docker."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose não encontrado. Por favor, instale o Docker Compose."
    exit 1
fi

# Create .env if not exists
if [ ! -f .env ]; then
    echo "📝 Criando arquivo .env..."
    cp .env.example .env
fi

# Start services
echo "🚀 Iniciando serviços..."
docker-compose up -d --build

# Wait for database
echo "⏳ Aguardando banco de dados..."
sleep 5

# Run migrations
echo "📦 Executando migrações..."
docker-compose exec -T api alembic upgrade head

# Seed database
echo "🌱 Populando banco de dados..."
docker-compose exec -T api python -m app.utils.seed

echo ""
echo "=================================================="
echo "  ✅ Setup completo!"
echo "=================================================="
echo ""
echo "📱 Acessos:"
echo "   Frontend:  http://localhost:3000"
echo "   API Docs:  http://localhost:8000/docs"
echo "   Database:  localhost:5432"
echo ""
echo "👤 Usuários:"
echo "   Dispatcher: dispatcher@example.com / dispatcher123"
echo "   Driver:     driver1@example.com / driver123"
echo ""
echo "🧪 Executar simulação:"
echo "   docker-compose exec api python -m simulation.run_simulation"
echo ""
