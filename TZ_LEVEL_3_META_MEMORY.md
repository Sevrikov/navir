# ТЗ Уровень 3 — Meta-Experience Memory
**Кодова назва:** `orbis-memory`
**Статус:** Готово до розробки
**Залежності:** FastClick MCP v2 (Python, робочий) → v3 (Rust, план)

---

## 1. Проблема яку вирішуємо

### Зараз (v2):
```
Задача: "добавь минус-слова в Google Ads"
→ агент сканує весь екран (300-800мс OCR)
→ шукає елементи методом проб і помилок
→ 27 кроків, записаних вручну в step1.py...step27.py
→ при зміні UI — всі скрипти ламаються
→ кожного разу починає з нуля
```

### З TZ-3:
```
Задача: "добавь минус-слова в Google Ads"
→ memory.recall("google_ads", "negative_keywords")
→ рецепт знайдено з confidence 0.91
→ [click "Tools" → "Keywords" → "Negative" → "+ Add"]
→ виконано за 3 секунди, 4 кліки, 0 помилок
→ якщо рецепт не спрацював → записано нову версію
```

---

## 2. Концепція: три рівні пам'яті

```
┌─────────────────────────────────────────────────────────────┐
│  L3: Wisdom (дистильовані правила)                          │
│  "В Google Ads кнопки зберігання завжди у правому верхньому"│
│  Оновлюється раз на тиждень LLM-аналізом                    │
├─────────────────────────────────────────────────────────────┤
│  L2: Recipes (навігаційні рецепти)                          │
│  "Щоб додати мінус-слова: Tools → Keywords → Negative → +"  │
│  Зберігаються після кожної успішної сесії                   │
├─────────────────────────────────────────────────────────────┤
│  L1: Raw Sessions (сирі записи взаємодій)                   │
│  scan_results_*.json + послідовність кліків                 │
│  Записується автоматично під час кожної дії                 │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Архітектура

```
┌─────────────────────────────────────────────────────────────────┐
│                    ORBIS / Claude Desktop                       │
│  Director отримує: goal="додати мінус-слова"                    │
│  → memory_client.recall(goal) → рецепт або None                │
│  → якщо рецепт: execute_recipe(recipe)                         │
│  → якщо None: standard agent + session_recorder.start()        │
└───────────────┬─────────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────────┐
│              orbis-memory  (Rust бінарник / PyO3)               │
│                                                                  │
│  ┌──────────────┐  ┌─────────────────┐  ┌────────────────────┐  │
│  │ SessionStore │  │  RecipeEngine   │  │  WisdomDistiller   │  │
│  │  (SQLite)    │  │  (Rust + HNSW)  │  │  (Python + LLM)    │  │
│  │              │  │                 │  │                    │  │
│  │ raw sessions │  │ embed + search  │  │ weekly cron        │  │
│  │ scan JSONs   │  │ recipe CRUD     │  │ pattern analysis   │  │
│  └──────────────┘  └─────────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────────┐
│          FastClick MCP (v2 Python / v3 Rust)                    │
│  scan_window_elements() → bind_to_window() → window_click()     │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. Структура даних

### 4.1 RawSession (L1)
```json
{
  "session_id": "sess_20260520_143022",
  "program": "Google Ads",
  "window_title": "Google Реклама",
  "goal": "додати мінус-слова до кампанії",
  "started_at": 1748000000,
  "finished_at": 1748000180,
  "success": true,
  "steps": [
    {
      "step": 1,
      "action": "click",
      "x": 40, "y": 348,
      "intent": "click Tools menu",
      "scan_before": "scan_results_step1.json",
      "scan_after": "scan_results_step2.json",
      "duration_ms": 350
    },
    {
      "step": 2,
      "action": "click",
      "x": 120, "y": 445,
      "intent": "click Keywords",
      ...
    }
  ],
  "errors": [],
  "total_steps": 8
}
```

