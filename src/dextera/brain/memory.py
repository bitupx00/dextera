"""Memoria de sesion: lecciones + notas de trabajo (automejora del agente).

- LECCIONES: errores que no debe repetir. Persisten entre sesiones en
  ~/.config/dextera/lessons.json y se inyectan en cada turno.
- NOTAS: memoria de trabajo de la partida actual (p.ej. que vio en cada
  tirada de personajes). Se inyectan en cada turno y se descartan al terminar.

El modelo deja notas en cualquier accion con el campo opcional "note":
  {"action":"key","key":"space","note":"equipo: tiro 5 cocina 3 - MAL, reroll"}
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_LESSONS = Path(os.environ.get(
    "DEXTERA_LESSONS", "~/.config/dextera/lessons.json")).expanduser()


@dataclass
class SessionMemory:
    lessons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    lessons_path: Path | None = DEFAULT_LESSONS
    new_lessons: list[str] = field(default_factory=list)
    max_lessons: int = 30
    max_notes: int = 20

    def __post_init__(self) -> None:
        if self.lessons_path is not None and self.lessons_path.exists():
            try:
                data = json.loads(self.lessons_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.lessons = [str(x) for x in data][-self.max_lessons:]
            except Exception:
                pass

    def reload(self) -> None:
        """Relee el archivo de lecciones (para que un supervisor externo
        pueda inyectar correcciones mientras la sesion corre)."""
        if self.lessons_path is None or not self.lessons_path.exists():
            return
        try:
            data = json.loads(self.lessons_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                nuevos = [str(x) for x in data][-self.max_lessons:]
                for n in nuevos:
                    if n not in self.lessons:
                        self.lessons.append(n)
                self.lessons = self.lessons[-self.max_lessons:]
        except Exception:
            pass

    def add_lesson(self, text: str) -> None:
        text = text.strip()
        if text and text not in self.lessons:
            self.lessons.append(text)
            self.new_lessons.append(text)
            if len(self.lessons) > self.max_lessons:
                self.lessons = self.lessons[-self.max_lessons:]

    def add_note(self, text: str) -> None:
        text = text.strip()
        if text:
            self.notes.append(text[:300])
            if len(self.notes) > self.max_notes:
                self.notes = self.notes[-self.max_notes:]

    # ---- conocimiento por app (manual que el agente se escribe el mismo) ----
    @staticmethod
    def apps_dir() -> Path:
        d = Path(os.environ.get("DEXTERA_APPS_DIR", "~/.config/dextera/apps")).expanduser()
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_app_knowledge(self, name: str, text: str) -> Path:
        """Guarda/actualiza el manual de una app (name sin espacios)."""
        name = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-") or "app"
        p = self.apps_dir() / f"{name}.md"
        prev = ""
        if p.exists():
            prev = p.read_text(encoding="utf-8")
            # evitar duplicar bloques identicos
        bloque = text.strip() if text.strip() in prev else (prev + ("\n\n" if prev else "") + text.strip())
        p.write_text(bloque[-6000:], encoding="utf-8")
        return p

    def app_knowledge(self, task: str) -> str:
        """Devuelve los manuales de las apps mencionadas en la tarea."""
        partes = []
        try:
            tarea_norm = re.sub(r"[-_\s]+", " ", task.lower())
            for f in sorted(self.apps_dir().glob("*.md")):
                clave = re.sub(r"[-_\s]+", " ", f.stem.lower())
                if clave in tarea_norm:
                    partes.append(f"=== MANUAL {f.stem} ===\n{f.read_text(encoding='utf-8')[:3500]}")
        except Exception:
            pass
        return "\n\n".join(partes)

    def save(self) -> None:
        if self.lessons_path is None or not self.new_lessons:
            return
        try:
            self.lessons_path.parent.mkdir(parents=True, exist_ok=True)
            self.lessons_path.write_text(
                json.dumps(self.lessons, ensure_ascii=False, indent=1),
                encoding="utf-8")
        except Exception:
            pass

    def render(self, task: str = "") -> str:
        parts = []
        if task:
            manual = self.app_knowledge(task)
            if manual:
                parts.append(manual)
        if self.lessons:
            parts.append("LECCIONES APRENDIDAS (NO repitas estos errores):\n" +
                         "\n".join(f"- {l}" for l in self.lessons[-12:]))
        if self.notes:
            parts.append("NOTAS DE ESTA SESION (tu memoria de trabajo):\n" +
                         "\n".join(f"- {n}" for n in self.notes[-10:]))
        return "\n\n".join(parts)
