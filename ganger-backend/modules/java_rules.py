# ganger-backend/modules/java_rules.py
"""
Rule-based Java -> Swift translation, driven by the tree-sitter-java syntax tree.

It converts language syntax. It does NOT replace Android APIs, so valid Swift syntax
here does not mean the file compiles. Anything it cannot express is left in a
TODO(manual) comment and reported as a warning.
"""

import re

try:
    import tree_sitter
    import tree_sitter_java

    _PARSER = tree_sitter.Parser(tree_sitter.Language(tree_sitter_java.language()))
except Exception:
    _PARSER = None

TYPES = {
    "int": "Int",
    "Integer": "Int",
    "long": "Int64",
    "Long": "Int64",
    "float": "Float",
    "Float": "Float",
    "double": "Double",
    "Double": "Double",
    "boolean": "Bool",
    "Boolean": "Bool",
    "char": "Character",
    "Character": "Character",
    "byte": "UInt8",
    "Byte": "UInt8",
    "short": "Int16",
    "Short": "Int16",
    "void": "Void",
    "Void": "Void",
    "Object": "Any",
    "CharSequence": "String",
    "Exception": "Error",
    "Throwable": "Error",
    "var": "",
}
DEFAULTS = {
    "Int": "0",
    "Int64": "0",
    "Float": "0",
    "Double": "0",
    "Bool": "false",
    "UInt8": "0",
    "Int16": "0",
}
LISTS = {"List", "ArrayList", "LinkedList", "Collection"}
MAPS = {"Map", "HashMap", "LinkedHashMap", "TreeMap"}
SETS = {"Set", "HashSet", "LinkedHashSet", "TreeSet"}
KEYWORDS = {
    "as",
    "associatedtype",
    "defer",
    "extension",
    "func",
    "guard",
    "in",
    "init",
    "inout",
    "is",
    "let",
    "operator",
    "protocol",
    "repeat",
    "rethrows",
    "struct",
    "subscript",
    "typealias",
    "var",
    "where",
    "self",
    "Type",
    "nil",
    "Any",
}
COMMENTS = ("line_comment", "block_comment")


STATIC_CALLS = {
    ("TextUtils", "isEmpty"): lambda a: f"((({a[0]}) as String?)?.isEmpty ?? true)",
    ("Integer", "parseInt"): lambda a: f"(Int({a[0]}) ?? 0)",
    ("Integer", "valueOf"): lambda a: f"(Int({a[0]}) ?? 0)",
    ("Long", "parseLong"): lambda a: f"(Int64({a[0]}) ?? 0)",
    ("Long", "valueOf"): lambda a: f"(Int64({a[0]}) ?? 0)",
    ("Double", "parseDouble"): lambda a: f"(Double({a[0]}) ?? 0)",
    ("String", "valueOf"): lambda a: f"String(describing: {a[0]})",
    ("Math", "max"): lambda a: f"max({', '.join(a)})",
    ("Math", "min"): lambda a: f"min({', '.join(a)})",
    ("Math", "abs"): lambda a: f"abs({a[0]})",
    ("Math", "sqrt"): lambda a: f"sqrt({a[0]})",
    ("Math", "pow"): lambda a: f"pow({', '.join(a)})",
    ("Math", "floor"): lambda a: f"floor({a[0]})",
    ("Math", "ceil"): lambda a: f"ceil({a[0]})",
    ("Objects", "equals"): lambda a: f"({a[0]} == {a[1]})",
    ("Objects", "requireNonNull"): lambda a: f"{a[0]}!",
    ("Objects", "hash"): lambda a: "{ var hasher = Hasher(); " + " ".join(f"hasher.combine({x});" for x in a) + " return hasher.finalize() }()",
    ("Arrays", "asList"): lambda a: (f"Array({a[0]})" if len(a) == 1 and not a[0].startswith(("\"", "[")) and not a[0][0].isdigit() else f"[{', '.join(a)}]"),
    ("String", "join"): lambda a: (f"{a[1]}.joined(separator: {a[0]})" if len(a) == 2 else f"[{', '.join(a[1:])}].joined(separator: {a[0]})"),
    ("Collections", "emptyList"): lambda a: "[]",
    ("Collections", "emptyMap"): lambda a: "[:]",
    ("System", "currentTimeMillis"): lambda a: "Int64(Date().timeIntervalSince1970 * 1000)",
    ("UUID", "randomUUID"): lambda a: "UUID()",
    ("Locale", "getDefault"): lambda a: "Locale.current",
    ("String", "format"): lambda a: "String(format: " + (a[0].replace("%s", "%@") if a else '""') + "".join(", " + x for x in a[1:]) + ")",
    ("Collections", "unmodifiableList"): lambda a: a[0],
    ("Collections", "unmodifiableMap"): lambda a: a[0],
    ("Collections", "unmodifiableSet"): lambda a: a[0],
    ("Collections", "sort"): lambda a: f"{a[0]}.sort()" if len(a) == 1 else f"{a[0]}.sort(by: {{ {a[1]}.compare($0, $1) < 0 }})",
    ("Collections", "reverse"): lambda a: f"{a[0]}.reverse()",
    ("Collections", "shuffle"): lambda a: f"{a[0]}.shuffle()",
    ("Thread", "sleep"): lambda a: f"Thread.sleep(forTimeInterval: Double({a[0]}) / 1000)",
    ("Character", "isDigit"): lambda a: f"{a[0]}.isNumber",
    ("Character", "isLetter"): lambda a: f"{a[0]}.isLetter",
    ("Boolean", "parseBoolean"): lambda a: f"({a[0]} == \"true\")",
}
# zero-argument instance methods that are properties/other forms in Swift
STRING_CALLS = {  # (method, arity) -> format; {t}=receiver, {0},{1}=arguments
    ("split", 1): "{t}.components(separatedBy: {0})",
    ("replace", 2): "{t}.replacingOccurrences(of: {0}, with: {1})",
    ("replaceAll", 2): "{t}.replacingOccurrences(of: {0}, with: {1}, options: .regularExpression)",
    ("matches", 1): "({t}.range(of: \"^(?:\" + {0} + \")$\", options: .regularExpression) != nil)",
    ("substring", 1): "String({t}.dropFirst({0}))",
    ("substring", 2): "String({t}.dropFirst({0}).prefix(({1}) - ({0})))",
    ("charAt", 1): "Array({t})[{0}]",
    ("indexOf", 1): "(({t}.firstIndex(of: {0})).map {{ {t}.distance(from: {t}.startIndex, to: $0) }} ?? -1)",
    ("toLowerCase", 1): "{t}.lowercased()",
    ("toUpperCase", 1): "{t}.uppercased()",
    ("compareTo", 1): "({t} < {0} ? -1 : ({t} == {0} ? 0 : 1))",
    ("intValue", 0): "Int({t})",
    ("longValue", 0): "Int64({t})",
    ("doubleValue", 0): "Double({t})",
    ("booleanValue", 0): "{t}",
    ("printStackTrace", 0): "print({t})",
    ("getMessage", 0): "{t}.localizedDescription",
    ("keySet", 0): "{t}.keys",
    ("values", 0): "{t}.values",
    ("entrySet", 0): "{t}",
    ("containsKey", 1): "({t}[{0}] != nil)",
    ("containsValue", 1): "{t}.values.contains({0})",
    ("getOrDefault", 2): "({t}[{0}] ?? {1})",
    ("removeAll", 0): "{t}.removeAll()",
    ("clone", 0): "{t}",
}
INSTANCE_PROPS = {"isEmpty": "isEmpty", "size": "count", "length": "count", "hashCode": "hashValue",
                  "toLowerCase": "lowercased()", "toUpperCase": "uppercased()",
                  "trim": "trimmingCharacters(in: .whitespacesAndNewlines)"}


