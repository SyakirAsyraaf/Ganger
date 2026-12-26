# ganger-backend/modules/kotlin_ast_expr.py
"""Functions, properties, statements and expressions for kotlin_ast.KotlinAstTranslator."""
import re

SUSPEND_BUILTINS = {"delay", "withContext", "coroutineScope", "supervisorScope", "awaitAll", "await", "join", "emit"}
FLOW_CTORS = ("MutableStateFlow", "MutableLiveData", "MutableSharedFlow")
JUMP_TYPES = ("jump_expression", "return_expression", "throw_expression", "break_expression", "continue_expression")
DEP_RECEIVER = re.compile(r"(?i)(repo|repository|api|service|dao|usecase|client|manager|interactor|gateway|datasource|source)\w*$")
TYPE_NODES = ("user_type", "nullable_type", "function_type", "parenthesized_type")
LITERAL_FUNCS = {"listOf", "mutableListOf", "arrayListOf", "arrayOf", "setOf", "mutableSetOf", "hashSetOf", "emptyList", "emptySet",
                 "mapOf", "mutableMapOf", "hashMapOf", "emptyMap", "linkedMapOf"}
# method -> (arity, template). {t}=receiver {0}{1}=args {L}=trailing lambda
METHODS = {
    ("isEmpty", 0): "{t}.isEmpty", ("isNotEmpty", 0): "!{t}.isEmpty", ("isBlank", 0): "{t}.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty",
    ("isNotBlank", 0): "!{t}.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty",
    ("isNullOrEmpty", 0): "({t}?.isEmpty ?? true)", ("isNullOrBlank", 0): "({t}?.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ?? true)",
    ("toString", 0): "String(describing: {t})", ("toInt", 0): "(Int({t}) ?? 0)", ("toLong", 0): "(Int64({t}) ?? 0)",
    ("toDouble", 0): "(Double({t}) ?? 0)", ("toFloat", 0): "(Float({t}) ?? 0)", ("toIntOrNull", 0): "Int({t})", ("toLongOrNull", 0): "Int64({t})",
    ("toDoubleOrNull", 0): "Double({t})", ("trim", 0): "{t}.trimmingCharacters(in: .whitespacesAndNewlines)",
    ("lowercase", 0): "{t}.lowercased()", ("uppercase", 0): "{t}.uppercased()", ("lowercase", 1): "{t}.lowercased()", ("uppercase", 1): "{t}.uppercased()",
    ("startsWith", 1): "{t}.hasPrefix({0})", ("endsWith", 1): "{t}.hasSuffix({0})",
    ("split", 1): "{t}.components(separatedBy: {0})", ("replace", 2): "{t}.replacingOccurrences(of: {0}, with: {1})",
    ("first", 0): "{t}.first!", ("last", 0): "{t}.last!", ("firstOrNull", 0): "{t}.first", ("lastOrNull", 0): "{t}.last",
    ("first", "L"): "{t}.first {L}!", ("firstOrNull", "L"): "{t}.first {L}", ("any", "L"): "{t}.contains {L}", ("all", "L"): "{t}.allSatisfy {L}",
    ("none", "L"): "!{t}.contains {L}", ("count", 0): "{t}.count", ("count", "L"): "{t}.filter {L}.count",
    ("sumOf", "L"): "{t}.map {L}.reduce(0, +)", ("sum", 0): "{t}.reduce(0, +)", ("mapNotNull", "L"): "{t}.compactMap {L}",
    ("filterNotNull", 0): "{t}.compactMap { $0 }", ("toList", 0): "Array({t})", ("toMutableList", 0): "Array({t})", ("toSet", 0): "Set({t})",
    ("toMutableSet", 0): "Set({t})", ("distinct", 0): "Array(Set({t}))", ("take", 1): "Array({t}.prefix({0}))", ("drop", 1): "Array({t}.dropFirst({0}))",
    ("add", 1): "{t}.append({0})", ("addAll", 1): "{t}.append(contentsOf: {0})", ("removeAt", 1): "{t}.remove(at: {0})",
    ("clear", 0): "{t}.removeAll()", ("indexOf", 1): "({t}.firstIndex(of: {0}) ?? -1)", ("joinToString", 0): "{t}.joined()",
    ("joinToString", 1): "{t}.map { String(describing: $0) }.joined(separator: {0})", ("put", 2): "{t}[{0}] = {1}", ("containsKey", 1): "({t}[{0}] != nil)",
    ("getOrNull", 1): "({t}.indices.contains({0}) ? {t}[{0}] : nil)", ("getOrDefault", 2): "({t}[{0}] ?: {1})",
    ("groupBy", "L"): "Dictionary(grouping: {t}, by: {L})", ("sortedBy", "K"): "{t}.sorted { {K0} < {K1} }",
    ("sortedByDescending", "K"): "{t}.sorted { {K0} > {K1} }", ("maxByOrNull", "K"): "{t}.max { {K0} < {K1} }", ("minByOrNull", "K"): "{t}.min { {K0} < {K1} }",
    ("trimIndent", 0): "{t}", ("copyOf", 0): "{t}", ("asStateFlow", 0): "{t}", ("asLiveData", 0): "{t}", ("asSharedFlow", 0): "{t}",
}
PROPS = {"size": "count", "length": "count", "message": "localizedDescription", "keys": "keys", "values": "values", "lastIndex": "count - 1"}


def fill(tpl: str, args=(), **kw) -> str:
    """Template substitution that tolerates literal Swift braces (unlike str.format)."""
    for k, v in kw.items():
        tpl = tpl.replace("{" + k + "}", v)
    for i, a in enumerate(args):
        tpl = tpl.replace("{" + str(i) + "}", a)
    return tpl


