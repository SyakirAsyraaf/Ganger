# ganger-backend/modules/kotlin_rules.py
"""
Deterministic Kotlin -> Swift translation used when no AI provider is reachable
(and as the baseline that is syntax-checked). It is intentionally conservative:
constructs it cannot convert are reported in `warnings` instead of being guessed.
"""
import re

TYPE_MAP = {
    "Boolean": "Bool", "Long": "Int64", "Short": "Int16", "Byte": "Int8",
    "Unit": "Void", "Char": "Character", "CharSequence": "String",
    "Number": "Double", "Nothing": "Never", "IntArray": "[Int]",
    "DoubleArray": "[Double]", "BooleanArray": "[Bool]", "StringBuilder": "String",
}
LIST_TYPES = {"List", "MutableList", "ArrayList", "Collection", "Iterable", "Array", "LinkedList"}
MAP_TYPES = {"Map", "MutableMap", "HashMap", "LinkedHashMap"}
SET_TYPES = {"Set", "MutableSet", "HashSet", "LinkedHashSet"}
OBSERVABLE_SUPERS = {
    "ViewModel", "AndroidViewModel", "AppCompatActivity", "ComponentActivity",
    "FragmentActivity", "Activity", "Fragment", "DialogFragment",
}
LIFECYCLE = {"onCreate", "onViewCreated", "onCreateView", "onStart", "onResume", "onPause", "onStop", "onDestroy"}
DEP_RECEIVER = r"\w*(?:repo|repository|api|service|dao|usecase|client|manager|interactor|gateway|datasource)\w*"

_STR = re.compile(r'"(?:[^"\\]|\\.)*"')


# ---------------------------------------------------------------- helpers
def split_top_level(s: str, sep: str = ",") -> list:
    parts, depth, cur, in_str, i = [], 0, [], False, 0
    while i < len(s):
        ch = s[i]
        if ch == '"' and (i == 0 or s[i - 1] != "\\"):
            in_str = not in_str
        if not in_str:
            if ch == "-" and i + 1 < len(s) and s[i + 1] == ">":
                cur.append("->"); i += 2; continue
            if ch in "<([{":
                depth += 1
            elif ch in ">)]}":
                depth -= 1
            elif ch == sep and depth == 0:
                parts.append("".join(cur).strip()); cur = []; i += 1; continue
        cur.append(ch); i += 1
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def normalize_kotlin_type(t: str) -> str:
    """Rewrite Kotlin-only type syntax into forms convert_type understands."""
    t = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", t)               # annotations on types
    t = re.sub(r"\b(?:out|in)\s+(?=[A-Za-z_(*])", "", t)       # declaration-site variance / projections
    t = re.sub(r"(?<![\w])\*(?![\w])", "Any", t)               # star projection
    is_suspend = bool(re.match(r"^\(?\s*suspend\b", t))
    t = re.sub(r"\bsuspend\s+", "", t)
    # receiver function type  R.(A) -> B   ==>   (R, A) -> B
    def recv(m):
        r, args = m.group(1), m.group(2).strip()
        return "(" + r + (", " + args if args else "") + ") ->"
    t = re.sub(r"([A-Z][\w.<>?, ]*?)\.\(([^()]*)\)\s*->", recv, t)
    if is_suspend:
        t = t.replace("->", "ASYNC_ARROW", 1)
    return t


