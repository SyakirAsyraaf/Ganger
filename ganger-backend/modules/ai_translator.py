<<<<<<< HEAD
import os
import random
=======
# ganger-backend/modules/ai_translator.py
>>>>>>> main
import re
import time

import requests


<<<<<<< HEAD
class _AuthError(Exception):
    """API key rejected; there is no point trying other models."""


class AITranslator:
    """
    Translates Kotlin/Java logic into Swift using OpenRouter.

    Design goal: translate_logic() NEVER raises and NEVER hangs.

    - Android XML layouts go straight to StaticMapper (SwiftUI).
    - Kotlin/Java logic is sent to AI models, trying several of them,
      with retries, backoff and an overall time budget.
    - If everything fails, a basic regex converter is used.

    After each call, check:
        translator.last_source  -> "ai:<model>", "static_mapper" or "local"
        translator.last_error   -> why the AI path failed (or None)
    """

    MODELS_URL = "https://openrouter.ai/api/v1/models"
    CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"

    # Used last, after any explicitly given or auto-discovered models.
    DEFAULT_MODELS = ["openrouter/free"]

    SYSTEM_PROMPT = (
        "You are an expert iOS developer. Translate "
        "the provided Kotlin or Java logic into Swift. "
        "Preserve the original behavior where possible. "
        "Replace Android-specific APIs with suitable "
        "iOS equivalents when possible. Identify "
        "unsupported behavior with TODO comments. "
        "Return only Swift code, without Markdown."
    )

    def __init__(
        self,
        api_key=None,
        models=None,
        mapper_rules_path="config/rules.json",
        max_tokens=6000,
        auto_discover_free=True,
        attempts_per_model=2,
        total_timeout=60,
    ):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.explicit_models = list(models) if models else []
        self.mapper_rules_path = mapper_rules_path
        self.max_tokens = max_tokens
        self.auto_discover_free = auto_discover_free
        self.attempts_per_model = max(1, attempts_per_model)
        self.total_timeout = total_timeout
        self.session = requests.Session()

        self.last_source = None
        self.last_error = None
        self._discovered = None  # cache for free-model discovery
        self._good_model = None  # last model that produced usable output
        self._cooldown = {}  # model -> time until which it is skipped

    # ------------------------------------------------------------------
    # Public API (never raises)
    # ------------------------------------------------------------------
    def translate_logic(self, code_string):
        self.last_error = None
        try:
            return self._translate_logic(code_string)
        except Exception as exc:  # last line of defence
            self.last_error = f"Unexpected error: {exc!r}"
            print(f"Unexpected translator error: {exc!r}", flush=True)
            return self._safe_local(code_string)

    # ------------------------------------------------------------------
    # Main flow
    # ------------------------------------------------------------------
    def _translate_logic(self, code_string):
        if not isinstance(code_string, str) or not code_string.strip():
            return "// No logic code provided for translation."
=======
class AITranslator:
    """
    Translates Kotlin/Java Business Logic (UC-21) and Backend/Data Layer (UC-22)
    into Swift using OpenRouter free models with deterministic local rule-based fallbacks.
    """

    RELIABLE_FREE_MODELS = [
        "google/gemini-2.0-flash-lite-preview-02-05:free",
        "google/gemini-2.0-pro-exp-02-05:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "qwen/qwen-2.5-coder-32b-instruct:free",
        "deepseek/deepseek-r1:free",
        "mistralai/mistral-7b-instruct:free",
    ]

    LOGIC_SYSTEM_PROMPT = (
        "You are an expert senior iOS architect. Translate the provided Android Kotlin/Java "
        "business logic (ViewModel, Activity, Fragment, or UseCase) into idiomatic Swift 5.9 "
        "using SwiftUI ObservableObject, @Published properties, and async/await concurrency. "
        "Return ONLY valid Swift code without markdown fences or explanations."
    )

    BACKEND_SYSTEM_PROMPT = (
        "You are an expert senior iOS data & networking engineer. Translate the provided Android "
        "Kotlin/Java backend/data layer (Retrofit API interface, Room DAO/Entity, Repository, "
        "SharedPreferences wrapper, or DTO data models) into idiomatic Swift 5.9 using URLSession "
        "async/await, Codable structs, SwiftData @Model, or UserDefaults. "
        "Return ONLY valid Swift code without markdown fences or explanations."
    )

    def __init__(self, api_key):
        self.api_key = api_key
        self.url = "https://openrouter.ai/api/v1/chat/completions"

    def _call_openrouter(self, system_prompt: str, code_string: str):
        if not self.api_key or not self.api_key.strip():
            return None
