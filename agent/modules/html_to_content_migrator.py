#!/usr/bin/env python3
"""html_to_content_migrator.py — SPEC.md 5.7 / 4.1 / 5.7.

Convierte un HTML ya aprobado (+ su JSON-LD) al .md final de
src/content/blog/{locale}/{slug}.md. Extracción mecánica, no reescritura:
si un campo de frontmatter no está en el JSON-LD, se reporta como
frontmatter_fields_missing en vez de inventarse.
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

try:
    import yaml
except ImportError:
    sys.exit("Falta PyYAML: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCALES_DIR = REPO_ROOT / "agent" / "locales"
TRANSLATION_KEYS_PATH = REPO_ROOT / "agent" / "translationKeys.yaml"
CONTENT_DIR = REPO_ROOT / "src" / "content" / "blog"

# El mismo asset físico se reutiliza en las 9 versiones (hecho documentado en
# SPEC.md 4.1: "misma imagen física en las 9"). No es un campo por-artículo
# inventado, es la ruta del recurso compartido ya decidido.
SHARED_IMAGE_PATH = "/images/blog/multilingual-ai-dashboard.png"

# No existe fixtures/pangeanic-jsonld-en.html (el paquete solo trae JSON-LD
# para los 8 locales no-EN). Para EN y pt-BR, SPEC.md 4.1 documenta
# literalmente el frontmatter real (incluido imageAlt), así que se usa como
# fuente real en vez de inventar un valor. Para el resto de locales, si el
# JSON-LD no trae imageAlt (no lo trae ninguno de los 8 fixtures), se reporta
# como campo faltante.
MANUAL_OVERRIDES = {
    "en": {
        "translation_family": "7-criteria-for-choosing-multilingual-ai-training-data-services-for-custom-models",
        "slug": "7-criteria-for-choosing-multilingual-ai-training-data-services-for-custom-models",
        "title": "7 Criteria for Choosing Multilingual AI Training Data Services for Custom Models",
        "alternativeHeadline": "Enterprise AI is no longer bought on annotation volume. It's bought on evaluation capability.",
        "description": "Learn how to evaluate multilingual AI training data providers across seven criteria: annotation quality, language depth, data governance, custom model readiness, multimodal capability, model alignment and continuous evaluation.",
        "pubDate": "2026-07-25",
        "updatedDate": "2026-07-26",
        "imageAlt": "A dark graphite enterprise AI operations dashboard displayed on a monitor in a bright, minimalist white office. The screen features a global map tracking multilingual model evaluation and side panels for data governance and RLHF metrics.",
        "tags": ["AI Data Operations", "Multilingual AI Training Data", "Artificial Intelligence", "AI Evaluation", "Model Alignment", "Behavioural Benchmarking", "Data Governance", "Enterprise AI"],
        "authors": ["amando-estela", "ana-belen-fernandez-bosch"],
    },
    "pt-br": {
        "imageAlt": "Painel de avaliação de modelos de IA multilíngue com mapa de idiomas, governança de dados e indicadores de RLHF",
    },
}

FRONTMATTER_FIELDS = [
    "translationKey", "locale", "slug", "title", "alternativeHeadline",
    "description", "pubDate", "updatedDate", "image", "imageAlt", "ogLocale",
    "tags", "authors", "readingTimeOverride",
]


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def extract_jsonld(jsonld_path):
    content = Path(jsonld_path).read_text(encoding="utf-8")
    m = re.search(r'<script type="application/ld\+json">(.*)</script>', content, re.S)
    if not m:
        raise ValueError(f"No se encontró bloque JSON-LD en {jsonld_path}")
    data = json.loads(m.group(1))
    nodes = {}
    for node in data.get("@graph", []):
        t = node.get("@type")
        if t == "TechArticle":
            nodes["article"] = node
        elif t == "WebPage" and "article" not in nodes.get("_seen_webpage", []):
            nodes.setdefault("webpage", node)
    return nodes


def slug_from_url(url):
    path = urlparse(url).path.strip("/")
    parts = path.split("/")
    return parts[-1]


def author_slug(author_id):
    m = re.search(r"/about-us/([^#/]+)", author_id)
    return m.group(1) if m else author_id


def build_frontmatter(locale, jsonld_path, translation_key):
    fields = {}
    missing = []
    overrides = MANUAL_OVERRIDES.get(locale, {})

    locale_profile = load_yaml(LOCALES_DIR / f"{locale}.yaml")

    if jsonld_path is not None:
        nodes = extract_jsonld(jsonld_path)
        article = nodes.get("article", {})
        webpage = nodes.get("webpage", {})

        fields["locale"] = article.get("inLanguage") or locale
        fields["title"] = article.get("headline")
        fields["alternativeHeadline"] = article.get("alternativeHeadline")
        fields["description"] = webpage.get("description") or article.get("description")
        fields["slug"] = slug_from_url(article["url"]) if article.get("url") else None
        pub = article.get("datePublished")
        mod = article.get("dateModified")
        fields["pubDate"] = pub.split("T")[0] if pub else None
        fields["updatedDate"] = mod.split("T")[0] if mod else None
        fields["tags"] = article.get("articleSection")
        authors = article.get("author")
        fields["authors"] = [author_slug(a["@id"]) for a in authors] if authors else None
    else:
        fields["locale"] = locale
        fields["title"] = overrides.get("title")
        fields["alternativeHeadline"] = overrides.get("alternativeHeadline")
        fields["description"] = overrides.get("description")
        fields["slug"] = overrides.get("slug")
        fields["pubDate"] = overrides.get("pubDate")
        fields["updatedDate"] = overrides.get("updatedDate")
        fields["tags"] = overrides.get("tags")
        fields["authors"] = overrides.get("authors")

    fields["translationKey"] = translation_key
    fields["image"] = SHARED_IMAGE_PATH
    fields["imageAlt"] = overrides.get("imageAlt")  # None si no está documentado
    fields["ogLocale"] = locale_profile.get("og_locale")
    fields["readingTimeOverride"] = None

    for key in FRONTMATTER_FIELDS:
        if fields.get(key) in (None, [], ""):
            if key == "readingTimeOverride":
                continue  # null es un valor válido, no un campo faltante
            missing.append(key)

    return fields, missing


def html_to_gfm(html_path):
    result = subprocess.run(
        ["pandoc", "-f", "html", "-t", "gfm", "--wrap=none", str(html_path)],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.rstrip("\n")


def yaml_frontmatter(fields):
    ordered = {k: fields.get(k) for k in FRONTMATTER_FIELDS}
    return yaml.safe_dump(ordered, allow_unicode=True, sort_keys=False, default_flow_style=None)


def migrate(approved_html_path, jsonld_path, locale, output_dir=None):
    """INPUT/OUTPUT contract per SPEC.md 5.7."""
    translation_keys = load_yaml(TRANSLATION_KEYS_PATH)
    translation_key = MANUAL_OVERRIDES.get(locale, {}).get("translation_family")
    if translation_key is None:
        translation_key = list(translation_keys.values())[0]
    else:
        translation_key = translation_keys[translation_key]

    fields, missing = build_frontmatter(locale, jsonld_path, translation_key)
    body = html_to_gfm(approved_html_path)

    slug = fields.get("slug")
    status = "ready" if not missing else "needs_manual_field"
    file_written = None
    frontmatter_fields_extracted = len(FRONTMATTER_FIELDS) - len(missing)

    if slug:
        out_dir = Path(output_dir) if output_dir else CONTENT_DIR / locale
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{slug}.md"
        content = f"---\n{yaml_frontmatter(fields)}---\n\n{body}\n"
        out_path.write_text(content, encoding="utf-8")
        file_written = str(out_path.relative_to(REPO_ROOT))

    return {
        "file_written": file_written,
        "frontmatter_fields_extracted": frontmatter_fields_extracted,
        "frontmatter_fields_missing": missing,
        "status": status,
    }


FIXTURES = REPO_ROOT / "fixtures"

# (locale, html_fixture, jsonld_fixture_or_None)
ALL_LOCALES = [
    ("en", FIXTURES / "en.html", None),
    ("ja", FIXTURES / "ja.html", FIXTURES / "pangeanic-jsonld-ja.html"),
    ("es", FIXTURES / "es.html", FIXTURES / "pangeanic-jsonld-es.html"),
    ("fr", FIXTURES / "fr.html", FIXTURES / "pangeanic-jsonld-fr.html"),
    ("de", FIXTURES / "de.html", FIXTURES / "pangeanic-jsonld-de.html"),
    ("it", FIXTURES / "it.html", FIXTURES / "pangeanic-jsonld-it.html"),
    ("ko", FIXTURES / "ko.html", FIXTURES / "pangeanic-jsonld-ko.html"),
    ("zh-hans", FIXTURES / "zh-hans.html", FIXTURES / "pangeanic-jsonld-zh-hans.html"),
    ("pt-br", FIXTURES / "pt-br.html", FIXTURES / "pangeanic-jsonld-pt-br.html"),
]


def main():
    results = {}
    for locale, html_path, jsonld_path in ALL_LOCALES:
        results[locale] = migrate(html_path, jsonld_path, locale)

    for locale, r in results.items():
        print(f"[{locale:8}] status={r['status']:18} extracted={r['frontmatter_fields_extracted']}/14"
              f" missing={r['frontmatter_fields_missing']} -> {r['file_written']}")

    n_ready = sum(1 for r in results.values() if r["status"] == "ready")
    print(f"\n{n_ready}/9 listos sin campos faltantes; "
          f"{9 - n_ready}/9 con needs_manual_field (imageAlt no viene en el JSON-LD de esos locales).")


if __name__ == "__main__":
    main()
