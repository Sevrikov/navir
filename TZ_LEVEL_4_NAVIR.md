# ТЗ Рівень 4 — NAVIR
## Autonomous Digital Operational Environment
**Кодова назва:** `navir`
**Версія:** 1.0
**Статус:** Архітектурне ТЗ

---

## 0. Суть

TZ-1, TZ-2, TZ-3 — це органи.
NAVIR — це жива сутність що ними керує.

```
НАВІР = TZ-4 (мета-шар)
  │
  ├── ORBIS (TZ-1 + TZ-2) — оркестрація агентів, веб-платформи
  ├── udesktop-mcp / FastClick (v3, Rust) — очі та руки в будь-якій програмі
  ├── Content Profile Memory (TZ-3) — розуміння будь-якого екрану
  └── Browser Extension — веб-інтерфейси без API
```

NAVIR не є:
- chatbot
- automation script
- AI wrapper

NAVIR є:
> автономне цифрове операційне середовище що набуває будь-якої форми заради досягнення мети

---

## 1. Головна петля — Self-Acceleration

```
Ціль надходить
        ↓
   Skill Check ──── є рецепт? ──→ виконати через відому траєкторію
        │                                      ↓
       немає                           Verification
        ↓                                      ↓
  NAVIR Stalker                        Memory Update
  знаходить спосіб                             ↓
        ↓                           СИСТЕМА СТАЛА РОЗУМНІШОЮ
  інтегрує в Skill Library
        ↓
  виконує ціль
        ↓
  Verification
        ↓
  SEMS оновлюється
        ↓
  наступна схожа ціль — вирішується швидше
```

Кожне завдання робить NAVIR здатнішим до наступного.
Це і є метаморфоза — система перетворює кожен досвід на нову здатність.

---

## 2. Архітектура: 8 шарів

```
┌─────────────────────────────────────────────────────────────────┐
│  L8: Goal Interface — приймає ціль користувача                  │
├─────────────────────────────────────────────────────────────────┤
│  L7: Orchestrator — декомпозиція, task graph, routing           │
├─────────────────────────────────────────────────────────────────┤
│  L6: Permission Gate — рівні доступу 0-4, sandbox              │
├─────────────────────────────────────────────────────────────────┤
│  L5: Subagent Swarm — Scout, Engineer, Operator, Verifier...    │
├─────────────────────────────────────────────────────────────────┤
│  L4: Skill Library — {program, task} → [кроки до виконання]    │
├─────────────────────────────────────────────────────────────────┤
│  L3: SEMS — Self-Evolving Memory System (граф знань)            │
├─────────────────────────────────────────────────────────────────┤
│  L2: Content Vision (TZ-3) — розуміє будь-який екран           │
├─────────────────────────────────────────────────────────────────┤
│  L1: Execution (ORBIS + udesktop-mcp + Extension)              │
│      браузер / вікна / API / термінал / камера робота          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Компоненти TZ-4

### N-0 — Goal Processing Engine (Python, 1 тиждень)

Приймає довільну ціль, перетворює на виконуваний Task Graph.

```python
@dataclass
class NavirGoal:
    raw_text:    str
    goal_type:   str          # "research" | "gui_task" | "code" | "data" | "robot"
    inputs:      dict
    constraints: list[str]    # "не публікувати без підтвердження"
    forbidden:   list[str]    # "не видаляти файли"
    success_def: list[str]    # критерії "готово"
    risk_level:  int          # 0-4
    timeout_min: int

@dataclass
class TaskNode:
    id:           str
    goal:         str
    inputs:       list[str]   # id залежностей
    outputs:      list[str]   # артефакти що виробляє
    allowed_tools: list[str]
    forbidden_tools: list[str]
    success_criteria: list[str]
    rollback:     str
    assigned_to:  str | None  # subagent role

class GoalProcessor:
    async def process(self, raw_goal: str) -> TaskGraph:
        # 1. Clarification pass: що є результатом, що не чіпати
        # 2. Skill check: є рецепт? → TaskGraph з одним вузлом
        # 3. Decomposition: великі цілі → дерево TaskNode
        # 4. Risk assessment: визначити permission level
        # 5. Assumption Mode якщо щось неясно (не гадати, записати допущення)
        ...
