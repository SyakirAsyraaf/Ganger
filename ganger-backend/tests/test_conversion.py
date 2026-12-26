"""Run with:  cd ganger-backend && python -m pytest tests -q   (or: python tests/test_conversion.py)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for k in ("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)

import kt_samples as K
import java_samples as J
from modules.java_rules import JavaToSwift
from modules.project_index import ProjectIndex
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


def test_java_files_that_failed_in_ci():
    for name, src in J.SAMPLES.items():
        code = JavaToSwift().translate(src, name + ".java")["code"]
        assert_parses(code)
        live = "\n".join(l for l in code.split("\n") if not l.strip().startswith("//"))  # comments keep original Java
        for bad in ("extends ", "implements ", " new ", "@interface", "-1L", "1.5f", "160f"):
            assert bad not in live, (name, bad)
    idx = ProjectIndex()
    for src in (J.DATA_MANAGER, J.APP_DATA_MANAGER, J.OPTION):
        idx.add_java(src)
    app = JavaToSwift(index=idx).translate(J.APP_DATA_MANAGER, "A.java")["code"]
    assert_parses(app)
    assert "init(" in app and "class AppDataManager: DataManager" in app
    live = "\n".join(l for l in app.split("\n") if not l.strip().startswith("//"))
    for bad in (" extends ", " implements ", " new "):
        assert bad not in live, bad
    ent = JavaToSwift(index=idx).translate(J.OPTION, "Option.java")["code"]
    assert_parses(ent)


def test_java_cross_file_override_and_statics():
    base = "public class Base { public void run() {} public static final int LIMIT = 3; }"
    iface = "public interface Callback { void done(); }"
    child = ("public class Child extends Base implements Callback {\n"
             "  @Override public void run() { int x = LIMIT; }\n  @Override public void done() { }\n}")
    idx = ProjectIndex()
    for src in (base, iface, child):
        idx.add_java(src)
    code = JavaToSwift(index=idx).translate(child, "Child.java")["code"]
    assert_parses(code)
    assert "override func run()" in code            # overrides a class method
    assert "override func done" not in code         # implements an interface method
    assert "Base.LIMIT" in code                     # inherited static needs its type prefix


def test_java_equals_hashcode_and_nulls():
    src = ("public class P { private String name; public String find(String k) { if (k == null) return null; return name; }\n"
           "  public boolean same(P o) { return !name.equals(o.name); } }")
    code = JavaToSwift().translate(src, "P.java")["code"]
    assert_parses(code)
    assert "-> String!" in code        # returns null -> implicitly unwrapped optional
    assert "!(name == o.name)" in code or "name != o.name" in code


def test_kotlin_ast_viewmodel():
    from modules.kotlin_ast import KotlinAstTranslator
    code = KotlinAstTranslator().translate(K.VM, "VM.kt")["code"]
    assert_parses(code)
    for needle in ("ObservableObject", "@Published private(set) var isLoading: Bool", "Task {", "try await repo.login", "switch code"):
        assert needle in code, needle
    live = "\n".join(l for l in code.split("\n") if not l.strip().startswith("//"))
    for bad in ("fun ", "viewModelScope", "StateFlow", "MutableLiveData", ": Boolean"):
        assert bad not in live, bad


KT_RICH = '''
data class User(val id: Int, val name: String?, val tags: List<String> = emptyList())
sealed interface Ui { object Loading : Ui; data class Ok(val x: Int) : Ui }
enum class Color(val rgb: Int) { RED(1), GREEN(2) }
class Repo(private val api: Api) {
    companion object { const val TAG = "Repo" }
    suspend fun load(id: String): User? {
        val u = api.get(id) ?: return null
        if (id == null) { return null }
        return u
    }
    fun tag() = TAG
}
'''


def test_kotlin_ast_declarations():
    from modules.kotlin_ast import KotlinAstTranslator
    code = KotlinAstTranslator().translate(KT_RICH, "R.kt")["code"]
    assert_parses(code)
    assert "struct User" in code and "func copy(" in code
    assert "protocol Ui" in code and "struct Ui_Ok" in code           # nested types hoisted out of the protocol
    assert "enum Color: CaseIterable" in code and "var rgb: Int" in code
    assert "static let TAG" in code and "Repo.TAG" in code            # companion const qualified
    assert "guard let u = try await api.get(id)" in code              # elvis-return -> guard let


def test_kotlin_type_syntax_normalised():
    from modules.kotlin_rules import convert_type
    assert convert_type("suspend () -> Unit") == "() async throws -> Void"
    assert convert_type("Foo.(Int) -> String") == "(Foo, Int) -> String"
    assert convert_type("Map<String, *>") == "[String: Any]"
    assert convert_type("List<out Foo>") == "[Foo]"


def test_number_literals_kotlin():
    code = KotlinToSwift().translate("class A {\n    val big: Long = 5L\n    val r = 1.5f\n    val q = 2f\n}", "A.kt")["code"]
    assert "5L" not in code and "1.5f" not in code and "2f" not in code
    assert_parses(code)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
