from __future__ import annotations

import html
import json
import os
from pathlib import Path

from .lotteries import MODALITIES

SITE_URL = os.environ.get("SITE_URL", "https://loterias.cartao.in").rstrip("/")
DEFAULT_ADSENSE_CLIENT_ID = "ca-pub-8978289829739285"


def _adsense_client_id() -> str:
    return os.environ.get("ADSENSE_CLIENT_ID", DEFAULT_ADSENSE_CLIENT_ID).strip()


def _adsense_meta_and_script() -> str:
    client_id = _adsense_client_id()
    if not client_id:
        return ""
    safe_id = html.escape(client_id, quote=True)
    return (
        f'<meta name="google-adsense-account" content="{safe_id}" />\n'
        f'  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={safe_id}" crossorigin="anonymous"></script>'
    )


def render_app_html(static_dir: Path, initial_modality: str | None = None) -> str:
    raw_html = (static_dir / "index.html").read_text(encoding="utf-8")

    spec = MODALITIES.get(initial_modality or "")
    if spec:
        title = f"{spec.name} — Resultados, Estatísticas Históricas e Fechamentos | Loterias.cartao.in"
        description = spec.seo_description or (
            f"Acompanhe todos os concursos da {spec.name}, ciclo das dezenas, mapa de calor, "
            "fechamentos matemáticos e conferidor completo."
        )
        canonical = f"{SITE_URL}/loteria/{spec.id}"
    else:
        title = "Loterias Caixa Pro — Estatísticas Históricas, Estratégias e Conferidor | loterias.cartao.in"
        description = (
            "Portal completo com banco de dados próprio de todos os concursos das 10 Loterias da Caixa: "
            "Mega-Sena, Lotofácil, Quina, Lotomania, Timemania, Dupla Sena, Dia de Sorte, +Milionária, Super Sete e Federal."
        )
        canonical = f"{SITE_URL}/"

    config_json = json.dumps(
        {
            "initialModality": spec.id if spec else None,
            "adsenseClientId": _adsense_client_id(),
            "adsenseSlotTop": os.environ.get("ADSENSE_SLOT_TOP", "").strip(),
            "adsenseSlotBottom": os.environ.get("ADSENSE_SLOT_BOTTOM", "").strip(),
            "siteUrl": SITE_URL,
        },
        ensure_ascii=False,
    )

    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Loterias Caixa Pro — loterias.cartao.in",
            "url": canonical,
            "applicationCategory": "UtilitiesApplication",
            "operatingSystem": "Web",
            "description": description,
            "inLanguage": "pt-BR",
        },
        ensure_ascii=False,
    )

    seo_head = (
        f"<title>{html.escape(title)}</title>\n"
        f'  <meta name="description" content="{html.escape(description, quote=True)}" />\n'
        f'  <link rel="canonical" href="{html.escape(canonical, quote=True)}" />\n'
        f'  <meta property="og:type" content="website" />\n'
        f'  <meta property="og:title" content="{html.escape(title, quote=True)}" />\n'
        f'  <meta property="og:description" content="{html.escape(description, quote=True)}" />\n'
        f'  <meta property="og:url" content="{html.escape(canonical, quote=True)}" />\n'
        f'  <script type="application/ld+json">{ld_json}</script>\n'
        f'  <script>window.__LOTERIAS_CONFIG__ = {config_json};</script>\n'
        f"  {_adsense_meta_and_script()}"
    )

    return raw_html.replace("<!-- SEO_HEAD_INJECT -->", seo_head)


def build_robots_txt() -> str:
    return f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {SITE_URL}/sitemap.xml\n"


def build_sitemap_xml() -> str:
    urls = [
        f"{SITE_URL}/",
        f"{SITE_URL}/sobre",
        f"{SITE_URL}/privacidade",
        f"{SITE_URL}/termos",
        f"{SITE_URL}/jogo-responsavel",
    ] + [f"{SITE_URL}/loteria/{m}" for m in MODALITIES.keys()]

    entries = "\n".join(
        f"  <url><loc>{html.escape(u)}</loc><changefreq>daily</changefreq><priority>{'1.0' if u.endswith('/') else '0.8'}</priority></url>"
        for u in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )


def build_ads_txt() -> str:
    client_id = _adsense_client_id()
    if not client_id:
        return "# Configure ADSENSE_CLIENT_ID (ex: ca-pub-XXXXXXXXXXXXXXXX) para publicar o ads.txt oficial.\n"
    pub_id = client_id.replace("ca-", "")
    return f"google.com, {pub_id}, DIRECT, f08c47fec0942fa0\n"


