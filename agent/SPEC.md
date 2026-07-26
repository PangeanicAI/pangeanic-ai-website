# Pangeanic Multilingual Content Release Engineer — Technical Spec v1.0

## 0. Arquitectura de dos sistemas (premisa fija)

```
┌─────────────────────────────┐         ┌──────────────────────────────┐
│   ASTRO + CLOUDFLARE         │         │        HUBSPOT                │
│   (contenido, verdad única)  │◄───────►│   (CRM, formularios, tracking)│
│                               │  script  │                                │
│  - Blog (9 idiomas)          │  embed   │  - Contactos / pipeline        │
│  - Home + páginas producto    │          │  - Formularios (embed/API)     │
│  - JSON-LD, hreflang, OG      │          │  - hs-script-loader (tracking) │
│  - Redirects 301              │         │  - Newsletters → export a Brevo│
└─────────────────────────────┘         └──────────────────────────────┘
```

**Regla de oro:** el contenido nunca vive en HubSpot. HubSpot nunca decide estructura, SEO ni QA. Los dos sistemas se tocan solo en tres puntos: tracking code, formularios embebidos, y redirects post-migración.

---

## 1. Hosting: AWS Amplify ahora, Cloudflare Pages como migración planificada

**Estado real:** el equipo de soporte ya creó `github.com/PangeanicSupport/hubspot-amplify` y lo conectó a AWS Amplify Hosting. La decisión de producto sigue siendo **Cloudflare Pages** a medio plazo (ver comparativa más abajo, sigue siendo válida), pero no tiene sentido pelear contra la infraestructura ya montada para empezar esta noche.

**Secuencia acordada:**
1. Construir el agente y el sitio Astro contra el repo ya existente (`PangeanicSupport/hubspot-amplify`)
2. Desplegar en Amplify Hosting mientras se construye y valida el pipeline completo
3. Migrar a Cloudflare Pages cuando el sitio esté estable — el coste de ese cambio se mantiene bajo si se sigue la regla de abajo

**Regla para no atarse a Amplify:** los redirects y la config de build viven en un formato propio, agnóstico de plataforma, y se generan al desplegar:

```
redirects/
  └── rules.yaml          # fuente única de verdad: {from, to, status}
scripts/
  ├── generate-amplify-redirects.js   # rules.yaml → customHttp.yml (Amplify)
  └── generate-cloudflare-redirects.js # rules.yaml → public/_redirects (Cloudflare)
```

Así, migrar de Amplify a Cloudflare el día que toque es: cambiar qué generador corre en el workflow de despliegue, repuntar DNS, y nada más — no se reescribe ni un redirect a mano ni se toca el contenido.

**Comparativa Pages vs. Workers (se mantiene, para cuando llegue el momento de migrar):**

| Criterio | Pages | Workers (+ Workers Sites / Assets) |
|---|---|---|
| Modelo | Sitio estático + Functions opcionales | Runtime de edge, control total de request/response |
| Astro SSG (nuestro caso) | Soporte nativo, build automático desde Git | Requiere adaptador manual, más configuración |
| i18n con rutas por idioma | Trivial — carpetas `/es/`, `/de/`, etc. como output estático | Igual de posible, pero sin ventaja añadida para contenido estático |
| Redirects 301 masivos | `_redirects` file nativo, sin código | Hay que escribirlo como lógica en el Worker |
| Coste para este caso de uso | Gratis en el tier que necesitáis | También gratis, pero añade complejidad sin beneficio |
| Cuándo tendría sentido Workers | Si necesitáramos lógica dinámica por request (A/B testing edge, personalización en tiempo real, geo-routing complejo) | — |

**Recomendación confirmada: Cloudflare Pages**, no Workers, cuando llegue la migración — mismo razonamiento que antes: caso 100% estático, Workers no aporta nada hoy.

---

## 2. Enrutado i18n

