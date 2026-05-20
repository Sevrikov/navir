# FastClick Universal MCP Server — Универсальный план

**Цель:** MCP сервер для автоматизации любого Windows приложения.
SolidWorks, COMSOL, Google Ads, AutoCAD, Office, и всё что запускается на Windows.
Ядро — Rust. GPU — AMD Radeon (Vulkan/wgpu). Агент говорит: `click("Simulation > Run")` — сервер находит и кликает.

---

## Почему нельзя просто расширить v2

| Проблема | v2 подход | Реальность |
|----------|-----------|------------|
| SolidWorks 3D вьюпорт | PrintWindow | **Чёрный экран** — OpenGL не идёт через PrintWindow |
| COMSOL диалоги | PrintWindow + OCR | Java Swing = Java Access Bridge, не UIA |
| AutoCAD командная строка | PrintWindow + OCR | OpenGL/DirectX — тот же чёрный экран |
| SolidWorks модель | UI клики | **Есть COM API** — зачем кликать? |
| COMSOL симуляция | UI клики | **Есть Python `mph`** — намного надёжнее |

**Вывод:** Универсальный сервер должен пробовать стратегии от умной к простой, а не всегда OCR.

---

## 4-уровневая архитектура

```
┌─────────────────────────────────────────────────────────────────┐
│  LLM Агент                                                      │
│  click("Run Simulation")  /  solidworks_api("open_part", path)  │
└──────────────────────────┬──────────────────────────────────────┘
                           │ MCP stdio
┌──────────────────────────▼──────────────────────────────────────┐
│  Rust MCP Server (rmcp)   — универсальные + app-specific tools  │
│  App Profile Router: читает profiles/*.json, выбирает стратегию │
└──┬──────────┬──────────┬──────────────────┬─────────────────────┘
   │          │          │                  │
   ▼          ▼          ▼                  ▼
┌──────┐  ┌──────┐  ┌──────────┐  ┌────────────────────────┐
│Lvl 1 │  │Lvl 2 │  │  Lvl 3  │  │       Lvl 4            │
│Native│  │ UIA  │  │ Visual  │  │   AI Vision Fallback    │
│  API │  │ /JAB │  │ (DXGI + │  │   screenshot →          │
│      │  │      │  │  GPU +  │  │   LLM смотрит глазами   │
│COM   │  │Win32 │  │  OCR)   │  │                        │
│Python│  │WPF   │  │         │  │   Последний резерв     │
│субпрц│  │Qt    │  │ AMD     │  │                        │
│      │  │Java  │  │ Radeon  │  │                        │
└──────┘  └──────┘  └──────────┘  └────────────────────────┘
  быстро    быстро   медленно           очень медленно
  надёжно   надёжно  для сложных UI     для неизвестных UI
```

**Принцип выбора:** сервер пробует уровни в порядке 1→2→3→4, останавливается на первом успешном.

---

## Уровень 1 — Native API (COM / Python subprocess)

Самый мощный способ. Приложение само отдаёт свои данные и принимает команды — без скриншотов вообще.

### 1.1 SolidWorks COM API (Rust + IDispatch)

SolidWorks экспортирует `ISldWorks` через COM/OLE Automation.

```rust
// src/adapters/solidworks.rs
use windows::Win32::System::Com::*;
use windows::core::*;

pub struct SolidWorksApi {
    app: IDispatch,  // ISldWorks
}

impl SolidWorksApi {
    pub fn connect() -> anyhow::Result<Self> {
        unsafe {
            CoInitializeEx(None, COINIT_APARTMENTTHREADED)?;
            let progid = w!("SldWorks.Application");
            let clsid = CLSIDFromProgID(progid)?;
            let app: IDispatch = CoCreateInstance(&clsid, None, CLSCTX_LOCAL_SERVER)?;
            Ok(Self { app })
        }
    }

    pub fn open_document(&self, path: &str) -> anyhow::Result<()> {
        // IDispatch::Invoke("OpenDoc6", path, ...)
        todo!()
    }

    pub fn run_macro(&self, macro_path: &str) -> anyhow::Result<()> {
        // IDispatch::Invoke("RunMacro2", ...)
        todo!()
    }

    pub fn get_active_document_name(&self) -> anyhow::Result<String> {
        todo!()
    }
}
```