### 4.2 Recipe (L2)
```json
{
  "recipe_id": "rec_google_ads_negative_keywords_v3",
  "program": "Google Ads",
  "goal": "додати мінус-слова",
  "goal_embedding": [0.12, -0.34, ...],  // 384-dim, all-MiniLM-L6-v2
  "confidence": 0.91,
  "usage_count": 14,
  "success_count": 13,
  "last_used": 1748000000,
  "steps": [
    {"action": "search_and_click", "query": "Інструменти", "fallback_coords": [40, 110]},
    {"action": "wait_element",     "query": "Ключові слова", "timeout_ms": 2000},
    {"action": "search_and_click", "query": "Ключові слова"},
    {"action": "search_and_click", "query": "Мінус-слова"},
    {"action": "search_and_click", "query": "+ Додати"},
    {"action": "type",             "text": "{INPUT:keywords}"},
    {"action": "search_and_click", "query": "Зберегти"}
  ],
  "created_from_sessions": ["sess_001", "sess_007", "sess_014"],
  "version": 3
}
```

### 4.3 WisdomRule (L3)
```json
{
  "rule_id": "wisdom_google_ads_save_button",
  "program": "Google Ads",
  "rule": "Кнопки збереження завжди у правому верхньому куті, колір синій (#1a73e8)",
  "confidence": 0.87,
  "evidence_sessions": 23,
  "applies_to": ["будь-яка форма редагування"]
}
```

---

## 5. Блоки реалізації

### M-1 — SessionRecorder (Python, 2-3 дні)

Обгортка над FastClick MCP що автоматично записує кожну дію.

```python
# backend/memory/session_recorder.py

class SessionRecorder:
    """Автоматично записує всі дії агента в сесію."""

    def __init__(self, program: str, goal: str):
        self.session_id = f"sess_{datetime.now():%Y%m%d_%H%M%S}"
        self.program = program
        self.goal = goal
        self.steps: list[dict] = []
        self._step_n = 0

    def record_action(self, action: str, **kwargs):
        """Викликати до кожної дії FastClick."""
        self._step_n += 1
        self.steps.append({
            "step": self._step_n,
            "action": action,
            "timestamp": time.time(),
            **kwargs
        })

    def record_scan(self, scan_result: dict, label: str = ""):
        """Зберегти результат OCR-скану як контекст кроку."""
        path = SESSIONS_DIR / self.session_id / f"scan_{self._step_n}_{label}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(scan_result, ensure_ascii=False, indent=2))
        if self.steps:
            self.steps[-1][f"scan_{label}"] = str(path)

    def finish(self, success: bool, error: str = ""):
        """Зберегти сесію. При success=True → передати в RecipeEngine."""
        session = {
            "session_id": self.session_id,
            "program": self.program,
            "goal": self.goal,
            "started_at": self.steps[0]["timestamp"] if self.steps else time.time(),
            "finished_at": time.time(),
            "success": success,
            "error": error,
            "steps": self.steps,
            "total_steps": len(self.steps)
        }
        path = SESSIONS_DIR / f"{self.session_id}.json"
        path.write_text(json.dumps(session, ensure_ascii=False, indent=2))

        if success:
            recipe_engine.ingest_session(session)

        return session
```

**Міграція v2 → M-1:** існуючі `step1.py...step27.py` + `scan_results_*.json` є першим набором сирих сесій. Конвертор перетворить їх у формат `RawSession` і запише в `SESSIONS_DIR`. Це дасть початковий рецепт для Google Ads вже з першого запуску.

---

### M-2 — RecipeEngine (Rust + PyO3, 1-1.5 тижні)

Серце системи — пошук і збереження рецептів.

```rust
// orbis-memory/src/recipe_engine.rs

use usearch::{Index, IndexOptions, MetricKind, ScalarKind};

pub struct RecipeEngine {
    index: Index,           // HNSW для векторного пошуку
    db: rusqlite::Connection,
}

impl RecipeEngine {
    /// Знайти рецепт за описом задачі (косинусна схожість)
    pub fn recall(&self, goal: &str, top_k: usize) -> Vec<RecipeMatch> {
        let embedding = embed(goal);  // all-MiniLM-L6-v2 через ort
        let results = self.index.search(&embedding, top_k).unwrap();

        results.keys.iter().zip(results.distances.iter())
            .filter(|(_, dist)| **dist < 0.4)  // поріг схожості
            .map(|(id, dist)| {
                let recipe = self.load_recipe(*id);
                RecipeMatch {
                    recipe,
                    confidence: 1.0 - dist,  // cosine → схожість
                }
            })
            .collect()
    }

    /// Зберегти нову сесію і оновити/створити рецепт
    pub fn ingest_session(&mut self, session: &RawSession) {
        // 1. Знайти існуючий рецепт для цього goal
        let matches = self.recall(&session.goal, 1);

        if let Some(m) = matches.first().filter(|m| m.confidence > 0.85) {
            // Оновити існуючий рецепт (merge кроків)
            self.update_recipe(&m.recipe.id, session);
        } else {
            // Створити новий рецепт з сесії
            let recipe = self.extract_recipe(session);
            self.save_recipe(&recipe);
        }
    }

    /// Витягти структурований рецепт з сирої сесії
    fn extract_recipe(&self, session: &RawSession) -> Recipe {
        // Конвертуємо кроки з абсолютних координат → search_and_click запити
        // якщо є текст поряд з координатами в scan_before → використовуємо його
        // інакше → fallback_coords
        todo!()
    }
}
```