```

**Правило Assumption Mode:**
Якщо ціль неясна — не гадати, а явно записати допущення і обрати безпечний шлях.
Необоротні дії — тільки після підтвердження.

---

### N-1 — NAVIR Stalker (Python + Browser, 1.5 тижні)

Автономний технологічний розвідник. Знаходить, розбирає, каталогізує.

```python
class NavirStalker:
    """
    Роль: Scout + Mechanic + Forger + Archivist + Judge + Cartographer
    Запускається коли:
      - Skill Library не знає як виконати задачу
      - явний запит "знайди технологію для X"
      - щотижневий scheduled scan
    """

    async def hunt(self, topic: str) -> list[Artifact]:
        # Scout: знайти 20 кандидатів
        candidates = await self.scout(topic, sources=[
            "github", "arxiv", "mcp_registry", "npm", "pypi", "hn"
        ])

        # Judge: відфільтрувати мусор
        candidates = [c for c in candidates if not self._is_trash(c)]

        # Mechanic: розібрати кожен
        artifacts = []
        for c in candidates[:10]:
            artifact = await self.mechanic(c.url)
            artifact.score = self._score(artifact)
            artifacts.append(artifact)

        # Archivist: зберегти в колекцію
        self.archive.save_all(artifacts)

        # Cartographer: оновити карту екосистеми
        self.ecosystem_map.update(topic, artifacts)

        return artifacts

    def _is_trash(self, candidate) -> bool:
        """Антимусорний фільтр."""
        red_flags = [
            not candidate.has_code,
            not candidate.has_docs,
            not candidate.has_license,
            candidate.last_commit_days > 365,
            candidate.stars < 10 and not candidate.is_official,
            "AI-powered" in candidate.desc and not candidate.has_mechanism,
        ]
        return sum(red_flags) >= 3

    def _score(self, artifact) -> ArtifactScore:
        return ArtifactScore(
            leverage    = self._rate_leverage(artifact),    # 0-10
            maturity    = self._rate_maturity(artifact),    # 0-10
            integration = self._rate_integration(artifact), # 1-10 (1=легко)
            risk        = self._rate_risk(artifact),        # 1-10
            navir_value = self._rate_navir_fit(artifact),   # 0-10
        )
```

**Колекція артефактів:**
```
~/.navir/artifacts/
  /mcp/
  /computer-use/
  /browser-automation/
  /orchestration/
  /memory/
  /skills/
  /verification/
  /desktop-runtime/
  /graveyard/       ← мусор з поясненням чому
  /maps/            ← Cartographer мапи екосистем
  /reports/         ← щоденні звіти
```

---

### N-2 — Skill Library (Python + Rust, 1 тиждень)

Бібліотека навичок роботи з кожною програмою. Skill Tree для кожного застосунку.

```python
@dataclass
class Skill:
    skill_id:   str           # "solidworks_export_step"
    program:    str           # "SolidWorks"
    task:       str           # "Експортувати деталь у STEP формат"
    domain:     str           # "CAD" | "CAE" | "math" | "browser" | ...
    steps: list[SkillStep]
    inputs:     list[str]     # що треба на вході
    outputs:    list[str]     # що отримаємо
    tools_required: list[str] # "udesktop-mcp", "window:SolidWorks"
    verification:   list[str] # як перевірити успіх
    known_failures: list[str] # типові помилки
    confidence: float         # наскільки надійний скіл
    usage_count: int
    last_success: float

@dataclass
class SkillStep:
    action:   str             # "search_and_click" | "type" | "wait" | "verify"
    target:   str             # "File → Export → STEP" або "{INPUT:filename}"
    fallback: str | None      # якщо не знайшло
    verify:   str | None      # як перевірити що крок спрацював

# Приклади скілів:

SKILL_SOLIDWORKS_EXPORT = Skill(
    skill_id="solidworks_export_step",
    program="SolidWorks",
    task="Експортувати деталь у STEP AP214",
    steps=[
        SkillStep("search_and_click", "File"),
        SkillStep("wait_element",     "Save As"),
        SkillStep("search_and_click", "Save As"),
        SkillStep("select_format",    "STEP AP214 (*.step)"),
        SkillStep("type",             "{INPUT:filename}"),
        SkillStep("search_and_click", "Save"),
        SkillStep("verify_file",      "{INPUT:filename}.step"),
    ],
    verification=["файл {filename}.step існує", "розмір > 0"],
)

