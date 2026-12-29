"""PNGTuber avatar: idle / talking / thinking holatlari."""
from __future__ import annotations

import customtkinter as ctk
from PIL import Image, ImageDraw

from core import config

TALK_MS = 140  # gapirayotganda og‘iz shu tezlikda ochilib-yopiladi


def load_image(tutor_id: str, state: str, size: int) -> Image.Image:
    """Rasm topilmasa yoki buzilgan bo‘lsa, ustoz rangidagi oddiy yuz chiziladi."""
    path = config.AVATARS_DIR / tutor_id / f"{state}.png"
    try:
        return Image.open(path).convert("RGBA").resize((size * 2, size * 2), Image.Resampling.LANCZOS)
    except OSError:
        return placeholder(config.tutor(tutor_id)["color"], state, size * 2)


def placeholder(color: str, state: str, size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    unit = size / 100
    draw.ellipse([2 * unit, 2 * unit, 98 * unit, 98 * unit], fill=color)
    lift = -4 if state == "thinking" else 0
    for x in (35, 65):
        draw.ellipse([(x - 5) * unit, (38 + lift) * unit, (x + 5) * unit, (48 + lift) * unit], fill="#14171F")
    if state == "talking":
        draw.ellipse([38 * unit, 58 * unit, 62 * unit, 78 * unit], fill="#14171F")
    elif state == "thinking":
        draw.line([40 * unit, 68 * unit, 60 * unit, 65 * unit], fill="#14171F", width=int(4 * unit))
    else:
        draw.arc([35 * unit, 50 * unit, 65 * unit, 72 * unit], 20, 160, fill="#14171F", width=int(4 * unit))
    return image


def picture(tutor_id: str, size: int, state: str = "idle") -> ctk.CTkImage:
    image = load_image(tutor_id, state, size)
    return ctk.CTkImage(light_image=image, dark_image=image, size=(size, size))


class Avatar(ctk.CTkLabel):
    def __init__(self, parent, tutor_id: str, size: int = 230) -> None:
        super().__init__(parent, text="", width=size, height=size)
        self._size = size
        self._frames: dict[str, ctk.CTkImage] = {}
        self._state = "idle"
        self._job: str | None = None
        self.set_tutor(tutor_id)

    def set_tutor(self, tutor_id: str) -> None:
        self._frames = {state: picture(tutor_id, self._size, state) for state in ("idle", "talking", "thinking")}
        self.set_state(self._state)

    def set_state(self, state: str) -> None:
        """idle | talking | thinking. talking holatida idle va talking almashib turadi."""
        self._state = state
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self.configure(image=self._frames[state])
        if state == "talking":
            self._job = self.after(TALK_MS, self._flip, False)

    def _flip(self, open_mouth: bool) -> None:
        self.configure(image=self._frames["talking" if open_mouth else "idle"])
        self._job = self.after(TALK_MS, self._flip, not open_mouth)