**Python bindings через PyO3:**
```python
# Використання з Python/ORBIS:
from orbis_memory import RecipeEngine

engine = RecipeEngine("~/.orbis/memory.db")
result = engine.recall("додати мінус-слова в Google Ads")
# → RecipeMatch(confidence=0.91, recipe=Recipe(...))
```

---

### M-3 — RecipeExecutor (Python, 2-3 дні)

Виконує рецепт через FastClick MCP із верифікацією кожного кроку.

```python
# backend/memory/recipe_executor.py

class RecipeExecutor:
    """Виконує збережений рецепт. При помилці — записує нову сесію."""

    def __init__(self, mcp_client, recorder: SessionRecorder):
        self.mcp = mcp_client
        self.recorder = recorder

    async def execute(self, recipe: Recipe, inputs: dict = {}) -> ExecutionResult:
        for step in recipe.steps:
            action = step["action"]

            try:
                if action == "search_and_click":
                    query = step["query"]
                    result = await self.mcp.call_tool("search_and_click", {"query": query})

                    if result["status"] != "success":
                        # Елемент не знайдено текстовим пошуком
                        # → спробуємо fallback_coords якщо є
                        if "fallback_coords" in step:
                            x, y = step["fallback_coords"]
                            await self.mcp.call_tool("window_click", {"x": x, "y": y})
                        else:
                            # → SoM screenshot → AI vision fallback
                            return await self._ai_vision_fallback(step, recipe)

                elif action == "wait_element":
                    await self._wait_for_element(step["query"], step.get("timeout_ms", 3000))

                elif action == "type":
                    text = step["text"]
                    # Підстановка змінних: {INPUT:keywords} → inputs["keywords"]
                    for key, val in inputs.items():
                        text = text.replace(f"{{INPUT:{key}}}", val)
                    await self.mcp.call_tool("window_type", {"text": text})

                self.recorder.record_action(action, **step)

            except Exception as e:
                self.recorder.finish(success=False, error=str(e))
                return ExecutionResult(success=False, error=str(e), failed_at_step=step)

        self.recorder.finish(success=True)
        return ExecutionResult(success=True)

    async def _ai_vision_fallback(self, failed_step, recipe):
        """Якщо рецепт не спрацював → робимо SoM скріншот → питаємо LLM."""
        screenshot = await self.mcp.call_tool("get_annotated_map", {})
        # Передаємо в ORBIS Director: "рецепт не спрацював, ось екран, що робити?"
        return ExecutionResult(success=False, needs_vision_fallback=True,
                               screenshot=screenshot["image_base64"])
```

---

### M-4 — WisdomDistiller (Python + LLM, 4-5 днів)

Раз на тиждень аналізує сирі сесії і дистилює правила.

```python
# backend/memory/wisdom_distiller.py

class WisdomDistiller:
    """
    Cron задача: аналізує 50+ сесій → витягує патерни → зберігає WisdomRules.
    Запускається щонеділі або при накопиченні 100+ нових сесій.
    """

    async def distill(self, program: str):
        sessions = session_store.get_recent(program=program, limit=100, only_success=True)

        if len(sessions) < 20:
            return  # недостатньо даних

        # Формуємо контекст для LLM
        summary = self._summarize_sessions(sessions)

        prompt = f"""
        Проаналізуй {len(sessions)} успішних взаємодій з "{program}".
        Знайди стійкі патерни і правила навігації.

        Дані:
        {summary}

        Поверни JSON масив WisdomRule:
        [{{"rule": "...", "confidence": 0.0-1.0, "applies_to": [...]}}]

        Правила мають бути практичними, конкретними, з координатами або
        назвами елементів де це можливо.
        """

        response = await llm.complete(prompt)
        rules = json.loads(response)

        for rule in rules:
            wisdom_store.upsert(program=program, **rule)

    def _summarize_sessions(self, sessions: list[RawSession]) -> str:
        """Стискаємо сесії до читабельного зведення щоб не перевищити контекст LLM."""
        lines = []
        for s in sessions[:50]:  # перші 50 для контексту
            steps_summary = " → ".join(
                f"{st['action']}({st.get('query', st.get('intent', ''))})"
                for st in s["steps"]
            )
            lines.append(f"Goal: {s['goal']} | Steps: {steps_summary}")
        return "\n".join(lines)
```