SKILL_ANSYS_READ_MAX_STRESS = Skill(
    skill_id="ansys_read_max_stress",
    program="ANSYS Mechanical",
    task="Зчитати максимальне напруження von Mises",
    steps=[
        SkillStep("analyze_window",   "content_type=CAE_postprocessor"),
        SkillStep("extract_value",    "Maximum.*MPa"),  # regex з OCR
        SkillStep("verify_value",     "is_numeric"),
    ],
    outputs=["max_stress_mpa: float"],
)
```

**Skill Library розширюється трьома способами:**
1. Ручне додавання (NAVIR Stalker знайшов workflow)
2. З Content Profile Memory (TZ-3 записала успішну сесію)
3. NAVIR вчиться спостерігаючи за користувачем (майбутнє)

---

### N-3 — SEMS (Self-Evolving Memory System, Rust + Python, 2 тижні)

Пам'ять що самоорганізується. Граф знань з динамічною топологією.

```
Замість статичного вектор-сховища:

Вузол = концепт / факт / патерн / скіл / артефакт
Ребро = зв'язок (is_part_of, enables, conflicts_with, learned_from, ...)
Вага  = confidence × relevance × recency
```

```rust
// navir-memory/src/sems.rs

pub struct MemoryNode {
    pub id:          u64,
    pub content:     String,
    pub node_type:   NodeType,      // Fact | Skill | Pattern | Artifact | Error
    pub embedding:   Vec<f32>,      // 384-dim
    pub confidence:  f32,
    pub created_at:  u64,
    pub expires_at:  Option<u64>,   // пам'ять зі строком придатності
    pub source:      String,        // звідки взято
    pub verified:    bool,
    pub access_count: u32,
}

pub enum NodeType {
    Fact,           // що відомо
    Skill,          // як робити
    Pattern,        // повторюваний патерн
    Artifact,       // знайдений артефакт
    Error,          // відома помилка
    Preference,     // уподобання користувача
    Forbidden,      // що не можна робити
}

pub struct MemoryEdge {
    pub from:   u64,
    pub to:     u64,
    pub rel:    EdgeType,
    pub weight: f32,        // динамічно оновлюється
}

pub enum EdgeType {
    IsPartOf,
    Enables,
    ConflictsWith,
    LearnedFrom,
    Requires,
    Supersedes,     // новіше знання замінює старе
    ValidatedBy,
}

pub struct SEMS {
    nodes: HashMap<u64, MemoryNode>,
    edges: Vec<MemoryEdge>,
    index: usearch::Index,  // HNSW для швидкого пошуку
    db:    rusqlite::Connection,
}

impl SEMS {
    /// Додати нове знання і автоматично зв'язати з існуючим
    pub fn learn(&mut self, node: MemoryNode) -> u64 {
        // 1. Знайти схожі вузли (cosine similarity > 0.8)
        let similar = self.find_similar(&node.embedding, 5);

        // 2. Перевірити чи не суперечить існуючому
        for s in &similar {
            if self.conflicts_with(&node, s) {
                // Записати конфлікт, знизити confidence старого
                self.add_edge(node.id, s.id, EdgeType::ConflictsWith, 1.0);
                self.decay_confidence(s.id, 0.8);
            }
        }

        // 3. Зберегти і проіндексувати
        let id = self.save_node(node);

        // 4. Автоматично побудувати ребра
        self.build_edges(id, &similar);

        id
    }

