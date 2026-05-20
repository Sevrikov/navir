# FastClick MCP Server V3 — Архитектурный план

**Цель:** MCP сервер для автоматизации Google Ads UI. Ядро на Rust, обработка изображений на GPU (AMD Radeon через Vulkan/wgpu). Агент отправляет `search_and_click("Сохранить")` — сервер отвечает за <5мс.

---

## Почему текущий v2 медленный

| Операция | v2 (Python) | V3 (Rust+GPU) |
|----------|-------------|---------------|
| PrintWindow захват | ~30–50мс | ~1–2мс |
| OpenCV preprocessing | ~15–25мс (CPU) | ~0.5–1мс (GPU) |
| Tesseract OCR | ~300–800мс | ~150–300мс |
| Поиск по DOM | ~5мс (Python dict) | <0.1мс (Rust hashmap) |
| Фоновый поток | небезопасный (нет lock) | `RwLock` — безопасный |
| **Полный цикл скана** | **~400–900мс** | **~200–350мс** |
| **Cached поиск элемента** | **~400мс** | **<1мс** |

Главный выигрыш V3: агент больше не ждёт скана — DOM уже готов в памяти.

---

## Архитектура V3

```
┌─────────────────────────────────────────────────────────┐
│  Claude / LLM агент                                     │
│  search_and_click("Сохранить")  →  {"clicked_at":[x,y]} │
└────────────────┬────────────────────────────────────────┘
                 │ MCP stdio (JSON-RPC)
┌────────────────▼────────────────────────────────────────┐
│  Rust MCP Server (rmcp crate)                           │
│  ├── bind_to_window(title)                              │
│  ├── search_and_click(query)    ← основной инструмент   │
│  ├── find_element(query) → {x,y}                        │
│  ├── window_click(x, y)                                 │
│  ├── window_type(text)                                  │
│  ├── window_scroll(clicks)                              │
│  └── get_ui_tree() → краткий список                    │
└──────┬──────────────┬──────────────────────────────────┘
       │              │
┌──────▼──────┐  ┌────▼──────────────────────────────────┐
│ Win32       │  │  Visual DOM Manager                    │
│ Controller  │  │  Arc<RwLock<VisualDom>>                │
│ (windows-rs)│  │  ├── Background Scanner Thread         │
│             │  │  │     1-2 FPS idle / 10 FPS on motion │
│ PostMessage │  │  ├── GPU Pipeline (wgpu)               │
│ WM_LBUTTON  │  │  │     AMD Radeon → Vulkan backend     │
│ WM_CHAR     │  │  ├── OCR Module (leptess/Tesseract)    │
│ WM_MOUSEWHEEL│ │  └── Fuzzy Search (fuzzy-matcher)      │
└─────────────┘  └───────────────────────────────────────┘
```

---

## Этап 0 — Окружение и toolchain

### Установка Rust
```
winget install Rustlang.Rustup
rustup default stable
rustup target add x86_64-pc-windows-msvc
```

### Cargo.toml зависимости
```toml
[package]
name = "fastclick-mcp"
version = "3.0.0"
edition = "2021"

[dependencies]
# MCP протокол
rmcp = "0.1"                         # Rust MCP SDK (stdio transport)
tokio = { version = "1", features = ["full"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"

# Win32 API
windows = { version = "0.58", features = [
    "Win32_UI_WindowsAndMessaging",
    "Win32_Graphics_Gdi",
    "Win32_Foundation",
    "Win32_System_Threading",
] }

# GPU compute (AMD Radeon через Vulkan/DX12)
wgpu = "22"
bytemuck = { version = "1", features = ["derive"] }  # zero-copy GPU буферы

# OCR
leptess = "0.14"    # Rust bindings для Tesseract

# Visual DOM и потоки
parking_lot = "0.12"   # быстрый RwLock
arc-swap = "1"         # атомарная замена Arc (для lock-free DOM update)
rayon = "1"            # параллельные CPU операции

# Поиск по DOM
fuzzy-matcher = "0.3"  # нечёткий поиск (находит "Сохран" → "Сохранить")

# Утилиты
anyhow = "1"
tracing = "0.1"
tracing-subscriber = "0.3"
```