---

### M-5 — ORBIS Director інтеграція (Python, 2 дні)

```python
# run_director.py — додати в _orchestrate()

async def _orchestrate(task: TaskState) -> str:
    # ... existing code ...

    # === НОВИЙ БЛОК: перевірка пам'яті перед плануванням ===
    memory_ctx = await _check_memory(task)

    if memory_ctx.has_recipe and memory_ctx.confidence > 0.88:
        # Є надійний рецепт → виконуємо без повного planning
        logger.info(f"Memory hit: recipe '{memory_ctx.recipe_id}' confidence={memory_ctx.confidence:.2f}")
        recorder = SessionRecorder(program=memory_ctx.program, goal=task.description)
        executor = RecipeExecutor(mcp_client, recorder)
        result = await executor.execute(memory_ctx.recipe, inputs=task.inputs or {})

        if result.success:
            return f"Виконано через рецепт '{memory_ctx.recipe_id}' за {result.duration_ms}мс"
        else:
            logger.warning(f"Recipe failed at step {result.failed_at_step}, falling back to standard planning")
            # Падаємо через до звичайного planning
    # === КІНЕЦЬ НОВОГО БЛОКУ ===

    # existing planning code...
    team = await _build_team(task, memory_ctx.hints)
    ...


async def _check_memory(task: TaskState) -> MemoryContext:
    """Шукає рецепти і дістає wisdom hints для задачі."""
    program = _detect_program(task.description)  # "Google Ads", "Chrome", etc.

    matches = recipe_engine.recall(task.description, top_k=3)
    wisdom = wisdom_store.get_hints(program=program, goal=task.description)

    return MemoryContext(
        program=program,
        has_recipe=bool(matches),
        recipe=matches[0].recipe if matches else None,
        confidence=matches[0].confidence if matches else 0.0,
        hints=wisdom
    )
```

---

## 6. Міграція існуючих даних v2 → TZ-3

Існуючі `step1.py...step27.py` та `scan_results_*.json` — це вже перша сесія. Конвертор:

```python
# scripts/migrate_v2_sessions.py

"""
Конвертує step*.py + scan_results_*.json з fastclick_rpa_v2
у формат RawSession для orbis-memory.
"""

import ast, json, re
from pathlib import Path

V2_DIR = Path("fastclick_rpa_v2")
OUT_DIR = Path("~/.orbis/sessions").expanduser()

def extract_click_from_step(py_file: Path) -> dict | None:
    """Парсить perform_background_click(x, y) з step*.py."""
    src = py_file.read_text(encoding="utf-8")
    m = re.search(r"perform_background_click\((\d+),\s*(\d+)\)", src)
    if not m:
        return None
    intent_m = re.search(r"print\(['\"](.+?)['\"]\)", src)
    return {
        "action": "click",
        "x": int(m.group(1)),
        "y": int(m.group(2)),
        "intent": intent_m.group(1) if intent_m else "",
    }

def migrate():
    steps = []
    step_files = sorted(V2_DIR.glob("step*.py"), key=lambda p: int(re.search(r'\d+', p.stem).group()))

    for i, sf in enumerate(step_files, start=1):
        step = extract_click_from_step(sf) or {"action": "unknown"}
        step["step"] = i

        # Прив'язуємо scan_results якщо є
        scan_file = V2_DIR / f"scan_results_step{i}.json"
        if not scan_file.exists():
            # шукаємо будь-який відповідний scan
            candidates = sorted(V2_DIR.glob(f"scan_results*step{i}*.json"))
            scan_file = candidates[0] if candidates else None

        if scan_file:
            step["scan_before"] = str(scan_file)

        steps.append(step)

    session = {
        "session_id": "sess_v2_migration_google_ads",
        "program": "Google Ads",
        "goal": "повне дослідження UI Google Ads — кампанії, мінус-слова, налаштування",
        "started_at": 1748000000,
        "finished_at": 1748003600,
        "success": True,
        "steps": steps,
        "total_steps": len(steps),
        "note": "Мігровано з fastclick_rpa_v2 step1-step27"
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "sess_v2_migration_google_ads.json"
    out_path.write_text(json.dumps(session, ensure_ascii=False, indent=2))
    print(f"Мігровано {len(steps)} кроків → {out_path}")

if __name__ == "__main__":
    migrate()
```

