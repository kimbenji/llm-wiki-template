**Languages**: [English](README.md) | [한국어](README.ko.md) | [Español](README.es.md) | [中文](README.zh.md) | [日本語](README.ja.md)

# LLM Wiki Starter Kit

Plantilla de base de conocimiento personal basada en el **patrón LLM Wiki de Karpathy**, diseñada para mantenerse de forma conjunta con **Antigravity** y **Claude Code**.  
Todas las verificaciones deterministas (`wiki_lint.py`), protecciones de hooks (`wiki_hook.py`), seguimiento de repaso espaciado (`study_tracker.py`) y sincronización con Git (`git_sync.py`) funcionan **solo con la biblioteca estándar de Python 3.9+**, sin paquetes externos ni llamadas a APIs de LLM dentro de las herramientas.

---

## Arquitectura de 3 capas

```text
my-llm-wiki/
├── raw/                ← Notas escritas por humanos (H) y recortes externos (raw/clippings/, X). Protegido contra escritura LLM sin etiqueta
├── _sources-llm/       ← Resúmenes de Q&A e informes generados por LLM (L). Trazabilidad en `sources`, sin contar como evidencia H/X independiente
├── _wiki/              ← Capa de conocimiento compilada por el LLM (_schema, _index, moc-*, topic-*, digest-*)
├── _workspace/         ← Espacio temporal y de auditoría (no se cita como fuente de conocimiento general)
├── _tools/             ← Herramientas deterministas de lint, estudio, sincronización Git, seguridad e inicialización
├── .agents/            ← Reglas, configuración de hooks y skills principales de Antigravity (wiki-query, wiki-lint, wiki-study, wiki-review)
└── .claude/            ← Configuración de Claude Code y enlaces a skills
```

---

## Inicio rápido en 3 minutos

### 1. Clonar e inicializar

```bash
git clone <YOUR_TEMPLATE_REPO_URL> my-llm-wiki
cd my-llm-wiki
python3 -I -B _tools/setup.py
```

Qué configura `setup.py` automáticamente:
- Detecta la ruta absoluta del vault y el intérprete de Python para generar `.agents/hooks.json`
- Configura `.claude/settings.json` y los enlaces `.claude/skills/*` (con copia de respaldo en Windows si los enlaces simbólicos están restringidos)
- Instala `.git/hooks/pre-commit` apuntando a `_tools/hooks/pre_commit_guard.py`

### 2. Verificar la instalación

```bash
# Ejecutar la suite de pruebas unitarias deterministas
python3 -I -B -m unittest discover -s _tools/tests -t _tools -v

# Ejecutar la verificación completa de integridad del wiki
python3 -I -B _tools/wiki_lint.py --report

# Ejecutar el escáner de seguridad y secretos en todo el vault
python3 -I -B _tools/hooks/pre_commit_guard.py --all
```

### 3. (Opcional) Conectar un repositorio privado de GitHub para Auto-Sync

```bash
git remote add origin <YOUR_PRIVATE_REPO_URL>
git push -u origin main
```

Con un remoto configurado, los hooks del agente sincronizan automáticamente:
- **`SessionStart`**: Ejecuta `git pull --rebase --autostash`. Si hay conflicto, aborta el rebase (`git rebase --abort`) y avisa sin sobrescribir tu trabajo local.
- **`Stop`**: Analiza los archivos modificados en `allowed_paths` con `pre_commit_guard.py` y luego hace `commit` y `push` automáticamente.
- **Sincronización manual** (por ejemplo, tras editar directamente en Obsidian):
  ```bash
  python3 -I -B _tools/git_sync.py sync
  ```

---

## Reglas integradas de calidad y aprendizaje

- **Fiabilidad de fuentes (`reliability`)**: Clasifica cada tema según la fuente verificada más débil (`A` documentación oficial/primaria, `B` instituciones o medios especializados, `C` fuentes secundarias cruzadas, `D` fuente única, además de `self` y `secret`). Marca `verified` como obsoleto tras 180 días y aísla afirmaciones sin verificar en `## Unverified Claims` (prohibido re-citar).
- **Puerta de captura (Capture Decision)**: Solo sugiere guardar conocimiento reutilizable con `reliability: C` o superior y bloquea adiciones que degraden la calificación de un tema existente.
- **Repaso espaciado (`study_stage`)**: Ruta opcional de estudio activo (`1` → `2` → `3` → `mastered` → `archived`) con límite WIP (recomendado 5, máximo 7) y práctica de recuperación de 1 pregunta por minuto.
- **Guardias de escritura y commit**: `pre-write` impide crear nuevos `.md` en `raw/` o en la raíz sin `written-by: llm` y guarda copias de respaldo en `_tools/.backups/`. `pre_commit_guard.py` bloquea claves API, claves privadas, `reliability: secret` y `blocked_domains`.
- **Política de idioma y licencia**: Las instrucciones del agente están en inglés. Las notas nuevas usan marcadores estructurales en inglés (`## Summary`, `> Source:`, `(unverified)`, `Correction:`). El agente escribe el texto y las respuestas en tu idioma. Los encabezados de tema, los marcadores de fuente y de contenido no verificado, las entradas de corrección y los encabezados de sesión del agente que ya estén en coreano pueden mantenerse tal como están. Licencia MIT (`LICENSE`).

---

## Personalización en `_tools/wiki_config.json`

Ajusta nombres de carpetas, horas de concentración, dominios bloqueados y opciones de Git sin modificar código Python:

| Clave | Valor por defecto | Descripción |
|---|---|---|
| `vault_name` | `"my-llm-wiki"` | Identificador del vault usado en el grupo de hooks |
| `human_dirs` | `["raw"]` | Carpetas principales de notas humanas (se puede adaptar a PARA, ej. `["1. Projects", ...]`) |
| `clip_prefixes` | `["raw/clippings"]` | Prefijos de ruta clasificados como recortes externos (evidencia `X`) |
| `deny_tops` | `["raw"]` | Carpetas donde `pre-write` bloquea nuevos `.md` sin `written-by: llm` |
| `focus_hours` | `[]` | Rango horario `[inicio, fin]` para ocultar recordatorios (ej. `[15, 19]`) |
| `blocked_domains` | `[]` | Dominios internos o privados bloqueados por `pre_commit_guard.py` |
| `git_sync` | `enabled: true` | Controla `auto_pull_on_start`, `auto_push_on_stop`, `timeout_sec` y `allowed_paths` |

---

## Integración con Obsidian

- Abre la carpeta como un vault en Obsidian para usar `_wiki/study.base` y `_wiki/reliability.base`.
- **Desactiva Obsidian Sync** al usar la sincronización automática con Git (`"sync": false` viene preconfigurado en `.obsidian/core-plugins.json`).

---

## Compatibilidad de SO y herramientas opcionales

- **macOS · Linux · Windows**: Bloqueo de archivos multiplataforma (`fcntl` en POSIX, `msvcrt` en Windows) y respaldo por copia si fallan los symlinks en `setup.py`.
- **Herramientas opcionales**: `rg` (ripgrep para búsqueda rápida en fuentes originales) y `npx ctx7@latest` (consulta de documentación oficial actualizada).