def render_legal_page(page_key: str) -> str:
    pages = {
        "sobre": (
            "Sobre o Portal — Loterias Caixa Pro",
            """
            <h2>Sobre o Loterias.cartao.in</h2>
            <p>O <strong>Loterias.cartao.in</strong> é uma plataforma independente de análise estatística, conferência em lote, fechamentos combinatórios e simulação matemática para todas as 10 modalidades das Loterias da Caixa Econômica Federal.</p>
            <h3>Fonte dos Dados &amp; Banco Próprio</h3>
            <p>Mantemos um banco de dados próprio atualizado automaticamente com todo o histórico oficial de concursos da Caixa Econômica Federal, permitindo consultas instantâneas, rastreamento do ciclo das dezenas e backtests completos desde o concurso #1.</p>
            <h3>Transparência Matemática</h3>
            <p>Todos os sorteios das Loterias Caixa são eventos aleatórios independentes. Nenhum método prevê resultados futuros. Nossas ferramentas ajudam você a entender probabilidades exatas, estruturar bolões com fechamentos combinatórios e evitar combinações populares que dividem prêmios.</p>
            <h3>Contato</h3>
            <p>Dúvidas ou sugestões podem ser encaminhadas pelo domínio oficial <strong>loterias.cartao.in</strong>.</p>
            """,
        ),
        "privacidade": (
            "Política de Privacidade — Loterias.cartao.in",
            """
            <h2>Política de Privacidade (LGPD)</h2>
            <p>Esta Política de Privacidade descreve como o portal <strong>loterias.cartao.in</strong> trata informações durante sua navegação, em conformidade com a Lei Geral de Proteção de Dados (Lei nº 13.709/2018).</p>
            <h3>1. Dados Coletados</h3>
            <p>Não exigimos cadastro pessoal para uso das ferramentas gratuitas. Jogos salvos pelo usuário no portal são armazenados apenas como combinações numéricas anônimas sem vínculo com CPF, e-mail ou nome completo.</p>
            <h3>2. Cookies e Google AdSense</h3>
            <p>Podemos exibir anúncios através do Google AdSense. O Google e seus parceiros utilizam cookies (como o cookie DART/DoubleClick) para veicular anúncios com base em visitas anteriores a este ou a outros sites na internet. Você pode gerenciar ou desativar a publicidade personalizada nas <a href="https://adssettings.google.com" target="_blank" rel="noopener">Configurações de Anúncios do Google</a>.</p>
            <h3>3. Registros Técnicos</h3>
            <p>Servidores web registram temporariamente endereço IP, navegador e páginas acessadas exclusivamente para segurança, prevenção contra abusos e estabilidade do serviço.</p>
            """,
        ),
        "termos": (
            "Termos de Uso — Loterias.cartao.in",
            """
            <h2>Termos de Uso</h2>
            <p>Ao acessar e utilizar o <strong>loterias.cartao.in</strong>, você concorda com os termos abaixo:</p>
            <ul>
              <li><strong>Caráter Informativo:</strong> Este site não tem vínculo oficial com a Caixa Econômica Federal e não realiza venda de apostas.</li>
              <li><strong>Conferência Oficial:</strong> Embora os resultados sejam sincronizados automaticamente com a base oficial da Caixa, sempre confira seu bilhete físico ou comprovante oficial em uma casa lotérica ou aplicativo oficial da Caixa antes de descartá-lo.</li>
              <li><strong>Sem Garantia de Lucro:</strong> Estatísticas históricas, ciclos e fechamentos combinatórios não garantem premiação ou retorno financeiro.</li>
            </ul>
            """,
        ),
        "jogo-responsavel": (
            "Jogo Responsável (+18) — Loterias.cartao.in",
            """
            <h2>Jogo Responsável (+18)</h2>
            <p>As loterias são uma forma de entretenimento destinada exclusivamente a maiores de 18 anos.</p>
            <ul>
              <li>Defina previamente um orçamento de lazer que não comprometa suas despesas essenciais.</li>
              <li>Nunca encare apostas como fonte de renda garantida ou forma de recuperar perdas financeiras.</li>
              <li>Se sentir que o hábito de apostar está causando estresse financeiro ou pessoal, procure apoio gratuito junto ao <a href="https://www.jogadoresanonimos.com.br/" target="_blank" rel="noopener">Jogadores Anônimos</a> ou orientação médica especializada.</li>
            </ul>
            """,
        ),
    }
    title, body = pages[page_key]
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)}</title>
  <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
  <link rel="stylesheet" href="/static/styles.css" />
  {_adsense_meta_and_script()}
</head>
<body>
  <header class="topbar">
    <div class="container topbar-inner">
      <a href="/" class="brand" style="text-decoration:none;color:inherit;">
        <span class="brand-badge">LC</span>
        <div>
          <h1>Loterias <span class="accent">Caixa Pro</span></h1>
          <p class="subtitle">loterias.cartao.in</p>
        </div>
      </a>
      <a href="/" class="btn btn-secondary btn-sm">← Voltar ao Portal</a>
    </div>
  </header>
  <main class="container" style="padding: 28px 0 48px;">
    <article class="card legal-article">{body}</article>
  </main>
  <footer class="footer container">
    <div class="footer-links">
      <a href="/">Início</a>
      <a href="/sobre">Sobre</a>
      <a href="/privacidade">Privacidade</a>
      <a href="/termos">Termos de Uso</a>
      <a href="/jogo-responsavel">Jogo Responsável (+18)</a>
    </div>
  </footer>
</body>
</html>"""
