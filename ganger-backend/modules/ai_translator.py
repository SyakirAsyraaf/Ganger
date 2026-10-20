# modules/ai_translator.py
import re
import requests

class AITranslator:
    """
    Translates Kotlin/Java logic to Swift using OpenRouter free models.
    Includes null-safe parsing and an instant local fallback converter if OpenRouter is rate-limited.
    """

    # Proven, high-availability free coding models on OpenRouter
    RELIABLE_FREE_MODELS = [
        "google/gemini-2.0-flash-lite-preview-02-05:free",
        "google/gemini-2.0-pro-exp-02-05:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "qwen/qwen-2.5-coder-32b-instruct:free",
        "deepseek/deepseek-r1:free",
        "mistralai/mistral-7b-instruct:free"
    ]

    def __init__(self, api_key):
        self.api_key = api_key
        self.url = "https://openrouter.ai/api/v1/chat/completions"

    def translate_logic(self, code_string):
        if not code_string or not code_string.strip():
            return "// No logic code provided for translation."

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://127.0.0.1:8000", 
            "X-Title": "Ganger Migration Platform"
        }

        # Try reliable free models first
        for model in self.RELIABLE_FREE_MODELS:
            print(f"🤖 Translating logic using OpenRouter [{model}]...")
            payload = {
                "model": model,
                "max_tokens": 1000,
                "messages": [
                    {
                        "role": "system", 
                        "content": "You are an expert iOS developer. Translate the provided Kotlin/Java logic into valid Swift code. Return ONLY valid Swift code. Do NOT include markdown blocks or explanations."
                    },
                    {
                        "role": "user", 
                        "content": code_string
                    }
                ]
            }

            try:
                response = requests.post(self.url, headers=headers, json=payload, timeout=8)
                if response.status_code == 200:
                    data = response.json()
                    choices = data.get('choices', [])
                    
                    if choices and len(choices) > 0:
                        message = choices[0].get('message', {})
                        content = message.get('content')
                        
                        # 🛡️ Null-safe extraction: Verify content is a non-empty string before calling .strip()
                        if content and isinstance(content, str) and content.strip():
                            result = content.strip()
                            # Clean markdown backticks
                            result = re.sub(r"^```swift\s*", "", result, flags=re.IGNORECASE)
                            result = re.sub(r"^```\s*", "", result)
                            result = re.sub(r"```$", "", result).strip()
                            print(f"✅ AI Translation successful via [{model}]")
                            return result
                
                print(f"⚠️ Model {model} returned status {response.status_code} or empty response, trying next...")
            except Exception as e:
                print(f"⚠️ Error with model {model}: {e}")

        # ⚡ Fallback: If all OpenRouter free models rate-limit (429/503), use instant local rule-based converter
        print("⚡ OpenRouter Free Tier rate-limited. Using Ganger Local Rule-Based Translator...")
        return self._local_rule_translator(code_string)

    def _local_rule_translator(self, kotlin_code):
        """
        Instant local rule-based syntax converter (Kotlin -> Swift) as a zero-downtime fallback.
        """
        swift = kotlin_code
        
        # Convert syntax keywords
        swift = re.sub(r'\bfun\b', 'func', swift)
        swift = re.sub(r'\bval\b', 'let', swift)
        swift = re.sub(r'\bvar\b', 'var', swift)
        swift = re.sub(r'\bprintln\b', 'print', swift)
        swift = re.sub(r'\bprint\b', 'print', swift)

        # Convert types
        swift = re.sub(r':\s*String', ': String', swift)
        swift = re.sub(r':\s*Int', ': Int', swift)
        swift = re.sub(r':\s*Boolean', ': Bool', swift)
        swift = re.sub(r':\s*Double', ': Double', swift)
        swift = re.sub(r':\s*Float', ': Float', swift)

        # Convert Toast / Android specifics
        swift = re.sub(r'Toast\.makeText\(.*?\)\.show\(\)', '// SwiftUI Alert: Toast notification mapped', swift)
        swift = re.sub(r'import android\..*', '// Mapped to Foundation/SwiftUI', swift)

        return f"// Local Rule-Based Translation (Fallback)\n{swift.strip()}"