>>>>>>> main

        # XML layouts are not "logic"; the static mapper handles them.
        if self._looks_like_xml(code_string):
            self.last_source = "static_mapper"
            return self._static_map_xml(code_string)

        if not self.api_key:
            self.last_error = "OPENROUTER_API_KEY is missing."
            print("Warning: OpenRouter API key missing.", flush=True)
            return self._safe_local(code_string)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
<<<<<<< HEAD
            "HTTP-Referer": "http://localhost",
            "X-Title": "Android-to-iOS Migration Assistant",
        }

        deadline = time.monotonic() + self.total_timeout
        errors = []

        try:
            for model in self._model_candidates(headers):
                if time.monotonic() >= deadline - 3:
                    errors.append("time budget exhausted")
                    break

                try:
                    content, truncated = self._try_model(
                        model, code_string, headers, deadline
                    )
                except _AuthError as exc:
                    errors.append(str(exc))
                    print(f"{exc} Skipping AI translation.", flush=True)
                    break
                except Exception as exc:  # never let one model kill the loop
                    errors.append(f"{model}: {exc!r}")
                    print(f"Model {model} crashed: {exc!r}", flush=True)
                    continue

                if not content:
                    errors.append(f"{model}: no usable content")
                    self._cooldown[model] = time.monotonic() + 300
                    continue

                result = self._clean_code(content)
                if not result or not self._looks_like_swift(result):
                    errors.append(f"{model}: output did not look like Swift")
                    print(f"{model}: output did not look like Swift.", flush=True)
                    self._cooldown[model] = time.monotonic() + 300
                    continue

                if truncated:
                    result += "\n// TODO: model output was truncated; review the end."

                self._good_model = model
                self.last_source = f"ai:{model}"
                print(f"Translation succeeded using {model}.", flush=True)
                return result
        except Exception as exc:
            errors.append(f"model loop failed: {exc!r}")

        self.last_error = "; ".join(errors) or "no models available"
        print(
            f"AI translation unavailable ({self.last_error}); " "using local fallback.",
            flush=True,
        )
        return self._safe_local(code_string)

    # ------------------------------------------------------------------
    # Model selection
    # ------------------------------------------------------------------
    def _model_candidates(self, headers):
        """Explicit models, then discovered free models, then defaults."""
        candidates = list(self.explicit_models)

        if self.auto_discover_free:
            candidates += self._discover_free_models(headers)

        if not self.explicit_models:
            candidates += self.DEFAULT_MODELS

        seen = set()
        unique = []
        for model in candidates:
            if model and model not in seen:
                seen.add(model)
                unique.append(model)

        now = time.monotonic()
        available = [m for m in unique if self._cooldown.get(m, 0) <= now]
        ordered = available or unique

        if self._good_model in ordered:
            ordered.remove(self._good_model)
            ordered.insert(0, self._good_model)
        return ordered

    def _discover_free_models(self, headers):
        """
        Ask OpenRouter which free text models exist right now, preferring
        ones that are not reasoning models (they waste tokens on hidden
        reasoning). Any failure just returns an empty list.
        """
        if self._discovered is not None:
            return self._discovered

        found = []
        try:
            response = self.session.get(
                self.MODELS_URL, headers=headers, timeout=(5, 15)
            )
            if response.status_code == 200:
                items = response.json().get("data") or []
                plain, reasoning = [], []

                for item in items:
                    model_id = item.get("id") or ""
                    pricing = item.get("pricing") or {}
                    is_free = model_id.endswith(":free") or (
                        str(pricing.get("prompt")) == "0"
                        and str(pricing.get("completion")) == "0"
                    )
                    if not is_free or model_id == "openrouter/free":
                        continue
                    if (item.get("context_length") or 0) < 8000:
                        continue

                    blocked = (
                        "lyria",
                        "image",
                        "audio",
                        "tts",
                        "embed",
                        "whisper",
                        "veo",
                    )
                    if any(word in model_id.lower() for word in blocked):
                        continue

                    arch = item.get("architecture") or {}
                    inputs = arch.get("input_modalities") or ["text"]
                    outputs = arch.get("output_modalities") or ["text"]
                    if list(outputs) != ["text"] or "text" not in inputs:
                        continue

                    params = item.get("supported_parameters") or []
                    (reasoning if "reasoning" in params else plain).append(model_id)

                found = (plain + reasoning)[:5]
        except Exception as exc:
            print(f"Could not list free models: {exc!r}", flush=True)

        self._discovered = found
        return found

    # ------------------------------------------------------------------
    # One model: retries, backoff, parsing
    # ------------------------------------------------------------------
    def _build_payload(self, model, code_string, use_reasoning):
        payload = {
            "model": model,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": code_string},
            ],
        }
        if use_reasoning:
            # Keeps reasoning models from burning the whole budget on
            # hidden reasoning. Not every model accepts it.
            payload["reasoning"] = {"effort": "low"}
        return payload

    def _try_model(self, model, code_string, headers, deadline):
        """Return (content, truncated). content is None if this model failed."""
        use_reasoning = True
        attempt = 1

        while attempt <= self.attempts_per_model:
            remaining = deadline - time.monotonic()
            if remaining <= 3:
                return None, False

            payload = self._build_payload(model, code_string, use_reasoning)

            try:
                response = self.session.post(
                    self.CHAT_URL,
                    headers=headers,
                    json=payload,
                    timeout=(5, min(90, remaining)),
                )
            except requests.RequestException as exc:
                print(
                    f"{model}: network error on attempt {attempt}: {exc}",
                    flush=True,
                )
                self._backoff(attempt, None, deadline)
                attempt += 1
                continue

            status = response.status_code

            if status in (401, 403):
                raise _AuthError(f"OpenRouter rejected the API key (HTTP {status}).")

            # The model may not support "reasoning"; retry once without it
            # (this does not use up a normal attempt).
            if status == 400 and use_reasoning:
                use_reasoning = False
                continue

            if status == 429 or status >= 500:
                print(f"{model}: HTTP {status} on attempt {attempt}.", flush=True)
                self._backoff(attempt, response.headers.get("Retry-After"), deadline)
                attempt += 1
                continue

            if status != 200:
                print(
                    f"{model}: HTTP {status}: {response.text[:200]}",
                    flush=True,
                )
                return None, False

            return self._parse_response(model, response)

        return None, False

    def _parse_response(self, model, response):
        """Return (content, truncated); never raises on odd payloads."""
        try:
            data = response.json()
        except ValueError:
            print(f"{model}: response was not JSON.", flush=True)
            return None, False

        if not isinstance(data, dict):
            return None, False

        choices = data.get("choices") or []

        # OpenRouter can return HTTP 200 with an "error" object.
        if not choices:
            error = data.get("error")
            if error:
                message = error.get("message") if isinstance(error, dict) else error
                print(f"{model}: error in 200 response: {message}", flush=True)
            else:
                print(f"{model}: returned no choices.", flush=True)
            return None, False

        choice = choices[0] or {}
        finish_reason = choice.get("finish_reason")
        message = choice.get("message") or {}
        content = message.get("content")

        # Some providers return content as a list of parts.
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )

        if not isinstance(content, str) or not content.strip():
            if finish_reason == "length":
                print(
                    f"{model}: hit the token limit before producing content "
                    "(probably spent on reasoning).",
                    flush=True,
                )
            else:
                print(f"{model}: returned empty content.", flush=True)
            return None, False

        return content, finish_reason == "length"

    @staticmethod
    def _backoff(attempt, retry_after, deadline):
        """Sleep a short, bounded time without overrunning the deadline."""
        try:
            delay = float(retry_after) if retry_after else 2**attempt
        except ValueError:
            delay = 2**attempt

        delay = min(delay, 6) + random.random()
        delay = min(delay, max(0, deadline - time.monotonic() - 3))
        if delay > 0:
            time.sleep(delay)

    # ------------------------------------------------------------------
    # Helpers and fallbacks
    # ------------------------------------------------------------------
    @staticmethod
    def _looks_like_swift(text):
        """Cheap sanity check so prose or garbage is not returned as code."""
        return bool(
            re.search(
                r"\b(func|let|var|class|struct|enum|import|extension|protocol|return)\b|//",
                text,
            )
        )

    @staticmethod
    def _looks_like_xml(text):
        stripped = text.strip()
        return stripped.startswith("<") and stripped.endswith(">")

    def _static_map_xml(self, xml_string):
        """Convert an Android XML layout with StaticMapper."""
        try:
            try:
                from static_mapper import StaticMapper
            except ImportError:
                from .static_mapper import StaticMapper

            return StaticMapper(self.mapper_rules_path).map_ui(xml_string)
        except Exception as exc:
            self.last_error = f"StaticMapper unavailable: {exc}"
            return f"// StaticMapper unavailable: {exc}"

    def _safe_local(self, code):
        """Local fallback that cannot raise."""
        self.last_source = "local"
        try:
            return self._local_rule_translator(code)
        except Exception as exc:
            return f"// Local fallback failed: {exc}\n{code}"

    @staticmethod
    def _clean_code(content):
        """Remove Markdown code fences if the model adds them."""
        content = content.strip()

        content = re.sub(
            r"\A```(?:swift)?[ \t]*\r?\n?",
            "",
            content,
            flags=re.IGNORECASE,
        )

        content = re.sub(r"\r?\n?```[ \t]*\Z", "", content)
        return content.strip()

    def _local_rule_translator(self, code):
        """
        Performs a few simple syntax substitutions.
        This is NOT a complete Kotlin/Java-to-Swift translator.
        """
        if not isinstance(code, str):
            return "// No logic code provided for translation."

        swift = code

        # Common Kotlin syntax substitutions.
        swift = re.sub(r"\bfun\b", "func", swift)
        swift = re.sub(r"\bval\b", "let", swift)
        swift = re.sub(r"\bprintln\b", "print", swift)
        swift = re.sub(r"\bBoolean\b", "Bool", swift)

        # Kotlin function return types use ': Type';
        # Swift function return types use '-> Type'.
        swift = re.sub(
            r"\)\s*:\s*(String|Int|Bool|Double|Float|Unit)\s*\{",
            lambda match: (
                ") {" if match.group(1) == "Unit" else f") -> {match.group(1)} {{"
            ),
            swift,
        )

        # Flag imports and APIs that need manual conversion.
        lines = []

        for line in swift.splitlines():
            if re.match(r"\s*import\s+android(?:\.|\s|$)", line):
                lines.append("// TODO: Replace Android import with an iOS equivalent.")
            else:
                lines.append(line)

        return (
            "// Experimental local conversion; review before use.\n"
            + "\n".join(lines).strip()
        )


