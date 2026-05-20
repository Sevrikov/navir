# ТЗ Рівень 3 — Content Profile Memory (Universal Visual Agent)
**Кодова назва:** `orbis-vision`
**Версія:** 2.0 (переписано з правильним фокусом)
**Статус:** Готово до розробки

---

## 1. Що будуємо

Система що **бачить будь-який екран** → **розуміє що там** → **запам'ятовує** → наступного разу розпізнає миттєво без повторного дорогого AI аналізу.

```
Джерела:                  Пайплайн:              Результат:

Win32 вікно ──────────┐
DXGI (OpenGL/DX) ─────┤   GPU preproc           Content Profile
Відео-стрім ───────────┤ → OCR (текст)    →  → {"type": "ANSYS_stress",
Камера робота ─────────┤   Vision AI           "elements": [...],
Скріншот файл ─────────┘   (локал/API)          "context": "von Mises..."}
                                                        ↓
                                               Memory Store
                                               (бачив → знаю)
```

---

## 2. Два AI пайплайни паралельно

### 2.1 OCR Pipeline (швидкий, текст)
```
Захват → GPU grayscale+threshold → Tesseract
→ [{text, x, y, conf}, ...]
→ Витягує: кнопки, підписи, значення, меню
→ Час: 150-300мс
```

### 2.2 Vision Pipeline (глибокий, розуміння)
```
Захват → resize до 1024px → Vision Model
→ {content_type, description, ui_structure, data_meaning}
→ Розуміє: "це постпроцесор ANSYS з картою напружень"
           "це LHC event display, треки мюонів"
           "це панель матеріалів SolidWorks"
→ Час: 50мс (локал) або 1-3с (API)
```

### 2.3 Злиття результатів
```python
profile = ContentProfile(
    # З OCR:
    text_elements = ocr_result,          # [{text, x, y, conf}]
    buttons       = filter_buttons(ocr), # кнопки та їх позиції

    # З Vision:
    content_type  = vision.type,         # "ANSYS_postprocessor"
    program       = vision.program,      # "ANSYS Mechanical 2024"
    data_context  = vision.context,      # "von Mises stress, max 347MPa"
    ui_panels     = vision.panels,       # ["toolbar", "model_tree", "results"]

    # Метадані:
    source        = "window:ANSYS",
    captured_at   = timestamp,
    embedding     = embed(vision.description),  # для пошуку схожих
)
```

---

## 3. Vision Model — вибір

Це найважливіше рішення архітектури. Три сценарії:

### Сценарій A: Тільки API (Claude / GPT-4V)
```
+ Найкраща якість розуміння (SolidWorks, наукові дані, LHC)
+ Нуль локальних ресурсів GPU для inference
- Потребує інтернет
- Дорого при великій кількості сканів
- Затримка 1-3 секунди

Коли: складний/новий контент що ніколи не бачили
```

### Сценарій B: Тільки локальна модель
```
Кандидати для AMD Radeon (Vulkan/DirectML):

Moondream2  (1.8B)  ~1.5GB VRAM   50мс/кадр   добре для UI
Qwen2-VL    (2B)    ~3GB VRAM     80мс/кадр   добре для тексту+UI
Florence-2  (0.2B)  ~0.5GB VRAM  20мс/кадр   спеціаліст по UI/документах
SmolVLM     (0.5B)  ~0.8GB VRAM  15мс/кадр   дуже швидко, для простих задач

+ Нема інтернету, нема затримки, нема вартості
- Слабше розуміє складні наукові дані (LHC, FEM)
- Потрібен VRAM (але на Radeon є)

Коли: відомий тип контенту (UI програм), швидке управління роботом
```

### Сценарій C: Гібрид (РЕКОМЕНДОВАНО)
```
Перший раз бачимо контент → API (Claude/GPT-4V)
                                      ↓
                              зберігаємо профіль
                                      ↓
Наступного разу → локальна модель перевіряє схожість
  → якщо confidence > 0.85 → використовуємо збережений профіль
  → якщо < 0.85 → API знову

Результат:
  Новий контент: API виклик (дорого, але рідко)
  Відомий контент: 15-80мс локально (безкоштовно, завжди)
  З часом: API виклики стають все рідшими
```

**Рішення:** Гібрид C. Починаємо з API для якості, накопичуємо профілі, переходимо на локальну для відомих типів.

---

## 4. Content Profile — схема даних

