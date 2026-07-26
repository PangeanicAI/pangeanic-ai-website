#!/usr/bin/env python3
"""terminology_controller.py — SPEC.md 5.1.

Codifica la regla de QA que se aplicaba a mano hoy: al corregir un término
(old_term -> new_term), hay que confirmar que no queda ninguna forma antigua
sin actualizar (residuo "pendiente"), distinguiéndola de coincidencias
"legítimas" (mismo string, otro significado).
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Falta PyYAML: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parents[2]
GLOSSARY_PATH = REPO_ROOT / "agent" / "glossaries" / "approved-terms.yaml"
FIXTURES = REPO_ROOT / "fixtures"


def check_terminology(html_content, old_term, new_term, glossary):
    """INPUT/OUTPUT contract per SPEC.md 5.1.

    glossary: {
      "variants": [str, ...],                    # variantes morfológicas adicionales a buscar
      "legitimate_context_patterns": [str, ...],  # regex; si matchea el contexto, es "legitima"
    }
    """
    glossary = glossary or {}
    # Paso 1: reemplazo de la forma EXACTA (misma mayúscula/minúscula, palabra
    # completa) -- así es como se hace hoy a mano (buscar/reemplazar exacto).
    # Es deliberadamente "ingenuo": no coge mayúsculas distintas, plurales ni
    # otras variantes morfológicas -- para eso está el paso 2.
    exact_pattern = re.compile(r"(?<!\w)" + re.escape(old_term) + r"(?!\w)")
    replaced_count = len(exact_pattern.findall(html_content))
    updated_content = exact_pattern.sub(new_term, html_content)

    # Paso 2: búsqueda amplia (insensible a mayúsculas, con límites de
    # palabra) de old_term y sus variantes sobre el resultado del paso 1, para
    # encontrar lo que el reemplazo ingenuo pudo haber dejado atrás.
    variants = {old_term, *glossary.get("variants", [])}
    legit_patterns = [re.compile(p, re.IGNORECASE) for p in glossary.get("legitimate_context_patterns", [])]

    residual_matches = []
    for variant in variants:
        vpattern = re.compile(r"(?<!\w)" + re.escape(variant) + r"(?!\w)", re.IGNORECASE)
        for m in vpattern.finditer(updated_content):
            start, end = max(0, m.start() - 40), min(len(updated_content), m.end() + 40)
            context = re.sub(r"\s+", " ", updated_content[start:end]).strip()
            classification = "legitima" if any(p.search(context) for p in legit_patterns) else "pendiente"
            residual_matches.append({
                "location": f"offset {m.start()}",
                "context": context,
                "classification": classification,
            })

    status = "needs_review" if any(r["classification"] == "pendiente" for r in residual_matches) else "clean"
    return {
        "replaced_count": replaced_count,
        "residual_matches": residual_matches,
        "status": status,
    }


LOCALE_HTML = {
    "en": FIXTURES / "en.html", "ja": FIXTURES / "ja.html", "es": FIXTURES / "es.html",
    "fr": FIXTURES / "fr.html", "de": FIXTURES / "de.html", "it": FIXTURES / "it.html",
    "ko": FIXTURES / "ko.html", "zh-hans": FIXTURES / "zh-hans.html", "pt-br": FIXTURES / "pt-br.html",
}


def check_all():
    """Corre, para cada locale, todas las reglas old->new/forbidden declaradas
    para ESE locale en approved-terms.yaml. Un locale que no declara una regla
    para un concepto (p.ej. fr/de no declaran regla de "score") simplemente no
    se comprueba en ese concepto para ese locale -- es una decisión editorial
    tomada (score es préstamo aceptado en fr/de), no un bug de scoping.
    """
    glossary = yaml.safe_load(GLOSSARY_PATH.read_text(encoding="utf-8"))
    results = {}
    for locale, html_path in LOCALE_HTML.items():
        content = html_path.read_text(encoding="utf-8")
        locale_results = []
        for concept, per_locale in glossary.items():
            entry = per_locale.get(locale)
            if not entry:
                continue
            forbidden = entry.get("forbidden", [])
            for old_term in forbidden:
                # Variantes morfológicas mínimas siempre razonables de comprobar:
                # plural y capitalización distinta a la declarada en old_term.
                variants = [old_term + "s", old_term.capitalize(), old_term.upper()]
                r = check_terminology(content, old_term, entry["term"], {"variants": variants})
                locale_results.append({"concept": concept, "old_term": old_term, "new_term": entry["term"], **r})
        results[locale] = locale_results
    return results


def print_report(results):
    any_needs_review = False
    for locale, checks in results.items():
        if not checks:
            print(f"[{locale:8}] sin reglas old->new declaradas para este locale (nada que comprobar)")
            continue
        for c in checks:
            flag = "OK   " if c["status"] == "clean" else "REVISAR"
            print(f"[{locale:8}] {c['concept']:26} '{c['old_term']}' -> '{c['new_term']}': "
                  f"status={c['status']:13} replaced_would_be={c['replaced_count']} residual={len(c['residual_matches'])}")
            if c["status"] != "clean":
                any_needs_review = True
                for rm in c["residual_matches"]:
                    if rm["classification"] == "pendiente":
                        print(f"           -> PENDIENTE en {rm['location']}: ...{rm['context']}...")
    print()
    print("Todos los locales limpios (los 9 artículos ya aprobados no tienen residuos pendientes)."
          if not any_needs_review else "Se han encontrado residuos pendientes -- revisar arriba.")


if __name__ == "__main__":
    if "--check-all" in sys.argv:
        print_report(check_all())
    else:
        print(__doc__)
