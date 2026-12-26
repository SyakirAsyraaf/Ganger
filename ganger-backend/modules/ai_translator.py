# ganger-backend/modules/ai_translator.py
"""
Kotlin/Java -> Swift translation.

Pipeline for every file:
  1. Try an LLM (Anthropic if ANTHROPIC_API_KEY is set, then OpenRouter models).
  2. Validate the result with a real Swift parser (tree-sitter-swift).
  3. If it fails to parse, ask the model once more with the parser errors.
  4. If AI is unavailable / still invalid, fall back to the rule-based translators.

`translate_logic_ex` / `translate_backend_ex` return a dict with the code AND how it was
produced, so the API can report honestly (engine, model, syntax_ok, warnings).
`translate_logic` / `translate_backend` keep returning plain strings for old callers.
"""

import os
import re
import requests

from modules.swift_check import check_swift_syntax
from modules.kotlin_rules import KotlinToSwift
from modules.data_layer_rules import DataLayerTranslator
from modules.java_rules import JavaToSwift
from modules.kotlin_ast import KotlinAstTranslator, _PARSER as _KOTLIN_PARSER

_KOTLIN_AST = _KOTLIN_PARSER is not None

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

# Used only if live discovery fails. Override with GANGER_MODELS=comma,separated,ids
STATIC_FREE_MODELS = [
    "qwen/qwen3-coder:free",
    "deepseek/deepseek-chat-v3.1:free",
    "meta-llama/llama-3.3-70b-instruct:free",
]

COMMON_RULES = """You are a senior iOS engineer migrating an Android app to native iOS.
Output ONLY valid Swift 5.9+ source code. No markdown fences, no explanations.
Hard rules:
- Must compile: no Kotlin syntax may remain (no `fun`, `val`, `->` return types, `?:`, `!!`, `null`, `when`).
- Keep every public type/function name and behaviour. Do not invent features. Do not drop code.
- Keep function parameters positional using `_` labels (Kotlin call sites are positional).
- If something has no safe equivalent, keep the surrounding code compiling and add a `// TODO(manual): ...` comment.
- Use `import Foundation` (+ `Combine` / `SwiftData` / `SwiftUI` only when used)."""

LOGIC_PROMPT = (
    COMMON_RULES
    + """
Mapping guide:
- ViewModel/Activity/Fragment -> `@MainActor final class X: ObservableObject`; var state -> `@Published`.
- MutableStateFlow/MutableLiveData -> `@Published private(set) var`; drop the public read-only alias.
- viewModelScope.launch / lifecycleScope.launch -> `Task { }`; suspend fun -> `async`; add `try await` on async/throwing calls.
- Coroutines withContext(Dispatchers.Main) -> `await MainActor.run { }`.
- Kotlin string templates -> Swift interpolation; when -> switch; List/Map/Set -> [T]/[K: V]/Set<T>.
- Toast/Intent/startActivity/Context -> `// TODO(manual)` comment with the intent of the code.
- SharedPreferences -> UserDefaults; Room -> SwiftData; Hilt/Dagger injection -> plain init parameters."""
)

BACKEND_PROMPT = COMMON_RULES + """
Mapping guide:
- Retrofit interface -> `final class` using URLSession async/await. Honour @Path, @Query, @Header, @Body, @Field,
  HTTP verb, base URL and the declared return type (`Response<T>` -> `T`). Check the HTTP status code.
- data class -> `Codable` struct (`Identifiable` only if it has `id`); @SerializedName -> CodingKeys.
- Room @Entity -> SwiftData `@Model final class`; @Dao -> `protocol` with the SQL kept as comments.
- Keep ALL data classes found in the file in the output."""