    /// Отримати контекст для задачі — найрелевантніші вузли
    pub fn recall(&self, query: &str, context_size: usize) -> Vec<MemoryNode> {
        let embedding = embed(query);
        let candidates = self.find_similar(&embedding, context_size * 3);

        // Зважений ранкінг: similarity × confidence × recency_score
        let mut ranked: Vec<_> = candidates.iter().map(|(node, sim)| {
            let recency = self.recency_score(node.created_at);
            let score = sim * node.confidence * recency;
            (node, score)
        }).collect();

        ranked.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap());
        ranked.into_iter().take(context_size).map(|(n, _)| n.clone()).collect()
    }

    /// Самоочищення: видалити застарілу або суперечливу пам'ять
    pub fn hygiene_pass(&mut self) {
        let now = unix_now();

        for node in self.nodes.values_mut() {
            // Видалити прострочену пам'ять
            if let Some(exp) = node.expires_at {
                if now > exp { self.mark_expired(node.id); }
            }

            // Знизити confidence у вузлів що давно не використовувались
            if node.access_count == 0 && now - node.created_at > 30 * 86400 {
                node.confidence *= 0.9;
            }

            // Видалити якщо confidence < 0.1
            if node.confidence < 0.1 { self.mark_for_deletion(node.id); }
        }
    }
}
```

**6 типів пам'яті** (з Deadlock Avoidance Protocol):
```
Episodic   — що відбувалось (сесії, події)
Semantic   — що означає (факти, концепти)
Procedural — як робити (навички, рецепти)
Preference — що подобається користувачу
Project    — стан поточних проектів
Forbidden  — що не можна робити
```

**Правило:** кожна пам'ять має `confidence` + `source` + `expires_at`.
Пам'ять без строку придатності стає отрутою.

---

### N-4 — Verification Engine (Python, 4-5 днів)

Кожна дія повинна залишити машинно-перевірюваний слід.

```python
class VerificationEngine:
    """
    Правило: немає сліду — немає дії.
    NAVIR не має права вірити собі. NAVIR зобов'язаний доказувати результат.
    """

    VERIFIERS = {
        "file_created":    lambda p: Path(p).exists() and Path(p).stat().st_size > 0,
        "file_changed":    lambda p, h: hashlib.md5(Path(p).read_bytes()).hexdigest() != h,
        "test_passed":     lambda cmd: subprocess.run(cmd, capture_output=True).returncode == 0,
        "http_200":        lambda url: requests.head(url, timeout=5).status_code == 200,
        "db_record":       lambda q: bool(db.execute(q).fetchone()),
        "screenshot_match": lambda template: vision_check(get_screenshot(), template),
        "element_visible": lambda query: bool(mcp.find_element(query)),
        "value_extracted": lambda val: val is not None and str(val).strip() != "",
    }

    async def verify_step(self, step: TaskNode, result: dict) -> VerificationResult:
        failures = []
        for criterion in step.success_criteria:
            verifier_fn = self._parse_criterion(criterion)
            if not await verifier_fn(result):
                failures.append(criterion)

        if failures:
            return VerificationResult(
                success=False,
                failures=failures,
                evidence=await self._collect_evidence(),  # screenshot + DOM snapshot
            )

        return VerificationResult(success=True, evidence=result)

    async def _collect_evidence(self) -> dict:
        """При помилці — зібрати докази для діагностики."""
        return {
            "screenshot":   await mcp.get_screenshot(),
            "dom_snapshot": await mcp.get_ui_tree(),
            "timestamp":    time.time(),
        }
```

**Error Taxonomy** (з Deadlock Avoidance):
```
PLAN_ERROR       — неправильна декомпозиція
TOOL_ERROR       — інструмент не спрацював
GUI_ERROR        — елемент не знайдено / зміщено
MODEL_ERROR      — LLM повернув неправильний результат
PERMISSION_ERROR — недостатньо прав
CONTEXT_ERROR    — контекст переповнений
MEMORY_ERROR     — суперечлива або застаріла пам'ять
VERIFICATION_ERROR — результат не підтверджено
NETWORK_ERROR    — мережева помилка
UNKNOWN
```

**Retry Policy:**
```
Спроба N провалилась
        ↓
Класифікувати помилку
        ↓
Згенерувати нову гіпотезу (змінити ОДНУ змінну)
        ↓
Retry
        ↓
Максимум: 3 retry × 2 альтернативні методи → потім escalate
```

Повтор без нової гіпотези — це не retry, це тупик.

---

### N-5 — Permission Gate (Rust, 3 дні)

П'ять рівнів доступу. Кожна дія класифікується перед виконанням.

```rust
// navir-core/src/permissions.rs

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum PermissionLevel {
    L0ReadOnly      = 0,  // читати, шукати, аналізувати
    L1SafeWrite     = 1,  // створювати файли в робочій папці
    L2ControlledExec= 2,  // запускати тести, sandbox команди
    L3ExternalAction= 3,  // публікувати, завантажувати (потрібен preview)
    L4HighRisk      = 4,  // видалення, платежі, production — ручне підтвердження
}