**Esquema: subdirectorio por idioma, inglés en la raíz** (igual que ya tenéis en blog.pangeanic.com, para no romper la arquitectura mental ni las URLs ya indexadas):

```
/                                          → EN (idioma raíz, sin prefijo)
/ja/多言語ai学習データサービスの選び方        → JA
/es/criterios-elegir-proveedor-...         → ES
/fr/criteres-choisir-prestataire-...       → FR
/de/ki-trainingsdaten-mehrsprachig-...     → DE
/it/criteri-scegliere-fornitore-...        → IT
/ko/multilingual-ai-training-data-...      → KO
/zh-hans/multilingual-ai-training-...      → ZH-Hans
/pt-br/criterios-escolher-fornecedor-...   → PT-BR
```

**Implementación en Astro:** usar `astro-i18next` o el soporte i18n nativo de Astro (`i18n.locales` + `i18n.defaultLocale` en `astro.config.mjs`), con `routing: { prefixDefaultLocale: false }` para que EN quede en la raíz sin prefijo, coherente con el patrón ya validado.

**Slugs no latinos (JA, KO, ZH-Hans):** Astro no tiene problema con slugs en UTF-8 en la ruta, pero hay que fijar `output: 'static'` con generación explícita de rutas (`getStaticPaths`) para evitar que el build intente inferir slugs automáticamente desde el nombre de fichero — mejor definir el slug como campo de frontmatter explícito por artículo, no derivado del nombre de fichero.

**hreflang:** se genera automáticamente en un componente compartido (`<HreflangLinks />`) que lee el mapa de traducciones del propio contenido (frontmatter `translationKey` compartido entre las 9 versiones de un mismo artículo) — no se mantiene a mano nunca más.

---

## 3. Estructura de repositorio

```
hubspot-amplify/          # repo real: github.com/PangeanicSupport/hubspot-amplify
├── astro.config.mjs
├── src/
│   ├── content/
│   │   └── blog/
│   │       ├── en/
│   │       │   └── 7-criteria-choosing-multilingual-ai-training-data.md
│   │       ├── ja/
│   │       ├── es/
│   │       ├── fr/
│   │       ├── de/
│   │       ├── it/
│   │       ├── ko/
│   │       ├── zh-hans/
│   │       └── pt-br/
│   ├── layouts/
│   │   └── BlogPost.astro          # incluye <HreflangLinks/>, JSON-LD, OG, tracking code
│   └── components/
│       ├── HreflangLinks.astro
│       ├── JsonLd.astro
│       └── HubSpotTracking.astro   # script embed, una sola vez, en el layout base
├── public/
│   └── _redirects                  # 301 de HubSpot → Astro
├── agent/
│   ├── locales/
│   │   ├── es.yaml
│   │   ├── fr.yaml
│   │   ├── de.yaml
│   │   ├── it.yaml
│   │   ├── ja.yaml
│   │   ├── ko.yaml
│   │   ├── zh-hans.yaml
│   │   └── pt-br.yaml
│   ├── glossaries/
│   │   └── approved-terms.yaml
│   ├── rules/
│   │   ├── structure.yaml
│   │   ├── metadata.yaml
│   │   └── release-gate.yaml
│   ├── modules/
│   │   ├── terminology_controller.py
│   │   ├── structural_comparator.py
│   │   ├── regulatory_verifier.py
│   │   ├── asset_synchronizer.py
│   │   ├── published_page_auditor.py
│   │   └── release_gate.py
│   └── reports/
│       └── qa-report-{date}.html
└── .github/
    └── workflows/
        ├── ci-qa.yml                # corre los módulos deterministas en cada PR
        └── deploy-amplify.yml   # hoy Amplify; se sustituye por deploy-cloudflare.yml en la migración
```

---

## 4. Esquema YAML — perfil de idioma