```python
@dataclass
class ContentProfile:
    # Ідентифікація
    profile_id:    str          # "prof_ansys_stress_v3"
    content_type:  str          # "CAE_postprocessor" | "CAD_modeling" | "math_package" | "web_ui" | "scientific_data" | "robot_view" | ...
    program:       str          # "ANSYS Mechanical" | "SolidWorks" | "COMSOL" | "Matlab" | ...
    version_hint:  str          # "2024 R1" (якщо видно)

    # Візуальний контекст
    data_context:  str          # "von Mises stress distribution, max=347MPa, step 15/20"
    ui_panels:     list[str]    # ["toolbar", "model_tree", "viewport", "properties"]
    active_panel:  str          # "Solution → Stress → Equivalent"

    # OCR елементи (з Tesseract)
    text_elements: list[dict]   # [{text, x, y, w, h, conf}]
    buttons:       list[dict]   # [{label, x, y, action_hint}]
    values:        list[dict]   # [{label, value, unit, x, y}]

    # Пам'ять
    embedding:     list[float]  # 384-dim для пошуку схожих
    seen_count:    int          # скільки разів бачили цей тип
    last_seen:     float
    confidence:    float        # наскільки впевнені в класифікації

    # Джерело
    source_type:   str          # "window" | "stream" | "camera" | "file"
    source_hint:   str          # "window:SolidWorks 2024" | "rtsp://robot/cam1"
```

### Приклади профілів

**SolidWorks:**
```json
{
  "content_type": "CAD_modeling",
  "program": "SolidWorks",
  "data_context": "Part modeling, active sketch on XY plane, 3 features in tree",
  "ui_panels": ["CommandManager", "FeatureManager", "Viewport", "PropertyManager"],
  "buttons": [
    {"label": "Extrude Boss", "x": 45,  "y": 62},
    {"label": "Sketch",       "x": 120, "y": 62},
    {"label": "Smart Dimension","x": 200,"y": 62}
  ]
}
```

**ANSYS Mechanical:**
```json
{
  "content_type": "CAE_postprocessor",
  "program": "ANSYS Mechanical",
  "data_context": "Static structural, von Mises stress, max=347.2 MPa at node 48291",
  "ui_panels": ["Outline", "Viewport_colored_mesh", "Details", "Graph"],
  "values": [
    {"label": "Maximum", "value": "347.2", "unit": "MPa"},
    {"label": "Minimum", "value": "0.023", "unit": "MPa"}
  ]
}
```

**LHC Event Display:**
```json
{
  "content_type": "scientific_data_particle",
  "program": "ATLAS Event Display",
  "data_context": "pp collision event, 4 muon tracks, 2 jets, MET=45GeV",
  "data_meaning": "candidate Z→μμ decay with additional hadronic activity",
  "ui_panels": ["event_view_transverse", "event_view_longitudinal", "legend"]
}
```

**Robot camera view:**
```json
{
  "content_type": "robot_camera",
  "program": "direct_feed",
  "data_context": "Industrial workspace, conveyor belt visible, 2 objects detected",
  "obstacles": [{"type": "box", "position": "left", "distance_est": "0.8m"}],
  "navigation_clear": "right_path"
}
```

---

## 5. Блоки реалізації

### V-1 — Universal Capture (Rust, 3-4 дні)

Розширення FastClick v3 — додаємо нові джерела.

```rust
// src/capture/mod.rs

pub enum CaptureSource {
    Window(HWND),                    // Win32 / DXGI — вже є
    VideoStream(String),             // rtsp:// або http:// стрім
    Camera(u32),                     // індекс камери (робот)
    File(PathBuf),                   // PNG/JPG файл
}

pub struct CaptureResult {
    pub pixels: Vec<u8>,             // BGRA
    pub width:  u32,
    pub height: u32,
    pub source: CaptureSource,
    pub timestamp: u64,
}

impl CaptureResult {
    pub fn to_png_base64(&self) -> String { ... }
    pub fn resize_to(&self, max_px: u32) -> CaptureResult { ... }  // для Vision API
}
```

```rust
// src/capture/stream.rs — відео-стрім (для робота)
// Використовуємо ffmpeg через subprocess або rustffmpeg
// Отримуємо кадр → повертаємо як CaptureResult

pub async fn capture_stream_frame(url: &str) -> anyhow::Result<CaptureResult> {
    // ffmpeg -i {url} -vframes 1 -f rawvideo pipe:1
    // або через OpenCV через subprocess Python
    todo!()
}
```

---

### V-2 — Content Classifier (Python, 1 тиждень)

Серце системи — визначає тип контенту і будує профіль.