**Что можно делать через COM без кликов:**
- Открыть/сохранить/закрыть деталь или сборку
- Изменить размеры, параметры
- Запустить симуляцию (SolidWorks Simulation API)
- Экспортировать (STL, STEP, PDF)
- Читать массы, объёмы, центры тяжести
- Управлять фичами Feature Manager

### 1.2 COMSOL через Python `mph` (subprocess)

COMSOL имеет Java API. `mph` — Python библиотека которая его оборачивает.
Rust запускает Python скрипт как subprocess, получает JSON.

```rust
// src/adapters/comsol.rs

pub struct ComsolBridge {
    python_path: PathBuf,
    bridge_script: PathBuf,
}

impl ComsolBridge {
    pub fn run_simulation(&self, model_path: &str) -> anyhow::Result<serde_json::Value> {
        let output = std::process::Command::new(&self.python_path)
            .arg(&self.bridge_script)
            .arg("run_simulation")
            .arg(model_path)
            .output()?;
        Ok(serde_json::from_slice(&output.stdout)?)
    }
}
```

```python
# adapters/comsol_bridge.py
import sys, json
import mph

def run_simulation(model_path):
    client = mph.start()
    model = client.load(model_path)
    model.solve()
    # Извлекаем результаты
    results = model.evaluate('es.normE', 'V/m')
    return {"status": "success", "data": results.tolist()}

if __name__ == "__main__":
    action = sys.argv[1]
    result = globals()[action](*sys.argv[2:])
    print(json.dumps(result))
```

**Что можно делать через mph без кликов:**
- Загружать `.mph` файлы
- Менять параметры симуляции
- Запускать расчёт
- Извлекать числовые результаты
- Экспортировать данные

---

## Уровень 2 — Windows UI Automation (UIA) + Java Access Bridge

Когда API нет или нужно кликнуть по UI — читаем дерево элементов из ОС. Без скриншотов и OCR.

### 2.1 UIA — для Win32/MFC/WPF/Qt приложений

**Работает для:** SolidWorks диалоги (MFC), AutoCAD, любые WPF/WinForms приложения, Qt 5.11+.

Rust crate: `uiautomation` (обёртка над `IUIAutomation` COM interface).

```rust
// src/uia_layer.rs
use uiautomation::{UIAutomation, UIElement, UITreeWalker};

pub struct UiaLayer {
    automation: UIAutomation,
}

impl UiaLayer {
    pub fn new() -> Self {
        Self { automation: UIAutomation::new().unwrap() }
    }

    /// Найти элемент по тексту, получить координаты центра
    pub fn find_by_text(&self, hwnd: isize, text: &str) -> Option<(i32, i32)> {
        let root = self.automation.element_from_handle(hwnd as _).ok()?;

        let condition = self.automation
            .create_property_condition(UIA_NamePropertyId, text)
            .ok()?;

        let element = root.find_first(TreeScope_Descendants, &condition).ok()?;
        let rect = element.get_bounding_rectangle().ok()?;

        Some((
            rect.left + (rect.right - rect.left) / 2,
            rect.top + (rect.bottom - rect.top) / 2,
        ))
    }

    /// Получить всё дерево элементов (для get_ui_tree tool)
    pub fn get_tree(&self, hwnd: isize) -> Vec<UiTreeNode> {
        // Обход дерева, возвращаем имена + координаты
        todo!()
    }

    /// Кликнуть через UIA InvokePattern (надёжнее чем PostMessage)
    pub fn invoke_element(&self, hwnd: isize, text: &str) -> bool {
        if let Some(element) = self.find_element_raw(hwnd, text) {
            if let Ok(pattern) = element.get_pattern::<IUIAutomationInvokePattern>() {
                pattern.Invoke().is_ok()
            } else { false }
        } else { false }
    }
}
```

**Преимущество над OCR:** UIA читает семантическое дерево — знает что это кнопка "Сохранить", а не просто пиксели с текстом. Работает в 0.1мс, не зависит от шрифта, масштаба, темы.

### 2.2 Java Access Bridge — для COMSOL и Java-приложений

Java Swing использует JAB (Java Access Bridge), а не UIA — это параллельная система доступности.

**Подход:** Python subprocess с `pywinauto` который поддерживает JAB.

```python
# adapters/jab_bridge.py
# Требует: pip install pywinauto
#          Java Access Bridge включён в JRE

from pywinauto import Application
import json, sys

def find_element(window_title, text):
    app = Application(backend='uia').connect(title_re=f".*{window_title}.*")
    # pywinauto автоматически использует JAB для Java приложений
    window = app.top_window()
    element = window.child_window(title=text, found_index=0)
    rect = element.rectangle()
    return {
        "x": (rect.left + rect.right) // 2,
        "y": (rect.top + rect.bottom) // 2
    }
```