---

## 7. Технічний стек

### Rust (orbis-memory бінарник)
```toml
[dependencies]
pyo3     = { version = "0.21", features = ["extension-module"] }
ort      = "2.0"          # ONNX Runtime для all-MiniLM-L6-v2 (22MB)
usearch  = "2.0"          # HNSW index — швидший за hnswlib
rusqlite = { version = "0.31", features = ["bundled"] }
serde    = { version = "1", features = ["derive"] }
serde_json = "1"
anyhow   = "1"
```

### Python (обгортки та дистиляція)
```
requirements-memory.txt:
orbis-memory    # PyO3 бінарник (після cargo build)
```

### Модель ембедінгів
```
all-MiniLM-L6-v2 (ONNX формат)
Розмір: 22MB
Розмірність: 384
Швидкість: ~20мс/запит на CPU
Джерело: huggingface.co/sentence-transformers/all-MiniLM-L6-v2
```

---

## 8. Структура файлів

```
orbis-memory/                    ← Rust crate
├── Cargo.toml
├── src/
│   ├── lib.rs                   ← PyO3 entry point
│   ├── recipe_engine.rs         ← HNSW + recall + ingest
│   ├── session_store.rs         ← SQLite CRUD
│   ├── embedder.rs              ← ONNX / all-MiniLM-L6-v2
│   └── wisdom_store.rs          ← WisdomRule CRUD
│
backend/memory/                  ← Python layer
├── session_recorder.py          ← M-1
├── recipe_executor.py           ← M-3
├── wisdom_distiller.py          ← M-4
└── memory_client.py             ← API для Director

~/.orbis/memory/                 ← дані (не в репо)
├── memory.db                    ← SQLite: recipes + wisdom
├── hnsw.index                   ← HNSW бінарний індекс
└── sessions/                    ← L1 сирі сесії
    ├── sess_v2_migration_*.json ← мігровані дані v2
    └── sess_20260520_*.json     ← нові сесії
```

---

## 9. Оцінка трудомісткості

| Блок | Складність | Час |
|------|-----------|-----|
| M-1 SessionRecorder (Python) | ⭐⭐ | 2-3 дні |
| Міграція v2 → M-1 | ⭐ | 1 день |
| M-2 RecipeEngine (Rust+PyO3) | ⭐⭐⭐⭐ | 1-1.5 тижні |
| M-3 RecipeExecutor (Python) | ⭐⭐⭐ | 2-3 дні |
| M-4 WisdomDistiller (Python+LLM) | ⭐⭐⭐ | 4-5 днів |
| M-5 Director інтеграція | ⭐⭐ | 2 дні |
| **Разом** | | **~4 тижні** |

**Швидкий старт (без Rust):**
M-1 + M-3 + M-5 на чистому Python з `sqlite-vec` або `chromadb` замість Rust HNSW.
Трохи повільніше але працює вже за тиждень. Rust додається пізніше як оптимізація.

---

## 10. Порядок реалізації

```
Тиждень 1:
  ✓ migrate_v2_sessions.py → перетворити step1-27 у RawSession
  ✓ SessionRecorder (Python) → логування кожної нової дії
  ✓ Базовий RecipeStore (SQLite, без Rust, без векторів)
    → зберігати рецепти вручну для Google Ads

Тиждень 2:
  ✓ RecipeExecutor → виконання збережених рецептів
  ✓ Director інтеграція (M-5)
  ✓ Перевірка на реальному Google Ads
    → чи виконується рецепт надійно?

Тиждень 3:
  ✓ orbis-memory Rust crate (embedder + HNSW)
  ✓ Замінити SQLite пошук на векторний recall
  ✓ RecipeEngine.ingest_session() → авто-генерація рецептів

Тиждень 4:
  ✓ WisdomDistiller (LLM аналіз сесій)
  ✓ Wisdom hints в Director planning
  ✓ Тести на реальних задачах
```
