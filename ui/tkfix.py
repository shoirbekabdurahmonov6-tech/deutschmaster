"""tkinter dagi bitta xatoni chetlab o‘tadi: har bir buyruqqa takrorlanmaydigan nom beriladi.

tkinter buyruq nomini Python obyektining xotiradagi manzilidan yasaydi. Vidjet o‘chirilgach, shu manzil yangi buyruqqa tegishi mumkin.
Shunda eski vidjetning after() bilan rejalashtirilgan ishi (CTkTextbox har 200 ms da o‘zini tekshiradi) boshqa vidjetning buyrug‘ini
chaqirib yuboradi. Raqamli nomlar takrorlanmagani uchun kechikkan ish shunchaki bajarilmaydi.
"""
from __future__ import annotations

import itertools
import tkinter

_numbers = itertools.count(1)


def _register(self, func, subst=None, needcleanup=1) -> str:
    name = f"command{next(_numbers)}"
    self.tk.createcommand(name, tkinter.CallWrapper(func, subst, self).__call__)
    if needcleanup:
        if self._tclCommands is None:
            self._tclCommands = []
        self._tclCommands.append(name)
    return name


def apply() -> None:
    tkinter.Misc._register = _register
