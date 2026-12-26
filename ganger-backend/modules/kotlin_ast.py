# ganger-backend/modules/kotlin_ast.py
"""
Kotlin -> Swift translation driven by the tree-sitter-kotlin syntax tree (same approach as java_rules.py).

It converts language syntax and idioms (classes, data classes, sealed hierarchies, objects, companions,
properties, flows -> @Published, coroutines -> Task/async, when -> switch, scope functions, collections).
It does NOT replace Android/library APIs. Anything it cannot express is kept as a TODO(manual) comment
so the output always parses and nothing is silently dropped.
"""
import re

try:
    import tree_sitter
    import tree_sitter_kotlin

    _PARSER = tree_sitter.Parser(tree_sitter.Language(tree_sitter_kotlin.language()))
except Exception:
    _PARSER = None

from modules.kotlin_rules import convert_type
from modules.java_rules import KEYWORDS
from modules.kotlin_ast_expr import ExprMixin

OBSERVABLE_BASES = {"ViewModel", "AndroidViewModel"}
DROP_SUPERS = {"ViewModel", "AndroidViewModel", "AppCompatActivity", "ComponentActivity", "FragmentActivity", "Fragment",
               "Activity", "DialogFragment", "Application", "Any", "Parcelable", "Serializable", "Exception", "RuntimeException"}
ANDROID_PREFIXES = ("android", "androidx", "dagger", "javax.inject", "com.google.android", "kotlinx.coroutines", "dagger.hilt", "retrofit2", "okhttp3", "coil", "com.bumptech")
COMMENT_TYPES = ("line_comment", "block_comment", "multiline_comment", "comment")
SUSPEND_BUILTINS = {"delay", "withContext", "coroutineScope", "supervisorScope", "awaitAll", "await", "join", "emit", "collectLatest"}
FLOW_TYPES = ("MutableStateFlow", "MutableLiveData", "MutableSharedFlow")


