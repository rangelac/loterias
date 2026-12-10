# Loterias Caixa Pro — Estatísticas, Estratégias e Conferidor (`loterias.cartao.in`)

Plataforma completa com **banco de dados SQLite próprio** sincronizado automaticamente com todos os concursos históricos oficiais das **10 loterias da Caixa Econômica Federal**:
**Mega-Sena**, **Lotofácil**, **Quina**, **Lotomania**, **Timemania**, **Dupla Sena**, **Dia de Sorte**, **+Milionária**, **Super Sete** e **Loteria Federal**.

## Recursos Principais
- **Banco Histórico Próprio (`draws` + Auto-Sync):** Importação completa de todos os concursos desde o #1 com atualização incremental automática pela API oficial da Caixa e fallback redundante.
- **Radar Hoje & Valor Esperado (EV):** Compara prêmios acumulados, probabilidade principal (`1 em N`), probabilidade de qualquer prêmio e Índice de Oportunidade nas 10 modalidades.
- **Estrategista & Melhor Forma de Ganhar:**
  - *Equilíbrio de Ouro* (soma p15–p85, Par/Ímpar, Baixos/Altos, Moldura/Miolo)
  - *Fechamento de Ciclo + Pressão de Atraso*
  - *Dezenas Quentes + Afinidade em Pares*
  - *Anti-Divisão de Prêmio* (evita vieses de datas 01–31 e sequências populares)
  - *Fechamento Matemático com Garantia* (economia calculada vs aposta múltipla + relatório de garantia condicional)
- **Estatísticas Completas:** Z-score, Qui-quadrado de uniformidade, Ciclo das Dezenas, Mapa de Calor por frequência/pressão, Duplas, Trincas, gráficos interativos (Chart.js) e tabela ordenável.
- **Conferidor & Backtest em Toda a História:** Volante digital (incluindo 7 colunas do Super Sete e bilhetes da Federal), nota 0–100 em tempo real e backtest contra todos os concursos históricos.
- **SEO & Google AdSense:** Rotas SSR `/loteria/{slug}`, `sitemap.xml`, `robots.txt`, `ads.txt`, páginas legais (`/sobre`, `/privacidade`, `/termos`, `/jogo-responsavel`) e tag oficial `ca-pub-8978289829739285`.

## Variáveis de Ambiente
- `DB_PATH` (padrão `/app/data/loterias.db`)
- `SITE_URL` (padrão `https://loterias.cartao.in`)
- `ADSENSE_CLIENT_ID` (padrão `ca-pub-8978289829739285`)
- `ADSENSE_SLOT_TOP` / `ADSENSE_SLOT_BOTTOM` (opcionais, para blocos manuais além dos Anúncios Automáticos)

## Testes Locais
```bash
python -m unittest discover -s tests -v
```

## Deploy com Docker (VPS + Caddy)
```bash
docker compose up -d --build
```