```yaml
# agent/locales/pt-br.yaml
language: pt-BR
inLanguage: pt-BR          # nota: distinto del hreflang/slug policy — decisión ya tomada
cms_locale: pt-BR
editorial_variant: Brazilian Portuguese
og_locale: pt_BR

commercial_scope:
  primary: Brazil
  secondary:
    - Portugal
    - Angola
    - Mozambique
    - Cabo Verde
    - Guinea-Bissau
    - São Tomé and Príncipe

slug_policy: localized       # regla: alfabeto latino = localizado; no-latino = evaluar transliteración
alphabet: latin

regulatory_scope:
  Brazil:
    laws: [LGPD]
    authority: ANPD
    ai_framework:
      name: "PL 2338/2023 (Marco Legal da IA)"
      status: "em tramitação"   # nunca "em vigor" salvo verificación explícita con fecha
      last_verified: "2026-07-26"
  Portugal:
    laws: [RGPD]
    authority: [CNPD, ANACOM]   # CNPD = dados pessoais; ANACOM = AI Act, nunca fusionar
    ai_framework:
      name: "EU AI Act"
      status: "aplicación progresiva, plena desde 2026-08-02"
      last_verified: "2026-07-26"

terminology:
  training_data: "dados de treinamento"
  local_quality_collapse: "colapso local da qualidade"
  reviewer: "revisor"
  evaluation_set: "conjunto de avaliação reservado e separado dos dados de treinamento"
  score: "pontuação"          # nunca "score" suelto
  behavioural_benchmarking: "benchmarking comportamental"

style:
  base: pt-BR
  avoid_hybrid_portuguese: true
  avoid_frontal_contrast: true   # regla aprendida: no "X não é Y", reformular
  english_c_level_titles: true   # CRO/COO se mantienen en inglés, no se traducen

native_review_required: false    # true para zh-Hans, ko, ja por defecto
```

---

## 4.1 Ejemplo de fichero de contenido (.md)

Así es como se ve realmente un fichero dentro de `src/content/blog/{locale}/`. El campo clave es `translationKey`: es el mismo string en las 9 versiones de un mismo artículo, y es lo que permite que `<HreflangLinks/>` genere el bloque de 9 `<link rel="alternate">` automáticamente sin mantenerlo a mano nunca más.

### `src/content/blog/en/7-criteria-choosing-multilingual-ai-training-data.md`

```markdown
---
translationKey: "7-criteria-multilingual-ai-training-data"
locale: en
slug: "7-criteria-for-choosing-multilingual-ai-training-data-services-for-custom-models"
title: "7 Criteria for Choosing Multilingual AI Training Data Services for Custom Models"
alternativeHeadline: "Enterprise AI is no longer bought on annotation volume. It's bought on evaluation capability."
description: "Learn how to evaluate multilingual AI training data providers across seven criteria: annotation quality, language depth, data governance, custom model readiness, multimodal capability, model alignment and continuous evaluation."
pubDate: 2026-07-25
updatedDate: 2026-07-26
image: "/images/blog/multilingual-ai-dashboard.png"
imageAlt: "A dark graphite enterprise AI operations dashboard displayed on a monitor in a bright, minimalist white office. The screen features a global map tracking multilingual model evaluation and side panels for data governance and RLHF metrics."
ogLocale: en_US
tags: ["AI Data Operations", "Multilingual AI Training Data", "Artificial Intelligence", "AI Evaluation", "Model Alignment", "Behavioural Benchmarking", "Data Governance", "Enterprise AI"]
authors: ["amando-estela", "ana-belen-fernandez-bosch"]
readingTimeOverride: null   # null = calcular automático; usar solo si el cálculo de HubSpot con CJK fallaba (ver bug JA/ZH-Hans)
---

**Enterprise AI is no longer bought on annotation volume. It's bought on evaluation capability.**
The same pattern shows up in many enterprise AI projects: the training data is annotated,
the volume looks sufficient, and the benchmark scores are good. But as soon as the model
goes into production, response quality drops noticeably in one language, one department,
or one type of query...

<!--more-->

## Quick guide: 7 criteria for multilingual AI training data services

1. **Annotation quality and reproducibility:** Labels, judgments and demonstrations
   produced through calibrated, auditable human workflows.
2. **Language depth and local coverage:** Operational capacity across languages,
   regional varieties, specialist terminology and cultural contexts.
...

[el resto del cuerpo sigue en GFM Markdown estándar: ## para H2, ### para H3,
#### para H4, tablas con sintaxis pipe, listas con -, enlaces [texto](url)]
```

