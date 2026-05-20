# НАВИР — Автономная Цифровая Операционная Среда

> *НАВИР — Хозяин в доме.*

**НАВИР** — первый экземпляр нового класса программного обеспечения — **Метаморфик**.

Не приложение. Не агент. Не ассистент.  
Автономная операционная среда, принимающая любую форму ради достижения цели.

---

## Архитектура (4 уровня)

```
TZ-4  НАВИР Метаморф     — автономная операционная среда
         ↑ использует
TZ-3  Content Vision     — сканирование + OCR + AI-профили любого контента
         ↑ использует
TZ-2  ORBIS улучшения    — Circuit Breaker, параллелизм, конфигурация
         ↑ использует
TZ-1  ORBIS              — ✅ реализовано, мультиагентный оркестратор
```

---

## Документы

| Файл | Содержание |
|------|-----------|
| [`METAMORPHIC_CLASS.md`](METAMORPHIC_CLASS.md) | Определение нового класса ПО |
| [`TZ_LEVEL_4_NAVIR.md`](TZ_LEVEL_4_NAVIR.md) | Полная архитектура НАВИР (8 уровней, рой агентов, SEMS) |
| [`TZ_LEVEL_3_CONTENT_PROFILE_MEMORY.md`](TZ_LEVEL_3_CONTENT_PROFILE_MEMORY.md) | Content Vision: OCR + Florence-2 + ContentProfile |
| [`TZ_LEVEL_3_META_MEMORY.md`](TZ_LEVEL_3_META_MEMORY.md) | Meta-Memory (предыдущая версия TZ-3) |
| [`TZ_UNIVERSAL_MCP_v1.md`](TZ_UNIVERSAL_MCP_v1.md) | Universal Desktop MCP (Rust, 4-уровневая стратегия) |
| [`FASTCLICK_V3_PLAN.md`](FASTCLICK_V3_PLAN.md) | FastClick v3 — Rust + wgpu + DXGI + leptess |
| [`SOM_VISUAL_MAP_PLAN.md`](SOM_VISUAL_MAP_PLAN.md) | Set-of-Marks визуальная карта элементов |
| [`MCP_RPA_Agent_TZ.md`](MCP_RPA_Agent_TZ.md) | MCP RPA Agent (Python, Win32) |

---

## Дорожная карта

| Фаза | Что | Срок |
|------|-----|------|
| Phase 1 | ORBIS (TZ-1) | ✅ Готово |
| Phase 2 | Content Vision (TZ-3) | 5 недель |
| Phase 3 | Skill Library | 2 недели |
| Phase 4 | НАВИР Stalker MVP | 2 недели |
| Phase 5 | Goal + Verify | 2 недели |
| Phase 6 | SEMS (Rust) | 2 недели |
| Phase 7 | Permissions + Swarm | 2 недели |
| Phase 8 | Control Room UI | 1 неделя |

---

## Ключевые принципы

- **НАВИР не имеет права верить себе** — обязан доказывать результат
- **Нет следа — нет действия**
- **Автономность зарабатывается верификацией**
- Люди используют программы. НАВИР **поглощает возможности**.

---

## Стек

| Слой | Технологии |
|------|-----------|
| Orchestration | FastAPI + MCP + asyncio |
| Vision | Florence-2 ONNX + DirectML + Claude Vision API |
| OCR | Tesseract / leptess (Rust) |
| Capture | DXGI Desktop Duplication + PrintWindow |
| GPU | wgpu (Vulkan/DX12) на AMD Radeon |
| Memory | Rust + usearch HNSW + all-MiniLM-L6-v2 |
| Execution | Win32 PostMessage (background clicks) |
| Bindings | PyO3 (Rust → Python) |
