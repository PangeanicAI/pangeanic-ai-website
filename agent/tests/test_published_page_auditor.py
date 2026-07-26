#!/usr/bin/env python3
"""Prueba published_page_auditor.py contra una pagina completa simulada.

No hay acceso de red saliente a blog.pangeanic.com desde este entorno (ver
la nota al principio de agent/modules/published_page_auditor.py), asi que
esta prueba reconstruye localmente el HTML de pagina completa que un deploy
correcto de Astro deberia producir para el locale ES -- usando el propio
JSON-LD ya aprobado del fixture -- y corre el auditor contra:

  1. Una version CORRECTA -> se espera status "match"
  2. Una version deliberadamente ROTA (menos hreflang de los que tocan, un
     UUID visible, un enlace javascript:void(0), footer en el idioma
     equivocado) -> se espera status "discrepancy" con cada bug detectado
"""
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "agent" / "modules"))
from published_page_auditor import audit_published_page  # noqa: E402

FIXTURES = REPO_ROOT / "fixtures"

LOCALES_FOR_HREFLANG = ["en", "ja", "es", "fr", "de", "it", "ko", "zh-hans", "pt-br"]
SLUGS = {
    "en": "7-criteria-for-choosing-multilingual-ai-training-data-services-for-custom-models",
    "ja": "多言語ai学習データサービスの選び方",
    "es": "criterios-elegir-proveedor-datos-entrenamiento-ia-multilingue",
    "fr": "criteres-choisir-prestataire-donnees-entrainement-ia-multilingue",
    "de": "ki-trainingsdaten-mehrsprachig-anbieter-kriterien",
    "it": "criteri-scegliere-fornitore-dati-addestramento-ia-multilingue",
    "ko": "multilingual-ai-training-data-provider-criteria",
    "zh-hans": "multilingual-ai-training-data-provider-criteria",
    "pt-br": "criterios-escolher-fornecedor-dados-treinamento-ia-multilingue",
}


def build_simulated_page(locale, jsonld_path, body_html, footer_text, include_all_hreflang=True,
                          inject_uuid=False, inject_broken_link=False, include_hubspot=True):
    jsonld_raw = re.search(
        r'<script type="application/ld\+json">(.*)</script>', jsonld_path.read_text(encoding="utf-8"), re.S
    ).group(0)

    hreflang_links = ""
    if include_all_hreflang:
        for loc in LOCALES_FOR_HREFLANG:
            prefix = "" if loc == "en" else f"/{loc}"
            hreflang_links += f'<link rel="alternate" hreflang="{loc}" href="https://blog.pangeanic.com{prefix}/{SLUGS[loc]}" />\n'
    else:
        for loc in LOCALES_FOR_HREFLANG[:5]:  # solo 5 de 9 -> discrepancia
            prefix = "" if loc == "en" else f"/{loc}"
            hreflang_links += f'<link rel="alternate" hreflang="{loc}" href="https://blog.pangeanic.com{prefix}/{SLUGS[loc]}" />\n'

    hubspot_script = '<script type="text/javascript" src="//js.hs-scripts.com/12345678.js"></script>' if include_hubspot else ""

    body = body_html
    if inject_uuid:
        body = body.replace("<p>", "<p>ID: 3f2504e0-4f89-11d3-9a0c-0305e82c3301 </p><p>", 1)
    if inject_broken_link:
        body += '\n<a href="javascript:void(0)">Leer mas</a>'

    return f"""<!doctype html>
<html lang="{locale}">
<head>
<title>Pagina de prueba {locale}</title>
<meta name="description" content="Descripcion de prueba" />
<link rel="canonical" href="https://blog.pangeanic.com/{locale}/{SLUGS[locale]}" />
<meta property="og:locale" content="{locale}" />
<meta property="og:type" content="article" />
{hreflang_links}
{jsonld_raw}
{hubspot_script}
</head>
<body>
<article>{body}</article>
<footer>{footer_text}</footer>
</body>
</html>"""