**Когда включать JAB:** Панель управления → Центр специальных возможностей → Java Access Bridge.

---

## Уровень 3 — DXGI Visual Capture + GPU + OCR

**Самое важное изменение vs v2:** заменяем `PrintWindow` на **DXGI Desktop Duplication**.

### Почему PrintWindow не работает для SolidWorks/COMSOL

`PrintWindow` работает только для GDI-рендеринга. SolidWorks использует OpenGL, COMSOL — Java2D/OpenGL. Оба дают **чёрный экран** через PrintWindow.

**DXGI Desktop Duplication** читает финальный кадр из DWM (Desktop Window Manager) — он уже содержит скомпозированное изображение любого приложения, независимо от API рендеринга.

### 3.1 DXGI Capture в Rust

Rust crate: `windows-capture` (обёртка над DXGI Desktop Duplication API).

```toml
# Cargo.toml
windows-capture = "1"
```

```rust
// src/capture.rs

use windows_capture::{
    capture::GraphicsCaptureSession,
    frame::Frame,
    graphics_capture_api::InternalCaptureControl,
    monitor::Monitor,
    window::Window,
};

pub struct DxgiCapture;

impl DxgiCapture {
    /// Захват конкретного окна по HWND — работает для ЛЮБОГО рендерера
    pub async fn capture_window(hwnd: isize) -> anyhow::Result<(Vec<u8>, u32, u32)> {
        let window = Window::from_raw_hwnd(hwnd as _);

        // Windows Graphics Capture API (Win10 1803+)
        // Читает из DWM — работает с OpenGL, DirectX, Vulkan, Java
        let (frame, w, h) = window.capture_single_frame().await?;
        let bgra = frame.buffer()?.as_raw_buffer().to_vec();

        Ok((bgra, w, h))
    }

    /// Захват всего монитора (для apps без конкретного HWND)
    pub async fn capture_monitor(monitor_index: usize) -> anyhow::Result<(Vec<u8>, u32, u32)> {
        let monitor = Monitor::primary();
        let (frame, w, h) = monitor.capture_single_frame().await?;
        Ok((frame.buffer()?.as_raw_buffer().to_vec(), w, h))
    }
}
```

**Требования:** Windows 10 версия 1803+ (апрель 2018). На любом современном Windows это есть.

### 3.2 GPU Pipeline — без изменений

Тот же wgpu + WGSL шейдеры из основного плана (preprocess + motion_diff).
BGRA буфер из DXGI напрямую отправляется в GPU — zero-copy через `bytemuck`.

### 3.3 Регионы интереса (ROI) — критично для сложных приложений

SolidWorks, COMSOL имеют чёткое разделение UI на зоны. OCR всего экрана — waste.

```json
// profiles/solidworks.json
{
  "app_id": "solidworks",
  "window_title_pattern": "SOLIDWORKS",
  "capture": "dxgi",
  "regions": {
    "menu_bar":        {"y": 0,    "h": 25,  "strategy": "uia"},
    "toolbar":         {"y": 25,   "h": 80,  "strategy": "uia"},
    "feature_tree":    {"x": 0,    "w": 250, "strategy": "uia"},
    "property_manager":{"x": 0,    "w": 250, "strategy": "uia_ocr"},
    "viewport":        {"dynamic": true, "strategy": "ai_vision"},
    "status_bar":      {"bottom": true, "h": 25, "strategy": "ocr"}
  },
  "api": {
    "type": "com",
    "progid": "SldWorks.Application"
  }
}
```

```json
// profiles/comsol.json
{
  "app_id": "comsol",
  "window_title_pattern": "COMSOL Multiphysics",
  "capture": "dxgi",
  "regions": {
    "model_tree":    {"x": 0, "w": 280, "strategy": "jab"},
    "ribbon":        {"y": 0, "h": 120, "strategy": "jab"},
    "graphics":      {"dynamic": true,  "strategy": "ai_vision"},
    "settings_panel":{"dynamic": true,  "strategy": "jab_ocr"}
  },
  "api": {
    "type": "python_subprocess",
    "script": "adapters/comsol_bridge.py"
  }
}
```

---

## Уровень 4 — AI Vision Fallback