```python
# backend/vision/content_classifier.py

class ContentClassifier:
    """
    Класифікує контент через гібридний підхід:
    1. Швидка перевірка по пам'яті (локальна модель)
    2. Якщо невідомо → API (Claude Vision / GPT-4V)
    """

    def __init__(self):
        self.local_model  = load_local_vision_model()  # Moondream2 або Florence-2
        self.profile_store = ProfileStore()

    async def classify(self, capture: CaptureResult) -> ContentProfile:
        # 1. Генеруємо ембедінг зображення (локально, швидко)
        img_embedding = self.local_model.embed_image(capture.to_png_bytes())

        # 2. Шукаємо схожий профіль в пам'яті
        match = self.profile_store.find_similar(img_embedding, threshold=0.85)

        if match and match.confidence > 0.85:
            # Відомий контент — оновлюємо OCR але не витрачаємо API
            ocr_data = run_ocr(capture)
            return match.update_ocr(ocr_data)

        # 3. Невідомий контент → глибокий аналіз через Vision
        profile = await self._deep_analyze(capture)
        self.profile_store.save(profile)
        return profile

    async def _deep_analyze(self, capture: CaptureResult) -> ContentProfile:
        """Повний аналіз через Vision API + OCR."""

        # OCR паралельно поки йде API запит
        ocr_task  = asyncio.create_task(run_ocr_async(capture))
        vision_task = asyncio.create_task(self._call_vision_api(capture))

        ocr_data, vision_data = await asyncio.gather(ocr_task, vision_task)

        return ContentProfile(
            content_type  = vision_data["type"],
            program       = vision_data["program"],
            data_context  = vision_data["context"],
            ui_panels     = vision_data["panels"],
            text_elements = ocr_data,
            buttons       = extract_buttons(ocr_data, vision_data),
            values        = extract_values(ocr_data, vision_data),
            embedding     = embed_text(vision_data["description"]),  # 384-dim
            confidence    = vision_data["confidence"],
            source_type   = capture.source.type_name(),
        )

    async def _call_vision_api(self, capture: CaptureResult) -> dict:
        """Claude Vision або GPT-4V — вибір через конфіг."""
        img_b64 = capture.resize_to(1024).to_png_base64()

        prompt = """Проаналізуй скріншот і поверни JSON:
{
  "type": "тип контенту (CAD_modeling | CAE_postprocessor | math_package | web_ui | scientific_data_particle | scientific_data_astro | robot_camera | desktop_ui | other)",
  "program": "назва програми якщо видно",
  "context": "що відбувається на екрані одним реченням",
  "panels": ["список видимих панелей/секцій UI"],
  "description": "детальний опис для векторного пошуку",
  "confidence": 0.0-1.0
}
Якщо це наукові дані — опиши що зображено (треки частинок, карта зірок, тощо).
Якщо це CAE/CAD — вкажи тип аналізу і видимі результати."""

        # Вибір провайдера через config
        if cfg.vision_provider == "claude":
            return await call_claude_vision(prompt, img_b64)
        elif cfg.vision_provider == "gpt4v":
            return await call_gpt4v(prompt, img_b64)
        else:
            return await call_local_vision(self.local_model, prompt, img_b64)
```

---

### V-3 — Profile Store (Rust + SQLite, 3-4 дні)

```rust
// orbis-vision/src/profile_store.rs

pub struct ProfileStore {
    db:    rusqlite::Connection,
    index: usearch::Index,  // HNSW для image embeddings
}

impl ProfileStore {
    /// Пошук за схожістю зображення
    pub fn find_similar(&self, embedding: &[f32], threshold: f32) -> Option<ProfileMatch> {
        let results = self.index.search(embedding, 5).unwrap();

        results.keys.iter().zip(results.distances.iter())
            .filter(|(_, dist)| 1.0 - **dist > threshold)
            .map(|(id, dist)| {
                let profile = self.load_profile(*id);
                ProfileMatch { profile, confidence: 1.0 - dist }
            })
            .next()  // найкращий збіг
    }

    /// Зберегти новий профіль
    pub fn save(&mut self, profile: &ContentProfile) -> u64 {
        let id = self.db.execute(
            "INSERT INTO profiles (content_type, program, data_context, json_data, seen_count)
             VALUES (?1, ?2, ?3, ?4, 1)",
            (profile.content_type, profile.program, profile.data_context,
             serde_json::to_string(profile).unwrap())
        ).unwrap();

        self.index.add(id, &profile.embedding).unwrap();
        id
    }

    /// Оновити статистику використання
    pub fn mark_seen(&mut self, profile_id: u64) {
        self.db.execute(
            "UPDATE profiles SET seen_count = seen_count + 1, last_seen = ?1 WHERE id = ?2",
            (unix_now(), profile_id)
        ).unwrap();
    }
}
```