pub struct PermissionPolicy {
    pub tool:         String,
    pub level:        PermissionLevel,
    pub requires_sandbox: bool,
    pub requires_log: bool,
    pub rollback:     Option<String>,
}

// Реєстр дозволів
static TOOL_PERMISSIONS: &[PermissionPolicy] = &[
    PermissionPolicy { tool: "web_search",       level: L0ReadOnly,       .. },
    PermissionPolicy { tool: "analyze_window",   level: L0ReadOnly,       .. },
    PermissionPolicy { tool: "file_write_draft", level: L1SafeWrite,      .. },
    PermissionPolicy { tool: "shell_run_test",   level: L2ControlledExec, .. },
    PermissionPolicy { tool: "browser_submit",   level: L3ExternalAction, requires_preview: true },
    PermissionPolicy { tool: "file_delete",      level: L4HighRisk,       requires_human: true },
    PermissionPolicy { tool: "payment_execute",  level: L4HighRisk,       requires_human: true },
];

pub struct PermissionGate;

impl PermissionGate {
    pub fn check(&self, tool: &str, current_level: PermissionLevel) -> PermissionDecision {
        let policy = TOOL_PERMISSIONS.iter().find(|p| p.tool == tool)
            .expect("Unknown tool — register it first");

        if current_level < policy.level {
            return PermissionDecision::Denied {
                reason: format!("Tool '{}' requires L{}, current L{}",
                    tool, policy.level as u8, current_level as u8),
            };
        }

        if policy.requires_human {
            return PermissionDecision::RequiresHumanApproval {
                action: tool.to_string(),
            };
        }

        PermissionDecision::Allowed { sandbox: policy.requires_sandbox }
    }
}
```

---

### N-6 — Subagent Swarm (Python + ORBIS Director, 1 тиждень)

Ролі субагентів (з NAVIR Stalker Protocol):

```python
SUBAGENT_ROLES = {
    "Scout":      "знайти 20 кандидатів по темі, тільки розвідка",
    "Mechanic":   "розібрати проект до архітектурного рівня",
    "Forger":     "створити адаптер/wrapper для знайденого",
    "Archivist":  "каталогізувати в картку артефакту",
    "Judge":      "відбракувати: TAKE / WATCH / GRAVEYARD",
    "Cartographer":"побудувати карту екосистеми",
    "Engineer":   "написати код, тести, інтеграцію",
    "Operator":   "виконати GUI/браузерну задачу",
    "Verifier":   "перевірити результат, зібрати докази",
    "Planner":    "побудувати task graph",
}

class SubagentSwarm:
    """
    Правила рою:
    - кожен агент має одну роль, не суміщає
    - тільки Planner змінює план
    - Operator не має доступу до production без L3
    - всі результати через Verifier
    - Orchestrator є арбітром при суперечностях
    """

    async def spawn(self, role: str, task: TaskNode) -> SubagentResult:
        policy = ROLE_POLICIES[role]

        agent = await orbis.create_agent(
            role=role,
            instructions=SUBAGENT_ROLES[role],
            allowed_tools=policy.tools,
            permission_level=policy.permission_level,
            timeout=policy.timeout,
        )

        result = await agent.execute(task)

        # Верифікація обов'язкова для будь-якої дії
        if policy.requires_verification:
            verification = await self.verifier.verify_step(task, result)
            if not verification.success:
                return await self._handle_failure(task, result, verification)

        return result
```

**Правило:** субагент не змінює стратегію. Він виконує призначену роль.

---

### N-7 — Control Room (React + ORBIS UI, 4-5 днів)

Показує що NAVIR робить прямо зараз.

```typescript
// Режими:
type NavirMode = 
  | "autopilot"   // виконує все в дозволеному scope
  | "copilot"     // підтверджує ключові кроки
  | "observe"     // тільки дивиться і пропонує
  | "replay"      // показує що зробив

// Timeline view:
interface TimelineEvent {
  timestamp: number
  type: "goal" | "plan" | "action" | "verify" | "error" | "memory"
  description: string
  artifact?: string      // посилання на файл/скріншот
  permission_level: 0|1|2|3|4
}