Когда всё остальное не нашло элемент — делаем скриншот нужного региона и возвращаем его агенту.

```rust
// MCP tool: screenshot_region
#[tool(description = "Take screenshot of a window region and return as base64 for visual analysis")]
async fn screenshot_region(&self, region: Option<RegionArgs>) -> Result<serde_json::Value> {
    let hwnd = self.dom.get_hwnd()?;
    let (bgra, w, h) = DxgiCapture::capture_window(hwnd).await?;
    // Кропаем регион если указан
    // Конвертируем в PNG base64
    // Агент видит картинку и сам находит координаты
    todo!()
}
```

Агент сам решает: "вижу кнопку Run на координатах 450, 320" → `window_click(450, 320)`.

---

## App Profile Router

Сердце универсальности. При `bind_to_window` сервер читает профиль и конфигурирует стратегии.

```rust
// src/profile.rs

#[derive(Deserialize)]
pub struct AppProfile {
    pub app_id: String,
    pub window_title_pattern: String,
    pub capture: CaptureStrategy,        // "dxgi" | "print_window"
    pub regions: HashMap<String, Region>,
    pub api: Option<ApiConfig>,
}

pub struct ProfileRouter {
    profiles: Vec<AppProfile>,
    active: Option<AppProfile>,
}

impl ProfileRouter {
    pub fn load_all() -> Self {
        // Читает все .json из папки profiles/
        // Встроенные: solidworks, comsol, google_ads, autocad, office
        // Пользователь может добавить свои
        todo!()
    }

    pub fn detect(&mut self, window_title: &str) -> &AppProfile {
        // Матчит window_title по паттернам, возвращает профиль
        // Fallback: "generic" профиль (всё через DXGI + OCR)
        todo!()
    }

    /// Выбрать правильную стратегию поиска для запроса
    pub fn strategy_for_query(&self, query: &str) -> SearchStrategy {
        // 1. Есть API и запрос похож на API операцию → Native API
        // 2. Регион с UIA/JAB → Accessibility
        // 3. Регион с OCR → Visual
        // 4. Неизвестно → пробуем все по очереди
        todo!()
    }
}
```

---

## Структура проекта

```
fastclick_universal/
├── Cargo.toml
├── src/
│   ├── main.rs                  # MCP server (rmcp)
│   ├── profile.rs               # App profile router
│   ├── capture/
│   │   ├── dxgi.rs              # DXGI Desktop Duplication (основной)
│   │   └── print_window.rs      # PrintWindow (для GDI apps)
│   ├── gpu/
│   │   ├── pipeline.rs          # wgpu init (AMD Radeon Vulkan)
│   │   └── shaders/
│   │       ├── preprocess.wgsl  # BGRA → grayscale + threshold
│   │       └── motion_diff.wgsl # Frame diff
│   ├── accessibility/
│   │   ├── uia.rs               # Windows UI Automation
│   │   └── jab_bridge.rs        # Java Access Bridge (через Python subprocess)
│   ├── ocr.rs                   # Tesseract (leptess)
│   ├── visual_dom.rs            # Arc<ArcSwap<VisualDom>> + background scanner
│   ├── controller.rs            # Win32 PostMessage clicks/type/scroll
│   └── adapters/
│       ├── solidworks.rs        # COM API (ISldWorks)
│       ├── comsol.rs            # Python mph subprocess
│       ├── generic.rs           # Fallback для неизвестных приложений
│       └── mod.rs
├── adapters/                    # Python bridge скрипты
│   ├── comsol_bridge.py         # mph: load/solve/export
│   └── jab_bridge.py            # pywinauto JAB
└── profiles/                    # JSON профили приложений
    ├── solidworks.json
    ├── comsol.json
    ├── google_ads.json          # текущий кейс
    ├── autocad.json
    └── generic.json             # fallback
```

---

## MCP инструменты (финальный список)

### Универсальные (работают для любого приложения)
```
bind_to_window(title)              → привязка к окну, загрузка профиля
search_and_click(query)            → найти + кликнуть (все стратегии)
find_element(query) → {x,y}        → только найти
window_click(x, y)                 → кликнуть по координатам
window_type(text)                  → ввод текста (кириллица OK)
window_scroll(clicks)              → скролл
screenshot_region(region?)         → скриншот для AI Vision fallback
get_ui_tree()                      → дерево элементов текущего окна
wait_for_element(query, timeout_ms)→ ждать пока элемент появится
```