class AITranslator:
    def __init__(
        self,
        api_key: str = None,
        anthropic_key: str = None,
        models=None,
        timeout: int = 90,
    ):
        self.openrouter_key = (
            api_key if api_key is not None else os.environ.get("OPENROUTER_API_KEY", "")
        )
        self.anthropic_key = (
            anthropic_key
            if anthropic_key is not None
            else os.environ.get("ANTHROPIC_API_KEY", "")
        )
        self.anthropic_model = os.environ.get(
            "GANGER_ANTHROPIC_MODEL", "claude-sonnet-4-6"
        )
        env_models = [
            m.strip()
            for m in os.environ.get("GANGER_MODELS", "").split(",")
            if m.strip()
        ]
        self._models = models or env_models or None
        self.timeout = int(os.environ.get("GANGER_AI_TIMEOUT", timeout))
        self.max_tokens = int(os.environ.get("GANGER_AI_MAX_TOKENS", 8000))
        self.last_errors = []

    # ------------------------------------------------------------ status
    @property
    def ai_enabled(self) -> bool:
        return bool(self.openrouter_key or self.anthropic_key)

    def status(self) -> dict:
        return {
            "anthropic": bool(self.anthropic_key),
            "openrouter": bool(self.openrouter_key),
            "swift_syntax_check": check_swift_syntax("let x = 1")["available"],
        }

    # ------------------------------------------------------------ models
    def _openrouter_models(self) -> list:
        if self._models:
            return self._models
        try:
            r = requests.get(OPENROUTER_MODELS_URL, timeout=10)
            data = r.json().get("data", [])
            free = [m for m in data if str(m.get("id", "")).endswith(":free")]
            pref = (
                "coder",
                "qwen",
                "deepseek",
                "llama",
                "gpt-oss",
                "gemini",
                "mistral",
            )
            free.sort(
                key=lambda m: (
                    not any(p in m["id"] for p in pref),
                    -(m.get("context_length") or 0),
                )
            )
            ids = [m["id"] for m in free[:5]]
            if ids:
                self._models = ids
                return ids
        except Exception as e:
            self.last_errors.append(f"model discovery failed: {e}")
        self._models = list(STATIC_FREE_MODELS)
        return self._models

    # ------------------------------------------------------------ calls
    def _call_anthropic(self, system: str, messages: list):
        r = requests.post(
            ANTHROPIC_URL,
            headers={
                "x-api-key": self.anthropic_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": self.anthropic_model,
                "max_tokens": self.max_tokens,
                "system": system,
                "messages": messages,
            },
            timeout=self.timeout,
        )
        r.raise_for_status()
        j = r.json()
        text = "".join(b.get("text", "") for b in j.get("content", []))
        return text, self.anthropic_model, j.get("stop_reason") == "max_tokens"

    def _call_openrouter(self, model: str, system: str, messages: list):
        r = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {self.openrouter_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": 0.1,
                "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}] + messages,
            },
            timeout=self.timeout,
        )
        r.raise_for_status()
        ch = r.json()["choices"][0]
        return (
            ch["message"]["content"] or "",
            model,
            ch.get("finish_reason") == "length",
        )

    def _providers(self):
        if self.anthropic_key:
            yield "anthropic", None
        if self.openrouter_key:
            for m in self._openrouter_models():
                yield "openrouter", m

    @staticmethod
    def _clean(text: str) -> str:
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
        m = re.search(r"```(?:swift)?\s*\n(.*?)```", text, re.S)
        if m:
            return m.group(1).strip()
        return re.sub(r"^```(?:swift)?|```$", "", text.strip(), flags=re.M).strip()

    # ------------------------------------------------------------ core
    def _translate(
        self, system: str, code: str, filename: str, rules_fn, kind: str
    ) -> dict:
        self.last_errors = []
        warnings = []
        lang = "java" if filename.endswith(".java") else "kotlin"
        user = f"File: {filename or 'Source'}\n\n```{lang}\n{code}\n```"
        messages = [{"role": "user", "content": user}]

        for provider, model in self._providers():
            try:
                call = (
                    (lambda msgs: self._call_anthropic(system, msgs))
                    if provider == "anthropic"
                    else (lambda msgs, m=model: self._call_openrouter(m, system, msgs))
                )
                raw, used, truncated = call(messages)
                if truncated:
                    self.last_errors.append(f"{used}: output truncated")
                    continue
                swift = self._clean(raw)
                if len(swift) < 20:
                    self.last_errors.append(f"{used}: empty response")
                    continue
                check = check_swift_syntax(swift)
                if check["ok"] is False:  # one repair round with parser feedback
                    errs = "\n".join(
                        f"line {e['line']}: {e['text']}" for e in check["errors"]
                    )
                    repair = messages + [
                        {"role": "assistant", "content": swift},
                        {
                            "role": "user",
                            "content": f"That Swift has syntax errors:\n{errs}\nReturn the corrected complete file only.",
                        },
                    ]
                    raw2, used, truncated2 = call(repair)
                    swift2 = self._clean(raw2)
                    check2 = check_swift_syntax(swift2)
                    if (
                        not truncated2
                        and len(swift2) > 20
                        and check2["ok"] is not False
                    ):
                        swift, check = swift2, check2
                if check["ok"] is False:
                    warnings.append(
                        "AI output still had syntax errors: "
                        + "; ".join(e["text"] for e in check["errors"][:3])
                    )
                    self.last_errors.append(f"{used}: syntax errors after repair")
                    continue
                return {
                    "code": swift,
                    "engine": "ai",
                    "model": used,
                    "syntax_ok": check["ok"],
                    "warnings": warnings,
                }
            except Exception as e:  # network, auth, rate limit, bad JSON...
                self.last_errors.append(
                    f"{provider}:{model or self.anthropic_model}: {str(e)[:120]}"
                )

        # ---- fallback: deterministic rules
        # The Kotlin rule translators cannot read Java, so Java has its own
        if lang == "java":
            rules_fn = JavaToSwift(index=getattr(self, "_index", None)).translate
            try:
                res = rules_fn(code, filename)
            except Exception as exc:
                warnings.append(f"Java translator failed ({type(exc).__name__}); the original is kept as comments.")
                res = {"code": "// TODO(manual): could not translate\n" + "\n".join("// " + l for l in code.split("\n")) + "\n", "warnings": []}
        else:
            res = None
            special = kind == "backend" and re.search(r"@(?:GET|POST|PUT|DELETE|PATCH|Entity|Dao)\b", code)
            if _KOTLIN_AST and not special:  # syntax-tree translator first; regex rules only as a fallback
                try:
                    ast_res = KotlinAstTranslator(index=getattr(self, "_index", None)).translate(code, filename)
                    if check_swift_syntax(ast_res["code"])["ok"] is not False:
                        res = ast_res
                    else:
                        warnings.append("The syntax-tree translator produced invalid Swift for this file; used the simpler fallback rules.")
                except Exception as exc:  # never let one file break the whole migration
                    warnings.append(f"Kotlin syntax-tree translator failed ({type(exc).__name__}); used the fallback rules.")
            if res is None:
                res = rules_fn(code, filename)
        if self.ai_enabled:
            warnings.append(
                "AI translation failed ("
                + "; ".join(self.last_errors[-3:])
                + "); used rule-based translation."
            )
        else:
            warnings.append(
                "No AI key configured (set ANTHROPIC_API_KEY or OPENROUTER_API_KEY in .env); used rule-based translation."
            )
        check = check_swift_syntax(res["code"])
        if check["ok"] is False:
            warnings.append(
                "Rule-based output has syntax issues near: "
                + "; ".join(e["text"] for e in check["errors"][:3])
            )
        return {
            "code": res["code"],
            "engine": "rules",
            "model": None,
            "syntax_ok": check["ok"],
            "warnings": warnings + res.get("warnings", []),
        }

    # ------------------------------------------------------------ public API
    def translate_logic_ex(self, code: str, filename: str = "", index=None) -> dict:
        self._index = index
        return self._translate(
            LOGIC_PROMPT,
            code,
            filename,
            lambda c, f: KotlinToSwift().translate(c, f),
            "logic",
        )

    def translate_backend_ex(self, code: str, filename: str = "", index=None) -> dict:
        self._index = index
        return self._translate(
            BACKEND_PROMPT,
            code,
            filename,
            lambda c, f: DataLayerTranslator().translate(c, f),
            "backend",
        )

    def translate_logic(self, code_string: str, filename: str = "") -> str:
        return self.translate_logic_ex(code_string, filename)["code"]

    def translate_backend_layer(self, code_string: str, filename: str = "") -> str:
        return self.translate_backend_ex(code_string, filename)["code"]
