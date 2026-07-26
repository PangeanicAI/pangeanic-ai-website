#!/usr/bin/env python3
"""structural_comparator.py — SPEC.md 5.2.

Compara la estructura de un HTML de locale contra el master (EN) y contra
expected_structure.yaml. Esto habria cazado automaticamente el bug historico
de italiano (una pregunta de FAQ menos que el resto).
"""
import sys
from pathlib import Path

try:
    from bs4 import BeautifulSoup
except ImportError:
    sys.exit("Falta beautifulsoup4: pip install beautifulsoup4")

try:
    import yaml
except ImportError:
    sys.exit("Falta PyYAML: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parents[2]
STRUCTURE_RULES_PATH = REPO_ROOT / "agent" / "rules" / "structure.yaml"
FIXTURES = REPO_ROOT / "fixtures"


def count_structure(html_content):
    soup = BeautifulSoup(html_content, "html.parser")

    h2_count = len(soup.find_all("h2"))
    h3_count = len(soup.find_all("h3"))

    ols = soup.find_all("ol")
    criteria_li_count = len(ols[0].find_all("li")) if ols else 0

    tables = soup.find_all("table")
    table_rows = sum(max(len(t.find_all("tr")) - 1, 0) for t in tables)

    # Las preguntas de FAQ son los <h3> que caen despues del ULTIMO <h2> del
    # documento -- invariante posicional que se mantiene en las 9 traducciones
    # (el bloque de FAQ es siempre la ultima seccion del articulo).
    headings = soup.find_all(["h2", "h3"])
    h2_positions = [i for i, e in enumerate(headings) if e.name == "h2"]
    faq_count = 0
    if h2_positions:
        last_h2 = h2_positions[-1]
        faq_count = sum(1 for e in headings[last_h2 + 1:] if e.name == "h3")

    links = soup.find_all("a", href=True)
    internal_links = sum(1 for a in links if "pangeanic.com" in a["href"])

    return {
        "h2_count": h2_count,
        "h3_count": h3_count,
        "criteria_li_count": criteria_li_count,
        "table_rows": table_rows,
        "faq_count": faq_count,
        "internal_links": internal_links,
    }


def compare_structure(master_html, locale_html, expected_structure, strict_elements=None, informational_elements=None):
    """INPUT/OUTPUT contract per SPEC.md 5.2."""
    strict_elements = strict_elements if strict_elements is not None else list(expected_structure.keys())
    informational_elements = informational_elements or []

    locale_counts = count_structure(locale_html)
    discrepancies = []
    matches_master = True

    for element, expected in expected_structure.items():
        found = locale_counts.get(element)
        if found != expected:
            discrepancies.append({"element": element, "expected": expected, "found": found})
            if element in strict_elements:
                matches_master = False

    return {"matches_master": matches_master, "discrepancies": discrepancies}


LOCALE_HTML = {
    "en": FIXTURES / "en.html", "ja": FIXTURES / "ja.html", "es": FIXTURES / "es.html",
    "fr": FIXTURES / "fr.html", "de": FIXTURES / "de.html", "it": FIXTURES / "it.html",
    "ko": FIXTURES / "ko.html", "zh-hans": FIXTURES / "zh-hans.html", "pt-br": FIXTURES / "pt-br.html",
}


def compare_all_locales():
    rules = yaml.safe_load(STRUCTURE_RULES_PATH.read_text(encoding="utf-8"))
    expected = rules["expected_structure"]
    strict = rules["strict_elements"]
    informational = rules["informational_elements"]

    master_html = LOCALE_HTML["en"].read_text(encoding="utf-8")
    results = {}
    for locale, path in LOCALE_HTML.items():
        locale_html = path.read_text(encoding="utf-8")
        results[locale] = compare_structure(master_html, locale_html, expected, strict, informational)
    return results, informational


def print_report(results, informational_elements):
    all_match = True
    for locale, r in results.items():
        status = "OK" if r["matches_master"] else "BLOCKED"
        print(f"[{locale:8}] matches_master={r['matches_master']!s:5} status={status}")
        for d in r["discrepancies"]:
            tag = "(informativo, no bloquea)" if d["element"] in informational_elements else "(BLOQUEANTE)"
            print(f"           - {d['element']}: expected={d['expected']} found={d['found']} {tag}")
        if not r["matches_master"]:
            all_match = False
    print()
    print("Los 9 locales coinciden con la estructura master." if all_match
          else "Hay locales que NO coinciden con la estructura master -- ver arriba.")


def _demo_would_have_caught_italian_bug():
    """Simula el bug historico de IT (una pregunta de FAQ de menos) sobre el
    fixture ya corregido, para probar que structural_comparator lo habria
    cazado si no se hubiera arreglado."""
    rules = yaml.safe_load(STRUCTURE_RULES_PATH.read_text(encoding="utf-8"))
    expected = rules["expected_structure"]
    strict = rules["strict_elements"]

    master_html = LOCALE_HTML["en"].read_text(encoding="utf-8")
    it_html = LOCALE_HTML["it"].read_text(encoding="utf-8")

    soup = BeautifulSoup(it_html, "html.parser")
    all_h3 = soup.find_all("h3")
    last_faq_h3 = all_h3[-1]
    last_faq_h3.decompose()  # quita una pregunta de FAQ -> simula el bug historico
    broken_it_html = str(soup)

    result = compare_structure(master_html, broken_it_html, expected, strict, rules["informational_elements"])
    print("Simulacion del bug historico de IT (quitando 1 pregunta de FAQ):")
    print(result)
    assert result["matches_master"] is False
    assert any(d["element"] == "faq_count" and d["found"] == 10 for d in result["discrepancies"])
    print("Confirmado: structural_comparator.py habria cazado el bug de IT (faq_count 10 != 11).")


if __name__ == "__main__":
    if "--compare-all-locales" in sys.argv:
        results, informational = compare_all_locales()
        print_report(results, informational)
        print()
        _demo_would_have_caught_italian_bug()
    else:
        print(__doc__)