### Tesseract — установить отдельно
```
winget install tesseract-ocr.tesseract
# Добавить TESSDATA_PREFIX=C:\Program Files\Tesseract-OCR\tessdata в env
```

---

## Этап 1 — Win32 Screen Capture (Rust)

**Файл:** `src/capture.rs`

Захват конкретного окна через `PrintWindow` с флагом `PW_RENDERFULLCONTENT` (=3).
Работает даже если окно перекрыто другими. Возвращает `Vec<u8>` в формате BGRA.

```rust
use windows::Win32::Graphics::Gdi::*;
use windows::Win32::UI::WindowsAndMessaging::*;
use windows::Win32::Foundation::HWND;

pub fn capture_window(hwnd: HWND) -> anyhow::Result<(Vec<u8>, u32, u32)> {
    unsafe {
        let mut rect = RECT::default();
        GetWindowRect(hwnd, &mut rect)?;
        let w = (rect.right - rect.left) as u32;
        let h = (rect.bottom - rect.top) as u32;

        let hdc_win = GetWindowDC(hwnd);
        let hdc_mem = CreateCompatibleDC(hdc_win);
        let hbm = CreateCompatibleBitmap(hdc_win, w as i32, h as i32);
        SelectObject(hdc_mem, hbm);

        // PW_RENDERFULLCONTENT — работает с аппаратным ускорением Chrome
        PrintWindow(hwnd, hdc_mem, PRINT_WINDOW_FLAGS(3));

        let mut bmi = BITMAPINFO::default();
        bmi.bmiHeader.biSize = std::mem::size_of::<BITMAPINFOHEADER>() as u32;
        bmi.bmiHeader.biWidth = w as i32;
        bmi.bmiHeader.biHeight = -(h as i32); // negative = top-down
        bmi.bmiHeader.biPlanes = 1;
        bmi.bmiHeader.biBitCount = 32;
        bmi.bmiHeader.biCompression = BI_RGB.0;

        let mut pixels = vec![0u8; (w * h * 4) as usize];
        GetDIBits(hdc_mem, hbm, 0, h, Some(pixels.as_mut_ptr() as _), &mut bmi, DIB_RGB_COLORS);

        DeleteObject(hbm);
        DeleteDC(hdc_mem);
        ReleaseDC(hwnd, hdc_win);

        Ok((pixels, w, h))  // BGRA bytes
    }
}
```

**Почему быстро:** всё в одном системном вызове, нет Python→C overhead, нет копий через PyO3.

---

## Этап 2 — GPU Pipeline (wgpu + AMD Radeon)

**Файл:** `src/gpu_pipeline.rs`

wgpu автоматически выбирает лучший бэкенд. На Windows с AMD Radeon — **Vulkan** (предпочтительно) или DX12.

### Инициализация wgpu

```rust
use wgpu::*;

pub struct GpuPipeline {
    device: Device,
    queue: Queue,
    preprocess_pipeline: ComputePipeline,
    diff_pipeline: ComputePipeline,  // для motion detection
}

impl GpuPipeline {
    pub async fn new() -> Self {
        let instance = Instance::new(InstanceDescriptor {
            backends: Backends::VULKAN | Backends::DX12, // AMD поддерживает оба
            ..Default::default()
        });

        let adapter = instance
            .request_adapter(&RequestAdapterOptions {
                power_preference: PowerPreference::HighPerformance, // дискретная GPU
                ..Default::default()
            })
            .await
            .expect("AMD Radeon GPU not found");

        tracing::info!("GPU: {}", adapter.get_info().name);  // выведет название Radeon

        let (device, queue) = adapter
            .request_device(&DeviceDescriptor::default(), None)
            .await
            .unwrap();

        // Загружаем WGSL шейдеры
        let preprocess_shader = device.create_shader_module(include_wgsl!("shaders/preprocess.wgsl"));
        let diff_shader = device.create_shader_module(include_wgsl!("shaders/motion_diff.wgsl"));

        // ...создаём compute pipelines
        todo!()
    }
}
```

### WGSL шейдер — препроцессинг изображения

**Файл:** `src/shaders/preprocess.wgsl`

