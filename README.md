# Loterias Caixa — Conferidor, Gerador e Simulador

Aplicação web completa para conferência, geração estratégica e simulação das principais loterias da Caixa Econômica Federal (**Mega-Sena**, **Lotofácil**, **Quina**, **Lotomania**, **Timemania**, **Dupla Sena**, **Dia de Sorte** e **+Milionária**).

## Recursos
- **Resultados Oficiais:** Consulta automática à API pública da Caixa com fallback e cache local em SQLite.
- **Conferidor em Lote & Volante Digital:** Confira dezenas clicando no volante ou colando dezenas em lote, com cálculo automático de faixas e multiplicadores de apostas múltiplas.
- **Histórico (Backtest):** Teste seus números contra os últimos 15 concursos oficiais.
- **Gerador Estratégico:** Filtros de pares/ímpares, baixos/altos, dezenas fixas, excluídas, pesos por frequência e modo fechamento (wheeling).
- **Simulador Monte Carlo & Bolão:** Simule até 25.000 sorteios, veja probabilidades exatas (`1 em N`) e calcule cotas de bolão.

## Deploy com Docker (VPS + Caddy)

1. Suba o container na mesma rede externa do Caddy (`escavador-emendas_default`):
   ```bash
   docker compose up -d --build
   ```
2. Adicione o bloco do `Caddyfile.snippet` no `Caddyfile` do proxy reverso e recarregue o Caddy:
   ```bash
   docker exec escavador-emendas-caddy-1 caddy reload --config /etc/caddy/Caddyfile
   ```