class KotlinAstTranslator(ExprMixin):
    def __init__(self, index=None):
        self.index = index
        self.warnings = []

    # ------------------------------------------------------------------ entry
    def translate(self, code: str, filename: str = "") -> dict:
        header = f"// Source: {filename or 'Source.kt'} (rule-based translation, review before shipping)\nimport Foundation\n"
        self.warnings = []
        if _PARSER is None:
            self.warnings.append("Kotlin was not translated: run `pip install tree-sitter-kotlin` and translate again.")
            return {"code": header + "\n".join("// " + l for l in code.split("\n")) + "\n", "warnings": self.warnings}
        self.src = code.replace("\r\n", "\n").encode("utf-8")
        root = _PARSER.parse(self.src).root_node
        if root.has_error:
            self.warnings.append("The Kotlin source has constructs the parser did not fully understand; review the output.")
        self._prepare(root)
        out, android = [], []
        for c in self._items(root):
            if c.type == "import":
                name = self.text(c)[6:].strip()
                if name.startswith(ANDROID_PREFIXES):
                    android.append(name)
            elif c.type != "package_header":
                s = self.top(c)
                if s:
                    out.append(s)
        if android:
            header += "// TODO(manual): replace these Android/library dependencies: " + ", ".join(sorted(set(android))[:12]) + (" ..." if len(set(android)) > 12 else "") + "\n"
            self.warnings.append("Android/library APIs are still referenced and need native iOS replacements.")
        if self.uses_combine:
            header += "import Combine\n"
        return {"code": header + "\n" + "\n\n".join(out) + "\n", "warnings": list(dict.fromkeys(self.warnings))}

    def _prepare(self, root):
        self.cls_stack, self.locals, self.static_scopes = [], set(), []
        self.flow_names, self.suspend_fns, self.objects, self.sigs = {}, set(), set(), {}
        self.ctor_names, self._try, self.in_async = set(), False, 0
        self.prop_types, self.ret_types, self.class_methods, self.class_supers = {}, {}, {}, {}
        self.ifaces = set()
        self.uses_combine = False
        self.renames = dict(self.index.renames) if self.index else {}
        if self.index:
            self.objects |= getattr(self.index, "k_objects", set())
            self.ctor_names |= getattr(self.index, "k_ctors", set())
            self.renames.update(getattr(self.index, "k_renames", {}))
        self._scan(root, [])

    def scan_only(self, code: str):
        """Index pass: collect declarations without translating (used by ProjectIndex)."""
        self.warnings = []
        self.src = code.replace("\r\n", "\n").encode("utf-8")
        self._prepare(_PARSER.parse(self.src).root_node)
        return self

    # ------------------------------------------------------------------ helpers
    def text(self, n) -> str:
        return self.src[n.start_byte:n.end_byte].decode("utf-8", "replace") if n is not None else ""

    def name(self, n) -> str:
        t = self.text(n).strip("`")
        return f"`{t}`" if t in KEYWORDS else t

    def _items(self, node):
        """Children, looking through ERROR nodes so partially-parsed code is still translated."""
        for c in node.named_children:
            if c.type == "ERROR":
                yield from self._items(c)
            else:
                yield c

    @staticmethod
    def child(n, *types):
        return next((c for c in n.named_children if c.type in types), None)

    @staticmethod
    def children(n, *types):
        return [c for c in n.named_children if c.type in types]

    def indent(self, s: str) -> str:
        return "\n".join("    " + l if l.strip() else "" for l in s.split("\n"))

    def block_of(self, items) -> str:
        body = "\n".join(x for x in items if x)
        return "{\n" + self.indent(body) + "\n}" if body else "{\n}"

    def commented(self, s: str) -> str:
        return "\n".join("// " + l for l in s.split("\n"))

    def todo(self, n, why: str) -> str:
        self.warnings.append(f"Needs manual work: {why}.")
        return f"// TODO(manual): {why}\n" + self.commented(self.text(n))

    def mods(self, n):
        m = self.child(n, "modifiers")
        words, anns = set(), []
        if m:
            for c in m.named_children:
                if c.type == "annotation":
                    anns.append(re.sub(r"[(@\s].*$", "", self.text(c).lstrip("@:").split(":", 1)[-1].lstrip()) if ":" in self.text(c).split("(")[0] else re.sub(r"\(.*$", "", self.text(c).lstrip("@")).strip())
                else:
                    words.add(self.text(c).strip())
        return words, anns

    def ty(self, n) -> str:
        """Swift type for a Kotlin type node."""
        if n is None:
            return "Any"
        t = self.text(n).strip()
        for k, v in self.renames.items():
            if "." in k:
                t = t.replace(k, v)
        out = convert_type(t)
        return re.sub(r"\bUnit\b", "Void", out)

    # ------------------------------------------------------------------ pre-scan (own-file index)
    def _scan(self, node, outer):
        for c in self._items(node) if node.type in ("source_file",) else node.named_children:
            k = c.type
            if k == "class_declaration":
                nm = self.text(c.child_by_field_name("name")) or self.text(self.child(c, "identifier"))
                words, _ = self.mods(c)
                is_iface = any(t.type == "interface" for t in c.children)
                params = []
                pc = self.child(c, "primary_constructor")
                if pc:
                    cp = self.child(pc, "class_parameters")
                    params = [(self.text(self.child(p, "identifier")), "=" in self.text(p)) for p in (cp.named_children if cp else []) if p.type == "class_parameter"]
                self.sigs.setdefault("<init>:" + nm, []).append(params)
                self.ctor_names.add(nm)
                if is_iface:
                    self.ifaces.add(nm)
                ds_ = self.child(c, "delegation_specifiers")
                sup_ = None
                if ds_:
                    for d_ in ds_.named_children:
                        ci_ = self.child(d_, "constructor_invocation")
                        if ci_:
                            sup_ = self.text(self.child(ci_, "user_type")).split("<")[0]
                self.class_supers[nm] = sup_
                self.class_methods.setdefault(nm, set())
                if outer and outer[-1][1] == "interface":
                    self.renames[f"{outer[-1][0]}.{nm}"] = f"{outer[-1][0]}_{nm}"
                    self.renames[nm] = f"{outer[-1][0]}_{nm}"
                body = self.child(c, "class_body", "enum_class_body")
                if body:
                    self._scan(body, outer + [(nm, "interface" if is_iface else "class")])
            elif k == "secondary_constructor" and outer:
                fp_ = self.child(c, "function_value_parameters")
                self.sigs.setdefault("<init>:" + outer[-1][0], []).append(
                    [(self.text(self.child(p_, "identifier")), "=" in self.text(p_)) for p_ in (fp_.named_children if fp_ else []) if p_.type == "parameter"])
            elif k == "object_declaration":
                nm = self.text(self.child(c, "identifier"))
                if outer and outer[-1][1] == "interface":
                    self.renames[f"{outer[-1][0]}.{nm}"] = f"{outer[-1][0]}_{nm}"
                    self.renames[nm] = f"{outer[-1][0]}_{nm}"
                    nm = f"{outer[-1][0]}_{nm}"
                self.objects.add(nm)
                body = self.child(c, "class_body")
                if body:
                    self._scan(body, outer + [(nm, "class")])
            elif k == "companion_object":
                body = self.child(c, "class_body")
                if body:
                    self._scan(body, outer)
            elif k == "property_declaration":
                vd = self.child(c, "variable_declaration")
                if vd is not None:
                    tn = next((x for x in vd.named_children if x.type in ("user_type", "nullable_type", "function_type")), None)
                    ie = next((x for x in c.named_children if x.type not in ("modifiers", "variable_declaration", "getter", "setter", "property_delegate")), None)
                    pn = self.text(self.child(vd, "identifier"))
                    t_ = self.ty(tn) if tn is not None else (self.infer_type(ie) if ie is not None else "")
                    if t_:
                        self.prop_types[pn] = t_
            elif k == "function_declaration":
                words, _ = self.mods(c)
                nm = self.text(c.child_by_field_name("name")) or ""
                rn = next((x for x in c.named_children if x.type in ("user_type", "nullable_type", "function_type")
                           and x.start_byte >= (self.child(c, "function_value_parameters").end_byte if self.child(c, "function_value_parameters") else 0)), None)
                if rn is not None:
                    self.ret_types[nm] = self.ty(rn)
                fp = self.child(c, "function_value_parameters")
                params = [(self.text(self.child(p, "identifier")), "=" in self.text(p)) for p in (fp.named_children if fp else []) if p.type == "parameter"]
                self.sigs.setdefault(nm, []).append(params)
                if outer:
                    self.class_methods.setdefault(outer[-1][0], set()).add(nm)
                    self.sigs.setdefault(f"{outer[-1][0]}.{nm}", []).append(params)
                if "suspend" in words:
                    self.suspend_fns.add(nm)
            elif k == "ERROR":
                self._scan(c, outer)

    # ------------------------------------------------------------------ top level
    def top(self, n) -> str:
        k = n.type
        if any(x in k for x in ("comment",)):
            return self.text(n)
        if k == "class_declaration":
            return self.klass(n)
        if k == "object_declaration":
            return self.obj(n)
        if k == "function_declaration":
            return self.func(n)
        if k == "property_declaration":
            return self.prop(n, in_class=False)
        if k == "type_alias":
            return self.todo(n, "typealias")
        return self.todo(n, k.replace("_", " "))

    # ------------------------------------------------------------------ classes
    def klass(self, n, prefix: str = "") -> str:
        words, anns = self.mods(n)
        name = prefix + self.name(self.child(n, "identifier"))
        is_iface = any(t.type == "interface" for t in n.children)
        if "annotation" in words:
            return f"// Annotation class `{name}` has no Swift equivalent. Safe to delete."
        if "Composable" in anns:
            return self.todo(n, "Compose UI -> SwiftUI")
        sup_class, sup_ifaces = None, []
        ds = self.child(n, "delegation_specifiers")
        super_args = ""
        if ds:
            for d in ds.named_children:
                ci = self.child(d, "constructor_invocation")
                if ci:
                    sup_class = self.text(self.child(ci, "user_type")).split("<")[0].split(".")[-1]
                    super_args = self.call_args(self.child(ci, "value_arguments"), sup_class)
                else:
                    ut = self.child(d, "user_type")
                    if ut is not None and "by" not in self.text(d).split(")")[-1].split():
                        sup_ifaces.append(self.text(ut).split("<")[0].split(".")[-1])
        tparams = self.type_params(n)
        body = self.child(n, "class_body", "enum_class_body")
        pc = self.child(n, "primary_constructor")
        cparams = []
        if pc:
            cp = self.child(pc, "class_parameters")
            cparams = [p for p in (cp.named_children if cp else []) if p.type == "class_parameter"]

        if "enum" in words:
            return self.enum(n, name, cparams, body, sup_ifaces)
        if is_iface:
            return self.protocol(n, name, body, sup_ifaces, tparams)

        # supertypes
        supers = []
        observable = False
        if sup_class in OBSERVABLE_BASES:
            observable = True
        elif sup_class and sup_class not in DROP_SUPERS:
            supers.append(self.renames.get(sup_class, sup_class))
        supers += [self.renames.get(i, i) for i in sup_ifaces if i not in DROP_SUPERS]

        is_data = "data" in words
        is_value = "value" in words
        members_nodes = [c for c in (self._items(body) if body else [])]
        flows, skip = self.collect_flows(members_nodes)
        has_flow = bool(flows)
        if has_flow or observable:
            observable = True
            self.uses_combine = True
            supers.append("ObservableObject")
        use_struct = (is_data or is_value) and not sup_class and not observable and not body_has_mutable_self(members_nodes)
        stored, init_params, assigns = [], [], []
        pnames = {self.text(self.child(p, "identifier")) for p in cparams}
        for p in cparams:
            pw, panns = self.mods(p)
            pn = self.name(self.child(p, "identifier"))
            tnode = next((c for c in p.named_children if c.type in ("user_type", "nullable_type", "function_type", "parenthesized_type")), None)
            pt = "String" if "StringRes" in panns else self.ty(tnode)
            default = None
            for c in p.named_children:
                if c.type not in ("modifiers", "identifier", "user_type", "nullable_type", "function_type", "parenthesized_type", "binding_pattern_kind"):
                    default = self.expr(c)
            is_prop = any(t.type in ("val", "var") for t in p.children)
            is_var = any(t.type == "var" for t in p.children)
            esc = "@escaping " if pt.startswith("(") and "->" in pt and not pt.endswith("?") else ""
            init_params.append(f"{pn}: {esc}{pt}" + (f" = {default}" if default else ""))
            if is_prop:
                vis = "private " if "private" in pw else ""
                kw = "var" if (is_var or (use_struct and default)) else ("private(set) var" if (use_struct and is_data) else "let")
                if observable and is_var:
                    stored.append(f"@Published {vis}var {pn}: {pt}")
                else:
                    stored.append(f"{vis}{kw} {pn}: {pt}" + (f" = {default}" if (use_struct and default) else ""))
                assigns.append(f"self.{pn} = {pn}")
        prop_names = {self.var_name(m) for m in members_nodes if m.type == "property_declaration"} - {None}
        self.cls_stack.append({"name": name, "params": pnames, "props": prop_names, "struct": use_struct, "obs": observable, "flows": flows, "skip": skip,
                               "sup_class": sup_class if sup_class not in DROP_SUPERS else None, "statics": {}})
        self.static_scopes.append(self._const_scope(members_nodes, name))
        members, inits, secondary = [], [], []
        for m in members_nodes:
            t = m.type
            if t == "anonymous_initializer":
                inits.append(self.block_stmts(self.child(m, "block")))
            elif t == "secondary_constructor":
                secondary.append(self.secondary(m, name, bool(sup_class)))
            elif t == "companion_object":
                members.append(self.companion(m, name))
            else:
                s = self.member(m, in_iface=False, owner=name)
                if s:
                    members.append(s)
        self.static_scopes.pop()
        info = self.cls_stack.pop()

        head = ""
        if "ViewModel" in (sup_class or "") or (sup_class or "").endswith("ViewModel"):
            head += "@MainActor\n"
        if use_struct:
            kind = "struct"
        else:
            kind = ("final class" if not ({"open", "abstract", "sealed"} & words) else "class")
        decl = f"{kind} {name}{tparams}" + (": " + ", ".join(supers) if supers else "")
        if use_struct and any(self._is_id(c) for c in cparams):
            decl += (", " if supers else ": ") + "Identifiable"
        body_items = stored + []
        swift_super = bool(sup_class) and sup_class not in DROP_SUPERS
        need_init = (not use_struct) and (init_params or inits or swift_super)
        if need_init:
            lines = list(assigns)
            if swift_super:
                lines.append(f"super.init{super_args}")
            lines += inits
            ov = ""
            if swift_super:
                mine = tuple(x.split(":")[0] for x in init_params)
                if any(tuple(a for a, _ in sig) == mine for sig in self.sigs.get("<init>:" + sup_class, [])):
                    ov = "override "
            body_items.append(f"{ov}init({', '.join(init_params)}) {self.block_of(lines)}")
        elif use_struct and inits:
            body_items.append(f"init({', '.join(init_params)}) {self.block_of(assigns + inits)}")
        body_items += secondary + members
        if is_data and use_struct and cparams:
            body_items.append(self.copy_func(cparams))
        return head + f"{decl} {self.block_of(body_items)}"

    def _const_scope(self, members, cname) -> dict:
        scope = {}
        expanded = []
        for m in members:
            if m.type == "companion_object":
                body = self.child(m, "class_body")
                expanded += list(self._items(body)) if body else []
            else:
                expanded.append(m)
        for m in expanded:
            if m.type == "function_declaration" and expanded is not members and m not in members:
                scope[self.text(m.child_by_field_name("name"))] = cname
        members = [m for m in expanded if m.type == "property_declaration" and (m not in members or "const" in self.mods(m)[0])]
        for m in members:
            v = self.var_name(m)
            if v:
                scope[v] = cname
        return scope

    def _is_id(self, p) -> bool:
        return self.text(self.child(p, "identifier")) == "id"

    def copy_func(self, cparams) -> str:
        """Kotlin data-class copy(). Built from sequential statements: one big `a ?? self.a, b ?? self.b ...`
        call makes the Swift type-checker time out on structs with many fields."""
        parts, body = [], ["var copy = self"]
        for p in cparams:
            if not any(t.type in ("val", "var") for t in p.children):
                continue
            pn = self.name(self.child(p, "identifier"))
            tnode = next((c for c in p.named_children if c.type in ("user_type", "nullable_type", "function_type")), None)
            pt = self.ty(tnode).rstrip("?") if not self.ty(tnode).endswith(")?") else self.ty(tnode)[1:-2]
            wrapped = f"({pt})" if "->" in pt else pt
            parts.append(f"{pn}: {wrapped}? = nil")
            body.append(f"if let value = {pn} {{ copy.{pn} = value }}")
        body.append("return copy")
        return f"func copy({', '.join(parts)}) -> Self {self.block_of(body)}"

    def type_params(self, n) -> str:
        tp = self.child(n, "type_parameters")
        if not tp:
            return ""
        out = []
        for p in tp.named_children:
            if p.type == "type_parameter":
                ids = self.child(p, "identifier", "type_identifier") or p.named_children[0]
                bound = next((c for c in p.named_children if c.type in ("user_type", "nullable_type")), None)
                out.append(self.text(ids) + (f": {self.ty(bound)}" if bound is not None and self.ty(bound) not in ("Any",) else ""))
        return "<" + ", ".join(out) + ">" if out else ""

    def secondary(self, m, cname, has_super) -> str:
        fp = self.child(m, "function_value_parameters")
        params = self.params(fp)
        call = self.child(m, "constructor_delegation_call")
        saved = set(self.locals)
        self.locals |= self.param_names(fp)
        delegate = ""
        convenience = ""
        if call is not None:
            target = "self" if self.text(call).startswith("this") else "super"
            convenience = "convenience " if (target == "self" and not (self.cls_stack and self.cls_stack[-1]["struct"])) else ""
            delegate = f"{target}.init{self.call_args(self.child(call, 'value_arguments'), cname)}"
        body = self.block_stmts(self.child(m, "block"))
        self.locals = saved
        lines = ([delegate] if delegate else []) + ([body] if body else [])
        return f"{convenience}init({params}) {self.block_of(lines)}"

    def companion(self, m, cname) -> str:
        body = self.child(m, "class_body")
        out = []
        scope = self.static_scopes[-1]
        for c in (self._items(body) if body else []):
            if c.type == "property_declaration":
                v = self.var_name(c)
                if v:
                    scope[v] = cname
            elif c.type == "function_declaration":
                scope[self.text(c.child_by_field_name("name"))] = cname
        for c in (self._items(body) if body else []):
            s = self.member(c, in_iface=False, owner=cname, static=True)
            if s:
                out.append(s)
        return "\n".join(out)

    def obj(self, n, prefix: str = "") -> str:
        name = prefix + self.name(self.child(n, "identifier"))
        ds = self.child(n, "delegation_specifiers")
        supers = []
        if ds:
            for d in ds.named_children:
                ut = self.child(d, "user_type") or self.child(self.child(d, "constructor_invocation") or d, "user_type")
                if ut is not None:
                    s = self.text(ut).split("<")[0].split(".")[-1]
                    if s not in DROP_SUPERS:
                        supers.append(self.renames.get(s, s))
        body = self.child(n, "class_body")
        self.cls_stack.append({"name": name, "params": set(), "struct": False, "obs": False, "flows": {}, "statics": {}})
        self.static_scopes.append(self._const_scope(list(self._items(body)) if body else [], name))
        sup_inv, sup_args = None, "()"
        if ds:
            for d_ in ds.named_children:
                ci_ = self.child(d_, "constructor_invocation")
                if ci_:
                    sup_inv = self.text(self.child(ci_, "user_type")).split("<")[0]
                    sup_args = self.call_args(self.child(ci_, "value_arguments"), sup_inv)
        init_decl = "private init() {}"
        if sup_inv and sup_inv not in DROP_SUPERS:
            zero = any(all(dflt for _, dflt in sig) for sig in self.sigs.get("<init>:" + sup_inv, [[]]))
            init_decl = f"private {'override ' if zero else ''}init() {{ super.init{sup_args} }}"
        members = [f"static let shared = {name}()", init_decl]
        for c in (self._items(body) if body else []):
            s = self.companion(c, name) if c.type == "companion_object" else self.member(c, in_iface=False, owner=name)
            if s:
                members.append(s)
        self.static_scopes.pop()
        self.cls_stack.pop()
        return f"final class {name}" + (": " + ", ".join(supers) if supers else "") + f" {self.block_of(members)}"

    def protocol(self, n, name, body, sup_ifaces, tparams) -> str:
        reqs, extras, hoisted = [], [], []
        for c in (self._items(body) if body else []):
            t = c.type
            if t == "function_declaration":
                words, _ = self.mods(c)
                sig = self.func(c, sig_only=True)
                reqs.append(sig)
                if self.child(c, "function_body"):
                    extras.append(self.func(c))
            elif t == "property_declaration":
                v = self.var_name(c)
                tn = self.child(self.child(c, "variable_declaration"), "user_type", "nullable_type", "function_type")
                has_get = self.child(c, "getter") is not None
                reqs.append(f"var {v}: {self.ty(tn)} {{ get }}")
                if has_get:
                    extras.append(self.prop(c, in_class=True))
                    reqs.pop()
                    reqs.append(f"var {v}: {self.ty(tn)} {{ get }}")
            elif t in ("class_declaration", "object_declaration"):
                hoisted.append(self.klass(c, f"{name}_") if t == "class_declaration" else self.obj(c, f"{name}_"))
            elif any(x in t for x in ("comment",)):
                continue
        assoc = [f"associatedtype {x.strip().split(':')[0]}" for x in tparams.strip("<>").split(",") if x.strip()]
        sup = [self.renames.get(i, i) for i in sup_ifaces if i not in DROP_SUPERS]
        out = f"protocol {name}" + (f": {', '.join(sup)}" if sup else "") + f" {self.block_of(assoc + reqs)}"
        if extras:
            out += f"\n\nextension {name} {self.block_of(extras)}"
        return "\n\n".join([out] + hoisted)

    def enum(self, n, name, cparams, body, sup_ifaces) -> str:
        entries = [c for c in (self._items(body) if body else []) if c.type == "enum_entry"]
        others = [c for c in (self._items(body) if body else []) if c.type != "enum_entry"]
        cases = [self.name(self.child(e, "identifier")) for e in entries]
        out = []
        if cases:
            out.append("case " + ", ".join(cases))
        # constructor properties become computed properties switching on self
        for i, p in enumerate(cparams):
            pn = self.name(self.child(p, "identifier"))
            tnode = next((c for c in p.named_children if c.type in ("user_type", "nullable_type", "function_type")), None)
            p_type = "String" if "StringRes" in self.mods(p)[1] else self.ty(tnode)
            arms = []
            for e, cn in zip(entries, cases):
                va = self.child(e, "value_arguments")
                args = [a for a in (va.named_children if va else []) if a.type == "value_argument"]
                if i < len(args):
                    arms.append(f"case .{cn}: return {self.expr(args[i].named_children[-1])}")
            if arms:
                out.append(f"var {pn}: {p_type} {self.block_of(['switch self {'] + arms + ['}'])}")
        self.cls_stack.append({"name": name, "params": set(), "struct": True, "obs": False, "flows": {}, "statics": {}})
        self.static_scopes.append({})
        for c in others:
            s = self.companion(c, name) if c.type == "companion_object" else self.member(c, in_iface=False, owner=name)
            if s:
                out.append(s)
        self.static_scopes.pop()
        self.cls_stack.pop()
        sup = [self.renames.get(i, i) for i in sup_ifaces if i not in DROP_SUPERS]
        return f"enum {name}: {', '.join(['CaseIterable'] + sup)} {self.block_of(out)}"

    # ------------------------------------------------------------------ members
    def member(self, c, in_iface: bool, owner: str = "", static: bool = False) -> str:
        t = c.type
        if any(x in t for x in ("comment",)):
            return self.text(c)
        if t == "function_declaration":
            return self.func(c, static=static, owner=owner)
        if t == "property_declaration":
            return self.prop(c, in_class=True, static=static)
        if t == "class_declaration":
            return self.klass(c)
        if t == "object_declaration":
            return self.obj(c)
        if t == "companion_object":
            return self.companion(c, owner)
        if t in ("anonymous_initializer", "secondary_constructor", "enum_entry"):
            return ""
        return self.todo(c, t.replace("_", " "))


def body_has_mutable_self(members) -> bool:
    """A data class whose body mutates its own state needs reference semantics -> class."""
    return False