def convert_type(t: str) -> str:
    t = normalize_kotlin_type((t or "").strip())
    if not t:
        return t
    nullable = t.endswith("?")
    core = t[:-1].strip() if nullable else t
    if core.startswith("(") and ("->" in core or "ASYNC_ARROW" in core):
        core = core.replace("ASYNC_ARROW", "->") if "ASYNC_ARROW" not in core else core
        params_s, ret = core.replace("ASYNC_ARROW", "->").rsplit("->", 1)
        inner = params_s.strip()[1:-1]
        params = [convert_type(p) for p in split_top_level(inner)] if inner.strip() else []
        out = f"({', '.join(params)}) -> {convert_type(ret)}"
        if "ASYNC_ARROW" in core:
            out = f"({', '.join(params)}) async throws -> {convert_type(ret)}"
        return f"({out})?" if nullable else out
    m = re.match(r"^([\w.]+)\s*<(.*)>$", core, re.S)
    if m:
        name = m.group(1).split(".")[-1]
        args = [convert_type(a) for a in split_top_level(m.group(2))]
        if name in LIST_TYPES and len(args) == 1:
            out = f"[{args[0]}]"
        elif name in MAP_TYPES and len(args) == 2:
            out = f"[{args[0]}: {args[1]}]"
        elif name in SET_TYPES and len(args) == 1:
            out = f"Set<{args[0]}>"
        elif name in ("StateFlow", "MutableStateFlow", "SharedFlow", "MutableSharedFlow") and args:
            out = args[0]
        elif name in ("LiveData", "MutableLiveData") and args:
            out = args[0] if args[0].endswith("?") else args[0] + "?"
        elif name == "Flow" and args:
            out = f"AsyncStream<{args[0]}>"
        elif name == "Result" and args:
            out = f"Result<{args[0]}, Error>"
        elif name == "Pair" and len(args) == 2:
            out = f"({args[0]}, {args[1]})"
        elif name in ("Response", "Call", "Deferred") and args:
            out = args[0]
        else:
            out = f"{name}<{', '.join(args)}>"
    else:
        base = core.split(".")[-1] if re.match(r"^[a-z]+\.", core) else core
        out = TYPE_MAP.get(base, base)
    return out + "?" if nullable and not out.endswith("?") else out


def outside_strings(line: str, fn) -> str:
    out, pos = [], 0
    for m in _STR.finditer(line):
        out.append(fn(line[pos:m.start()])); out.append(m.group(0)); pos = m.end()
    out.append(fn(line[pos:]))
    return "".join(out)


def brace_delta(line: str) -> int:
    code = _STR.sub('""', line)
    code = re.sub(r"//.*$", "", code)
    return code.count("{") - code.count("}")


def find_matching_paren(s: str, start: int) -> int:
    depth, in_str = 0, False
    for i in range(start, len(s)):
        c = s[i]
        if c == '"' and s[i - 1] != "\\":
            in_str = not in_str
        if in_str:
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def convert_data_class(name: str, raw_params: str) -> str:
    """Kotlin data class -> Swift Codable struct (shared with data_layer_rules)."""
    props, keys, needs_keys = [], [], False
    for p in split_top_level(raw_params):
        serial = re.search(r'@(?:SerializedName|Json|field:SerializedName)\(\s*(?:value\s*=\s*)?"([^"]+)"', p)
        p = re.sub(r"@[\w:]+(?:\([^)]*\))?\s*", "", p)
        m = re.match(r"^(?:(?:private|public|internal)\s+)?(val|var)\s+(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?$", p.strip(), re.S)
        if not m:
            continue
        kw, pname, ptype, default = m.groups()
        sw_type = convert_type(ptype)
        if default is not None and default.strip() == "null":
            default = None
            kw = "val"
        decl = ("let" if (kw == "val" and default is None) else "var") + f" {pname}: {sw_type}"
        if default is not None:
            decl += " = " + re.sub(r"\bemptyMap\(\)", "[:]", re.sub(r"\bemptyList\(\)", "[]", re.sub(r"\bnull\b", "nil", default.strip())))
        props.append(decl)
        keys.append((pname, serial.group(1) if serial else pname))
        needs_keys = needs_keys or bool(serial and serial.group(1) != pname)
    has_id = any(re.match(r"(?:let|var) id\b", d) for d in props)
    conform = "Codable, Identifiable" if has_id else "Codable"
    body = "\n".join(f"    {d}" for d in props) or "    // (no properties)"
    if needs_keys:
        cases = "\n".join(f'        case {k} = "{raw}"' if k != raw else f"        case {k}" for k, raw in keys)
        body += f"\n\n    enum CodingKeys: String, CodingKey {{\n{cases}\n    }}"
    return f"struct {name}: {conform} {{\n{body}\n}}"