### `src/content/blog/pt-br/criterios-escolher-fornecedor-dados-treinamento-ia-multilingue.md`

Mismo `translationKey`, todo lo demás cambia:

```markdown
---
translationKey: "7-criteria-multilingual-ai-training-data"   # ← idéntico al de EN, ese es el enlace
locale: pt-BR
slug: "criterios-escolher-fornecedor-dados-treinamento-ia-multilingue"
title: "Dados de treinamento de IA multilíngue: 7 critérios para escolher um fornecedor"
alternativeHeadline: "Hoje, a IA corporativa não é mais avaliada pelo volume de anotação, mas pela capacidade de avaliação"
description: "Conheça 7 critérios para escolher um fornecedor de dados de treinamento de IA multilíngue, da qualidade da anotação à governança, avaliação e alinhamento."
pubDate: 2026-07-26
updatedDate: 2026-07-26
image: "/images/blog/multilingual-ai-dashboard.png"   # misma imagen física en las 9
imageAlt: "Painel de avaliação de modelos de IA multilíngue com mapa de idiomas, governança de dados e indicadores de RLHF"
ogLocale: pt_BR
tags: ["AI Data Operations", "Dados de treinamento de IA multilíngue", "Inteligência Artificial", "Avaliação de IA", "Alinhamento de Modelo", "Benchmarking Comportamental", "Governança de Dados", "IA Corporativa"]
authors: ["amando-estela", "ana-belen-fernandez-bosch"]
readingTimeOverride: null
---
```

**Nota sobre la conversión real:** los 9 artículos ya aprobados en HTML se convierten a este formato con `pandoc -f html -t gfm`, y el frontmatter se genera a partir de los metadatos ya fijados en cada uno de los ficheros JSON-LD que construimos hoy (título, descripción, alt, slug) — es una extracción mecánica, no una reescritura. Este paso queda formalizado como módulo propio: ver 5.7 `html_to_content_migrator.py`.

---

## 5. Especificación de módulos (contratos de entrada/salida)

### 5.1 `TerminologyController`

```
INPUT:  (html_content: str, old_term: str, new_term: str, glossary: dict)
PROCESS:
  1. Reemplaza old_term → new_term en el contenido dado
  2. Ejecuta búsqueda global de old_term Y sus variantes morfológicas
     (raíz + sufijos comunes del idioma, no solo string exacto)
  3. Clasifica cada coincidencia residual: "legítima" (otro significado)
     vs "pendiente" (misma forma antigua sin actualizar)
OUTPUT: {
  replaced_count: int,
  residual_matches: [{location: str, context: str, classification: str}],
  status: "clean" | "needs_review"
}
```

Esto es exactamente la regla de QA que fijamos manualmente hoy — aquí queda codificada, no depende de que alguien se acuerde de hacerla.

### 5.2 `StructuralComparator`

```
INPUT: (master_html: str, locale_html: str, expected_structure: dict)
PROCESS:
  1. Parsea ambos a DOM (BeautifulSoup / lxml)
  2. Cuenta: h2, h3, <li> en listas de criterios, filas de tabla, 
     preguntas en FAQPage, enlaces internos
  3. Compara contra expected_structure.yaml (7 criterios, 9 preguntas, 
     8 filas de tabla, 11 FAQ, etc.)
OUTPUT: {
  matches_master: bool,
  discrepancies: [{element: str, expected: int, found: int}]
}
```

