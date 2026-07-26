#!/usr/bin/env python3
"""release_gate.py — SPEC.md 5.6.

Aplica la tabla de bloqueo sobre los resultados de todos los modulos
anteriores para un locale dado. Ninguna version se marca "closed" si
status != "approved" (regla dura, ver SPEC.md 5.6 y release-gate.yaml).

regulatory_verifier.py y asset_synchronizer.py no estan construidos en esta
pasada (ver START_HERE.md "Que NO hacer todavia") -- sus checks
(regulation_verified, assets_complete) llegan aqui como None ("stub, aun no
verificado") y por diseno bloquean el release hasta que se construyan e
informen True explicitamente. No se asume True por defecto: un check no
verificado no es un check que pasa.
"""
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Falta PyYAML: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCALES_DIR = REPO_ROOT / "agent" / "locales"

CHECK_KEYS = [
    "content_complete", "terminology_clean", "regulation_verified",
    "structure_aligned", "metadata_complete", "assets_complete",
    "hubspot_tracking_present",
]


def evaluate_release(results):
    """INPUT/OUTPUT contract per SPEC.md 5.6.

    results: dict con las claves de CHECK_KEYS (bool o None si aun no
    verificado/stub), mas 'native_review_status'
    ("passed"|"required"|"not_applicable") y opcionalmente
    'published_page_matches_source' (bool o None, solo aplica post-deploy).
    """
    blocking_reasons = []

    for key in CHECK_KEYS:
        if results.get(key) is not True:
            blocking_reasons.append(key)

    published_page_matches_source = results.get("published_page_matches_source")
    if published_page_matches_source is False:
        blocking_reasons.append("published_page_matches_source")

    native_review_status = results.get("native_review_status", "not_applicable")

    if blocking_reasons:
        status = "blocked"
    elif native_review_status == "required":
        status = "pending_native_review"
    else:
        status = "approved"

    return {"status": status, "blocking_reasons": blocking_reasons}


def native_review_status_for_locale(locale):
    profile = yaml.safe_load((LOCALES_DIR / f"{locale}.yaml").read_text(encoding="utf-8"))
    return "required" if profile.get("native_review_required") else "not_applicable"


def build_results_for_locale(locale, migration_result, terminology_ok, structure_ok):
    return {
        "content_complete": migration_result["file_written"] is not None,
        "terminology_clean": terminology_ok,
        "regulation_verified": None,   # stub: regulatory_verifier.py no construido esta pasada
        "structure_aligned": structure_ok,
        "metadata_complete": migration_result["frontmatter_fields_missing"] == [],
        "assets_complete": None,       # stub: asset_synchronizer.py no construido esta pasada
        "hubspot_tracking_present": None,  # pendiente de pagina publicada (published_page_auditor.py)
        "native_review_status": native_review_status_for_locale(locale),
        "published_page_matches_source": None,  # solo aplica post-deploy
    }


def _run_against_real_pipeline():
    sys.path.insert(0, str(REPO_ROOT / "agent" / "modules"))
    from html_to_content_migrator import migrate, ALL_LOCALES
    from terminology_controller import check_all as terminology_check_all
    from structural_comparator import compare_all_locales

    migration_results = {locale: migrate(html, jsonld, locale) for locale, html, jsonld in ALL_LOCALES}
    terminology_results = terminology_check_all()
    structure_results, _ = compare_all_locales()

    report = {}
    for locale, _, _ in ALL_LOCALES:
        terminology_ok = all(c["status"] == "clean" for c in terminology_results.get(locale, []))
        structure_ok = structure_results[locale]["matches_master"]
        results = build_results_for_locale(locale, migration_results[locale], terminology_ok, structure_ok)
        report[locale] = evaluate_release(results)
    return report


def print_report(report):
    for locale, gate in report.items():
        print(f"[{locale:8}] status={gate['status']:22} blocking_reasons={gate['blocking_reasons']}")
    print()
    print("Ninguna version puede marcarse 'closed' todavia: regulation_verified, "
          "assets_complete y hubspot_tracking_present siguen sin construirse/ejecutarse "
          "(regulatory_verifier.py, asset_synchronizer.py y una pagina real desplegada "
          "para auditar). Esto es el comportamiento correcto del esqueleto, no un bug.")


if __name__ == "__main__":
    print_report(_run_against_real_pipeline())