if __name__ == "__main__":
    # Quick self-test: python ai_translator.py
    translator = AITranslator()
    sample = "fun add(a: Int, b: Int): Int { return a + b }"
    print(translator.translate_logic(sample))
    print("\nsource:", translator.last_source)
    print("last_error:", translator.last_error)
=======
            "HTTP-Referer": "http://127.0.0.1:8000",
            "X-Title": "Ganger Migration Platform",
        }

        for model in self.RELIABLE_FREE_MODELS:
            payload = {
                "model": model,
                "max_tokens": 1400,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": code_string},
                ],
            }
            try:
                response = requests.post(self.url, headers=headers, json=payload, timeout=8)
                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content")
                        if content and isinstance(content, str) and content.strip():
                            result = content.strip()
                            result = re.sub(r"^```swift\s*", "", result, flags=re.IGNORECASE)
                            result = re.sub(r"^```\s*", "", result)
                            result = re.sub(r"```$", "", result).strip()
                            return result
            except Exception:
                continue
        return None

    # UC-21: Translate Business Logic to Swift
    def translate_logic(self, code_string: str, filename: str = "") -> str:
        if not code_string or not code_string.strip():
            return "// No business logic code provided for translation."

        ai_output = self._call_openrouter(self.LOGIC_SYSTEM_PROMPT, code_string)
        if ai_output:
            return ai_output

        return self._local_logic_translator(code_string, filename)

    # UC-22: Translate Backend and Data Layer to Swift
    def translate_backend_layer(self, code_string: str, filename: str = "") -> str:
        if not code_string or not code_string.strip():
            return "// No backend or data layer code provided for translation."

        ai_output = self._call_openrouter(self.BACKEND_SYSTEM_PROMPT, code_string)
        if ai_output:
            return ai_output

        return self._local_backend_translator(code_string, filename)

    def _base_kotlin_to_swift_syntax(self, code: str) -> str:
        swift = code
        swift = re.sub(r"^package\s+[\w.]+;?\s*$", "", swift, flags=re.MULTILINE)
        swift = re.sub(r"^import\s+[\w.*]+;?\s*$", "", swift, flags=re.MULTILINE)

        # Keywords & declarations
        swift = re.sub(r"\bsuspend\s+fun\b", "func", swift)
        swift = re.sub(r"\boverride\s+fun\b", "func", swift)
        swift = re.sub(r"\bprivate\s+fun\b", "private func", swift)
        swift = re.sub(r"\bfun\b", "func", swift)
        swift = re.sub(r"\bval\b", "let", swift)
        swift = re.sub(r"\bvar\b", "var", swift)
        swift = re.sub(r"\bprintln\b", "print", swift)
        swift = re.sub(r"\bnull\b", "nil", swift)
        swift = re.sub(r"\bthis\b", "self", swift)

        # Common Android/Kotlin types -> Swift
        swift = re.sub(r":\s*Boolean\b", ": Bool", swift)
        swift = re.sub(r":\s*List<([^>]+)>", r": [\1]", swift)
        swift = re.sub(r":\s*ArrayList<([^>]+)>", r": [\1]", swift)
        swift = re.sub(r":\s*MutableList<([^>]+)>", r": [\1]", swift)
        swift = re.sub(r":\s*Map<([^,]+),\s*([^>]+)>", r": [\1: \2]", swift)
        swift = re.sub(r"\bMutableLiveData<([^>]+)>\([^)]*\)", r"@Published var state: \1?", swift)
        swift = re.sub(r"\bMutableStateFlow<([^>]+)>\(([^)]*)\)", r"@Published var state: \1 = \2", swift)
        swift = re.sub(
            r"Toast\.makeText\(.*?\)\.show\(\)",
            "// SwiftUI Alert: Toast message mapped to state alert",
            swift,
        )
        return swift.strip()

    def _local_logic_translator(self, kotlin_code: str, filename: str = "") -> str:
        swift = self._base_kotlin_to_swift_syntax(kotlin_code)
        swift = re.sub(
            r"\bclass\s+(\w+)\s*:\s*(?:Android)?ViewModel\s*\([^)]*\)",
            r"@MainActor\nfinal class \1: ObservableObject",
            swift,
        )
        swift = re.sub(
            r"\bclass\s+(\w+)\s*:\s*(?:AppCompatActivity|ComponentActivity|Fragment)\s*\([^)]*\)",
            r"struct \1View: View",
            swift,
        )
        header = (
            f"// Translated Business Logic (Swift 5.9 / Combine)\n"
            f"// Source: {filename or 'LogicModule.kt'}\n"
            f"import Foundation\n"
            f"import Combine\n\n"
        )
        return header + swift

    def _local_backend_translator(self, kotlin_code: str, filename: str = "") -> str:
        swift = self._base_kotlin_to_swift_syntax(kotlin_code)

        # Convert Kotlin data class -> Swift Codable struct
        swift = re.sub(
            r"\bdata\s+class\s+(\w+)\s*\(([\s\S]*?)\)",
            self._convert_data_class_to_codable,
            swift,
        )

        # Convert Retrofit @GET / @POST interfaces into URLSession async service stubs
        if re.search(r"@(?:GET|POST|PUT|DELETE)\b", kotlin_code):
            endpoints = re.findall(
                r'@(GET|POST|PUT|DELETE)\(\s*["\']([^"\']+)["\']\s*\)\s*(?:suspend\s+)?fun\s+(\w+)\s*\(([^)]*)\)(?:\s*:\s*([^\n{]+))?',
                kotlin_code,
            )
            iface_match = re.search(r"\binterface\s+(\w+)", kotlin_code)
            service_name = iface_match.group(1) if iface_match else "APIService"

            methods_swift = []
            for http_method, route, fn_name, _params, ret_type in endpoints:
                clean_ret = (ret_type or "Data").strip()
                clean_ret = re.sub(r"^Response<(.+)>$", r"\1", clean_ret)
                clean_ret = re.sub(r"^Call<(.+)>$", r"\1", clean_ret)
                clean_ret = re.sub(r"^List<(.+)>$", r"[\1]", clean_ret)
                methods_swift.append(
                    f'    func {fn_name}() async throws -> {clean_ret} {{\n'
                    f'        guard let url = URL(string: baseURL + "{route}") else {{ throw URLError(.badURL) }}\n'
                    f'        var request = URLRequest(url: url)\n'
                    f'        request.httpMethod = "{http_method}"\n'
                    f'        let (data, _) = try await URLSession.shared.data(for: request)\n'
                    f'        return try JSONDecoder().decode({clean_ret}.self, from: data)\n'
                    f'    }}'
                )

            if methods_swift:
                return (
                    f"// Translated Backend Network Layer (URLSession + Codable)\n"
                    f"// Source: {filename or 'ApiService.kt'}\n"
                    f"import Foundation\n\n"
                    f"final class {service_name} {{\n"
                    f'    private let baseURL = "[https://api.example.com/](https://api.example.com/)"\n\n'
                    + "\n\n".join(methods_swift)
                    + "\n}"
                )

        # Convert Room @Entity -> SwiftData @Model
        if "@Entity" in kotlin_code:
            swift = re.sub(r"@Entity(?:\([^)]*\))?", "@Model", swift)
            swift = re.sub(r"@PrimaryKey(?:\([^)]*\))?", "@Attribute(.unique)", swift)
            return (
                f"// Translated Persistence Entity (SwiftData)\n"
                f"// Source: {filename or 'Entity.kt'}\n"
                f"import Foundation\n"
                f"import SwiftData\n\n"
                + swift
            )

        # Convert SharedPreferences -> UserDefaults wrapper
        if "SharedPreferences" in kotlin_code:
            swift = swift.replace("SharedPreferences", "UserDefaults")

        header = (
            f"// Translated Backend & Data Layer (Swift 5.9)\n"
            f"// Source: {filename or 'DataLayer.kt'}\n"
            f"import Foundation\n\n"
        )
        return header + swift

    def _convert_data_class_to_codable(self, match) -> str:
        struct_name = match.group(1)
        raw_params = match.group(2)
        lines = []
        for param in raw_params.split(","):
            cleaned = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", param).strip()
            cleaned = re.sub(r"\b(?:val|var)\b\s*", "", cleaned).strip()
            if cleaned:
                lines.append(f"    let {cleaned}")
        body = "\n".join(lines) if lines else "    // Properties"
        return f"struct {struct_name}: Codable, Identifiable {{\n{body}\n}}"
>>>>>>> main
