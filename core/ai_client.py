"""Groq va Gemini bilan HTTP aloqa: eng tez javob bergan modelni tanlash, limitni kutish, xatoni tushunarli qilish.

Bu fayl o‘quv mazmunidan bexabar. Model nomlari va kutish vaqtlari models.json faylida.
"""
from __future__ import annotations

import base64
import json
import logging
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable

import requests

from core import config

log = logging.getLogger(__name__)
TIMEOUT = (10, 75)
SLOW_MEMORY = 600  # kechikkan model shuncha soniya navbat oxirida turadi
LANGUAGE_TAGS = {"uz": "uz-UZ", "de": "de-DE", "en": "en-US", "ru": "ru-RU"}


class AIError(Exception):
    """kind: no_key | auth | denied | rate | network | slow | model | request | bad_json | server"""

    def __init__(self, kind: str, message: str, retry_after: float = 0) -> None:
        super().__init__(message)
        self.kind = kind
        self.retry_after = retry_after


MESSAGES = {
    "no_key": "AI kaliti kiritilmagan. “Sozlamalar” bo‘limida bepul Groq yoki Gemini kalitini kiriting.",
    "auth": "{provider} kaliti qabul qilinmadi. “Sozlamalar” bo‘limida kalitni tekshiring.",
    "denied": "{provider} so‘rovni rad etdi. Kalitni tekshiring. Kalit to‘g‘ri bo‘lsa, tarmoq yoki VPN to‘sqinlik qilayotgan bo‘lishi mumkin.",
    "rate": "{provider} bepul limiti vaqtincha tugadi. Birozdan keyin qayta urinib ko‘ring.",
    "network": "Internetga ulanib bo‘lmadi. Aloqani tekshirib, qayta urinib ko‘ring.",
    "slow": "AI hozir juda sekin javob beryapti. Birozdan keyin qayta urinib ko‘ring.",
    "model": "{provider} modeli topilmadi. models.json faylida model nomini yangilang.",
    "request": "{provider} so‘rovni qabul qilmadi. Tafsiloti data/xatolar.log faylida.",
    "bad_json": "AI javobi buzilib keldi. Qayta urinib ko‘ring.",
    "server": "{provider} serverida nosozlik. Birozdan keyin qayta urinib ko‘ring.",
}
# Bir nechta provayder xato bersa, foydalanuvchiga eng foydali xabar ko‘rsatiladi.
PRIORITY = ("auth", "denied", "rate", "network", "slow", "model", "request", "server", "bad_json", "no_key")


def make_error(kind: str, provider: str = "AI", retry_after: float = 0) -> AIError:
    return AIError(kind, MESSAGES[kind].format(provider=provider), retry_after)


@dataclass(frozen=True)
class Step:
    provider: str
    model: dict


