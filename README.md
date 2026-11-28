# agents-template

Шаблон **мультиагентного конвейера разработки кода** (паттерн [Subagents](https://docs.langchain.com/oss/python/langchain/multi-agent/subagents)): оркестратор декомпозирует задачу, субагенты реализуют каждую подзадачу, ревьюер проверяет, тестировщик гоняет pytest, оркестратор внедряет результат в workspace.

## Конвейер

```mermaid
graph LR
    A[Задача] --> O[Orchestrator]
    O --> P[plan: декомпозиция в JSON]
    P --> C[code: один сабтаск]
    C --> R[review: APPROVE / REVISE]
    R -- REVISE --> C
    R -- APPROVE --> T[test: pytest PASS / FAIL]
    T -- FAIL --> C
    T -- PASS --> D[PLAN.md: done, итоги]
```

- Все сабагенты stateless, каждый вызов — чистое контекстное окно (context isolation).
- Вся файловая работа — в песочнице `workspace/` (`WORKSPACE_DIR` переопределяет); пути наружу отклоняются.
- Контракты стадий: `review` → `VERDICT: APPROVE|REVISE`, `test` → `TESTS: PASS|FAIL` — оркестратор ветвится по ним (циклы правок, бюджет: 2 раунда).
- Прогресс — в `workspace/PLAN.md`; трассировка делегирования — print в `subagents/base.py`.

## Структура

```
src/agents_template/
├── config.py              # модель через AGENT_MODEL
├── fs_tools.py            # list/read/write/delete_file, run_tests (pytest в песочнице)
├── supervisor.py          # оркестратор + prompt конвейера
├── main.py                # CLI
└── subagents/
    ├── __init__.py        # реестр: SUBAGENTS / SPECS / PIPELINE_TOOLS
    ├── base.py            # create_subagent() + as_tool(isolated|forked) + трассировка
    ├── planner.py         # декомпозиция задачи (JSON, без доступа к файлам)
    ├── coder.py           # реализация сабтаска (write-доступ)
    ├── reviewer.py        # ревью (только чтение)
    └── tester.py          # тесты (read/write + run_tests)
```

## Запуск

```bash
uv sync
cp .env.example .env   # AGENT_MODEL + ключ провайдера
uv run agent           # демо-задача по умолчанию
uv run agent "Сделай CLI-конвертер CSV в JSON в workspace/ с тестами"
```

## Контракты и правила

| Стадия | Инструмент | Вход | Выход |
| - | - | - | - |
| Декомпозиция | `plan` | задача | JSON-массив сабтасков |
| Реализация | `code` | сабтаск + файлы | сводка изменённых файлов |
| Ревью | `review` | сабтаск + файлы | `VERDICT: APPROVE/REVISE` + список правок |
| Тесты | `test` | описание изменений | `TESTS: PASS/FAIL` + отчёт |

Оркестратор не пишет код сам и не пропускает стадии — это зашито в `supervisor.py` (ORCHESTRATOR_PROMPT).

## Добавить стадию

1. `subagents/<name>.py` → `create_subagent(system_prompt=..., tools=...)`
2. Реестр: `SUBAGENTS` + `SUBAGENT_SPECS` (`subagents/__init__.py`) — tool появится автоматически
3. Промпт конвейера: шаг с новым инструментом в `supervisor.py`

Расширения из документации: forked-режим (`as_tool(..., mode="forked")`) — сабагенту нужна история родителя; async-джобы (start/check/get) — независимые длинные задачи; Deep Agents — те же паттерны из коробки.