**Schema SQLite:**
```sql
CREATE TABLE profiles (
    id           INTEGER PRIMARY KEY,
    content_type TEXT NOT NULL,
    program      TEXT,
    data_context TEXT,
    json_data    TEXT NOT NULL,  -- повний ContentProfile як JSON
    seen_count   INTEGER DEFAULT 1,
    created_at   REAL,
    last_seen    REAL
);

CREATE INDEX idx_content_type ON profiles(content_type);
CREATE INDEX idx_program ON profiles(program);
```

---

### V-4 — MCP Tools (оновлення FastClick, 2-3 дні)

Додаємо нові інструменти до існуючого MCP сервера.

```python
# local_rpa_mcp.py — нові інструменти

@mcp.tool()
async def analyze_window(source: str = "bound") -> dict:
    """
    Повний аналіз поточного вікна через Vision AI.
    Повертає ContentProfile: тип контенту, елементи, контекст.
    source: "bound" = поточне прив'язане вікно, або назва вікна
    """
    capture = capturer.get_frame(source)
    profile = await classifier.classify(capture)
    return profile.to_dict()

@mcp.tool()
async def get_annotated_map(highlight_type: str = "all") -> dict:
    """
    SoM карта: PNG з підсвіченими елементами + реєстр ID.
    highlight_type: "all" | "buttons" | "values" | "text"
    Повертає: {"image": base64_png, "elements": [{id, label, x, y, type}]}
    """
    capture = capturer.get_current_frame()
    profile = await classifier.classify(capture)
    som_map = renderer.render_som(capture, profile, highlight_type)
    return {
        "image": som_map.to_base64(),
        "elements": som_map.element_registry,
        "content_type": profile.content_type,
        "context": profile.data_context,
    }

@mcp.tool()
async def connect_stream(url: str) -> dict:
    """
    Підключитись до відео-стріму (робот, камера, RTSP).
    url: "rtsp://192.168.1.100/cam" або "http://robot/video"
    """
    result = await capturer.connect_stream(url)
    return {"status": "success", "stream_id": result.id, "resolution": result.res}

@mcp.tool()
async def analyze_frame_from_stream(stream_id: str) -> dict:
    """
    Взяти кадр зі стріму і проаналізувати.
    Для дистанційного управління роботом.
    """
    capture = await capturer.get_stream_frame(stream_id)
    profile = await classifier.classify(capture)
    return profile.to_dict()
```

---

### V-5 — SoM Renderer (Rust + wgpu, 3-4 дні)

GPU рендеринг анотованої карти елементів.

```rust
// src/registry/som.rs

pub struct SomMap {
    pub base_image:       Vec<u8>,         // оригінальний скріншот
    pub annotated_image:  Vec<u8>,         // з рамками та номерами
    pub element_registry: Vec<SomElement>,
}

#[derive(Serialize)]
pub struct SomElement {
    pub id:    u32,
    pub label: String,
    pub x: u32, pub y: u32, pub w: u32, pub h: u32,
    pub element_type: String,  // "button" | "text" | "value" | "chart" | "panel"
    pub color: [u8; 3],        // колір рамки по типу
}

impl SomRenderer {
    pub fn render(&self, capture: &CaptureResult, profile: &ContentProfile) -> SomMap {
        // Кольори по типу елементу:
        // buttons → зелений #00FF00
        // values  → жовтий  #FFFF00
        // text    → синій   #0088FF
        // panels  → червоний #FF4444

        // Рендеримо через wgpu overlay pipeline (вже є в v3)
        // Додаємо номери елементів для "click_element(7)"
    }
}
```

---

## 6. Сценарій: SolidWorks + ANSYS

Приклад повного циклу:

```
1. Агент отримує задачу: "Перевір максимальне напруження і збережи звіт"

2. analyze_window() →
   ContentProfile {
     type: "CAE_postprocessor",
     program: "ANSYS Mechanical",
     context: "von Mises stress, max=347.2 MPa",
     buttons: [{"label": "Report Preview", x:450, y:35}, ...]
   }

3. Агент читає context → вже знає відповідь: "max = 347.2 MPa"

4. Для звіту: search_and_click("Report Preview")
   → результат зберігається в профіль пам'яті

5. Наступного разу ANSYS з напруженнями →
   find_similar() повертає цей профіль з confidence=0.93
   → не витрачаємо API виклик
   → одразу знаємо структуру UI
```

---

## 7. Сценарій: Дистанційний робот