def main():
    es_body = (FIXTURES / "es.html").read_text(encoding="utf-8")
    es_jsonld = FIXTURES / "pangeanic-jsonld-es.html"

    print("=== 1) Pagina ES simulada CORRECTA ===")
    good_page = build_simulated_page(
        "es", es_jsonld, es_body,
        footer_text="Pangeanic - Inteligencia artificial multilingüe. Todos los derechos reservados.",
        include_all_hreflang=True, inject_uuid=False, inject_broken_link=False, include_hubspot=True,
    )
    result = audit_published_page(
        "https://blog.pangeanic.com/es/criterios-elegir-proveedor-datos-entrenamiento-ia-multilingue",
        FIXTURES / "es.html", locale="es", _html_override=good_page,
    )
    print(result)
    assert result["status"] == "match", result
    assert result["hreflang_count"] == 9
    print("OK: status=match, hreflang_count=9\n")

    print("=== 2) Pagina ES simulada ROTA (5/9 hreflang, UUID visible, javascript:void(0), sin tracking) ===")
    broken_page = build_simulated_page(
        "es", es_jsonld, es_body,
        footer_text="Pangeanic - Inteligencia artificial multilingüe. Todos los derechos reservados.",
        include_all_hreflang=False, inject_uuid=True, inject_broken_link=True, include_hubspot=False,
    )
    result = audit_published_page(
        "https://blog.pangeanic.com/es/criterios-elegir-proveedor-datos-entrenamiento-ia-multilingue",
        FIXTURES / "es.html", locale="es", _html_override=broken_page,
    )
    print(result)
    assert result["status"] == "discrepancy"
    assert result["hreflang_count"] == 5
    assert result["hubspot_tracking_present"] is False
    assert any(p["pattern"] == "uuid_visible" for p in result["broken_link_patterns"])
    assert any(p["pattern"] == "broken_link" for p in result["broken_link_patterns"])
    print("OK: status=discrepancy, todos los bugs inyectados fueron detectados.\n")

    print("=== 3) Pagina JA simulada con footer en ingles (mismatch de alfabeto: se esperaba no-latino) ===")
    ja_body = (FIXTURES / "ja.html").read_text(encoding="utf-8")
    ja_jsonld = FIXTURES / "pangeanic-jsonld-ja.html"
    ja_page_wrong_footer = build_simulated_page(
        "ja", ja_jsonld, ja_body,
        footer_text="Pangeanic - Multilingual artificial intelligence. All rights reserved.",
        include_all_hreflang=True, inject_uuid=False, inject_broken_link=False, include_hubspot=True,
    )
    result = audit_published_page(
        "https://blog.pangeanic.com/ja/multilingual-ai-training-data",
        FIXTURES / "ja.html", locale="ja", _html_override=ja_page_wrong_footer,
    )
    print(result)
    assert result["language_mismatch_detected"] is True, result
    assert result["status"] == "discrepancy"
    print("OK: footer en alfabeto latino detectado en pagina que se esperaba no-latina (ja).\n")

    print("=== 4) Pagina JA simulada con footer japones (correcto) -> sin mismatch ===")
    ja_page_correct_footer = build_simulated_page(
        "ja", ja_jsonld, ja_body,
        footer_text="Pangeanic - 多言語人工知能。全著作権所有。",
        include_all_hreflang=True, inject_uuid=False, inject_broken_link=False, include_hubspot=True,
    )
    result = audit_published_page(
        "https://blog.pangeanic.com/ja/multilingual-ai-training-data",
        FIXTURES / "ja.html", locale="ja", _html_override=ja_page_correct_footer,
    )
    print(result)
    assert result["language_mismatch_detected"] is False, result
    assert result["status"] == "match"
    print("OK: footer japones correcto -> no se marca mismatch.")


if __name__ == "__main__":
    main()