Esto habría cazado automáticamente la pregunta que faltaba en italiano.

### 5.3 `RegulatoryVerifier`

```
INPUT: (claim: str, jurisdiction: str, locale_profile: yaml)
PROCESS:
  1. Extrae afirmaciones con patrón temporal ("en vigor", "entró en vigor",
     "está vigente", fechas) mediante regex + NER ligero
  2. Contrasta contra locale_profile.regulatory_scope[jurisdiction]
  3. Si el claim no tiene last_verified dentro de N días, marca para
     re-verificación (búsqueda web obligatoria antes de aprobar)
OUTPUT: {
  claims_found: [...],
  stale_claims: [...],   # requieren nueva búsqueda antes de aprobar
  status: "verified" | "requires_verification"
}
```

### 5.4 `PublishedPageAuditor`

```
INPUT: (live_url: str, approved_html_path: str)
PROCESS:
  1. Fetch de la URL en vivo
  2. Extrae: title, canonical, meta description, og:*, hreflang links,
     JSON-LD, selector de idiomas (cuenta de <link hreflang> presentes),
     tags/categorías
  3. Compara contra el HTML aprobado + metadata_rules.yaml
  4. Detecta patrones de bug conocidos vía regex:
     - UUID visible en texto: \b[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\b
     - enlaces "javascript:void(0)"
     - footer en idioma distinto al de la página (heurística: % de
       caracteres del alfabeto esperado por debajo de umbral)
OUTPUT: {
  hreflang_count: int,          # debe ser 9
  broken_link_patterns: [...],
  language_mismatch_detected: bool,
  status: "match" | "discrepancy"
}
```

### 5.5 `AssetSynchronizer`

```
INPUT: (image_url: str, alt_text_per_locale: dict)
PROCESS:
  1. Verifica que la misma imagen (mismo hash/URL) se usa en las 9 versiones
  2. Verifica que og:image:alt y meta og:image:alt coinciden con el alt
     aprobado para ese idioma (no el genérico "Featured Image")
OUTPUT: {
  image_consistent: bool,
  alt_text_status: {locale: "localized" | "generic" | "missing"}
}
```

### 5.6 `ReleaseGate`

```
INPUT: resultados de todos los módulos anteriores para un locale dado
PROCESS: aplica la tabla de bloqueo:
  content_complete: bool
  terminology_clean: bool          # TerminologyController.status == "clean"
  regulation_verified: bool        # RegulatoryVerifier.status == "verified"
  structure_aligned: bool          # StructuralComparator.matches_master
  metadata_complete: bool
  assets_complete: bool            # AssetSynchronizer.image_consistent
  hubspot_tracking_present: bool   # NUEVO: <script> de HubSpot detectado en <head>
  native_review_status: "passed" | "required" | "not_applicable"
  published_page_matches_source: bool  # solo aplica post-deploy

OUTPUT: {
  status: "approved" | "blocked" | "pending_native_review",
  blocking_reasons: [...]
}
```

**No se marca ninguna versión como cerrada si `ReleaseGate.status != "approved"`.**

### 5.7 `html_to_content_migrator.py`

```
INPUT:  (approved_html_path: str, jsonld_path: str, locale: str)
PROCESS:
  1. Convierte el HTML aprobado a GFM Markdown vía pandoc
     (pandoc -f html -t gfm --wrap=none)
  2. Extrae frontmatter directamente del JSON-LD ya construido para ese
     idioma: title, description, slug (de la url), imageAlt, ogLocale,
     tags (de articleSection), authors (de author[].@id)
  3. Inserta translationKey compartido (mismo valor en las 9 versiones,
     tomado de un registro central translationKeys.yaml)
  4. Escribe el fichero final en src/content/blog/{locale}/{slug}.md
OUTPUT: {
  file_written: str,
  frontmatter_fields_extracted: int,
  frontmatter_fields_missing: [...],   # si el JSON-LD no tenía algo, no se inventa
  status: "ready" | "needs_manual_field"
}
```