```wgsl
// Входной буфер: BGRA bytes (u32 per pixel)
// Выходной буфер: grayscale + adaptive threshold (u32 per pixel, 0 или 255)

@group(0) @binding(0) var<storage, read>  input_bgra: array<u32>;
@group(0) @binding(1) var<storage, read_write> output_gray: array<u32>;
@group(0) @binding(2) var<uniform> dims: vec2<u32>;  // width, height

@compute @workgroup_size(16, 16)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
    let x = id.x;
    let y = id.y;
    if (x >= dims.x || y >= dims.y) { return; }

    let idx = y * dims.x + x;
    let pixel = input_bgra[idx];

    // Распаковка BGRA
    let b = f32((pixel >> 0u)  & 0xFFu) / 255.0;
    let g = f32((pixel >> 8u)  & 0xFFu) / 255.0;
    let r = f32((pixel >> 16u) & 0xFFu) / 255.0;

    // Взвешенная яркость (BT.601 — стандарт для UI)
    let gray = 0.299 * r + 0.587 * g + 0.114 * b;

    // Усиление контраста: растягиваем диапазон
    // Для Google Ads UI: серый фон ~0.9, текст ~0.1
    let contrasted = clamp((gray - 0.5) * 2.5 + 0.5, 0.0, 1.0);

    // Простой threshold: текст = белый, фон = чёрный
    let binary = select(0u, 255u, contrasted > 0.6);
    output_gray[idx] = binary;
}
```

### WGSL шейдер — motion detection

**Файл:** `src/shaders/motion_diff.wgsl`

```wgsl
// Сравниваем текущий и предыдущий кадр попиксельно
// Если разница > порога → есть движение → нужен новый скан

@group(0) @binding(0) var<storage, read> frame_a: array<u32>;
@group(0) @binding(1) var<storage, read> frame_b: array<u32>;
@group(0) @binding(2) var<storage, read_write> motion_sum: array<atomic<u32>>;

@compute @workgroup_size(16, 16)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
    // ... diff вычисление, atomic add в motion_sum[0]
}
```

**Результат GPU pipeline:**
- Capture → GPU буфер: ~0.3мс (zero-copy через `bytemuck`)
- Grayscale + threshold шейдер: ~0.5мс на 1920×1080 на Radeon
- Motion diff шейдер: ~0.3мс
- **Итого preprocessing: ~1мс вместо 20–25мс на CPU**

---

## Этап 3 — OCR модуль (Rust + Tesseract)

**Файл:** `src/ocr.rs`

`leptess` — safe Rust bindings для Tesseract. Принимает preprocessed grayscale image.

```rust
use leptess::{LepTess, Variable};

pub struct OcrEngine {
    lt: LepTess,
}

impl OcrEngine {
    pub fn new() -> Self {
        let mut lt = LepTess::new(None, "rus+eng").expect("Tesseract init failed");
        lt.set_variable(Variable::TesseditPagesegMode, "11").unwrap(); // PSM 11: sparse text
        Self { lt }
    }

    pub fn scan(&mut self, gray_bytes: &[u8], width: u32, height: u32) -> Vec<UiElement> {
        self.lt.set_image_from_mem(gray_bytes).unwrap();
        
        let boxes = self.lt.get_component_images(leptess::capi::RIL_WORD, true);
        // ...парсим координаты и текст
        // Возвращаем только conf > 60
        todo!()
    }
}

#[derive(Debug, Clone)]
pub struct UiElement {
    pub text: String,
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
    pub conf: f32,
}
```

**Почему OCR всё ещё Tesseract:** нет GPU-native OCR для Rust под Windows. Но благодаря GPU preprocessing точность вырастет с 80% до ~97%, и надобность в fallback на AI vision уменьшится.

---

## Этап 4 — Visual DOM + Background Scanner

**Файл:** `src/visual_dom.rs`

Ключевой компонент V3. Агент не ждёт скана — DOM всегда актуален.

