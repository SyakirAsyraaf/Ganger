"""Run with:  cd ganger-backend && python -m pytest tests -q   (or: python tests/test_conversion.py)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for k in ("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)

import kt_samples as K
from modules.kotlin_rules import KotlinToSwift
from modules.data_layer_rules import DataLayerTranslator
from modules.static_mapper import StaticMapper
from modules.swift_check import check_swift_syntax
from modules.ai_translator import AITranslator

RETROFIT = '''data class User(@SerializedName("user_name") val name: String, val id: Int, val email: String?)
data class LoginRequest(val email: String, val password: String)
interface ApiService {
    @GET("users/{id}") suspend fun getUser(@Path("id") id: Int, @Query("q") q: String?): Response<User>
    @POST("login") suspend fun login(@Body req: LoginRequest): Response<User>
}'''
LAYOUT = '''<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android" android:orientation="vertical" android:padding="16dp">
<TextView android:text="@string/hi"/><EditText android:id="@+id/userEmail" android:hint="Email" android:inputType="textEmailAddress"/>
<Button android:id="@+id/btnLogin" android:text="Log in"/></LinearLayout>'''


def assert_parses(code):
    r = check_swift_syntax(code)
    assert r["available"], "install tree-sitter-swift"
    assert r["ok"], r["errors"]


def test_viewmodel():
    code = KotlinToSwift().translate(K.VM, "VM.kt")["code"]
    assert_parses(code)
    for needle in ("ObservableObject", "@Published private(set) var isLoading: Bool", "Task {", "try await repo.login", "-> Bool", "switch code"):
        assert needle in code, needle
    for bad in ("fun ", "viewModelScope", "StateFlow", "MutableLiveData", ": Boolean"):
        assert bad not in code, bad


def test_activity():
    assert_parses(KotlinToSwift().translate(K.ACT, "A.kt")["code"])


def test_retrofit_keeps_params_and_models():
    code = DataLayerTranslator().translate(RETROFIT, "Api.kt")["code"]
    assert_parses(code)
    for needle in ("struct User: Codable, Identifiable", 'case name = "user_name"', "func getUser(_ id: Int, _ q: String? = nil)",
                   'baseURL + "users/\\(id)"', "encoder.encode(req)", "decoder.decode(User.self"):
        assert needle in code, needle
    assert "](" not in code.split("baseURL = ")[1].split("\n")[0]  # no markdown-link corruption


def test_ui_resources_and_escaping():
    res = {"strings": {"hi": 'Say "hi"'}, "colors": {}}
    b = StaticMapper("config/rules.json").generate_swiftui_bundle(LAYOUT, "ActivityLoginView", resources=res)
    assert b["syntax_ok"] is True, b["warnings"]
    assert 'Text("Say \\"hi\\"")' in b["swift_code"]
    assert "Color(hex" not in b["swift_code"]
    assert b["swift_code"].count(".padding(16)") == 1
    assert ".keyboardType(.emailAddress)" in b["swift_code"]


def test_ai_repair_and_fallback():
    t = AITranslator(api_key="k"); t._models = ["m"]
    seq = iter(["class A(x: Int) { fun f() {} }", "import Foundation\nfinal class A { func f() {} }"])
    t._call_openrouter = lambda m, s, msgs: (next(seq), m, False)
    r = t.translate_logic_ex("class A {\n fun f() {}\n}", "A.kt")
    assert r["engine"] == "ai" and r["syntax_ok"] is True
    def boom(*a, **k): raise RuntimeError("401")
    t._call_openrouter = boom
    r = t.translate_logic_ex("class A {\n fun f() {\n }\n}", "A.kt")
    assert r["engine"] == "rules" and any("AI translation failed" in w for w in r["warnings"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