class JavaToSwift:
    def __init__(self, index=None):
        self.warnings = []
        self.index = index
        self.cls = None
        self.static_scopes, self.locals, self.in_hash = [], set(), False
        self.user_methods, self.user_sigs = set(), set()
        if index:
            for t in index.types.values():
                self.user_methods |= set(t["methods"])
                for mn, sigs in t["methods"].items():
                    self.user_sigs |= {(mn, len(sg)) for sg in sigs}

    def translate(self, code: str, filename: str = "") -> dict:
        header = f"// Source: {filename or 'Source.java'} (rule-based translation, review before shipping)\nimport Foundation\n"
        self.warnings = []
        if _PARSER is None:
            self.warnings.append(
                "Java was not translated: run `pip install tree-sitter-java` and translate again."
            )
            return {"code": header + self._commented(code), "warnings": self.warnings}

        self.src = code.replace("\r\n", "\n").encode("utf-8")
        root = _PARSER.parse(self.src).root_node
        if root.has_error:
            self.warnings.append(
                "The Java source has syntax errors, so parts of the output may be wrong."
            )

        self.hoisted, self.types = [], {}
        self.renames = dict(self.index.renames) if self.index else {}
        self.has_super = False
        self._find_nested_interfaces(root, [])

        out, android = [], []
        for node in root.named_children:
            if node.type == "import_declaration":
                name = self.text(node)[6:].strip(" ;")
                if name.startswith(("android", "dagger", "butterknife")):
                    android.append(name)
            elif node.type != "package_declaration":
                out.append(self.member(node, top=True))
        if android:
            header += (
                "// TODO(manual): replace these Android dependencies: "
                + ", ".join(android)
                + "\n"
            )
            self.warnings.append(
                "Android APIs are still referenced and need native iOS replacements."
            )
        body = "\n\n".join(x for x in out + self.hoisted if x)
        return {
            "code": header + "\n" + body + "\n",
            "warnings": list(dict.fromkeys(self.warnings)),
        }

    # ------------------------------------------------------------ helpers
    def text(self, node) -> str:
        return (
            self.src[node.start_byte : node.end_byte].decode("utf-8", "replace")
            if node
            else ""
        )

    def name(self, node) -> str:
        t = self.text(node).replace("$", "_")
        return f"`{t}`" if t in KEYWORDS else t

    @staticmethod
    def indent(s: str) -> str:
        return "\n".join("    " + l if l.strip() else "" for l in s.split("\n"))

    def block_of(self, items) -> str:
        body = "\n".join(x for x in items if x)
        return "{\n" + self.indent(body) + "\n}" if body else "{\n}"

    def _commented(self, code: str) -> str:
        return "\n".join("// " + l for l in code.split("\n"))

    def todo(self, node, why: str) -> str:
        self.warnings.append(f"Needs manual work: {why}.")
        return f"// TODO(manual): {why}\n" + self._commented(self.text(node))

    @staticmethod
    def child(node, *types):
        return next((c for c in node.named_children if c.type in types), None)

    def modifiers(self, node):
        mods = self.child(node, "modifiers")
        if not mods:
            return set(), []
        words = {c.type for c in mods.children if not c.is_named}
        notes = [
            self.text(c)
            for c in mods.named_children
            if c.type in ("annotation", "marker_annotation")
        ]
        return words, notes

    @staticmethod
    def note_lines(notes):
        return [
            self_line for n in notes for self_line in ("// " + l for l in n.split("\n"))
        ]

    def _find_nested_interfaces(self, node, outer):
        """Swift protocols are hoisted to top level as Outer_Name."""
        if node.type in ("class_declaration", "interface_declaration"):
            name = self.text(node.child_by_field_name("name"))
            if node.type == "interface_declaration" and outer:
                flat = "_".join(outer + [name])
                self.renames[f"{outer[-1]}.{name}"] = flat
                self.renames[name] = flat
        if node.type == "class_declaration":
            outer = outer + [self.text(node.child_by_field_name("name"))]
        if node.type == "interface_declaration":
            owner = self.text(node.child_by_field_name("name"))
            for c in node.child_by_field_name("body").named_children:
                if c.type in ("class_declaration", "enum_declaration"):
                    inner = self.text(c.child_by_field_name("name"))
                    self.renames[f"{owner}.{inner}"] = inner
            outer = outer + [name]
        for c in node.named_children:
            self._find_nested_interfaces(c, outer)

    # ------------------------------------------------------------ types
    def type(self, node) -> str:
        if node is None:
            return "Any"
        k = node.type
        if k == "array_type":
            inner = self.type(node.child_by_field_name("element"))
            depth = self.text(node.child_by_field_name("dimensions")).count("[")
            return "[" * depth + inner + "]" * depth
        if k == "generic_type":
            base = self.text(node.named_children[0])
            args_node = self.child(node, "type_arguments")
            args = [self.type(a) for a in args_node.named_children] if args_node else []
            if base in LISTS:
                return f"[{args[0] if args else 'Any'}]"
            if base in SETS:
                return f"Set<{args[0] if args else 'AnyHashable'}>"
            if base in MAPS:
                return (
                    f"[{args[0]}: {args[1]}]"
                    if len(args) == 2
                    else "[AnyHashable: Any]"
                )
            base = self.renames.get(base, base)
            if self.index and args_node:
                info = self.index.info(base)
                if info and info["type_params"]:
                    for i, a in enumerate(args_node.named_children):
                        if a.type == "wildcard" and i < len(info["type_params"]):
                            bound = info["type_params"][i][1]
                            if not [c for c in a.named_children if c.type not in ("annotation", "marker_annotation", "super")]:
                                args[i] = (self.renames.get(bound, bound) if bound else "Any")
            return f"{base}<{', '.join(args)}>" if args else base
        if k == "wildcard":
            bound = [
                c
                for c in node.named_children
                if c.type not in ("annotation", "marker_annotation", "super")
            ]
            return self.type(bound[-1]) if bound else "Any"
        t = self.text(node)
        if t in LISTS:
            return "[Any]"
        if t in MAPS:
            return "[AnyHashable: Any]"
        if t in SETS:
            return "Set<AnyHashable>"
        out = self.renames.get(t) or TYPES.get(t, t)
        if "." in out:
            out = ".".join(f"`{x}`" if x in KEYWORDS else x for x in out.split("."))
        if self.index and k == "type_identifier":  # raw generic type: fill with the erasure bound
            fill = self.index.generic_fill(t, 0)
            if fill:
                out += "<" + ", ".join(fill) + ">"
        return out

    def type_params(self, node) -> str:
        tp = node.child_by_field_name("type_parameters")
        if not tp:
            return ""
        out = []
        for p in tp.named_children:
            ident = self.child(p, "type_identifier", "identifier")
            bound = self.child(p, "type_bound")
            out.append(
                self.text(ident)
                + (f": {self.type(bound.named_children[0])}" if bound else "")
            )
        return "<" + ", ".join(out) + ">"

    def type_list(self, node):
        if not node:
            return []
        inner = self.child(node, "type_list") or node
        return [self.type(c) for c in inner.named_children]

    # ------------------------------------------------------------ declarations
    def member(self, node, top=False, in_interface=False) -> str:
        k = node.type
        if k in COMMENTS:
            return self.text(node)
        if k == "class_declaration":
            return self.klass(node)
        if k == "interface_declaration":
            swift = self.interface(node)
            if top:
                return swift
            self.hoisted.append(swift)
            return ""
        if k == "enum_declaration":
            return self.enum(node)
        if k in ("field_declaration", "constant_declaration"):
            return self.field(node, in_interface)
        if k in ("method_declaration", "constructor_declaration"):
            return self.method(node, in_interface)
        if k == "static_initializer":
            return self.todo(node, "static initializer block")
        if k == ";":
            return ""
        return self.todo(node, k.replace("_", " "))

    def klass(self, node) -> str:
        words, notes = self.modifiers(node)
        name = self.name(node.child_by_field_name("name"))
        sup = node.child_by_field_name("superclass")
        supers = self.type_list(sup) if sup else []
        supers += self.type_list(node.child_by_field_name("interfaces"))
        before, self.has_super = self.has_super, bool(sup)
        prev_cls, self.cls = self.cls, self.text(node.child_by_field_name("name"))
        self.static_scopes.append(self._static_scope(node, name))
        cbody = node.child_by_field_name("body")
        prev_null, self.null_fields = getattr(self, "null_fields", set()), self._null_assigned(cbody)
        for fm in cbody.named_children:  # register field types first: methods may precede the field declaration
            if fm.type == "field_declaration":
                ft = self.type(fm.child_by_field_name("type"))
                for d in fm.named_children:
                    if d.type == "variable_declarator":
                        self.types.setdefault(self.name(d.child_by_field_name("name")), f"[{ft}]" if d.child_by_field_name("dimensions") else ft)
        members = [
            self.member(m) for m in node.child_by_field_name("body").named_children
        ]
        self.static_scopes.pop()
        self.null_fields = prev_null
        self.cls = prev_cls
        self.has_super = before
        head = "".join(l + "\n" for l in self.note_lines(notes)) + (
            "final " if "final" in words else ""
        )
        head += f"class {name}{self.type_params(node)}"
        if supers:
            head += ": " + ", ".join(supers)
        return f"{head} {self.block_of(members)}"

    # ----- null analysis: Java references are nullable, Swift types are not -> use `T!`
    @staticmethod
    def _bang(t: str) -> str:
        return t if t.endswith(("?", "!")) or t == "Void" else t + "!"

    def _returns_null(self, body) -> bool:
        def walk(n):
            if n.type == "return_statement":
                v = n.named_children[0] if n.named_children else None
                if v is not None and (v.type == "null_literal" or (
                        v.type == "ternary_expression" and any(
                            c.type == "null_literal" for c in (v.child_by_field_name("consequence"), v.child_by_field_name("alternative"))))):
                    return True
            if n.type in ("lambda_expression", "class_body"):
                return False
            return any(walk(c) for c in n.named_children)
        return walk(body)

    def _null_assigned(self, cls_body) -> set:
        names = set()
        def walk(n):
            if n.type == "assignment_expression":
                r = n.child_by_field_name("right")
                if r is not None and r.type == "null_literal":
                    l = n.child_by_field_name("left")
                    names.add(self.text(l.child_by_field_name("field")) if l.type == "field_access" else self.text(l))
            for c in n.named_children:
                walk(c)
        walk(cls_body)
        return names

    def kind_of(self, n) -> str:
        """Best-effort Swift kind of an expression: 'String', '[..]' list, '[K: V]' map, or ''."""
        if n is None:
            return ""
        k = n.type
        if k == "string_literal":
            return "String"
        if k == "parenthesized_expression" and n.named_children:
            return self.kind_of(n.named_children[0])
        if k == "identifier":
            return self.types.get(self.text(n), "")
        if k == "field_access":
            return self.types.get(self.text(n.child_by_field_name("field")), "")
        if k == "method_invocation":
            nm = self.text(n.child_by_field_name("name"))
            rt = self.index.return_kind(nm) if self.index else None
            if rt == "String" or (not self.index and nm in ("toString", "trim", "toLowerCase", "toUpperCase", "substring")):
                return "String"
            if rt and rt.startswith(("List<", "ArrayList<")):
                return "[Any]"
            if rt and rt.startswith(("Map<", "HashMap<")):
                return "[AnyHashable: Any]"
        return ""

    def _static_scope(self, node, swift_name):
        """Names that need a `Type.` prefix in Swift (static fields/methods, own and inherited)."""
        fields, methods = {}, {}
        raw = self.text(node.child_by_field_name("name"))
        if self.index:
            classes, ifaces, _ = self.index.ancestors(raw)
            for a in reversed(classes + ifaces):
                t = self.index.info(a)
                owner = self.renames.get(a, a)
                for n_ in t["static_fields"]: fields[n_] = owner
                for n_ in t["static_methods"]: methods[n_] = owner
        is_iface = node.type == "interface_declaration"
        for m in node.child_by_field_name("body").named_children:
            words, _ = self.modifiers(m)
            if m.type in ("field_declaration", "constant_declaration") and ("static" in words or is_iface):
                for d in m.named_children:
                    if d.type == "variable_declarator":
                        fields[self.text(d.child_by_field_name("name"))] = swift_name
            elif m.type == "method_declaration" and "static" in words:
                methods[self.text(m.child_by_field_name("name"))] = swift_name
            elif m.type == "enum_constant":
                fields[self.text(m.child_by_field_name("name"))] = swift_name
        return {"fields": fields, "methods": methods}

    def static_owner(self, name, kind):
        if name in self.locals:
            return None
        for scope in reversed(self.static_scopes):
            if name in scope[kind]:
                return scope[kind][name]
        return None

    def interface(self, node) -> str:
        raw = self.text(node.child_by_field_name("name"))
        name = self.renames.get(raw, raw)
        _, notes = self.modifiers(node)
        supers = self.type_list(self.child(node, "extends_interfaces"))
        self.static_scopes.append(self._static_scope(node, name))
        try:
            return self._interface(node, raw, name, notes, supers)
        finally:
            self.static_scopes.pop()

    def _interface(self, node, raw, name, notes, supers) -> str:
        reqs, extras = [], []
        tp = node.child_by_field_name("type_parameters")
        if tp:
            reqs += [
                f"associatedtype {self.text(p.named_children[-1] if len(p.named_children) == 1 else p.named_children[0])}"
                for p in tp.named_children
            ]
        for m in node.child_by_field_name("body").named_children:
            words, _ = self.modifiers(m)
            if (
                m.type == "method_declaration"
                and m.child_by_field_name("body")
                and "static" not in words
            ):
                extras.append(self.method(m, False))
                reqs.append(self.method(m, True))
            elif m.type == "constant_declaration" or (
                m.type == "method_declaration" and "static" in words
            ):
                extras.append(
                    self.member(m, in_interface=False)
                    if m.type != "constant_declaration"
                    else self.field(m, False, static=True, computed=True)
                )
            elif m.type in ("class_declaration", "enum_declaration"):
                inner = self.text(m.child_by_field_name("name"))
                self.hoisted.append(
                    f"// Declared inside {raw} in Java\n{self.member(m)}"
                )
                self.warnings.append(
                    f"{inner} was moved out of {raw}; update references to {raw}.{inner}."
                )
            else:
                reqs.append(self.member(m, in_interface=True))
        head = "".join(l + "\n" for l in self.note_lines(notes))
        head += f"protocol {name}: {', '.join(supers or ['AnyObject'])}"
        swift = f"{head} {self.block_of(reqs)}"
        if extras:
            swift += f"\n\nextension {name} {self.block_of(extras)}"
        return swift

    def enum(self, node) -> str:
        name = self.name(node.child_by_field_name("name"))
        self.static_scopes.append(self._static_scope(node, name))
        try:
            return self._enum(node, name)
        finally:
            self.static_scopes.pop()

    def _enum(self, node, name) -> str:
        body = node.child_by_field_name("body")
        constants = [c for c in body.named_children if c.type == "enum_constant"]
        decls = self.child(body, "enum_body_declarations")
        members = [self.member(m) for m in decls.named_children] if decls else []
        if any(
            c.child_by_field_name("arguments") or c.child_by_field_name("body")
            for c in constants
        ):
            statics = []
            for c in constants:
                args = c.child_by_field_name("arguments")
                statics.append(
                    f"static let {self.name(c.child_by_field_name('name'))} = {name}{self.args(args) if args else '()'}"
                )
                if c.child_by_field_name("body"):
                    statics.append(self.todo(c, "enum constant with its own methods"))
            return f"final class {name} {self.block_of(statics + members)}"
        cases = [f"case {self.name(c.child_by_field_name('name'))}" for c in constants]
        return f"enum {name}: CaseIterable {self.block_of(cases + members)}"

    def field(self, node, in_interface, static=False, computed=False) -> str:
        words, notes = self.modifiers(node)
        swift_type = self.type(node.child_by_field_name("type"))
        prefix = "private " if "private" in words else ""
        if static or "static" in words:
            prefix += "static "
        out = self.note_lines(notes)
        for d in node.named_children:
            if d.type != "variable_declarator":
                continue
            name = self.name(d.child_by_field_name("name"))
            declared = (
                f"[{swift_type}]" if d.child_by_field_name("dimensions") else swift_type
            )
            self.types[name] = declared
            value = d.child_by_field_name("value")
            kw = "let" if "final" in words or static else "var"
            if (value is not None and value.type == "null_literal") or (
                    value is None and name in getattr(self, "null_fields", ()) and "final" not in words):
                declared = self._bang(declared)
                out.append(f"{prefix}var {name}: {declared}" + (" = nil" if value is not None else ""))
                continue
            if value and computed:
                out.append(f"{prefix}var {name}: {declared} {{ return {self.value(value, declared)} }}")
            elif value:
                out.append(
                    f"{prefix}{kw} {name}: {declared} = {self.widen(self.value(value, declared), declared, value)}"
                )
            elif declared in DEFAULTS and "final" not in words:
                out.append(f"{prefix}var {name}: {declared} = {DEFAULTS[declared]}")
            elif "final" in words:
                out.append(f"{prefix}let {name}: {declared}")
            else:
                out.append(f"{prefix}var {name}: {declared}!")
        return "\n".join(out)

    def params(self, node, key=None) -> str:
        out = []
        plist = [q for q in (node.named_children if node else []) if q.type == "formal_parameter"]
        arity = len(plist)
        for p in node.named_children if node else []:
            if p.type == "formal_parameter":
                name = self.name(p.child_by_field_name("name"))
                t = self.type(p.child_by_field_name("type"))
                if self.text(p.child_by_field_name("type")) == "Object":
                    t = "Any?"
                elif key and self.index and self.index.param_nullable(key, arity, plist.index(p)):
                    t = self._bang(t)
                self.types[name] = t
                self.locals.add(name)
                out.append(f"_ {name}: {t}")
            elif p.type == "spread_parameter":
                decl = self.child(p, "variable_declarator")
                kind = next(
                    c
                    for c in p.named_children
                    if c.type not in ("modifiers", "variable_declarator")
                )
                out.append(
                    f"_ {self.name(decl.child_by_field_name('name'))}: {self.type(kind)}..."
                )
        return ", ".join(out)

    def method(self, node, in_interface) -> str:
        words, notes = self.modifiers(node)
        saved, saved_locals, saved_hash = dict(self.types), set(self.locals), self.in_hash
        self.locals = set()
        is_init = node.type == "constructor_declaration"
        body = node.child_by_field_name("body")
        mname = self.text(node.child_by_field_name("name"))
        self.in_hash = mname == "hashCode"
        override = "@Override" in notes and self.has_super and not in_interface
        if self.index and self.cls and not in_interface:
            pnode = node.child_by_field_name("parameters")
            plist = [p for p in (pnode.named_children if pnode else []) if p.type in ("formal_parameter", "spread_parameter")]
            if is_init:
                ptypes = tuple(self.text(p.child_by_field_name("type")) for p in plist if p.type == "formal_parameter")
                override = self.index.overrides_ctor(self.cls, ptypes)
            else:
                decided = self.index.overrides_class_method(self.cls, mname, len(plist))
                if decided is not None:
                    override = decided
        notes = self.note_lines(
            [n for n in notes if n != "@Override" and not n.startswith("@Nullable")]
        )

        head = ""
        if not in_interface:
            head += "private " if "private" in words else ""
            head += "static " if "static" in words else ""
            head += "override " if override else ""
        key = f"<init>:{self.cls}" if is_init else mname
        params = self.params(node.child_by_field_name("parameters"), key)
        throws = " throws" if self.child(node, "throws") else ""
        if is_init:
            first = body.named_children[0] if body is not None and body.named_children else None
            if first is not None and first.type == "explicit_constructor_invocation" and self.text(first).startswith("this"):
                head += "convenience "
            head += f"init({params}){throws}"
        else:
            ret = self.type(node.child_by_field_name("type"))
            if body is not None and ret != "Void" and self._returns_null(body):
                ret = self._bang(ret)
            self.ret_type = ret
            head += f"func {self.name(node.child_by_field_name('name'))}{self.type_params(node)}({params}){throws}"
            head += "" if ret == "Void" else f" -> {ret}"

        if in_interface:
            swift = head
        elif body is None:
            swift = (
                head + ' {\n    fatalError("Subclasses must override this method")\n}'
            )
        else:
            # Java parameters can be reassigned, Swift parameters cannot
            shadows = [f"var {n} = {n}" for n in self._reassigned(node, body)]
            swift = f"{head} {self.block_of(shadows + [self.stmt(s) for s in body.named_children])}"
        self.types, self.locals, self.in_hash = saved, saved_locals, saved_hash
        return "\n".join(notes + [swift])

    def _reassigned(self, method, body):
        params = method.child_by_field_name("parameters")
        names = (
            {
                self.text(p.child_by_field_name("name"))
                for p in params.named_children
                if p.type == "formal_parameter"
            }
            if params
            else set()
        )
        found = []

        def walk(n):
            target = None
            if n.type == "assignment_expression":
                target = n.child_by_field_name("left")
            elif n.type == "update_expression":
                target = n.named_children[0]
            if (
                target is not None
                and target.type == "identifier"
                and self.text(target) in names
            ):
                found.append(self.name(target))
            for c in n.named_children:
                walk(c)

        walk(body)
        return list(dict.fromkeys(found))

    # ------------------------------------------------------------ statements
    def body(self, node) -> str:
        """A braced Swift block for any Java statement."""
        if node is None:
            return "{\n}"
        items = node.named_children if node.type == "block" else [node]
        return self.block_of([self.stmt(s) for s in items])

    NUMERIC = {"Int", "Int64", "Int16", "Int8", "UInt8", "Double", "Float"}

    def widen(self, rhs: str, declared: str, node) -> str:
        """Java converts int->long->double implicitly; Swift never does."""
        if declared in self.NUMERIC and node is not None and node.type not in (
                "decimal_integer_literal", "hex_integer_literal", "decimal_floating_point_literal", "null_literal"):
            if not rhs.startswith(declared + "("):
                return f"{declared}({rhs})"
        return rhs

    def stmt(self, n) -> str:
        saved, self._try = getattr(self, "_try", False), False
        out = self._stmt(n)
        if self._try and n.type in ("expression_statement", "return_statement", "local_variable_declaration", "if_statement", "while_statement", "throw_statement"):
            out = self._with_try(out)
        self._try = saved
        return out

    @staticmethod
    def _with_try(out: str) -> str:
        if out.startswith(("return ", "throw ")):
            kw, rest = out.split(" ", 1)
            return f"{kw} try {rest}"
        if out.startswith(("if ", "while ")):
            kw, rest = out.split(" ", 1)
            return f"{kw} try {rest}"
        m = re.match(r"^((?:var|let) \w+(?:: [^=]+)? = )(.*)$", out, re.S)
        if m:
            return m.group(1) + "try " + m.group(2)
        return "try " + out

    def _stmt(self, n) -> str:
        k = n.type
        if k in COMMENTS:
            return self.text(n)
        if k == "block":
            return "do " + self.body(n)
        if k == "local_variable_declaration":
            return self.local(n)
        if k == "expression_statement":
            return self.effect(n.named_children[0])
        if k == "return_statement":
            return (
                f"return {self.widen(self.expr(n.named_children[0]), getattr(self, 'ret_type', ''), n.named_children[0])}"
                if n.named_children
                else "return"
            )
        if k == "if_statement":
            out = f"if {self.cond(n.child_by_field_name('condition'))} {self.body(n.child_by_field_name('consequence'))}"
            alt = n.child_by_field_name("alternative")
            if alt:
                out += " else " + (
                    self.stmt(alt) if alt.type == "if_statement" else self.body(alt)
                )
            return out
        if k == "while_statement":
            return f"while {self.cond(n.child_by_field_name('condition'))} {self.body(n.child_by_field_name('body'))}"
        if k == "do_statement":
            return f"repeat {self.body(n.child_by_field_name('body'))} while {self.cond(n.child_by_field_name('condition'))}"
        if k == "enhanced_for_statement":
            name = self.name(n.child_by_field_name("name"))
            self.locals.add(name)
            return f"for {name} in {self.expr(n.child_by_field_name('value'))} {self.body(n.child_by_field_name('body'))}"
        if k == "for_statement":
            return self.for_loop(n)
        if k in ("break_statement", "continue_statement"):
            return self.text(n).rstrip(";")
        if k == "throw_statement":
            return f"throw {self.expr(n.named_children[0])}"
        if k in ("try_statement", "try_with_resources_statement"):
            return self.try_stmt(n)
        if k in ("switch_expression", "switch_statement"):
            return self.switch(n)
        if k == "explicit_constructor_invocation":
            target = "super.init" if self.text(n).startswith("super") else "self.init"
            return target + self.args(n.child_by_field_name("arguments"))
        if k == "synchronized_statement":
            return (
                "// TODO(manual): protect this block with a lock or an actor\ndo "
                + self.body(n.child_by_field_name("body"))
            )
        if k == "labeled_statement":
            return f"{self.text(n.named_children[0])}: {self.stmt(n.named_children[1])}"
        if k == ";":
            return ""
        return self.todo(n, k.replace("_", " "))

    def local(self, n) -> str:
        words, _ = self.modifiers(n)
        swift_type = self.type(n.child_by_field_name("type"))
        out = []
        for d in n.named_children:
            if d.type != "variable_declarator":
                continue
            name = self.name(d.child_by_field_name("name"))
            declared = (
                f"[{swift_type}]" if d.child_by_field_name("dimensions") else swift_type
            )
            value = d.child_by_field_name("value")
            self.types[name] = declared
            self.locals.add(name)
            kw = "let" if "final" in words else "var"
            if value is None:
                out.append(
                    f"var {name}: {declared}" + ("" if declared in DEFAULTS else "!")
                )
                continue
            if value.type == "null_literal":
                out.append(f"var {name}: {self._bang(declared)} = nil")
                continue
            rhs = self.widen(self.value(value, declared), declared, value)
            # let Swift infer the type when the right side already names it
            infer = (
                not declared
                or rhs.startswith(declared + "(")
                or value.type == "string_literal"
            )
            out.append(
                f"{kw} {name} = {rhs}" if infer else f"{kw} {name}: {declared} = {rhs}"
            )
        return "\n".join(out)

    def cond(self, node) -> str:
        if node.type == "parenthesized_expression":
            node = node.named_children[0]
        return self.expr(node)

    def effect(self, n) -> str:
        """An expression used as a statement."""
        if n.type == "update_expression":
            op = "+=" if "++" in self.text(n) else "-="
            return f"{self.expr(n.named_children[0])} {op} 1"
        if n.type == "assignment_expression":
            left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
            op = self.text(n.child_by_field_name("operator"))
            lhs = self.expr(left)
            return f"{lhs} {op} {self.value(right, self.types.get(lhs.replace('self.', ''), ''))}"
        return self.expr(n)

    def for_loop(self, n) -> str:
        inits = n.children_by_field_name("init")
        cond = n.child_by_field_name("condition")
        updates = n.children_by_field_name("update")
        body = n.child_by_field_name("body")
        # for (int i = a; i < b; i++)  ->  for i in a..<b
        if (
            len(inits) == 1
            and inits[0].type == "local_variable_declaration"
            and cond is not None
            and cond.type == "binary_expression"
            and len(updates) == 1
            and updates[0].type == "update_expression"
        ):
            d = self.child(inits[0], "variable_declarator")
            name = self.name(d.child_by_field_name("name"))
            op = self.text(cond.child_by_field_name("operator"))
            if (
                op in ("<", "<=")
                and "++" in self.text(updates[0])
                and self.expr(cond.child_by_field_name("left")) == name
            ):
                rng = "..<" if op == "<" else "..."
                return (
                    f"for {name} in {self.expr(d.child_by_field_name('value'))}{rng}"
                    f"{self.expr(cond.child_by_field_name('right'))} {self.body(body)}"
                )
        setup = [
            self.local(i) if i.type == "local_variable_declaration" else self.effect(i)
            for i in inits
        ]
        inner = [
            self.stmt(s)
            for s in (body.named_children if body.type == "block" else [body])
        ]
        if "continue" in self.text(body):
            inner.insert(
                0, "// TODO(manual): `continue` here skips the loop update below"
            )
            self.warnings.append("A for loop with `continue` needs checking.")
        inner += [self.effect(u) for u in updates]
        loop = f"while {self.expr(cond) if cond is not None else 'true'} {self.block_of(inner)}"
        return "do " + self.block_of(setup + [loop])

    def try_stmt(self, n) -> str:
        inner = []
        finally_clause = self.child(n, "finally_clause")
        if finally_clause:
            inner.append("defer " + self.body(finally_clause.named_children[0]))
        resources = n.child_by_field_name("resources")
        if resources:
            inner.append(self.todo(resources, "close these resources"))
        inner += [self.stmt(s) for s in n.child_by_field_name("body").named_children]
        out = "do " + self.block_of(inner)
        catches = [c for c in n.named_children if c.type == "catch_clause"]
        if catches:
            param = self.child(catches[0], "catch_formal_parameter")
            name = self.name(param.child_by_field_name("name"))
            handled = [
                self.stmt(s)
                for s in catches[0].child_by_field_name("body").named_children
            ]
            if len(catches) > 1:
                handled.append(self.todo(catches[1], "extra catch clause"))
            if any(re.search(rf"\b{re.escape(name.strip('`'))}\b", h) for h in handled):
                handled.insert(0, f"let {name} = error")
            out += " catch " + self.block_of(handled)
        else:
            out += " catch {\n    // TODO(manual): the Java code let this error propagate\n}"
        return out

    def switch(self, n) -> str:
        subject = self.cond(n.child_by_field_name("condition"))
        groups = [
            g
            for g in n.child_by_field_name("body").named_children
            if g.type in ("switch_block_statement_group", "switch_rule")
        ]
        out, labels, has_default = [], [], False
        for i, g in enumerate(groups):
            stmts = []
            for c in g.named_children:
                if c.type == "switch_label":
                    if self.text(c).startswith("default"):
                        has_default = True
                        labels.append(None)
                    else:
                        labels += [self.expr(v) for v in c.named_children]
                else:
                    stmts.append(c)
            if not stmts and i < len(groups) - 1:
                continue
            flat = []
            for s in stmts:
                flat += s.named_children if s.type == "block" else [s]
            ends = flat[-1].type if flat else "break_statement"
            if flat and ends == "break_statement":
                flat = flat[:-1]
            lines = [self.stmt(s) for s in flat]
            if (
                ends
                not in (
                    "break_statement",
                    "return_statement",
                    "throw_statement",
                    "continue_statement",
                    "expression_statement" if g.type == "switch_rule" else "",
                )
                and i < len(groups) - 1
            ):
                lines.append("fallthrough")
            label = "default:" if None in labels else f"case {', '.join(labels)}:"
            out.append(
                label + "\n" + self.indent("\n".join(x for x in lines if x) or "break")
            )
            labels = []
        if not has_default:
            out.append("default:\n    break")
        return f"switch {subject} {{\n" + "\n".join(out) + "\n}"

    # ------------------------------------------------------------ expressions
    def value(self, node, declared: str) -> str:
        """Right-hand side, using the declared type to pick literal forms."""
        if node.type == "array_initializer":
            inner = declared[1:-1] if declared.startswith("[") else ""
            return (
                "["
                + ", ".join(
                    self.value(c, inner)
                    for c in node.named_children
                    if c.type not in COMMENTS
                )
                + "]"
            )
        if (
            node.type == "object_creation_expression"
            and not node.child_by_field_name("arguments").named_children
            and not self.child(node, "class_body")
        ):
            base = self.text(node.child_by_field_name("type")).split("<")[0]
            if declared and base in LISTS | SETS:
                return "[]"
            if declared and base in MAPS:
                return "[:]"
        return self.expr(node)

    def args(self, node) -> str:
        return (
            "("
            + ", ".join(
                self.expr(a) for a in node.named_children if a.type not in COMMENTS
            )
            + ")"
        )

    def expr(self, n) -> str:
        k = n.type
        if k == "identifier":
            nm = self.name(n)
            owner = self.static_owner(self.text(n), "fields")
            return f"{owner}.{nm}" if owner else nm
        if k == "type_identifier":
            return self.name(n)
        if k in ("this", "super"):
            return "self" if k == "this" else "super"
        if k == "null_literal":
            return "nil"
        if k in ("true", "false"):
            return k
        if k == "string_literal":
            return re.sub(r"\\u([0-9a-fA-F]{4})", r"\\u{\1}", self.text(n))
        if k == "character_literal":
            return '"' + self.text(n)[1:-1].replace('"', '\\"') + '"'
        if k.endswith("integer_literal"):
            t = self.text(n).rstrip("lL")
            return "0o" + t[1:] if re.fullmatch(r"0[0-7]+", t) else t
        if k.endswith("floating_point_literal"):
            t = self.text(n).rstrip("fFdD")
            return t + "0" if t.endswith(".") else ("0" + t if t.startswith(".") else t)
        if k == "parenthesized_expression":
            return f"({self.expr(n.named_children[0])})"
        if k == "binary_expression":
            return self.binary(n)
        if k == "unary_expression":
            op = self.text(n.child_by_field_name("operator"))
            operand = n.child_by_field_name("operand")
            inner = self.expr(operand)
            if op == "!" and operand.type in ("binary_expression", "instanceof_expression", "ternary_expression"):
                inner = f"({inner})"
            return op + inner
        if k == "ternary_expression":
            return (
                f"{self.expr(n.child_by_field_name('condition'))} ? {self.expr(n.child_by_field_name('consequence'))}"
                f" : {self.expr(n.child_by_field_name('alternative'))}"
            )
        if k == "field_access":
            obj, field = n.child_by_field_name("object"), n.child_by_field_name("field")
            flat = self.renames.get(self.text(n))
            if flat:
                return flat
            if self.text(field) == "length" and self.types.get(
                self.text(obj), ""
            ).startswith("["):
                return f"{self.expr(obj)}.count"
            return f"{self.expr(obj)}.{self.name(field)}"
        if k == "scoped_type_identifier":
            return self.type(n)
        if k == "method_invocation":
            return self.call(n)
        if k == "object_creation_expression":
            made = self.type(n.child_by_field_name("type"))
            base_t = self.text(n.child_by_field_name("type")).split("<")[0]
            if not self.child(n, "class_body"):
                arg_n = [a for a in n.child_by_field_name("arguments").named_children if a.type not in COMMENTS]
                if base_t in LISTS | SETS and not arg_n:
                    return "[]"
                if base_t in MAPS and not arg_n:
                    return "[:]"
                if base_t in LISTS | SETS and len(arg_n) == 1 and arg_n[0].type != "integer_literal":
                    return f"{made.split('<')[0] if made.startswith('Set') else 'Array'}({self.expr(arg_n[0])})"
            out = (
                made
                + ("" if made.startswith("[") else "")
                + self.args(n.child_by_field_name("arguments"))
            )
            body = self.child(n, "class_body")
            if body:
                self.warnings.append(
                    "Anonymous classes must be rewritten as closures or named classes."
                )
                out += f" /* TODO(manual): anonymous class body\n{self.text(body).replace('*/', '* /').replace('/*', '/ *')}\n*/"
            return out
        if k == "array_creation_expression":
            init = self.child(n, "array_initializer")
            kind = self.type(n.child_by_field_name("type"))
            if init:
                return self.value(init, f"[{kind}]")
            size = self.child(n, "dimensions_expr")
            fill = DEFAULTS.get(kind)
            count = self.expr(size.named_children[0]) if size else "0"
            return (
                f"Array(repeating: {fill}, count: {count})"
                if fill
                else f"[{kind}?](repeating: nil, count: {count})"
            )
        if k == "array_access":
            return f"{self.expr(n.child_by_field_name('array'))}[{self.expr(n.child_by_field_name('index'))}]"
        if k == "cast_expression":
            kind = self.type(n.child_by_field_name("type"))
            value = self.expr(n.child_by_field_name("value"))
            return f"{kind}({value})" if kind in DEFAULTS else f"({value} as! {kind})"
        if k == "instanceof_expression":
            right = n.child_by_field_name("right")
            return f"{self.expr(n.child_by_field_name('left'))} is {self.type(right)}"
        if k == "class_literal":
            return f"{self.text(n.named_children[0])}.self" if self.text(n.named_children[0]) in ("String", "Int") else f"{self.type(n.named_children[0])}.self"
        if k == "lambda_expression":
            params = n.child_by_field_name("parameters")
            if params.type == "identifier":
                names = [self.name(params)]
            else:
                names = [
                    self.name(p.child_by_field_name("name") or p)
                    for p in params.named_children
                ]
            self.locals.update(names)
            head = f"{', '.join(names) or '()'} in" if names else ""
            body = n.child_by_field_name("body")
            if body.type == "block":
                return (
                    "{ "
                    + head
                    + "\n"
                    + self.indent("\n".join(self.stmt(s) for s in body.named_children))
                    + "\n}"
                )
            return "{ " + (head + " " if head else "") + self.effect(body) + " }"
        if k == "method_reference":
            left, _, right = self.text(n).partition("::")
            left = {"this": "self"}.get(left, left)
            return f"{left}.{'init' if right == 'new' else right}"
        if k == "assignment_expression":
            self.warnings.append(
                "An assignment used inside an expression needs rewriting."
            )
            return f"/* TODO(manual): assignment inside expression */ {self.expr(n.child_by_field_name('left'))}"
        if k == "update_expression":
            self.warnings.append("++ or -- used inside an expression needs rewriting.")
            return (
                f"{self.expr(n.named_children[0])} /* TODO(manual): {self.text(n)} */"
            )
        self.warnings.append(f"Unsupported expression: {k.replace('_', ' ')}.")
        return f"nil /* TODO(manual): {self.text(n).replace('*/', '* /')} */"

    def binary(self, n) -> str:
        op = self.text(n.child_by_field_name("operator"))
        left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
        if op == "+":
            parts = []

            def flatten(x):
                if (
                    x.type == "binary_expression"
                    and self.text(x.child_by_field_name("operator")) == "+"
                ):
                    flatten(x.child_by_field_name("left"))
                    flatten(x.child_by_field_name("right"))
                else:
                    parts.append(x)

            flatten(n)
            if any(p.type == "string_literal" for p in parts):
                return (
                    '"'
                    + "".join(
                        (
                            self.expr(p)[1:-1]
                            if p.type == "string_literal"
                            else f"\\({self.expr(p)})"
                        )
                        for p in parts
                    )
                    + '"'
                )
        if op in ("==", "!=") and (left.type == "this" or right.type == "this"):
            other = right if left.type == "this" else left
            if other.type != "null_literal":
                return f"self {'===' if op == '==' else '!=='} ({self.expr(other)} as AnyObject?)"
        if self.in_hash and op in ("+", "*", "-"):
            op = {"+": "&+", "*": "&*", "-": "&-"}[op]
        return f"{self.expr(left)} {'>>' if op == '>>>' else op} {self.expr(right)}"

    def call(self, n) -> str:
        obj = n.child_by_field_name("object")
        name = self.text(n.child_by_field_name("name"))
        arg_nodes = [
            a
            for a in n.child_by_field_name("arguments").named_children
            if a.type not in COMMENTS
        ]
        args = [self.expr(a) for a in arg_nodes]
        if self.index and self.index.throws_call(name, len(args)):
            self._try = True
        if obj is None:
            if name == "getClass" and not args:
                return "type(of: self)"
            owner = self.static_owner(name, "methods")
            pre = f"{owner}." if owner else ""
            return f"{pre}{self.name(n.child_by_field_name('name'))}({', '.join(args)})"
        target = self.expr(obj)
        raw = self.text(obj)
        kind = self.types.get(target.replace("self.", ""), "")
        if raw in ("Log", "Timber", "AppLogger") or raw == "System.out":
            return f"print({', '.join(args)})"
        if (raw, name) in STATIC_CALLS and len(args) >= (2 if name in ("max", "min", "pow", "equals") else 1 if args or name not in ("currentTimeMillis", "randomUUID", "emptyList", "emptyMap") else 0):
            return STATIC_CALLS[(raw, name)](args)
        user_defined = (name, len(args)) in self.user_sigs
        kind = kind or self.kind_of(obj)
        if (name, len(args)) in STRING_CALLS and not (name in ("values", "keySet", "entrySet") and raw[:1].isupper()):
            if not user_defined or kind == "String":
                return STRING_CALLS[(name, len(args))].format(*args, t=target)
        if name == "getClass" and not args:
            base = target.replace("self.", "")
            return f"type(of: {target}{'!' if self.types.get(base, '').endswith('?') else ''})"
        if name in ("getSimpleName", "getName") and not args and (target.endswith(".self") or target.startswith("type(of:")):
            return f"String(describing: {target})"
        if name == "equals" and len(args) == 1 and not user_defined or (name == "equals" and len(args) == 1 and obj is not None):
            return f"({target} == {args[0]})"
        if name == "equalsIgnoreCase" and len(args) == 1:
            return f"({target}.lowercased() == {args[0]}.lowercased())"
        if name == "toString" and not args and not user_defined:
            return f"String(describing: {target})"
        if name in ("getKey", "getValue") and not args and not user_defined:
            return f"{target}.{'key' if name == 'getKey' else 'value'}"
        if name in ("startsWith", "endsWith") and len(args) == 1:
            return f"{target}.{'hasPrefix' if name == 'startsWith' else 'hasSuffix'}({args[0]})"
        if name in INSTANCE_PROPS and not args and not (user_defined and name not in ("hashCode",)):
            if kind.startswith("[") and name == "hashCode":
                return f"{target}.count"
            return f"{target}.{INSTANCE_PROPS[name]}"
        if kind == "String" and name == "length" and not args:
            return f"{target}.count"
        if kind.startswith("[") and ": " not in kind:  # arrays / lists
            if name == "size" and not args:
                return f"{target}.count"
            if name == "add" and len(args) == 1:
                return f"{target}.append({args[0]})"
            if name == "addAll" and len(args) == 1:
                return f"{target}.append(contentsOf: {args[0]})"
            if name == "get" and len(args) == 1:
                return f"{target}[{args[0]}]"
            if name == "clear" and not args:
                return f"{target}.removeAll()"
        if kind.startswith("[") and ": " in kind:  # maps
            if name == "put" and len(args) == 2:
                return f"{target}[{args[0]}] = {args[1]}"
            if name == "get" and len(args) == 1:
                return f"{target}[{args[0]}]"
            if name == "size" and not args:
                return f"{target}.count"
        return f"{target}.{self.name(n.child_by_field_name('name'))}({', '.join(args)})"