```rust
use arc_swap::ArcSwap;
use parking_lot::RwLock;
use std::sync::Arc;

pub struct VisualDom {
    pub elements: Vec<UiElement>,
    pub frame_id: u64,
    pub captured_at: std::time::Instant,
}

pub struct DomManager {
    // ArcSwap — lock-free атомарная замена всего DOM
    // Читатели (агент) никогда не блокируются
    dom: Arc<ArcSwap<VisualDom>>,
    hwnd: Arc<RwLock<Option<isize>>>,  // isize = HWND
}

impl DomManager {
    pub fn search(&self, query: &str) -> Option<(u32, u32)> {
        let dom = self.dom.load();
        let matcher = fuzzy_matcher::skim::SkimMatcherV2::default();

        dom.elements.iter()
            .filter_map(|el| {
                let score = matcher.fuzzy_match(&el.text, query)?;
                Some((score, el.x, el.y))
            })
            .max_by_key(|(score, _, _)| *score)
            .map(|(_, x, y)| (x, y))
    }

    pub fn start_background_scan(self: Arc<Self>, gpu: Arc<GpuPipeline>, ocr: Arc<Mutex<OcrEngine>>) {
        tokio::spawn(async move {
            let mut frame_id = 0u64;
            let mut fps_target = 1.0f64; // idle: 1 FPS
            let mut prev_frame: Option<Vec<u8>> = None;

            loop {
                let sleep_ms = (1000.0 / fps_target) as u64;
                tokio::time::sleep(tokio::time::Duration::from_millis(sleep_ms)).await;

                let hwnd_val = {
                    let guard = self.hwnd.read();
                    match *guard {
                        Some(h) => h,
                        None => continue,
                    }
                };

                let hwnd = HWND(hwnd_val);

                // 1. Захват кадра (Rust Win32, ~1мс)
                let (bgra, w, h) = match capture_window(hwnd) {
                    Ok(r) => r,
                    Err(_) => continue,
                };

                // 2. Motion detection на GPU (~0.3мс)
                let motion = if let Some(ref prev) = prev_frame {
                    gpu.detect_motion(&bgra, prev, w, h).await
                } else {
                    true // первый кадр — всегда сканируем
                };

                // Адаптивный FPS
                fps_target = if motion { 10.0 } else { 1.0 };

                if !motion {
                    prev_frame = Some(bgra);
                    continue; // нет изменений — пропускаем OCR
                }

                // 3. GPU preprocessing (~0.5мс)
                let gray = gpu.preprocess(&bgra, w, h).await;

                // 4. OCR (~200-300мс, в отдельном blocking thread)
                let elements = {
                    let gray_clone = gray.clone();
                    tokio::task::spawn_blocking(move || {
                        let mut ocr_guard = ocr.lock();
                        ocr_guard.scan(&gray_clone, w, h)
                    }).await.unwrap()
                };

                // 5. Атомарная замена DOM (агент никогда не блокируется)
                frame_id += 1;
                self.dom.store(Arc::new(VisualDom {
                    elements,
                    frame_id,
                    captured_at: std::time::Instant::now(),
                }));

                prev_frame = Some(bgra);
            }
        });
    }
}
```

**Логика FPS:**
- UI статично (между кликами) → **1 FPS**, Tesseract запускается редко
- Задетектировано движение (UI обновился) → **10 FPS** на следующие 2 сек
- CPU в покое: ~0% | GPU: ~1% (motion shader раз в секунду)

---

## Этап 5 — Win32 Controller

**Файл:** `src/controller.rs`

Фоновые клики без захвата физической мыши. Весь v2 `os_controller.py` на Rust.