Este módulo es el que cierra el círculo entre todo lo construido hoy (HTML + JSON-LD) y el repo de Astro — convierte trabajo ya aprobado en contenido deployable sin reescritura ni reinterpretación.

---



Estas tres reglas se añaden a `rules/release-gate.yaml` y las verifica `PublishedPageAuditor` en cada página:

1. **Tracking code presente**: `<script>` de HubSpot (`js.hs-scripts.com` o `js.hs-analytics.net`) debe existir en el `<head>` de toda página nueva. Check: búsqueda de substring en el HTML servido.
2. **Dominio registrado**: verificación manual única (no automatizable sin API de HubSpot) de que el dominio de Cloudflare está en Tracking Code → Advanced Tracking → Additional site domains.
3. **Formularios**: cualquier CTA/formulario debe usar el embed code oficial de HubSpot (Marketing → Forms), nunca un `<form>` construido a mano que dependa de "non-HubSpot forms" — es más frágil (depende de heurística de detección) y menos preciso para atribución.

---

## 7. CI/CD (GitHub Actions)

```yaml
# .github/workflows/ci-qa.yml
on: pull_request
jobs:
  qa:
    steps:
      - run: python agent/modules/terminology_controller.py --check-all
      - run: python agent/modules/structural_comparator.py --compare-all-locales
      - run: python agent/modules/regulatory_verifier.py --flag-stale
      # Bloquea el merge si cualquier check falla
```

```yaml
# .github/workflows/deploy-amplify.yml
# (se sustituirá por deploy-cloudflare.yml en la migración — ver sección 1)
on:
  push:
    branches: [main]
jobs:
  deploy:
    steps:
      - run: node scripts/generate-amplify-redirects.js   # rules.yaml → customHttp.yml
      # Amplify Hosting despliega automáticamente al detectar el push conectado al repo;
      # este job cubre solo la generación de redirects + la auditoría post-deploy
      - run: python agent/modules/published_page_auditor.py --all-locales
      - run: python agent/modules/asset_synchronizer.py --verify
```

**Al migrar a Cloudflare:** sustituir `generate-amplify-redirects.js` por `generate-cloudflare-redirects.js` (misma `rules.yaml` de entrada, sale `public/_redirects` en vez de `customHttp.yml`), añadir el paso `cloudflare/pages-action@v1`, repuntar DNS. Nada del resto del pipeline cambia.

---

## 8. Alcance del MVP (lo que construyo esta noche)

Orden de prioridad, por el mismo criterio que usamos hoy (lo más mecánico primero):

0. `html_to_content_migrator.py` — desbloquea todo lo demás: convierte los 9 artículos ya aprobados (HTML + JSON-LD) en los `.md` reales de `src/content/blog/`, dando al resto de módulos contenido real con el que probarse desde el primer día, no solo fixtures inventados
1. `terminology_controller.py` — el más usado hoy, el más fácil de validar contra los 9 artículos ya cerrados como caso de prueba
2. `structural_comparator.py` — habría cazado el bug de italiano
3. `release_gate.py` — el esqueleto de reglas, aunque al principio la mayoría de checks sean manuales (`native_review_status` sigue siendo humano)
4. `published_page_auditor.py` — el más valioso a largo plazo, pero depende de tener páginas ya desplegadas en Astro para probarlo con datos reales; mientras tanto se prueba contra las URLs de HubSpot que ya auditamos a mano hoy

`regulatory_verifier.py` y `asset_synchronizer.py` quedan para una segunda pasada — dependen de integraciones (búsqueda web, comparación de imágenes) que no son bloqueantes para empezar a validar el resto del pipeline.