class ExprMixin:
    # ================================================================== functions
    def param_names(self, fp) -> set:
        return {self.text(self.child(p, "identifier")) for p in (fp.named_children if fp else []) if p.type == "parameter"}

    def params(self, fp) -> str:
        out = []
        for p in (fp.named_children if fp else []):
            if p.type != "parameter":
                continue
            words, panns = self.mods(p)
            nm = self.name(self.child(p, "identifier"))
            tnode = next((c for c in p.named_children if c.type in TYPE_NODES), None)
            t = "String" if "StringRes" in panns else self.ty(tnode)
            default = None
            for c in p.named_children:
                if c.type not in ("modifiers", "identifier", *TYPE_NODES, "parameter_modifiers"):
                    default = self.expr(c)
            if "vararg" in words:
                t += "..."
            esc = "@escaping " if t.startswith("(") and "->" in t and not t.endswith("?") else ""
            out.append(f"{nm}: {esc}{t}" + (f" = {default}" if default else ""))
        return ", ".join(out)

    def func(self, n, sig_only=False, static=False, owner="") -> str:
        words, anns = self.mods(n)
        nm_node = n.child_by_field_name("name") or self.child(n, "identifier")
        name = self.name(nm_node)
        if "Composable" in anns:
            return self.todo(n, "Compose UI function -> SwiftUI View")
        fp = self.child(n, "function_value_parameters")
        recv, ret_node = None, None
        for c in n.named_children:
            if c.type in TYPE_NODES:
                if c.end_byte <= nm_node.start_byte:
                    recv = c
                elif fp is not None and c.start_byte >= fp.end_byte:
                    ret_node = c
        body = self.child(n, "function_body")
        is_async = "suspend" in words
        ret = self.ty(ret_node) if ret_node is not None else ""
        if not ret and body is not None and self.child(body, "block") is None:
            ex = next((c for c in body.named_children), None)
            inferred = self.infer_type(ex) if ex is not None else ""
            if inferred:
                ret = inferred
        if ret == "Void":
            ret = ""
        info = self.cls_stack[-1] if self.cls_stack else None
        if name == "onCleared" and "override" in words:
            saved = set(self.locals)
            out = f"deinit {self._func_body(body, '', False)}"
            self.locals = saved
            return out
        tparams = self.type_params(n)
        mods = ("private " if "private" in words else "") + ("static " if static else "")
        if "override" in words and info and self._is_class_override(info, self.text(nm_node)):
            mods += "override "
        head = f"{mods}func {name}{tparams}({self.params(fp)})" + (" async throws" if is_async else "") + (f" -> {ret}" if ret else "")
        if sig_only:
            return head
        saved_l, saved_a, saved_r = set(self.locals), self.in_async, getattr(self, "ret_type", "")
        self.locals |= self.param_names(fp)
        self.in_async = self.in_async + 1 if is_async else 0
        self.ret_type = ret
        txt = self._func_body(body, ret, bool(ret))
        self.locals, self.in_async, self.ret_type = saved_l, saved_a, saved_r
        out = f"{head} {txt}"
        if recv is not None:
            base = self._ext_base(self.ty(recv), set(re.findall(r"\w+", tparams)))
            if base is None:
                return self.todo(n, "extension function on an unsupported receiver")
            return f"extension {base} {self.block_of([out])}"
        return out

    def infer_type(self, n) -> str:
        """Best-effort type of an expression (Swift needs explicit return types)."""
        if n is None:
            return ""
        k, t = n.type, self.text(n).strip()
        if k == "string_literal":
            return "String"
        if t in ("true", "false"):
            return "Bool"
        if k == "number_literal" or re.fullmatch(r"-?\d+(\.\d+)?[fFL]?", t):
            return "Double" if "." in t or t.endswith(("f", "F")) else "Int"
        if k == "identifier":
            return self.prop_types.get(t, "")
        if k == "navigation_expression":
            return self.prop_types.get(t.split(".")[-1], "")
        if k == "call_expression":
            callee = self.text(n.named_children[0])
            if callee in self.ctor_names:
                return self.renames.get(callee, callee)
            return self.ret_types.get(callee.split(".")[-1], "")
        return ""

    def _is_class_override(self, info, mname) -> bool:
        sup = info.get("sup_class")
        if not sup:
            return False
        if self.index and sup in getattr(self.index, "k_classes", {}):
            return mname in self.index.k_classes[sup]["methods"]
        return True  # unknown (external) superclass: keep override

    def _ext_base(self, t: str, generics=frozenset()):
        opt = t.endswith("?")
        t = t.rstrip("?")
        if opt:
            return f"Optional where Wrapped == {t}"
        if t.startswith("[") and ": " in t:
            k_, v_ = t[1:-1].split(": ", 1)
            conds = [f"{n} == {x}" for n, x in (("Key", k_), ("Value", v_)) if x not in generics]
            return "Dictionary" + (" where " + ", ".join(conds) if conds else "")
        if t.startswith("["):
            el = t[1:-1]
            return "Array" + (f" where Element == {el}" if el not in generics and el != "Any" else "")
        if re.fullmatch(r"[A-Za-z_][\w.]*(<.*>)?", t):
            return re.sub(r"<.*>", "", t)
        return None

    def _func_body(self, body, ret, has_ret) -> str:
        if body is None:
            return "{\n}"
        blk = self.child(body, "block")
        if blk is not None:
            return self.block_of([self.block_stmts(blk)])
        expr = next((c for c in body.named_children), None)
        if expr is None:
            return "{\n}"
        if expr.type == "try_expression":  # `fun f() = try { a } catch (e: X) { b }`
            return self.block_of([self.try_stmt(expr, with_return=has_ret)])
        saved = self._try
        self._try = False
        e = self.expr(expr)
        e = self._wrap_try(e, "return " if has_ret else "")
        self._try = saved
        return f"{{ {'return ' if has_ret else ''}{e} }}"

    # ================================================================== properties
    def var_name(self, c):
        vd = self.child(c, "variable_declaration")
        idn = self.child(vd, "identifier") if vd else None
        return self.text(idn) if idn else None

    def _flow_decl(self, c):
        init = [x for x in c.named_children if x.type == "call_expression"]
        if not init:
            return None
        callee = init[0].named_children[0]
        if callee.type == "identifier" and self.text(callee) in FLOW_CTORS:
            return self.text(callee)
        return None

    def collect_flows(self, members):
        flows, skip = {}, set()
        for m in members:
            if m.type == "property_declaration" and self._flow_decl(m):
                nm = self.var_name(m)
                pub = nm[1:] if nm.startswith("_") else nm
                for o in members:
                    if o.type == "property_declaration" and o is not m:
                        e = [x for x in o.named_children if x.type not in ("modifiers", "variable_declaration")]
                        if e and re.fullmatch(rf"{re.escape(nm)}(\.as\w+\(\))?", self.text(e[-1]).strip()):
                            pub = self.var_name(o)
                            skip.add(pub)
                flows[nm] = pub
                flows[pub] = pub
        return flows, skip

    def prop(self, n, in_class: bool, static: bool = False) -> str:
        words, anns = self.mods(n)
        vd = self.child(n, "variable_declaration")
        if vd is None:
            return self.todo(n, "destructuring property")
        name = self.name(self.child(vd, "identifier"))
        raw = self.text(self.child(vd, "identifier"))
        tnode = next((c for c in vd.named_children if c.type in TYPE_NODES), None)
        t = self.ty(tnode) if tnode is not None else ""
        if "StringRes" in anns:
            t = "String"
        is_var = any(c.type == "var" for c in n.children)
        info = self.cls_stack[-1] if (self.cls_stack and in_class) else None
        if info and raw in info.get("skip", ()):
            return ""
        delegate = self.child(n, "property_delegate")
        getter = self.child(n, "getter")
        setter = self.child(n, "setter")
        init_node = next((c for c in n.named_children if c.type not in ("modifiers", "variable_declaration", "property_delegate", "getter", "setter", "type_constraints")), None)
        vis = "private " if "private" in words else ""
        st = "static " if (in_class and (static or "const" in words)) else ""
        if info and raw in info.get("flows", {}) and self._flow_decl(n):
            return self._flow_prop(n, raw, info)
        if delegate is not None:
            dtxt = self.text(delegate)
            if re.search(r"\blazy\b", dtxt):
                lam = delegate.named_children[0] if delegate.named_children else None
                inner = self.expr(lam) if lam is not None else "nil"
                self.locals_hint = True
                return f"{vis}{'lazy ' if in_class else ''}var {name}{': ' + t if t else ''} = {{ {self._lazy_body(lam)} }}()"
            self.warnings.append(f"Delegated property `{raw}` needs manual conversion.")
            return f"// TODO(manual): delegated property\n{vis}var {name}: {t or 'Any'}!\n" + self.commented(self.text(n))
        if getter is not None:
            gb = self.child(getter, "function_body")
            body = self._func_body(gb, t, True) if gb is not None else "{ }"
            if setter is not None:
                self.warnings.append(f"Custom setter on `{raw}` was dropped.")
            return f"{vis}{st}var {name}: {t or 'Any'} {body}"
        if "lateinit" in words:
            return f"{vis}var {name}: {t}!"
        # initializer
        if init_node is None:
            if t.endswith("?"):
                return f"{vis}{st}var {name}: {t}"
            return f"{vis}{st}var {name}: {t}!" if in_class else f"{vis}var {name}: {t}!"
        saved = self._try
        self._try = False
        expr = self.expr(init_node)
        expr = self._wrap_try(expr, "")
        self._try = saved
        kw = "var" if is_var else "let"
        if info and not static:
            refs = (info["params"] | (info.get("props", set()) - {raw})) | ({"self"} if "this" in self.text(init_node) else set())
            if refs and any(re.search(rf"\b{re.escape(r)}\b", self.text(init_node)) for r in refs) and not info["struct"]:
                return f"{vis}lazy var {name}{': ' + t if t else ''} = {expr}"
            if info["struct"] and refs and any(re.search(rf"\b{re.escape(r)}\b", self.text(init_node)) for r in refs):
                return f"{vis}var {name}{': ' + t if t else ': Any'} {{ {expr} }}"
            if info["obs"] and is_var and not static:
                return f"@Published {vis}var {name}{': ' + t if t else ''} = {expr}"
        if in_class and (static or "const" in words):
            return f"{vis}static let {name}{': ' + t if t else ''} = {expr}"
        return f"{vis}{kw} {name}{': ' + t if t else ''} = {expr}"

    def _lazy_body(self, lam) -> str:
        if lam is None:
            return ""
        lit = lam if lam.type == "lambda_literal" else self.child(lam, "lambda_literal")
        if lit is None:
            return self.expr(lam)
        stmts = [c for c in lit.named_children if c.type not in ("lambda_parameters",)]
        if len(stmts) == 1:
            return f"return {self.expr(stmts[0])}"
        return "\n".join(self.stmt(s) for s in stmts)

    def _flow_prop(self, n, raw, info) -> str:
        pub = info["flows"][raw]
        call = [x for x in n.named_children if x.type == "call_expression"][0]
        kind = self.text(call.named_children[0])
        targs = self.child(call, "type_arguments")
        va = self.child(call, "value_arguments")
        args = [a for a in (va.named_children if va else []) if a.type == "value_argument"]
        init = self.arg_expr(args[0]) if args else "nil"
        if targs is not None:
            t = self.ty_text(self.text(targs)[1:-1])
        else:
            vd = self.child(n, "variable_declaration")
            tn = next((c for c in vd.named_children if c.type in TYPE_NODES), None) if vd else None
            t = self.ty(tn) if tn is not None else self.literal_type(init)
        if kind == "MutableLiveData":
            t = t if t.endswith("?") else t + "?"
            init = init if args else "nil"
        elif not args:
            init = "nil"
            t = t if t.endswith("?") else t + "?"
        self.uses_combine = True
        return f"@Published private(set) var {pub}: {t} = {init}"

    def arg_expr(self, a) -> str:
        return self.expr(a.named_children[-1]) if a.named_children else {"null": "nil"}.get(self.text(a).strip(), self.text(a).strip())

    def ty_text(self, s: str) -> str:
        from modules.kotlin_rules import convert_type
        return re.sub(r"\bUnit\b", "Void", convert_type(s.strip()))

    @staticmethod
    def literal_type(init: str) -> str:
        if init in ("true", "false"):
            return "Bool"
        if re.fullmatch(r"-?\d+", init):
            return "Int"
        if re.fullmatch(r"-?\d+\.\d+", init):
            return "Double"
        if init.startswith('"'):
            return "String"
        return "Any"

    # ================================================================== statements
    def block_stmts(self, blk) -> str:
        if blk is None:
            return ""
        return "\n".join(s for s in (self.stmt(c) for c in self._items(blk)) if s)

    def _wrap_try(self, text: str, lead: str) -> str:
        if not self._try:
            return text
        aw = "try await " if self.in_async or getattr(self, "_await", False) else "try "
        return aw + text

    def stmt(self, n) -> str:
        saved_t, saved_a = self._try, getattr(self, "_await", False)
        self._try, self._await = False, False
        out = self._stmt(n)
        if self._try and out and n.type not in ("if_expression", "when_expression", "for_statement", "while_statement", "try_expression", "do_while_statement"):
            out = self._insert_try(out)
        self._try, self._await = saved_t, saved_a
        return out

    def _insert_try(self, out: str) -> str:
        kw = "try await " if (self.in_async or self._await) else "try "
        first = out.split("\n", 1)
        line = first[0]
        for lead in ("return ", "throw "):
            if line.startswith(lead):
                line = lead + kw + line[len(lead):]
                return line + ("\n" + first[1] if len(first) > 1 else "")
        m = re.match(r"^((?:var|let|lazy var|private var|private let) [\w`]+(?:: [^=]+?)? = )(.*)$", line)
        if m:
            line = m.group(1) + kw + m.group(2)
        elif line.startswith("guard let "):
            line = re.sub(r"(= )", r"\1" + kw, line, count=1)
        else:
            line = kw + line
        return line + ("\n" + first[1] if len(first) > 1 else "")

    def _stmt(self, n) -> str:
        k = n.type
        if any(x in k for x in ("comment",)):
            return self.text(n)
        t = self.text(n)
        if re.match(r"^super[.<]", t):
            return f"// (call to super removed: {t[:60]})"
        if k == "property_declaration":
            return self.local_prop(n)
        if k == "assignment":
            return self.assignment(n)
        if k == "if_expression":
            return self.if_stmt(n)
        if k == "when_expression":
            return self.when(n, False)
        if k == "for_statement":
            return self.for_stmt(n)
        if k == "while_statement":
            return f"while {self.expr(n.child_by_field_name('condition') or n.named_children[0])} {self.body_of(self.child(n, 'block') or n.named_children[-1])}"
        if k == "do_while_statement":
            return f"repeat {self.body_of(self.child(n, 'block'))} while {self.expr(n.named_children[-1])}"
        if k == "try_expression":
            return self.try_stmt(n)
        if k in JUMP_TYPES:
            return self.jump(n)
        if k in ("postfix_expression",) and re.search(r"(\+\+|--)$", t):
            return f"{self.expr(n.named_children[0])} {'+=' if t.endswith('++') else '-='} 1"
        if k == "unary_expression" and re.match(r"^(\+\+|--)", t):
            return f"{self.expr(n.named_children[0])} {'+=' if t.startswith('++') else '-='} 1"
        if k == "labeled_expression" or k == "annotated_expression":
            return self.stmt(n.named_children[-1])
        if k in ("class_declaration", "object_declaration", "function_declaration"):
            return self.top(n)
        e = self.expr(n)
        return e

    def body_of(self, node) -> str:
        if node is None:
            return "{\n}"
        if node.type == "block":
            return self.block_of([self.block_stmts(node)])
        if node.type == "control_structure_body":
            inner = self.child(node, "block")
            if inner is not None:
                return self.block_of([self.block_stmts(inner)])
            return self.block_of([self.stmt(c) for c in node.named_children])
        return self.block_of([self.stmt(node)])

    def local_prop(self, n) -> str:
        vd = self.child(n, "variable_declaration")
        words, _ = self.mods(n)
        is_var = any(c.type == "var" for c in n.children)
        kw = "var" if is_var else "let"
        init_node = next((c for c in n.named_children if c.type not in ("modifiers", "variable_declaration", "multi_variable_declaration", "property_delegate", "type_constraints")), None)
        multi = self.child(n, "multi_variable_declaration")
        if multi is not None:
            names = [self.name(self.child(x, "identifier")) for x in multi.named_children if x.type == "variable_declaration"]
            return f"{kw} ({', '.join(names)}) = {self.expr(init_node)}" if init_node is not None else ""
        if vd is None:
            return self.todo(n, "local declaration")
        raw = self.text(self.child(vd, "identifier"))
        name = self.name(self.child(vd, "identifier"))
        self.locals.add(raw)
        tnode = next((c for c in vd.named_children if c.type in TYPE_NODES), None)
        t = self.ty(tnode) if tnode is not None else ""
        if self.child(n, "property_delegate") is not None:
            lam = self.child(n, "property_delegate").named_children[0]
            return f"lazy var {name}{': ' + t if t else ''} = {{ {self._lazy_body(lam)} }}()" if "lazy" in self.text(n) else self.todo(n, "delegated local")
        if init_node is None:
            return f"var {name}: {t or 'Any'}" + ("" if t.endswith("?") else "!")
        # val x = expr ?: return / throw  ->  guard let
        if init_node.type == "binary_expression" and "?:" in self.text(init_node):
            right = init_node.child_by_field_name("right")
            if right is not None and right.type in JUMP_TYPES:
                left = self.expr(init_node.child_by_field_name("left"))
                return f"guard let {name} = {left} else {{ {self.jump(right)} }}"
        return f"{kw} {name}{': ' + t if t else ''} = {self.expr(init_node)}"

    def assignment(self, n) -> str:
        left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
        op = next((c for c in n.children if not c.is_named and c.type in ("=", "+=", "-=", "*=", "/=", "%=")), None)
        opt = self.text(op) if op is not None else "="
        lhs = self.expr(left)
        return f"{lhs} {opt} {self.expr(right)}"

    def if_stmt(self, n) -> str:
        cond = n.child_by_field_name("condition") or n.named_children[0]
        blocks = [c for c in n.named_children if c != cond]
        cons = blocks[0] if blocks else None
        alt = blocks[1] if len(blocks) > 1 else None
        ctext = self.text(cond).strip().strip("()").strip()
        m_null = re.fullmatch(r"(\w+)\s*(==|!=)\s*null", ctext)
        if m_null and m_null.group(1) not in ("it",):
            v = m_null.group(1)
            if m_null.group(2) == "==" and alt is None and cons is not None and self._exits(cons):
                return f"guard let {v} = {self.ident_text(v)} else {self.body_of(cons)}"
            if m_null.group(2) == "!=" and v in self.locals:
                out = f"if let {v} = {v} {self.body_of(cons)}"
                if alt is not None:
                    out += " else " + (self.if_stmt(alt) if alt.type == "if_expression" else self.body_of(alt))
                return out
        out = f"if {self.cond(cond)} {self.body_of(cons)}"
        if alt is not None:
            out += " else " + (self.if_stmt(alt) if alt.type == "if_expression" else self.body_of(alt))
        return out

    def _exits(self, body) -> bool:
        items = list(self._items(self.child(body, "block") or body))
        if not items:
            return False
        last = items[-1]
        return last.type in JUMP_TYPES or re.match(r"^(return|throw|continue|break)\b", self.text(last)) is not None

    def cond(self, c) -> str:
        if c.type == "parenthesized_expression" and c.named_children:
            c = c.named_children[0]
        return self.expr(c)

    def for_stmt(self, n) -> str:
        kids = [c for c in n.named_children]
        var = next((c for c in kids if c.type in ("variable_declaration", "multi_variable_declaration")), None)
        body = next((c for c in reversed(kids) if c.type in ("block", "control_structure_body")), kids[-1])
        it = next((c for c in kids if c != var and c != body), None)
        if var is not None and var.type == "multi_variable_declaration":
            names = ", ".join(self.name(self.child(x, "identifier")) for x in var.named_children if x.type == "variable_declaration")
            self.locals |= set(re.findall(r"\w+", names))
            v = f"({names})"
        else:
            raw = self.text(self.child(var, "identifier")) if var is not None else "_"
            self.locals.add(raw)
            v = self.name(self.child(var, "identifier")) if var is not None else "_"
        itx = self.expr(it).replace(".withIndex()", ".enumerated()")
        return f"for {v} in {itx} {self.body_of(body)}"

    def body_returning(self, blk) -> str:
        """Statements of a block where the final expression becomes the returned value."""
        items = list(self._items(blk)) if blk is not None else []
        out = []
        for i, c in enumerate(items):
            s = self.stmt(c)
            last_expr = i == len(items) - 1 and c.type not in (
                "property_declaration", "assignment", "for_statement", "while_statement", "if_expression", "when_expression", "try_expression", "jump_expression", "return_expression", "throw_expression")
            out.append(("return " + s) if (last_expr and s) else s)
        return self.block_of(["\n".join(x for x in out if x)])

    def try_stmt(self, n, with_return: bool = False) -> str:
        blk = self.child(n, "block")
        out = f"do {self.body_returning(blk) if with_return else self.body_of(blk)}"
        for c in self.children(n, "catch_block"):
            ev = self.text(self.child(c, "identifier"))
            cb = self.child(c, "block")
            out += f" catch let {ev} {self.body_returning(cb) if with_return else self.body_of(cb)}"
        if not self.children(n, "catch_block"):
            out = f"do {self.body_of(blk)} catch {{ }}"
        fb = self.child(n, "finally_block")
        if fb is not None:
            out = f"defer {self.body_of(self.child(fb, 'block'))}\n" + out
        return out

    def jump(self, n) -> str:
        t = self.text(n)
        if t.startswith("return"):
            vals = [c for c in n.named_children if c.type not in ("label",)]
            if not vals:
                return "return"
            return "return " + self.expr(vals[-1])
        if t.startswith("throw"):
            return "throw " + self.expr(n.named_children[-1])
        return re.sub(r"@\w+", "", t.split()[0])

    # ================================================================== when
    def when(self, n, as_expr: bool) -> str:
        subj_node = self.child(n, "when_subject")
        subj = None
        if subj_node is not None and subj_node.named_children:
            sn = subj_node.named_children[-1]
            subj = self.expr(sn)
        entries = self.children(n, "when_entry")
        arms, has_else = [], False
        ident = subj if subj and re.fullmatch(r"\w+", subj) else None
        for e in entries:
            conds = [c for c in e.named_children if e.field_name_for_child(list(e.children).index(c)) == "condition"] if hasattr(e, "field_name_for_child") else []
            body = [c for c in e.named_children if not any(c == x for x in conds)]
            if not conds and any(not x.is_named and x.type == "else" for x in e.children):
                label, has_else = "default:", True
            elif subj is None:
                label = "case " + self.expr(conds[0]) + ":" if conds else "default:"
            else:
                pats = []
                for c in conds:
                    if c.type == "range_test":
                        pats.append(self.expr(c.named_children[0]))
                    elif c.type == "type_test":
                        ty = self.ty(self.child(c, "user_type"))
                        neg = self.text(c).startswith("!")
                        pats.append(f"let {ident} as {ty}" if (ident and not neg) else f"is {ty}")
                    else:
                        pats.append(self.expr(c))
                label = "case " + ", ".join(pats) + ":"
            arms.append((label, body))
        if subj is None:  # when { cond -> ... } -> if / else if chain
            out, first = "", True
            for label, body in arms:
                cond = label[5:-1] if label.startswith("case ") else None
                bs = self._arm_body(body, as_expr)
                if cond is None:
                    out += f" else {self.block_of([bs])}"
                else:
                    out += (f"if {cond} " if first else f" else if {cond} ") + self.block_of([bs])
                first = False
            return out
        lines = []
        for label, body in arms:
            lines.append(label)
            lines.append(self.indent(self._arm_body(body, as_expr)))
        if not has_else and not as_expr:
            lines += ["default:", "    break"]
        return f"switch {subj} " + self.block_of(lines)

    def _arm_body(self, body, as_expr) -> str:
        if not body:
            return "break" if not as_expr else "()"
        node = body[0]
        if node.type in ("block", "control_structure_body"):
            inner = self.child(node, "block") or node
            items = list(self._items(inner))
            if as_expr and len(items) == 1:
                return self.expr(items[0])
            s = "\n".join(self.stmt(c) for c in items)
            return s or "break"
        return self.expr(node) if as_expr else self.stmt(node)

    # ================================================================== expressions
    def expr(self, n) -> str:
        k = n.type
        t = self.text(n)
        if k == "identifier":
            return self.ident(n)
        if k in ("number_literal", "integer_literal", "real_literal", "long_literal", "hex_literal", "bin_literal"):
            return self.number(t)
        if k == "boolean_literal" or t in ("true", "false"):
            return t
        if t == "null" or k == "null_literal":
            return "nil"
        if k == "string_literal":
            return self.string(n)
        if k == "character_literal":
            return '"' + t[1:-1].replace('"', '\\"') + '"'
        if k == "parenthesized_expression":
            return "(" + self.expr(n.named_children[0]) + ")" if n.named_children else "()"
        if k == "this_expression":
            return "self"
        if k == "super_expression":
            return "super"
        if k == "call_expression":
            return self.call(n)
        if k == "navigation_expression":
            return self.nav(n)
        if k in ("binary_expression", "infix_expression", "comparison_expression", "equality_expression",
                 "conjunction_expression", "disjunction_expression", "additive_expression", "multiplicative_expression",
                 "elvis_expression", "range_expression", "in_expression"):
            return self.binary(n)
        if k == "unary_expression" or k == "prefix_expression":
            return self.unary(n)
        if k == "postfix_expression":
            return self.unary(n)
        if k == "as_expression":
            left = self.expr(n.child_by_field_name("left") or n.named_children[0])
            ty = self.ty(n.child_by_field_name("right") or n.named_children[-1])
            return f"({left} as? {ty})" if "as?" in t else f"({left} as! {ty})"
        if k == "is_expression":
            left = self.expr(n.child_by_field_name("left") or n.named_children[0])
            ty = self.ty(n.child_by_field_name("right") or n.named_children[-1])
            return f"({left} is {ty})" if "!is" not in t else f"(!({left} is {ty}))"
        if k == "if_expression":
            return self.if_expr(n)
        if k == "when_expression":
            return self.when(n, True)
        if k == "try_expression":
            return "(try? { " + self.block_stmts(self.child(n, "block")) + " }())"
        if k in ("lambda_literal", "annotated_lambda"):
            return self.lambda_(n)
        if k == "index_expression":
            kids = n.named_children
            return f"{self.expr(kids[0])}[{', '.join(self.expr(x) for x in kids[1:])}]"
        if k == "callable_reference":
            if t.endswith("::class") or t.endswith("::class.java"):
                return re.sub(r"::class(\.java)?$", ".self", t)
            m = re.fullmatch(r"([A-Z]\w*)::(\w+)", t)
            if m and m.group(2) in self.sigs and m.group(1) not in self.objects:
                return "{ $0.%s() }" % m.group(2)
            if m and m.group(2)[:1].islower() is False:
                return f"{m.group(1)}.init"
            return t.replace("::", ".")
        if k in JUMP_TYPES:
            return self.jump(n)
        if k == "spread_expression":
            return self.expr(n.named_children[0])
        if k == "range_test":
            return self.expr(n.named_children[0])
        if k == "object_literal":
            self.warnings.append("Anonymous objects must be rewritten as closures or named types.")
            return "nil /* TODO(manual): anonymous object */"
        if k == "assignment":
            return self.assignment(n)
        if k in ("block", "statements"):
            return "{ " + self.block_stmts(n) + " }()"
        if re.fullmatch(r"-?[\d_]+(\.\d+)?([eE][+-]?\d+)?[fFlLuU]*|0[xX][0-9a-fA-F_]+[uUlL]*", t.strip()):
            return self.number(t.strip())
        self.warnings.append(f"Unsupported expression: {k.replace('_', ' ')}.")
        return "nil /* TODO(manual): " + t.replace("*/", "* /").replace("\n", " ")[:80] + " */"

    def ident(self, n) -> str:
        raw = self.text(n)
        if raw == "null":
            return "nil"
        if raw in ("true", "false"):
            return raw
        if raw in self.locals:
            return self.name(n)
        if raw == "it" and getattr(self, "it_depth", 0) > 0:
            return "$0"
        info = self.cls_stack[-1] if self.cls_stack else None
        if info and raw in info.get("flows", {}):
            return info["flows"][raw]
        for scope in reversed(self.static_scopes):
            if raw in scope:
                return f"{scope[raw]}.{self.name(n)}"
        if raw in self.objects and False:
            return raw + ".shared"
        return self.name(n)

    @staticmethod
    def number(t: str) -> str:
        t = t.replace("_", "")
        if re.match(r"^0[xX]", t):
            return re.sub(r"[uUlL]+$", "", t)
        t = re.sub(r"[uUlL]+$", "", t)
        if re.fullmatch(r"\d+[fF]", t):
            return t[:-1] + ".0"
        return re.sub(r"[fF]$", "", t)

    def string(self, n) -> str:
        t = self.text(n)
        if t.startswith('"""'):
            body = t[3:-3]
            out = body.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            out = re.sub(r"\$\{([^}]*)\}", r"\\(\1)", out)
            out = re.sub(r"\$(\w+)", r"\\(\1)", out)
            return f'"{out}"'
        parts, buf = [], []

        def flush():
            if not buf:
                return
            txt = "".join(buf)
            buf.clear()
            txt = re.sub(r"(?<!\\)\$([A-Za-z_]\w*)", lambda m: "\\(" + self.ident_text(m.group(1)) + ")", txt)
            txt = txt.replace("\\$", "$").replace("\\'", "'")
            txt = re.sub(r"\\u([0-9a-fA-F]{4})", r"\\u{\1}", txt)
            parts.append(txt)
        for c in n.children:
            if c.type in ('"', "string_start", "string_end"):
                continue
            if c.type == "interpolation":
                flush()
                inner = [x for x in c.named_children]
                parts.append("\\(" + (self.expr(inner[0]) if inner else "") + ")")
            elif c.is_named or c.type == "string_content":
                buf.append(self.text(c))
        flush()
        return '"' + "".join(parts) + '"'

    def ident_text(self, raw: str) -> str:
        if raw in self.locals:
            return raw
        info = self.cls_stack[-1] if self.cls_stack else None
        if info and raw in info.get("flows", {}):
            return info["flows"][raw]
        if raw == "it" and getattr(self, "it_depth", 0) > 0:
            return "$0"
        return raw

    def if_expr(self, n) -> str:
        cond = n.child_by_field_name("condition") or n.named_children[0]
        blocks = [c for c in n.named_children if c != cond]
        cons = blocks[0] if blocks else None
        alt = blocks[1] if len(blocks) > 1 else None

        def single(node):
            if node is None:
                return None
            if node.type in ("block", "control_structure_body"):
                items = list(self._items(self.child(node, "block") or node))
                return self.expr(items[0]) if len(items) == 1 else None
            return self.expr(node)
        a, b = single(cons), single(alt)
        if a is not None and b is not None and alt is not None and alt.type != "if_expression":
            return f"({self.cond(cond)} ? {a} : {b})"
        return self.if_stmt(n)

    def binary(self, n) -> str:
        t = self.text(n)
        kids = [c for c in n.children]
        ops = [c for c in kids if not c.is_named and c.type not in ("(", ")")]
        named = [c for c in kids if c.is_named]
        if n.type == "infix_expression" or (len(named) == 3 and named[1].type == "identifier" and not ops):
            left, op, right = self.expr(named[0]), self.text(named[1]), self.expr(named[2])
            return {"to": f"({left}, {right})", "until": f"{left}..<{right}", "shl": f"({left} << {right})", "shr": f"({left} >> {right})",
                    "and": f"({left} & {right})", "or": f"({left} | {right})", "xor": f"({left} ^ {right})",
                    "downTo": f"stride(from: {left}, through: {right}, by: -1)",
                    "step": f"stride(from: {left}.lowerBound, through: {left}.upperBound, by: {right})",
                    "in": f"{right}.contains({left})", "is": f"({left} is {right})"}.get(op, f"{left}.{op}({right})")
        left_n = n.child_by_field_name("left") or named[0]
        right_n = n.child_by_field_name("right") or named[-1]
        op = self.text(ops[0]) if ops else ""
        if not op:
            m = re.search(r"\s(in|!in|\?:|\.\.|\.\.<)\s", t)
            op = m.group(1) if m else ""
        left, right = self.expr(left_n), self.expr(right_n)
        if op == "?:":
            if right_n.type in JUMP_TYPES:
                return f"{left} ?? nil /* TODO(manual): {self.text(right_n)} */"
            return f"{left} ?? {right}"
        if op == "..":
            return f"{left}...{right}"
        if op == "..<":
            return f"{left}..<{right}"
        if op == "in":
            return f"{right}.contains({left})"
        if op == "!in":
            return f"!{right}.contains({left})"
        if op in ("==", "!=", "===", "!==", "&&", "||", "<", ">", "<=", ">=", "+", "-", "*", "/", "%"):
            return f"{left} {op} {right}"
        return f"{left} {op} {right}"

    def unary(self, n) -> str:
        t = self.text(n).strip()
        arg = n.named_children[0] if n.named_children else None
        if arg is None:
            return t
        inner = self.expr(arg)
        if t.endswith("!!"):
            return inner + "!"
        if t.endswith("++") or t.endswith("--"):
            return f"{inner} {'+=' if t.endswith('++') else '-='} 1"
        if t.startswith("!"):
            return "!" + (f"({inner})" if re.search(r"[ ]", inner) and not inner.startswith("(") else inner)
        if t.startswith("-"):
            return "-" + inner
        return inner

    def lambda_(self, n) -> str:
        lit = n if n.type == "lambda_literal" else self.child(n, "lambda_literal")
        if lit is None:
            return "{ }"
        params = self.child(lit, "lambda_parameters")
        saved_l = set(self.locals)
        names = []
        if params is not None:
            for p in params.named_children:
                if p.type == "variable_declaration":
                    raw = self.text(self.child(p, "identifier"))
                    self.locals.add(raw)
                    names.append(self.name(self.child(p, "identifier")))
                elif p.type == "multi_variable_declaration":
                    inner = [self.name(self.child(x, "identifier")) for x in p.named_children if x.type == "variable_declaration"]
                    self.locals |= set(inner)
                    names.append("(" + ", ".join(inner) + ")")
        self.it_depth = getattr(self, "it_depth", 0) + (0 if names else 1)
        saved_try, saved_aw = self._try, getattr(self, "_await", False)
        body_nodes = [c for c in self._items(lit) if c.type != "lambda_parameters"]
        stmts = []
        for c in body_nodes:
            self._try = False
            s = self.stmt(c)
            if s:
                stmts.append(s)
        self._try, self._await = saved_try, saved_aw
        self.it_depth -= (0 if names else 1)
        self.locals = saved_l
        head = f" {', '.join(names)} in" if names else ""
        if len(stmts) == 1 and "\n" not in stmts[0]:
            return "{" + head + " " + stmts[0] + " }"
        return "{" + head + "\n" + self.indent("\n".join(stmts)) + "\n}"

    # ------------------------------------------------------------------ navigation
    def nav(self, n) -> str:
        kids = n.children
        recv = kids[0]
        member = n.named_children[-1]
        op = next((c for c in kids if not c.is_named and c.type in (".", "?.", "::")), None)
        safe = op is not None and op.type == "?."
        r_raw = self.text(recv)
        m_raw = self.text(member)
        if member.type == "navigation_suffix":
            m_raw = self.text(member).lstrip("?.")
        m_raw = m_raw.strip()
        info = self.cls_stack[-1] if self.cls_stack else None
        r = self.expr(recv)
        if m_raw == "value" and recv.type == "identifier" and info and r_raw in info.get("flows", {}):
            return info["flows"][r_raw]
        if m_raw == "value" and re.fullmatch(r"\w+", r_raw) and r_raw in getattr(self, "all_flows", set()):
            return r
        full = f"{r_raw}.{m_raw}"
        if full in self.renames:
            return self.renames[full]
        if r_raw in self.objects:
            r = r_raw + ".shared"
        if re.fullmatch(r"R\.(string|plurals)\.\w+", r_raw + "." + m_raw):
            return f'NSLocalizedString("{m_raw}", comment: "")'
        if m_raw in ("dp", "sp") and re.fullmatch(r"[\d.]+", r_raw):
            return r
        if m_raw in PROPS and not r_raw.endswith("::class"):
            if m_raw == "message":
                return f"{r}{'?' if safe else ''}.localizedDescription"
            return f"{r}{'?' if safe else ''}.{PROPS[m_raw]}"
        if m_raw == "java" and r_raw.endswith("::class"):
            return r
        if m_raw == "ordinal":
            return f"{r}.hashValue"
        if m_raw == "name" and False:
            return f"String(describing: {r})"
        return f"{r}{'?' if safe else ''}.{self.name(member) if member.type == 'identifier' else m_raw}"

    # ------------------------------------------------------------------ calls
    def call_args(self, va, callee: str, extra_trailing: int = 0) -> str:
        args = [a for a in (va.named_children if va is not None else []) if a.type == "value_argument"]
        labels = self.labels_for(callee, len(args) + extra_trailing, [self._is_named(a) for a in args])
        out = []
        for i, a in enumerate(args):
            expr_node = a.named_children[-1] if a.named_children else None
            val = self.expr(expr_node) if expr_node is not None else ""
            if self._is_named(a):
                lbl = self.text(self.child(a, 'identifier'))
                out.append((labels.index(lbl) if labels and lbl in labels else 99 + i, f"{lbl}: {val}"))
            elif labels and i < len(labels) and labels[i]:
                out.append((i, f"{labels[i]}: {val}"))
            else:
                out.append((i, val))
        if labels:  # Swift requires declaration order; Kotlin allows any order for named arguments
            out.sort(key=lambda x: x[0])
        return "(" + ", ".join(x[1] for x in out) + ")"

    @staticmethod
    def _is_named(a) -> bool:
        return any(c.type == "=" for c in a.children)

    def labels_for(self, callee: str, nargs: int, named_flags):
        key = "<init>:" + callee if callee in self.ctor_names else callee
        cands = [p for p in self.sigs.get(key, [])]
        if self.index and not cands:
            cands = list(getattr(self.index, "k_sigs", {}).get(key, []))
        if "." not in callee:
            cands = cands  # unqualified: use every known overload
        else:
            cands = list(self.sigs.get(callee, [])) or (list(getattr(self.index, "k_sigs", {}).get(callee, [])) if self.index else [])
            if not cands:
                plain = callee.split(".")[-1]
                cands = list(self.sigs.get(plain, [])) or (list(getattr(self.index, "k_sigs", {}).get(plain, [])) if self.index else [])
        ok = [p for p in cands if sum(1 for x in p if not x[1]) <= nargs <= len(p)]
        if not ok:
            return None
        from collections import Counter
        best = Counter(tuple(x[0] for x in p) for p in ok).most_common(1)[0][0]
        return list(best)

    def call(self, n) -> str:
        kids = n.named_children
        callee = kids[0]
        targs = self.child(n, "type_arguments")
        va = self.child(n, "value_arguments")
        lam = self.child(n, "annotated_lambda")
        c_raw = self.text(callee)
        name = c_raw.split(".")[-1].split("?")[0] if callee.type in ("identifier", "navigation_expression") else ""
        nargs = len([a for a in (va.named_children if va is not None else []) if a.type == "value_argument"]) if va is not None else 0
        if name in self.suspend_fns or name in SUSPEND_BUILTINS or (self.index and name in getattr(self.index, "k_suspend", ())):
            self._try = True
            self._await = True
        elif self.in_async and callee.type == "navigation_expression":
            recv_last = self.text(callee.named_children[0]).split(".")[-1].split("?")[0]
            if DEP_RECEIVER.search(recv_last) and recv_last not in self.locals:
                self._try = True
                self._await = True
        # ---- coroutine builders
        if callee.type == "navigation_expression":
            recv_raw = self.text(callee.named_children[0])
            if name in ("launch", "async") and (re.search(r"(Scope|scope)$", recv_raw) or recv_raw.endswith("Scope")) and lam is not None:
                self.in_async += 1
                body = self.lambda_(lam)
                self.in_async -= 1
                return f"{'_Concurrency.Task' if 'Task' in self.ctor_names else 'Task'} {body}"
        if callee.type == "identifier":
            if c_raw == "withContext" and lam is not None:
                self.in_async += 1
                body = self.lambda_(lam)
                self.in_async -= 1
                if "Main" in self.text(va):
                    return f"await MainActor.run {body}"
                return f"try await Task.detached {body}.value"
            if c_raw in LITERAL_FUNCS:
                return self.literal(c_raw, va, targs)
            if c_raw in ("println", "print"):
                return f"print{self.call_args(va, '')}"
            if c_raw in ("require", "check", "assert"):
                return f"precondition{self.call_args(va, '')}"
            if c_raw in ("error",) and va is not None:
                return f"fatalError{self.call_args(va, '')}"
            if c_raw == "TODO":
                return 'fatalError("TODO")'
            if c_raw in ("mutableStateOf", "remember", "derivedStateOf", "rememberSaveable"):
                return self.expr(va.named_children[0].named_children[-1]) if va is not None and va.named_children else "nil"
            if c_raw in ("stringResource", "getString") and va is not None:
                m = re.search(r"R\.string\.(\w+)", self.text(va))
                if m:
                    return f'NSLocalizedString("{m.group(1)}", comment: "")'
            if c_raw in ("Pair",):
                return "(" + ", ".join(self.expr(a.named_children[-1]) for a in va.named_children) + ")"
        # ---- method-style mappings on a receiver
        if callee.type == "navigation_expression":
            mapped = self.mapped_method(callee, name, va, lam)
            if mapped is not None:
                return mapped
        # ---- generic call
        head = self.expr(callee)
        targ = ""
        qual = name
        if callee.type == "navigation_expression":
            rl = self.text(callee.named_children[0]).split(".")[-1]
            if rl[:1].isupper():
                qual = f"{rl}.{name}"
        args = self.call_args(va, qual, 1 if lam is not None else 0) if va is not None else ("" if lam is not None else "()")
        out = f"{head}{targ}{args}"
        if lam is not None:
            out += " " + self.lambda_(lam)
        return out

    def literal(self, fn, va, targs) -> str:
        args = [a for a in (va.named_children if va is not None else []) if a.type == "value_argument"]
        if fn in ("emptyList", "emptySet") or (fn.startswith(("mutableListOf", "arrayListOf", "mutableSetOf", "hashSetOf")) and not args):
            if targs is not None:
                t = self.ty_text(self.text(targs).strip("<>"))
                return f"[{t}]()" if "Set" not in fn else f"Set<{t}>()"
            return "[]"
        if fn in ("emptyMap",) or (fn.endswith(("mapOf", "MapOf")) and not args):
            if targs is not None:
                parts = self.text(targs)[1:-1].split(",", 1)
                if len(parts) == 2:
                    return f"[{self.ty_text(parts[0])}: {self.ty_text(parts[1])}]()"
            return "[:]"
        vals = [a.named_children[-1] for a in args]
        if fn.lower().endswith("mapof"):
            pairs = []
            for v in vals:
                if v.type == "infix_expression" and " to " in self.text(v):
                    k_, _, val_ = [self.expr(x) for x in v.named_children if x.type != "identifier" or self.text(x) != "to"][0], None, [self.expr(x) for x in v.named_children if x.type != "identifier" or self.text(x) != "to"][1]
                    pairs.append(f"{k_}: {val_}")
                else:
                    pairs.append(self.expr(v))
            return "[" + ", ".join(pairs) + "]"
        body = "[" + ", ".join(self.expr(v) for v in vals) + "]"
        return f"Set({body})" if "set" in fn.lower() else body

    def mapped_method(self, callee, name, va, lam):
        recv_node = callee.named_children[0]
        member = callee.named_children[-1]
        if self.text(member).strip(".?") != name:
            return None
        safe = "?." in self.text(callee)[len(self.text(recv_node)):len(self.text(recv_node)) + 3]
        r = self.expr(recv_node)
        r_raw = self.text(recv_node)
        if r_raw in self.objects or r_raw[:1].isupper():
            return None
        args = [a for a in (va.named_children if va is not None else []) if a.type == "value_argument"]
        argv = [self.expr(a.named_children[-1]) for a in args]
        # scope functions
        if name in ("let", "also", "run", "apply", "with") and lam is not None:
            body = self.lambda_(lam)
            if name == "let":
                return f"{r}.map {body}" if safe else f"({body})({r})"
            if name == "also":
                return f"({{ ($0) in {body[1:-1].strip() if False else ''} }})({r})" if False else f"{{ let it = {r}; _ = ({body})(it); return it }}()"
            self.warnings.append(f".{name} {{ }} (receiver lambda) needs manual conversion.")
            return f"{r} /* TODO(manual): .{name} {{ ... }} */"
        key = (name, len(args))
        lam_txt = self.lambda_(lam) if lam is not None else ""
        if name == "update" and lam is not None and not args:
            info = self.cls_stack[-1] if self.cls_stack else None
            pub = info["flows"].get(r_raw) if info else None
            if pub:
                return f"{pub} = ({lam_txt})({pub})"
        if lam is not None and (name, "K") in METHODS:
            body = lam_txt
            m = re.match(r"^\{\s*(.*?)\s*\}$", body, re.S)
            inner = m.group(1) if m else body
            return fill(METHODS[(name, "K")], t=r, K0=inner, K1=inner.replace("$0", "$1"))
        if lam is not None and (name, "L") in METHODS:
            return fill(METHODS[(name, "L")], t=r, L=lam_txt)
        if lam is None and key in METHODS:
            tpl = METHODS[key]
            res = fill(tpl, argv, t=r)
            if safe and tpl.startswith("{t}"):
                res = res.replace(r, r + "?", 1)
            return res
        return None