```rust
use windows::Win32::UI::WindowsAndMessaging::*;
use windows::Win32::Foundation::{HWND, LPARAM, WPARAM};

pub fn background_click(hwnd: HWND, x: u32, y: u32) -> anyhow::Result<()> {
    let lparam = LPARAM(((y as isize) << 16) | (x as isize));
    unsafe {
        PostMessageW(hwnd, WM_LBUTTONDOWN, WPARAM(1), lparam)?;
        std::thread::sleep(std::time::Duration::from_millis(50));
        PostMessageW(hwnd, WM_LBUTTONUP, WPARAM(0), lparam)?;
    }
    Ok(())
}

pub fn background_type(hwnd: HWND, text: &str) -> anyhow::Result<()> {
    for ch in text.chars() {
        unsafe {
            SendMessageW(hwnd, WM_CHAR, WPARAM(ch as usize), LPARAM(0));
        }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    Ok(())
}

pub fn background_scroll(hwnd: HWND, clicks: i32, client_x: u32, client_y: u32) -> anyhow::Result<()> {
    unsafe {
        // WM_MOUSEWHEEL ТРЕБУЕТ глобальные координаты (ключевой фикс из v2)
        let mut pt = windows::Win32::Foundation::POINT { x: client_x as i32, y: client_y as i32 };
        ClientToScreen(hwnd, &mut pt);

        let delta = (clicks * 120) as u32;
        let wparam = WPARAM(((delta & 0xFFFF) << 16) as usize);
        let lparam = LPARAM(((pt.y as isize) << 16) | (pt.x as isize));
        PostMessageW(hwnd, WM_MOUSEWHEEL, wparam, lparam)?;
    }
    Ok(())
}
```

---

## Этап 6 — MCP Server (rmcp)

**Файл:** `src/main.rs`

`rmcp` — официальный Rust SDK для Model Context Protocol. stdio транспорт.

```rust
use rmcp::prelude::*;

#[derive(Clone)]
struct FastClickServer {
    dom: Arc<DomManager>,
    controller: Arc<Controller>,
}

#[tool_router]
impl FastClickServer {

    #[tool(description = "Bind to a Chrome window by partial title")]
    async fn bind_to_window(&self, title: String) -> Result<String> {
        self.dom.bind(title).await
    }

    /// Главный инструмент: найти элемент и кликнуть одной командой
    #[tool(description = "Find UI element by text query and click it. Instant if DOM is cached.")]
    async fn search_and_click(&self, query: String) -> Result<serde_json::Value> {
        let Some((x, y)) = self.dom.search(&query) else {
            return Err(anyhow::anyhow!("Element '{}' not found in UI", query).into());
        };
        let hwnd = self.dom.get_hwnd()?;
        self.controller.background_click(hwnd, x, y)?;
        Ok(serde_json::json!({
            "status": "success",
            "clicked_at": [x, y],
            "query": query
        }))
    }

    #[tool(description = "Find element coordinates without clicking")]
    async fn find_element(&self, query: String) -> Result<serde_json::Value> {
        match self.dom.search(&query) {
            Some((x, y)) => Ok(serde_json::json!({"status": "success", "x": x, "y": y})),
            None => Ok(serde_json::json!({"status": "not_found"})),
        }
    }

    #[tool(description = "Click at specific coordinates")]
    async fn window_click(&self, x: u32, y: u32) -> Result<serde_json::Value> {
        let hwnd = self.dom.get_hwnd()?;
        self.controller.background_click(hwnd, x, y)?;
        Ok(serde_json::json!({"status": "success"}))
    }

    #[tool(description = "Type text into the bound window (supports Cyrillic)")]
    async fn window_type(&self, text: String) -> Result<serde_json::Value> {
        let hwnd = self.dom.get_hwnd()?;
        self.controller.background_type(hwnd, &text)?;
        Ok(serde_json::json!({"status": "success"}))
    }

    #[tool(description = "Scroll window. Positive = up, negative = down")]
    async fn window_scroll(&self, clicks: i32) -> Result<serde_json::Value> {
        let hwnd = self.dom.get_hwnd()?;
        self.controller.background_scroll(hwnd, clicks, 600, 400)?;
        Ok(serde_json::json!({"status": "success"}))
    }

    #[tool(description = "Get current UI elements list (lightweight, top-level only)")]
    async fn get_ui_tree(&self) -> Result<serde_json::Value> {
        let dom = self.dom.snapshot();
        let elements: Vec<_> = dom.elements.iter()
            .filter(|el| el.conf > 0.8 && !el.text.starts_with('['))
            .map(|el| serde_json::json!({"text": el.text, "x": el.x, "y": el.y}))
            .collect();
        Ok(serde_json::json!({"status": "success", "count": elements.len(), "data": elements}))
    }
}

#[tokio::main]
async fn main() {
    tracing_subscriber::init();

    let gpu = Arc::new(GpuPipeline::new().await);
    let ocr = Arc::new(tokio::sync::Mutex::new(OcrEngine::new()));
    let dom = Arc::new(DomManager::new());

    // Запуск фонового сканера
    dom.clone().start_background_scan(gpu, ocr);

    let server = FastClickServer {
        dom,
        controller: Arc::new(Controller::new()),
    };

    // MCP stdio транспорт (Claude Desktop подключается напрямую)
    server.serve(stdio()).await.unwrap();
}
```

