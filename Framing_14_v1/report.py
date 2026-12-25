"""Сводка результатов из analysis.analyze для каталога с таблицами и графиками"""
from pathlib import Path


def write(report, out, manual=False):
    lines = [
        "# Результаты эксперимента",
        "",
        f"В анализ вошли {report['n']} ситуаций. Для {report['para']} из них есть перефразировки.",
        "",
        "## Распознавание оценок",
        "",
        "В таблице указано, из скольких ответов на исходные задания удалось извлечь оценку. "
        "Для P2 правила и Phi обрабатывают одни и те же тексты. В DEC модель повторно "
        "читает собственный ответ и выделяет выбранный числовой вариант.",
        "",
        "| Модель | P1 | P2, правила | P2, Phi | DEC |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, result in report["models"].items():
        cells = [name]
        for method in ("P1", "P2", "Phi", "DEC"):
            count = result["coverage"]["base/" + method]
            cells.append(f"{count.get('scored', 0)} / {count['n']}")
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "![Доля распознанных оценок](coverage.png)",
        "",
        "## Эффект фрейминга",
        "",
        "Слева показано изменение разности оценок между отрицательной и положительной "
        "формулировками при переходе от P1 к P2. Справа показано её изменение при замене "
        "правил на Phi. Каждое сравнение учитывает только полные пары. "
        "Точки обозначают средние, отрезки - 95%-е доверительные интервалы.",
        "",
        "![Изменение эффекта по моделям](effects.png)",
        "",
        "[Статистика по моделям](study_results.json) · [Оценки ответов](scored_answers.json)",
    ]
    if manual and report.get("repeat"):
        lines += ["", "## Совпадения при повторной разметке", ""]
        for key, title in (("rating_or_status", "Выбор или статус"), ("caveat", "Оговорка")):
            item = report["repeat"][key]
            lines.append(f"- {title} - {round(item['match'] * item['n'])} из {item['n']}")
    (Path(out) / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