```
1. connect_stream("rtsp://robot-arm-1/cam")

2. loop:
   frame = analyze_frame_from_stream("stream_1")
   → {
       type: "robot_camera",
       obstacles: [{"type": "box", "pos": "left", "dist": "0.8m"}],
       navigation_clear: "center_right",
       gripper_status: "open"
     }

3. Агент приймає рішення → відправляє команду актуатору
   (через окремий MCP tool або WebSocket до контролера робота)

4. Профіль "robot_camera + box_obstacle_left" зберігається
   → наступного разу розпізнається локально за 50мс
   → без API виклику
```

---

## 8. Локальна Vision модель — рекомендація для AMD Radeon

Для AMD через **ONNX Runtime + DirectML**:

```python
# backend/vision/local_model.py

import onnxruntime as ort
from transformers import AutoProcessor

class LocalVisionModel:
    """
    Florence-2-base (231M параметрів) через ONNX+DirectML
    Спеціально натренована на документах і UI
    VRAM: ~500MB, Час: 20-40мс/кадр на Radeon
    """

    def __init__(self, model_path: str):
        providers = ["DmlExecutionProvider", "CPUExecutionProvider"]
        self.session   = ort.InferenceSession(model_path, providers=providers)
        self.processor = AutoProcessor.from_pretrained("microsoft/Florence-2-base")

    def embed_image(self, image_bytes: bytes) -> list[float]:
        """Швидкий ембедінг для пошуку схожих (384-dim)."""
        ...

    def classify_quick(self, image_bytes: bytes) -> dict:
        """Швидка класифікація відомих типів контенту."""
        inputs = self.processor(images=image_bytes, text="<CAPTION>", return_tensors="pt")
        outputs = self.session.run(None, dict(inputs))
        return parse_florence_output(outputs)
```

**Порівняння моделей для цього проекту:**

| Модель | VRAM | Час | Сильна сторона |
|--------|------|-----|----------------|
| Florence-2 (231M) | 0.5GB | 20мс | UI, документи, кнопки |
| Moondream2 (1.8B) | 1.5GB | 50мс | Загальне розуміння |
| Qwen2-VL (2B) | 3GB | 80мс | Текст + UI |
| SmolVLM (500M) | 0.8GB | 15мс | Дуже швидко, прості задачі |

**Рекомендація:** Florence-2 для швидкого UI/документів + API для складних наукових даних (LHC, FEM результати).

---

## 9. Оцінка трудомісткості

| Блок | Складність | Час |
|------|-----------|-----|
| V-1 Universal Capture (Rust) | ⭐⭐⭐ | 3-4 дні |
| V-2 Content Classifier (Python) | ⭐⭐⭐⭐ | 1 тиждень |
| V-3 Profile Store (Rust) | ⭐⭐⭐ | 3-4 дні |
| V-4 MCP Tools (Python) | ⭐⭐ | 2-3 дні |
| V-5 SoM Renderer (Rust+wgpu) | ⭐⭐⭐ | 3-4 дні |
| Florence-2 ONNX інтеграція | ⭐⭐⭐ | 3-4 дні |
| **Разом** | | **~5 тижнів** |

**Мінімальний робочий варіант (2 тижні):**
V-1 (тільки Window) + V-2 (тільки API, без локальної моделі) + V-4 (базові tools)
→ вже аналізує SolidWorks/ANSYS, будує профілі, запам'ятовує

---

## 10. Порядок реалізації

```
Тиждень 1: Основа
  ✓ V-1: Window + File capture (без стріму)
  ✓ V-2: classify через Claude Vision API (без локальної моделі)
  ✓ V-3: Profile Store SQLite (без HNSW поки)
  ✓ Тест: аналізуємо реальний SolidWorks і ANSYS екран

Тиждень 2: MCP інтеграція
  ✓ V-4: analyze_window() і get_annotated_map() в MCP
  ✓ Тест: Claude Desktop бачить SolidWorks, розуміє контент
  ✓ V-5: базовий SoM renderer (рамки без wgpu спочатку)

Тиждень 3: Пам'ять
  ✓ HNSW індекс в Profile Store
  ✓ find_similar() → якщо знайшли → не витрачаємо API
  ✓ Статистика: скільки API викликів зекономлено

Тиждень 4: Локальна модель
  ✓ Florence-2 ONNX + DirectML на Radeon
  ✓ Замінюємо API для відомих типів контенту
  ✓ GPU wgpu SoM renderer

Тиждень 5: Відео-стрім
  ✓ V-1 stream capture (ffmpeg subprocess)
  ✓ connect_stream() і analyze_frame_from_stream() в MCP
  ✓ Тест на реальному сценарії камери
```