class AIClient:
    def __init__(self, preference: Callable[[], str] = lambda: "auto") -> None:
        self._http = requests.Session()
        self._http.headers["User-Agent"] = f"DeutschMasterAI/{config.APP_VERSION}"
        self._preference = preference
        self._blocked_until: dict[str, float] = {}
        self._slow_until: dict[str, float] = {}
        self.last_model = ""

    # --- tashqi interfeys ----------------------------------------------------
    def available(self) -> dict[str, bool]:
        return {name: bool(config.api_key(p["env_key"])) for name, p in config.models()["providers"].items()}

    def has_any_key(self) -> bool:
        return any(self.available().values())

    def ask_json(self, task: str, system: str, messages: list[dict], schema: dict, *,
                 effort: str = "low", max_tokens: int = 1500) -> dict:
        """messages: [{"role": "user"|"assistant", "text": "..."}]. Sxemaga mos lug‘at (dict) qaytaradi."""
        def call(step: Step) -> dict:
            handler = self._groq_chat if step.provider == "groq" else self._gemini_chat
            return parse_json(handler(step.model, system, messages, schema, effort, max_tokens))

        return self._first_success(task, call)

    def transcribe(self, wav: bytes, languages: list[str], vocabulary: list[str], prompt: str, schema: dict) -> list[str]:
        """Nutq -> matn. languages: aytilishi mumkin bo‘lgan tillar (“uz”, “de”).

        Gemini aralash nutqni bitta matn qilib beradi. Whisper faqat bitta tilda yozadi, shuning uchun u
        har til uchun alohida eshitadi va shuncha variant qaytadi: to‘g‘risini AIEngine tanlaydi.
        """
        def call(step: Step) -> list[str]:
            if step.provider == "groq":
                with ThreadPoolExecutor(len(languages)) as pool:
                    return list(pool.map(lambda lang: self._groq_listen(step.model["id"], wav, lang), languages))
            if step.model["how"] == "speech_model":
                return [self._gemini_listen(step.model["id"], wav, languages, vocabulary)]
            return [self._gemini_listen_chat(step.model["id"], wav, prompt, schema)]

        return [text.strip() for text in self._first_success("stt", call)]

    def read_image(self, jpeg: bytes, prompt: str, schema: dict, max_tokens: int = 4000) -> dict:
        """Suratdagi yozuv -> sxemaga mos lug‘at. prompt da javobning JSON shakli ham yozilgan bo‘lsin: Groq suratli so‘rovda sxemani qabul qilmaydi."""
        def call(step: Step) -> dict:
            return parse_json((self._groq_look if step.provider == "groq" else self._gemini_look)(step.model, jpeg, prompt, schema, max_tokens))

        return self._first_success("vision", call)

    def reset(self) -> None:
        """Kalit almashganda vaqtinchalik bloklarni bekor qiladi."""
        self._blocked_until.clear()
        self._slow_until.clear()

    def test_provider(self, name: str) -> str:
        """Kalitni tekshiradi va ishlagan model nomini qaytaradi."""
        provider = config.models()["providers"][name]
        if not config.api_key(provider["env_key"]):
            raise make_error("no_key")
        last: AIError | None = None
        for model in ({"id": name_, **options} for name_, options in provider["models"].items()):
            handler = self._groq_chat if name == "groq" else self._gemini_chat
            schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False}
            try:
                handler(model, "Return JSON with ok = true.", [{"role": "user", "text": "ping"}], schema, "low", 400)
                return model["id"]
            except AIError as error:
                last = error
                if error.kind in ("auth", "denied", "network"):
                    break
        raise last or make_error("server", provider["title"])

    # --- marshrut ------------------------------------------------------------
    def _steps(self, task: str) -> list[Step]:
        registry = config.models()
        route = registry["routes"][task]
        order = list(route["providers"])
        preferred = self._preference()
        if preferred in order and not route.get("ignore_preference"):
            order.sort(key=lambda name: name != preferred)
        steps = []
        for name in order:
            provider = registry["providers"][name]
            if config.api_key(provider["env_key"]):
                steps += [Step(name, model if isinstance(model, dict) else {"id": model, **provider["models"][model]})
                          for model in provider[route["pool"]]]
        now = time.monotonic()
        return sorted(steps, key=lambda step: self._slow_until.get(step.model["id"], 0) > now)

    def _first_success(self, task: str, call: Callable):
        """Modellarni navbat bilan sinaydi va birinchi kelgan to‘g‘ri javobni qaytaradi.

        Model “patience” soniyada javob bermasa, u to‘xtatilmaydi, lekin yoniga keyingisi ham ishga tushadi. Hammasiga birga “limit” soniya
        beriladi. Ikkala son models.json dagi marshrutda turadi.
        """
        waiting = self._steps(task)
        if not waiting:
            raise make_error("no_key")
        route = config.models()["routes"][task]
        deadline = time.monotonic() + route["limit"]
        answers: queue.Queue = queue.Queue()
        errors: list[AIError] = []
        running: list[Step] = []
        while True:
            step = self._next_step(waiting, errors)
            if step:
                running.append(step)
                threading.Thread(target=_attempt, args=(step, call, answers), daemon=True).start()
            elif not running:
                raise _most_useful(errors)
            left = max(0.0, deadline - time.monotonic())
            try:
                step, result, error = answers.get(timeout=min(left, route["patience"]) if waiting else left)
            except queue.Empty:
                self._slow_until.update({late.model["id"]: time.monotonic() + SLOW_MEMORY for late in running})
                if time.monotonic() >= deadline:
                    raise _most_useful([*errors, make_error("slow")]) from None
                continue
            running.remove(step)
            if error is None:
                self.last_model = step.model["id"]
                return result
            self._remember_failure(step, error, waiting)
            errors.append(error)

    def _next_step(self, waiting: list[Step], errors: list[AIError]) -> Step | None:
        """Navbatdagi model. Limiti tugagani uchun vaqtincha bloklanganlari o‘tkazib yuboriladi."""
        while waiting:
            step = waiting.pop(0)
            if self._blocked_until.get(step.model["id"], 0) <= time.monotonic():
                return step
            errors.append(make_error("rate", config.models()["providers"][step.provider]["title"]))
        return None

    def _remember_failure(self, step: Step, error: Exception, waiting: list[Step]) -> None:
        if not isinstance(error, AIError):
            raise error
        key = step.model["id"]
        log.warning("%s: %s (%s)", key, error, error.kind)
        if error.kind in ("auth", "denied", "network"):  # shu provayderning boshqa modellari ham ishlamaydi
            waiting[:] = [other for other in waiting if other.provider != step.provider]
        elif error.kind == "rate":
            self._blocked_until[key] = time.monotonic() + (error.retry_after or 30)
        elif error.kind == "model":
            self._blocked_until[key] = time.monotonic() + 3600

    # --- HTTP ------------------------------------------------------------------
    def _post(self, provider: str, url: str, **kwargs) -> dict:
        title = config.models()["providers"][provider]["title"]
        try:
            response = self._http.post(url, timeout=TIMEOUT, **kwargs)
        except requests.RequestException as error:
            raise make_error("network") from error
        if response.ok:
            try:
                return response.json()
            except ValueError as error:
                raise make_error("server", title) from error

        body = response.text[:600]
        log.warning("%s HTTP %s: %s", provider, response.status_code, body)
        lowered = body.lower()
        if response.status_code == 401 or "api key not valid" in lowered or "api_key_invalid" in lowered:
            raise make_error("auth", title)
        if response.status_code == 403:
            raise make_error("denied", title)
        if response.status_code == 429 or response.status_code == 413:
            raise make_error("rate", title, _retry_after(response))
        if response.status_code == 404 or "decommissioned" in lowered or "model_not_found" in lowered:
            raise make_error("model", title)
        if response.status_code == 400:
            raise make_error("bad_json" if "json" in lowered and "schema" not in lowered else "request", title)
        raise make_error("server", title)

    def _groq_chat(self, model: dict, system: str, messages: list[dict], schema: dict, effort: str, max_tokens: int) -> str:
        base, key = _endpoint("groq")
        body = {
            "model": model["id"],
            "messages": [{"role": "system", "content": system}]
            + [{"role": m["role"], "content": m["text"]} for m in messages],
            "max_completion_tokens": max_tokens,
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}},
            **model.get("params", {}),
        }
        if model.get("effort"):
            body["reasoning_effort"] = model["effort"][effort]
        data = self._post("groq", f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"})
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as error:
            raise make_error("bad_json") from error

    def _gemini_chat(self, model: dict, system: str, messages: list[dict], schema: dict, effort: str, max_tokens: int) -> str:
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["text"]}]} for m in messages]
        generation = {
            # Gemini o‘ylash tokenlarini ham shu limitga qo‘shadi, shuning uchun zaxira beriladi.
            "maxOutputTokens": max_tokens + 4000,
            "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}},
            **model.get("params", {}),
        }
        if model.get("effort"):
            generation["thinkingConfig"] = {"thinkingLevel": model["effort"][effort]}
        return self._gemini_generate(model["id"], {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": generation,
        })

    def _gemini_generate(self, model_id: str, body: dict) -> str:
        base, key = _endpoint("gemini")
        data = self._post("gemini", f"{base}/models/{model_id}:generateContent", json=body, headers={"x-goog-api-key": key})
        try:
            parts = data["candidates"][0].get("content", {}).get("parts", [])
        except (KeyError, IndexError, AttributeError) as error:
            raise make_error("bad_json") from error
        return "".join(part.get("text", "") for part in parts if not part.get("thought"))

    # --- nutqni tanish --------------------------------------------------------
    def _groq_listen(self, model_id: str, wav: bytes, language: str) -> str:
        """Whisper. Namuna matn (prompt) ataylab berilmaydi: u modelni nemischa eshitishga og‘dirib yuboradi."""
        base, key = _endpoint("groq")
        data = self._post("groq", f"{base}/audio/transcriptions", headers={"Authorization": f"Bearer {key}"},
                          data={"model": model_id, "language": language, "response_format": "json", "temperature": "0"},
                          files={"file": ("nutq.wav", wav, "audio/wav")})
        return str(data.get("text", ""))

    def _gemini_listen(self, model_id: str, wav: bytes, languages: list[str], vocabulary: list[str]) -> str:
        """Nutq uchun maxsus model: o‘zbek tilini biladi va gap ichida til almashsa ham adashmaydi."""
        body = {"contents": [{"role": "user", "parts": [_part("audio/wav", wav)]}]}
        options = {"mode": "VERBATIM", "languageCodes": [LANGUAGE_TAGS[code] for code in languages]}
        if vocabulary:
            options["customVocabulary"] = vocabulary[:50]
        try:
            return self._gemini_generate(model_id, {**body, "generationConfig": {"audioTranscriptionConfig": options}})
        except AIError as error:
            if error.kind != "request":
                raise
            return self._gemini_generate(model_id, body)  # sozlama qo‘llanmasa, model tilni o‘zi aniqlaydi

    def _gemini_listen_chat(self, model_id: str, wav: bytes, prompt: str, schema: dict) -> str:
        """Maxsus model limiti tugaganda oddiy suhbat modeli ham yozib beradi."""
        answer = self._gemini_generate(model_id, {
            "contents": [{"role": "user", "parts": [_part("audio/wav", wav), {"text": prompt}]}],
            "generationConfig": {"responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}},
                                 "thinkingConfig": {"thinkingLevel": "low"}},
        })
        return str(parse_json(answer).get("text", ""))

    # --- suratni o‘qish ---------------------------------------------------------
    def _gemini_look(self, model: dict, jpeg: bytes, prompt: str, schema: dict, max_tokens: int) -> str:
        options = {"maxOutputTokens": max_tokens + 4000, "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}},
                   "thinkingConfig": {"thinkingLevel": model.get("effort", {}).get("low", "low")}}
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}, _part("image/jpeg", jpeg)]}]}
        try:  # mayda qo‘lyozma uchun surat yuqori aniqlikda o‘qiladi
            return self._gemini_generate(model["id"], {**body, "generationConfig": {**options, "mediaResolution": "MEDIA_RESOLUTION_HIGH"}})
        except AIError as error:
            if error.kind != "request":
                raise
            return self._gemini_generate(model["id"], {**body, "generationConfig": options})

    def _groq_look(self, model: dict, jpeg: bytes, prompt: str, _schema: dict, max_tokens: int) -> str:
        base, key = _endpoint("groq")
        picture = f"data:image/jpeg;base64,{base64.b64encode(jpeg).decode('ascii')}"
        body = {"model": model["id"], "max_completion_tokens": max_tokens, "response_format": {"type": "json_object"}, **model.get("params", {}),
                "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": picture}}]}]}
        if model.get("effort"):
            body["reasoning_effort"] = model["effort"]["low"]
        data = self._post("groq", f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"})
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as error:
            raise make_error("bad_json") from error


def _part(kind: str, data: bytes) -> dict:
    return {"inlineData": {"mimeType": kind, "data": base64.b64encode(data).decode("ascii")}}


def _attempt(step: Step, call: Callable, answers: queue.Queue) -> None:
    """Alohida oqimda bitta modeldan so‘raydi."""
    try:
        answers.put((step, call(step), None))
    except Exception as error:  # noqa: BLE001 - xato kutayotgan oqimda ko‘rib chiqiladi
        answers.put((step, None, error))


def _most_useful(errors: list[AIError]) -> AIError:
    return min(errors, key=lambda error: PRIORITY.index(error.kind))


def _endpoint(provider: str) -> tuple[str, str]:
    entry = config.models()["providers"][provider]
    return entry["base_url"].rstrip("/"), config.api_key(entry["env_key"])


def _retry_after(response: requests.Response) -> float:
    header = response.headers.get("retry-after", "")
    if re.fullmatch(r"\d+(\.\d+)?", header):
        return min(float(header), 3600)
    match = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', response.text)
    return float(match.group(1)) if match else 0


def parse_json(text: str) -> dict:
    """Model ba’zan JSON ni ```json ... ``` ichida qaytaradi, shuni ham o‘qiydi."""
    cleaned = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise make_error("bad_json")
    try:
        value = json.loads(cleaned[start:end + 1])
    except ValueError as error:
        raise make_error("bad_json") from error
    if not isinstance(value, dict):
        raise make_error("bad_json")
    return value