// Приклад Timeline:
// 12:01 🎯 Goal received: "Перевір максимальне напруження і збережи звіт"
// 12:02 📋 Plan: 3 tasks [read_stress, generate_report, save_file]
// 12:03 👁 analyze_window → ANSYS Mechanical, von Mises stress
// 12:03 ✅ Value extracted: max=347.2 MPa
// 12:04 🔧 Engineer: generating report draft
// 12:05 📄 File created: stress_report_2026-05-20.pdf (L1)
// 12:05 ✅ Verification: file exists, size=284KB
// 12:06 💾 Memory updated: skill "ansys_read_max_stress" confidence +0.05
```

---

## 4. Порядок реалізації

```
PHASE 1 (вже є — TZ-1/TZ-2):
  ✅ ORBIS: багатоагентний оркестратор
  ✅ Browser Extension: веб-платформи
  ✅ FastClick v3: desktop GUI

PHASE 2 (TZ-3, ~5 тижнів):
  → Content Profile Memory
  → analyze_window, get_annotated_map
  → Florence-2 локальна модель

PHASE 3 — N-2 Skill Library (2 тижні):
  → базова бібліотека скілів для SolidWorks, ANSYS, Google Ads
  → мігрувати step1-27 як перший скіл
  → Skill executor через FastClick MCP

PHASE 4 — N-1 NAVIR Stalker (2 тижні):
  → Scout + Judge + Archivist
  → GitHub search workflow
  → Artifact collection
  → Technology карти

PHASE 5 — N-0 Goal Processing + N-4 Verification (2 тижні):
  → Task Graph
  → Error taxonomy
  → Retry policy
  → Evidence collection

PHASE 6 — N-3 SEMS (2 тижні):
  → Rust граф пам'яті
  → Hygiene pass
  → Інтеграція з Director

PHASE 7 — N-5 Permission Gate + N-6 Swarm (2 тижні):
  → 5 рівнів доступу
  → Повні ролі субагентів
  → Arbiter

PHASE 8 — N-7 Control Room (1 тиждень):
  → Timeline view
  → Режими autopilot/copilot/observe
  → Artifact browser
```

**Загальна оцінка:** 3-4 місяці до NAVIR Phase 6 (Controlled Autonomy).

---

## 5. Self-Acceleration Benchmark

NAVIR "починає жити" коли:

```
Week 1:  вирішує знайому задачу за 3с замість 45с (Skill Library)
Month 1: сам знаходить нові інструменти і пропонує інтеграції (Stalker)
Month 2: пам'ятає помилки і не повторює їх (SEMS Forbidden Memory)
Month 3: нова задача типу "схожа на ту що вже вирішував"
         → NAVIR сам будує план на основі попереднього досвіду
Month 4: пропонує покращення власного workflow
         (тільки через benchmark + sandbox, не автоматично)
```

---

## 6. Головне правило NAVIR

З Deadlock Avoidance Protocol:

```
NAVIR не має права вірити собі.
NAVIR зобов'язаний доказувати результат.
```

Автономність не вмикається прапором.
Вона видається поступово:
- інструмент працює стабільно
- помилки класифіковані
- rollback є
- перевірки є
- benchmark пройдено
- користувач довіряє

```
Autonomy is earned by verification.
```

---

## 7. Чого НЕ робимо

З NAVIR Zero Phase:
```
❌ GUI automation першим — хрупко
❌ Full autonomy відразу — небезпечно
❌ Self-modifying core без sandbox — катастрофа
❌ Universal agent з самого початку — архітектурна пастка
❌ Swarm без orchestrator — цифровий базар
❌ Пам'ять без hygiene — система навчиться сміттю
❌ GUI кліки по координатах — піксельне болото
❌ "Потім додамо безпеку" — ніколи
```

Спочатку вертикаль.
Потім платформа.

---

## 8. Фінальна формула

```
OBSERVE → SALVAGE → ARCHIVE → INTEGRATE → EXPAND → OPTIMIZE → REPEAT
```

NAVIR не поглинає програми.
NAVIR поглинає здатності.

Кожна програма — майбутня рука.
Кожен скіл — новий орган.
Кожна помилка — новий захист.
Кожна сесія — крок до автономності.
