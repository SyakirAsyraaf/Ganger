# ganger-backend/modules/ai_translator.py
import re
import requests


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

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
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