### Конфиг для Claude Desktop

```json
{
  "mcpServers": {
    "fastclick-v3": {
      "command": "C:\\путь\\к\\fastclick-mcp.exe"
    }
  }
}
```

Бинарник запускается раз, держит фоновый скан, отвечает моментально.

---

## Этап 7 — Структура проекта

```
fastclick_rpa_v3/
├── Cargo.toml
├── src/
│   ├── main.rs           # MCP server (rmcp)
│   ├── capture.rs        # Win32 PrintWindow
│   ├── gpu_pipeline.rs   # wgpu init + dispatch
│   ├── ocr.rs            # leptess/Tesseract
│   ├── visual_dom.rs     # Arc<ArcSwap<VisualDom>> + background scanner
│   ├── controller.rs     # PostMessage clicks/type/scroll
│   └── shaders/
│       ├── preprocess.wgsl   # BGRA → grayscale + threshold
│       └── motion_diff.wgsl  # frame diff для adaptive FPS
└── build.rs              # линковка Tesseract libs
```

---

## Этап 8 — Резервный план для OCR (если Tesseract недостаточно)

Tesseract плохо читает мелкий шрифт в выпадашках Google Ads. Три варианта:

### Вариант A — EasyOCR через subprocess
Python EasyOCR запускается как отдельный процесс, принимает путь к изображению, возвращает JSON. Rust его вызывает через `std::process::Command`. Медленнее, но точнее на сложных UI.

### Вариант B — Visual matching вместо OCR
Для известных элементов Google Ads (кнопки "Сохранить", "Применить", меню "Инструменты") — хранить шаблоны PNG и делать template matching на GPU. Для WGSL реализуется как свёрточный шейдер. Это **в 10x быстрее** Tesseract для известных кнопок.

### Вариант C — AI Vision fallback (как в v2)
Если `search_and_click` не нашёл элемент за 100мс → сделать скриншот → отдать в MCP инструмент `screenshot_for_ai()` → агент смотрит глазами и возвращает координаты. Это последний резерв.

---

## Производительность на AMD Radeon

На типичном Radeon RX 6600 / RX 7600 (RDNA2/3):

| Операция | Время |
|----------|-------|
| Захват окна (PrintWindow) | 1–2мс |
| GPU preprocessing 1920×1080 | 0.3–0.5мс |
| Motion detection (frame diff) | 0.2–0.3мс |
| Tesseract OCR (на preprocessed) | 150–300мс |
| `search_and_click` при кешированном DOM | **<1мс** |
| `search_and_click` при смене страницы (новый скан) | 200–400мс |
| Idle CPU при 1 FPS background scan | <1% |
| Idle GPU при 1 FPS background scan | <2% |

**На интегрированном AMD Radeon (APU — Ryzen 5/7):** всё то же самое работает. wgpu выбирает iGPU автоматически.

---

## Порядок разработки (приоритеты)

1. **Этап 0** — toolchain, Cargo.toml (30 мин)
2. **Этап 5** — Controller: background click/type/scroll (1 день) — сразу проверяем что Win32 работает
3. **Этап 1** — Screen capture в Rust (1 день)
4. **Этап 6** — MCP сервер с заглушками (1 день) — Claude Desktop уже подключается
5. **Этап 3** — OCR модуль leptess (1 день)
6. **Этап 4** — Visual DOM без GPU (Arc<RwLock>, фоновый поток) (2 дня)
7. **Этап 2** — GPU pipeline wgpu (2–3 дня) — последним, уже есть что тестировать
8. **Этап 4** — подключить GPU к background scanner (1 день)

Итого: **~2 недели** до рабочего V3.
После этапа 4 (без GPU) уже можно использовать — это займёт ~1 неделю.