### SolidWorks-specific
```
sw_open_document(path)
sw_save_document()
sw_get_mass_properties() → {mass, volume, cog}
sw_set_dimension(name, value)
sw_export(path, format)   # STL, STEP, PDF, DXF
sw_run_macro(path)
sw_rebuild()
```

### COMSOL-specific
```
comsol_load_model(path)
comsol_set_parameter(name, value)
comsol_solve()
comsol_get_result(expression, unit)
comsol_export_data(path, format)
comsol_get_convergence()
```

---

## Cargo.toml финальный

```toml
[dependencies]
# MCP
rmcp = "0.1"
tokio = { version = "1", features = ["full"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"

# Capture
windows-capture = "1"            # DXGI Desktop Duplication

# Windows APIs (Win32)
windows = { version = "0.58", features = [
    "Win32_UI_WindowsAndMessaging",
    "Win32_Graphics_Gdi",
    "Win32_Foundation",
    "Win32_System_Com",              # COM dispatch (SolidWorks API)
    "Win32_UI_Accessibility",        # UIA
] }

# UIA (высокоуровневый)
uiautomation = "0.3"

# GPU compute (AMD Radeon через Vulkan)
wgpu = "22"
bytemuck = { version = "1", features = ["derive"] }

# OCR
leptess = "0.14"

# Visual DOM
parking_lot = "0.12"
arc-swap = "1"

# Поиск
fuzzy-matcher = "0.3"

# Утилиты
anyhow = "1"
tracing = "0.1"
tracing-subscriber = "0.3"
base64 = "0.22"    # для screenshot_region → AI Vision
image = "0.25"     # конвертация PNG для base64
```

---

## Производительность по стратегиям

| Стратегия | Латентность | Надёжность | Когда |
|-----------|-------------|------------|-------|
| Native COM (SolidWorks) | **<5мс** | 99% | Операции с моделью |
| Python mph (COMSOL) | **~500мс** | 99% | Симуляции, параметры |
| UIA (диалоги) | **<2мс** | 97% | Win32/WPF/Qt кнопки |
| JAB Bridge (Java) | **~50мс** | 90% | COMSOL диалоги |
| DXGI + GPU + OCR | **~250мс** | 85% | Нестандартный UI |
| AI Vision fallback | **~3–10с** | 80% | 3D вьюпорт, иконки |

---

## Поэтапная разработка

### Неделя 1 — Фундамент
1. Cargo.toml, структура проекта
2. DXGI capture (`windows-capture`) — проверить на SolidWorks
3. Win32 controller (click/type/scroll) — из v2 портировать на Rust
4. rmcp MCP server с заглушками — Claude Desktop уже подключается

### Неделя 2 — Visual layer
5. wgpu GPU pipeline (preprocess + motion)
6. leptess OCR
7. Visual DOM + background scanner
8. `search_and_click` работает для Google Ads (текущий кейс)

### Неделя 3 — Accessibility layer
9. `uiautomation` crate — UIA для SolidWorks диалогов
10. `jab_bridge.py` — COMSOL диалоги
11. Profile system (profiles/*.json)
12. App profile router

### Неделя 4 — Native API
13. SolidWorks COM adapter (`IDispatch`)
14. COMSOL mph bridge (Python subprocess)
15. App-specific MCP tools
16. `screenshot_region` + AI Vision fallback

### После MVP
- AutoCAD профиль (COM API + DXGI)
- Office профиль (COM API богатый — Excel, Word)
- Пользовательские профили через UI
- Браузерные приложения (DXGI + DevTools Protocol опционально)
---

## Ключевые технические решения

**DXGI вместо PrintWindow** — единственный способ захватить SolidWorks/COMSOL. DWM даёт нам финальный кадр независимо от рендерера.

**UIA вместо OCR для диалогов** — SolidWorks меню и диалоги это стандартный MFC/Win32 — UIA читает их семантически за 2мс без OCR вообще.

**COM для SolidWorks** — 80% задач с моделями решаются через API без скриншотов. Открыть файл, задать размер, запустить симуляцию — одна строка кода.

**mph для COMSOL** — Python библиотека которая оборачивает Java API COMSOL. Запускать симуляцию через `model.solve()` надёжнее чем кликать "Run" на экране.

**Профили приложений** — сервер знает что SolidWorks viewport это OpenGL и туда нужен AI Vision, а тулбары — это MFC и туда нужен UIA. Разные регионы — разные стратегии.