# ---------------------------------------------------------------- translator
class KotlinToSwift:
    def __init__(self):
        self.warnings = []

    # ---- public API
    def translate(self, code: str, filename: str = "") -> dict:
        self.warnings = []
        text = code.replace("\r\n", "\n")
        text = re.sub(r"^\s*(?:package|import)\s+[\w.*]+;?[ \t]*\n?", "", text, flags=re.M)
        text = re.sub(r"@(?:Inject|HiltViewModel|AndroidEntryPoint|Suppress\w*|SuppressLint|Override|JvmStatic|JvmOverloads|JvmField)(?:\([^)]*\))?[ \t]*", "", text)
        text = self._join_decls(text)
        text, flow_names = self._convert_flows(text)
        self.flow_names = flow_names
        self.suspend_names = set(re.findall(r"\bsuspend\s+fun\s+(?:<[^>]+>\s*)?(\w+)", text))
        out = self._line_pass(text.split("\n"))
        swift = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
        self._collect_warnings(code)
        uses_published = "@Published" in swift or "ObservableObject" in swift
        header = f"// Source: {filename or 'Logic.kt'} (rule-based translation, review before shipping)\nimport Foundation\n"
        if uses_published:
            header += "import Combine\n"
        return {"code": header + "\n" + swift + "\n", "warnings": self.warnings}

    # ---- pre-passes
    def _join_decls(self, text: str) -> str:
        pat = re.compile(r"\b(?:class|fun)\s+(?:<[^>]+>\s*)?[\w.]+\s*(?:<[^>]*>\s*)?(?:constructor\s*)?\(")
        pos, out = 0, []
        while True:
            m = pat.search(text, pos)
            if not m:
                out.append(text[pos:]); break
            open_i = m.end() - 1
            close_i = find_matching_paren(text, open_i)
            if close_i < 0:
                out.append(text[pos:]); break
            chunk = text[m.start():close_i + 1]
            chunk = re.sub(r"\s*\n\s*", " ", chunk)
            chunk = re.sub(r",\s*\)", ")", chunk)
            out.append(text[pos:m.start()]); out.append(chunk); pos = close_i + 1
        return "".join(out)

    def _convert_flows(self, text: str):
        names = {}
        pat = re.compile(
            r"^([ \t]*)(?:private\s+|protected\s+|internal\s+)?val\s+(\w+)\s*(?::\s*[^=\n]+?)?=\s*"
            r"(MutableStateFlow|MutableLiveData|MutableSharedFlow)\s*(?:<(.+?)>)?\s*\((.*)\)\s*$", re.M)

        def literal_type(init):
            init = init.strip()
            if init in ("true", "false"): return "Bool"
            if re.match(r"^-?\d+$", init): return "Int"
            if re.match(r"^-?\d+\.\d+f?$", init): return "Double"
            if init.startswith('"'): return "String"
            if init.startswith(("emptyList", "listOf")): return "[Any]"
            return "Any"

        def repl(m):
            indent, name, kind, targ, init = m.groups()
            pub = name
            alias = re.search(rf"^[ \t]*(?:val|var)\s+(\w+)\s*(?::[^=\n]+)?=\s*{re.escape(name)}(?:\.as\w+\(\))?[ \t]*$", text, re.M)
            if name.startswith("_"):
                pub = alias.group(1) if alias else name[1:]
            names[name] = pub
            names[pub] = pub
            t = convert_type(targ) if targ else literal_type(init)
            init = re.sub(r"\bnull\b", "nil", init.strip())
            if kind == "MutableLiveData":
                t = t if t.endswith("?") else t + "?"
                init = init or "nil"
            elif not init:
                init = "nil"
            return f"{indent}@Published private(set) var {pub}: {t} = {init}"

        text = pat.sub(repl, text)
        for priv, pub in list(names.items()):
            text = re.sub(rf"^[ \t]*(?:val|var)\s+{re.escape(pub)}\s*(?::[^=\n]+)?=\s*{re.escape(priv)}(?:\.as\w+\(\))?[ \t]*\n?", "", text, flags=re.M) if priv != pub else text
        for priv, pub in names.items():
            text = re.sub(rf"\b{re.escape(priv)}\.(?:value|postValue)\b", pub, text)
            if priv != pub:
                text = re.sub(rf"\b{re.escape(priv)}\b", pub, text)
        text = re.sub(r"\b(\w+)\.postValue\(([^)]*)\)", r"\1 = \2", text)
        return text, set(names.values())

    # ---- main line pass
    def _line_pass(self, lines: list) -> list:
        out, depth = [], 0
        classes, whens, drop_close, tasks, async_fn = [], [], [], [], []
        for idx, raw in enumerate(lines):
            before = depth
            depth += brace_delta(raw)
            s = raw.strip()
            indent = raw[: len(raw) - len(raw.lstrip())]

            if not s or s.startswith(("//", "/*", "*", "*/")):
                out.append(raw); continue
            if drop_close and s == "}" and before == drop_close[-1]:
                drop_close.pop(); self._pop_scopes(depth, classes, whens, tasks, async_fn); continue

            line = None
            in_class_body = bool(classes) and before == classes[-1]["body"]

            # -- enums / interfaces / objects / classes
            m = re.match(r"^((?:\w+\s+)*)enum\s+class\s+(\w+)\s*(?:\([^)]*\))?\s*\{\s*([^}]*)\}\s*$", s)
            if m:
                cases = ", ".join(c.strip().split("(")[0] for c in m.group(3).replace(";", "").split(",") if c.strip())
                out.append(f"{indent}enum {m.group(2)} {{ case {cases} }}"); continue
            m = re.match(r"^((?:\w+\s+)*)enum\s+class\s+(\w+).*\{$", s)
            if m:
                out.append(f"{indent}enum {m.group(2)} {{"); classes.append({"body": before + 1, "enum": True, "obs": False}); continue
            if classes and classes[-1].get("enum") and in_class_body:
                em = re.match(r"^([A-Z][A-Z0-9_]*)\s*(?:\(.*\))?\s*[,;]?$", s)
                if em:
                    out.append(f"{indent}case {em.group(1)}"); continue
            m = re.match(r"^((?:\w+\s+)*)interface\s+(\w+).*\{$", s)
            if m:
                out.append(f"{indent}protocol {m.group(2)} {{"); classes.append({"body": before + 1, "obs": False}); continue
            m = re.match(r"^((?:\w+\s+)*)object\s+(\w+)\s*\{$", s)
            if m:
                out += [f"{indent}final class {m.group(2)} {{", f"{indent}    static let shared = {m.group(2)}()", f"{indent}    private init() {{}}"]
                classes.append({"body": before + 1, "obs": False}); continue
            m = re.match(r"^((?:\w+\s+)*)data\s+class\s+(\w+)\s*\((.*)\)\s*\{?\s*\}?$", s)
            if m:
                out += [indent + l for l in convert_data_class(m.group(2), m.group(3)).split("\n")]; continue
            cm = re.match(r"^((?:(?:private|public|internal|open|abstract|sealed|final|inner)\s+)*)class\s+(\w+)\s*(?:<[^>]*>)?\s*(?:constructor\s*)?", s)
            if cm and "fun " not in s:
                rest, ctor = s[cm.end():], None
                if rest.startswith("("):
                    close = find_matching_paren(rest, 0)
                    ctor, rest = rest[:close + 1], rest[close + 1:]
                sm = re.match(r"^\s*(?::\s*(.+?))?\s*\{?\s*$", rest)
                out += self._class_header(indent, cm.group(1), cm.group(2), ctor, sm.group(1) if sm else "", lines, idx)
                classes.append({"body": before + 1, "obs": self._last_obs})
                continue

            # -- companion / secondary constructs we cannot map
            if re.match(r"^companion\s+object", s):
                out.append(f"{indent}// TODO(manual): companion object -> use `static` members"); continue

            # -- init block
            if in_class_body and re.match(r"^init\s*\{$", s):
                out.append(f"{indent}private func setup() {{"); continue

            # -- functions
            fm = re.match(r"^((?:(?:private|public|internal|protected|override|open|suspend|inline|operator|abstract)\s+)*)fun\s+(?:<[^>]+>\s*)?(?:[\w.<>?]+\.)?(\w+)\s*\(", s)
            if fm:
                pclose = find_matching_paren(s, fm.end() - 1)
                tm = re.match(r"^\s*(?::\s*([^{=]+?))?\s*(\{|=\s*(.*))?$", s[pclose + 1:]) if pclose > 0 else None
                if tm is None:
                    out.append(raw); continue
                mods, name, params = fm.group(1), fm.group(2), s[fm.end():pclose]
                ret, tail, expr = tm.group(1), tm.group(2), tm.group(3)
                if name == "onCleared" and "override" in mods:
                    out.append(f"{indent}deinit {{"); continue
                if name in LIFECYCLE:
                    params = ""
                sw_params = ", ".join(self._param(p) for p in split_top_level(params))
                keep = "private " if "private" in mods else ""
                is_async = "suspend" in mods
                sig = f"{indent}{keep}func {name}({sw_params})"
                if is_async: sig += " async throws"
                r = convert_type(ret) if ret else ""
                if r and r != "Void": sig += f" -> {r}"
                if tail and tail.strip() == "{":
                    out.append(sig + " {")
                    if is_async: async_fn.append(before)
                elif expr is not None:
                    body = self._expr(expr.strip())
                    out.append(sig + (f" {{ return {body} }}" if r and r != "Void" else f" {{ {body} }}"))
                else:
                    out.append(sig)
                continue

            # -- properties
            pm = re.match(r"^((?:(?:private|protected|public|internal|override|lateinit|const|open)\s+)*)(val|var)\s+(\w+)\s*(?::\s*([^=]+?))?\s*(?:=\s*(.*?))?\s*;?$", s)
            if pm and not re.search(r"\bby\b", s):
                mods, kw, name, typ, init = pm.groups()
                sw_t = convert_type(typ) if typ else ""
                keep = "private " if "private" in mods else ("public " if "public" in mods else "")
                if in_class_body:
                    if "const" in mods:
                        out.append(f"{indent}static let {name}{': ' + sw_t if sw_t else ''} = {self._expr(init or '')}"); continue
                    if "lateinit" in mods:
                        out.append(f"{indent}{keep}var {name}: {sw_t}!"); continue
                    obs = classes[-1]["obs"] and kw == "var"
                    decl = f"{indent}{'@Published ' if obs else ''}{keep}{'let' if kw == 'val' else 'var'} {name}"
                    if sw_t: decl += f": {sw_t}"
                    if init: decl += f" = {self._expr(init)}"
                    out.append(decl); continue
                decl = f"{indent}{'let' if kw == 'val' else 'var'} {name}"
                if sw_t: decl += f": {sw_t}"
                if init: decl += f" = {self._expr(init, in_async=bool(tasks or async_fn))}"
                out.append(self._add_await(decl, bool(tasks or async_fn))); continue
            if re.search(r"\b(?:val|var)\s+\w+\s*(?::[^=]+)?\bby\b", s):
                out.append(f"{indent}// TODO(manual): delegated property: {s}"); continue

            # -- when
            wm = re.match(r"^(.*?)\bwhen\s*(?:\((.*)\))?\s*\{$", s)
            if wm:
                prefix = re.sub(r"\bval\b", "let", wm.group(1))
                subj = self._expr(wm.group(2)) if wm.group(2) else "true"
                out.append(f"{indent}{prefix}{'switch ' if not prefix.strip().startswith(('let','var')) or True else ''}{subj} {{")
                whens.append({"branch": before + 1}); continue
            if whens and before == whens[-1]["branch"] and "->" in s:
                out += self._when_branch(indent, s, before, drop_close); continue
            if whens and s == "}" and before == whens[-1]["branch"]:
                whens.pop(); out.append(raw); self._pop_scopes(depth, classes, whens, tasks, async_fn); continue

            # -- control flow / generic statements
            line = self._statement(raw, indent, s, tasks, before, depth)
            if self.suspend_names or tasks or async_fn:
                line = self._add_await(line, bool(tasks or async_fn))
            if s == "}" and classes and before == classes[-1]["body"]:
                classes.pop()
            out.append(line)
            self._pop_scopes(depth, classes, whens, tasks, async_fn)
        return out

    def _pop_scopes(self, depth, classes, whens, tasks, async_fn):
        while tasks and depth <= tasks[-1]: tasks.pop()
        while async_fn and depth <= async_fn[-1]: async_fn.pop()

    # ---- pieces
    def _class_header(self, indent, mods, name, ctor, supers, lines, idx):
        mods, supers = mods or "", supers or ""
        sup_list = [re.sub(r"\(.*\)$", "", x).strip() for x in split_top_level(supers)]
        obs = any(x in OBSERVABLE_SUPERS or x.endswith("ViewModel") for x in sup_list)
        is_vm = any(x.endswith("ViewModel") for x in sup_list)
        self._last_obs = obs
        final = "" if ("open" in mods or "abstract" in mods) else "final "
        head = []
        if is_vm: head.append(f"{indent}@MainActor")
        head.append(f"{indent}{final}class {name}{': ObservableObject' if obs else ''} {{")
        stored, init_params, assigns = [], [], []
        for p in split_top_level((ctor or "")[1:-1]):
            pm = re.match(r"^(?:(private|public|internal|protected)\s+)?(val|var)?\s*(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?$", p.strip(), re.S)
            if not pm: continue
            vis, kw, pname, ptype, default = pm.groups()
            sw_t = convert_type(ptype)
            esc = "@escaping " if ptype.strip().startswith("(") and "->" in ptype and not ptype.strip().endswith("?") else ""
            init_params.append(f"{pname}: {esc}{sw_t}" + (f" = {self._expr(default)}" if default else ""))
            if kw:
                keep = "private " if vis == "private" else ""
                stored.append(f"{indent}    {keep}{'let' if kw == 'val' else 'var'} {pname}: {sw_t}")
                assigns.append(f"{indent}        self.{pname} = {pname}")
        has_init_block = self._class_has_init(lines, idx)
        body = list(stored)
        if init_params or has_init_block:
            body.append(f"{indent}    init({', '.join(init_params)}) {{")
            body += assigns
            if has_init_block: body.append(f"{indent}        setup()")
            body.append(f"{indent}    }}")
        if supers and not obs and any("(" in x for x in split_top_level(supers)):
            self.warnings.append(f"{name}: superclass '{supers}' has no automatic Swift equivalent.")
        return head + body

    def _class_has_init(self, lines, idx):
        depth = 0
        for i in range(idx, len(lines)):
            before = depth
            depth += brace_delta(lines[i])
            if i > idx and before == 1 and re.match(r"^\s*init\s*\{", lines[i]): return True
            if i > idx and depth <= 0: break
        return False

    def _param(self, p: str) -> str:
        p = re.sub(r"\b(?:vararg|noinline|crossinline)\s+", "", p.strip())
        m = re.match(r"^(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?$", p, re.S)
        if not m: return p
        name, typ, default = m.groups()
        esc = "@escaping " if typ.strip().startswith("(") and "->" in typ and not typ.strip().endswith("?") else ""
        return f"_ {name}: {esc}{convert_type(typ)}" + (f" = {self._expr(default)}" if default else "")

    def _when_branch(self, indent, s, before, drop_close):
        cond, _, rest = s.partition("->")
        cond, rest = cond.strip(), rest.strip()
        if cond == "else":
            label = "default:"
        else:
            conds = []
            for c in split_top_level(cond):
                c = c.strip()
                rm = re.match(r"^in\s+(.+?)\.\.(.+)$", c)
                conds.append(f"{rm.group(1)}...{rm.group(2)}" if rm else self._expr(c))
            label = "case " + ", ".join(conds) + ":"
        if rest == "{":
            drop_close.append(before + 1)
            return [f"{indent}{label}"]
        return [f"{indent}{label} {self._expr(rest)}" if rest else f"{indent}{label}"]

    def _statement(self, raw, indent, s, tasks, before, depth):
        # whole-line rewrites
        if re.match(r"^(?:super\.\w+\(.*\)|setContentView\(.*\))$", s):
            return f"{indent}// (Android lifecycle call removed: {s})"
        if re.search(r"Toast\.makeText\(.*\)\.show\(\)|Snackbar\.make\(", s):
            return f"{indent}// TODO(manual): show an alert/banner (was: {s[:60]})"
        if re.match(r"^(?:startActivity|startActivityForResult)\(", s) or s == "finish()":
            return f"{indent}// TODO(manual): navigation (was: {s[:60]})"
        s2 = re.sub(r'Log\.\w\(\s*[^,()]+,\s*', "print(", s)
        s2 = re.sub(r"\b(?:viewModelScope|lifecycleScope|GlobalScope)\.launch(?:\([^)]*\))?\s*\{", "Task {", s2)
        s2 = re.sub(r"CoroutineScope\([^)]*\)\.launch\s*\{", "Task {", s2)
        s2 = re.sub(r"withContext\(Dispatchers\.Main\)\s*\{", "await MainActor.run {", s2)
        if "Task {" in s2 and brace_delta(raw) > 0:
            tasks.append(before)
        s2 = re.sub(r"^try\s*\{", "do {", s2)
        s2 = re.sub(r"catch\s*\((\w+)\s*:\s*[\w.]+\)\s*\{", r"catch let \1 {", s2)
        s2 = re.sub(r"^((?:\}\s*)?)finally\s*\{", r"\1// TODO(manual): finally -> defer", s2)
        s2 = self._control_flow(s2)
        s2 = re.sub(r"^val\b", "let", s2)
        s2 = self._expr(s2, in_async=bool(tasks))
        return indent + s2

    def _control_flow(self, s: str) -> str:
        m = re.match(r"^(\}\s*else\s+|else\s+|\}\s*)?(if|while)\s*\(", s)
        if m:
            open_i = m.end() - 1
            close_i = find_matching_paren(s, open_i)
            if close_i > 0:
                prefix, kw = m.group(1) or "", m.group(2)
                cond, rest = s[open_i + 1:close_i].strip(), s[close_i + 1:].strip()
                cond = self._expr(cond)
                if rest in ("{", ""): return f"{prefix}{kw} {cond} {rest}".rstrip()
                if rest.startswith("{"): return f"{prefix}{kw} {cond} {rest}"
                return f"{prefix}{kw} {cond} {{ {self._expr(rest)} }}"
        m = re.match(r"^for\s*\((.+?)\s+in\s+(.+)\)\s*\{$", s)
        if m:
            var, it = m.groups()
            it = re.sub(r"\.withIndex\(\)", ".enumerated()", it)
            it = re.sub(r"(\S+)\s+until\s+(\S+)", r"\1..<\2", it)
            it = re.sub(r"(?<!\.)(\w+)\.\.(?![.<])(\w+)", r"\1...\2", it)
            var = var.strip()
            if var.startswith("(("): var = var[1:-1]
            return f"for {var} in {self._expr(it)} {{"
        return s

    def _add_await(self, line: str, in_async: bool) -> str:
        if in_async:
            line = re.sub(rf"(?<![\w.])(?<!await )(?<!try )((?:self\.)?{DEP_RECEIVER})\.(\w+)\(", r"try await \1.\2(", line, flags=re.I)
        for name in self.suspend_names:
            line = re.sub(rf"(?<![\w.])(?<!func )(?<!await ){re.escape(name)}\(", f"try await {name}(", line)
        # `await` is illegal inside a non-async closure: turn single-line forEach into a for-loop
        fe = re.match(r"^(\s*)([\w.]+)\.forEach\s*\{\s*(.*?)\s*\}$", line)
        if fe and "await" in line:
            body = fe.group(3).replace("$0", "item")
            return f"{fe.group(1)}for item in {fe.group(2)} {{ {body} }}"
        return line

    def _expr(self, e: str, in_async: bool = False) -> str:
        if not e: return e
        e = _STR.sub(lambda m: re.sub(r"\b(e|ex|exception|err|throwable)\.message\b", r"\1.localizedDescription",
                     re.sub(r"\$\{([^}]*)\}", r"\\(\1)", re.sub(r"\$(\w+)", r"\\(\1)", m.group(0)))), e)
        e = re.sub(r"getString\(R\.string\.(\w+)\)", r'NSLocalizedString("\1", comment: "")', e)

        def code(c: str) -> str:
            c = re.sub(r"\b(\d+)[lL]\b", r"\1", c)
            c = re.sub(r"\b(\d+\.\d+)[fF]\b", r"\1", c)
            c = re.sub(r"\b(\d+)[fF]\b", r"\1.0", c)
            c = re.sub(r"\bthis@\w+", "self", c)
            c = re.sub(r"\bnull\b", "nil", c)
            c = re.sub(r"\bthis\b", "self", c)
            c = re.sub(r"!!(?!=)", "!", c)
            c = c.replace("?:", "??")
            c = re.sub(r"\breturn@\w+", "return", c)
            c = re.sub(r"'(\\?.)'", r'"\1"', c)
            c = re.sub(r"\bprintln\(", "print(", c)
            c = re.sub(r"\.trim\(\)", ".trimmingCharacters(in: .whitespacesAndNewlines)", c)
            R = r"((?:[\w.\x00]|\([^()]*\))+)"
            c = re.sub(R + r"\.isNotEmpty\(\)", r"!\1.isEmpty", c)
            c = re.sub(R + r"\.isNotBlank\(\)", r"!\1.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty", c)
            c = re.sub(R + r"\.isBlank\(\)", r"\1.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty", c)
            c = re.sub(R + r"\.isNullOrEmpty\(\)", r"(\1?.isEmpty ?? true)", c)
            c = re.sub(R + r"\.isNullOrBlank\(\)", r"(\1?.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ?? true)", c)
            c = c.replace(".isEmpty()", ".isEmpty")
            c = re.sub(r"\.(?:length|size)\b(?!\()", ".count", c)
            c = re.sub(R + r"\.toString\(\)", r"String(describing: \1)", c)
            c = re.sub(R + r"\.toInt\(\)", r"(Int(\1) ?? 0)", c)
            c = re.sub(R + r"\.toDouble\(\)", r"(Double(\1) ?? 0)", c)
            c = re.sub(R + r"\.toIntOrNull\(\)", r"Int(\1)", c)
            c = re.sub(R + r"\.toDoubleOrNull\(\)", r"Double(\1)", c)
            c = re.sub(r"\.(?:lowercase|toLowerCase)\(\)", ".lowercased()", c)
            c = re.sub(r"\.(?:uppercase|toUpperCase)\(\)", ".uppercased()", c)
            c = c.replace(".startsWith(", ".hasPrefix(").replace(".endsWith(", ".hasSuffix(")
            c = c.replace(".firstOrNull", ".first").replace(".any {", ".contains {").replace(".all {", ".allSatisfy {")
            c = re.sub(r"\.add\(", ".append(", c)
            c = re.sub(r"\.removeAt\((\w+)\)", r".remove(at: \1)", c)
            c = c.replace(".clear()", ".removeAll()").replace(".sum()", ".reduce(0, +)")
            c = re.sub(r"\b(?:mutableListOf|arrayListOf|listOf)<([^>()]+)>\(\)", r"[\1]()", c)
            c = re.sub(r"\b(?:mutableListOf|arrayListOf|listOf)\(([^()]*)\)", r"[\1]", c)
            c = re.sub(r"\bemptyList\(\)", "[]", c)
            c = re.sub(r"\bmutableMapOf<([^>,]+),\s*([^>()]+)>\(\)", r"[\1: \2]()", c)
            c = re.sub(r"\bmapOf\(([^()]*)\)", lambda m: "[" + (m.group(1).replace(" to ", ": ") or ":") + "]", c)
            c = re.sub(r"(\w+)\+\+", r"\1 += 1", c)
            c = re.sub(r"(\w+)--", r"\1 -= 1", c)
            c = re.sub(r"(\w+)\s+until\s+(\w+)", r"\1..<\2", c)
            c = re.sub(r"\bInt\.MAX_VALUE\b", "Int.max", c)
            c = re.sub(r"\{\s*(\w+(?:\s*,\s*\w+)*)\s*->", r"{ \1 in", c)
            c = re.sub(r"\bit\b(?=[\s.)\]]|$)", "$0", c) if "{" in c or "$0" in c else c
            c = re.sub(r"\b(e|ex|exception|err|t|throwable)\.message\b", r"\1.localizedDescription", c)
            c = re.sub(r"\bdelay\((\d+)\)", lambda m: f"try? await Task.sleep(nanoseconds: {int(m.group(1)) * 1_000_000})", c)
            c = re.sub(r"\bdelay\(([^)]+)\)", r"try? await Task.sleep(nanoseconds: UInt64(\1) * 1_000_000)", c)
            c = re.sub(r"\b(let|var)\s+(\w+)\s*:\s*([^=]+?)(\s*=|$)", lambda m: f"{m.group(1)} {m.group(2)}: {convert_type(m.group(3))}{m.group(4)}", c)
            return c

        strings = []
        def mask(m):
            strings.append(m.group(0)); return f"\x00{len(strings) - 1}\x00"
        masked = _STR.sub(mask, e)
        masked = code(masked)
        return re.sub(r"\x00(\d+)\x00", lambda m: strings[int(m.group(1))], masked)

    def _collect_warnings(self, original: str):
        checks = [
            (r"\bcompanion\s+object", "companion object needs manual conversion to static members."),
            (r"\bby\s+lazy\b|\bby\s+viewModels", "Delegated properties (by lazy / by viewModels) need manual conversion."),
            (r"Dispatchers\.(?:IO|Default)", "withContext(Dispatchers.IO/Default) has no direct rule; review concurrency."),
            (r"\.collect\s*\{|\.observe\(", "Flow.collect / LiveData.observe need Combine or async-sequence wiring."),
            (r"\.copy\(", "Kotlin .copy(...) has no Swift struct equivalent; build a new value instead."),
            (r"\bfindViewById|\bbinding\.", "View binding / findViewById has no equivalent; bind state in SwiftUI instead."),
            (r"\bR\.(?:id|drawable|layout)\.", "R.* resource references need manual mapping to assets / views."),
            (r"\bContext\b|\bIntent\b|\bBundle\b", "Android framework types (Context/Intent/Bundle) remain and need replacing."),
            (r"\bsealed\s+class", "sealed class should be converted to a Swift enum with associated values."),
        ]
        for pat, msg in checks:
            if re.search(pat, original):
                self.warnings.append(msg)
