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


class JavaToSwift:
    def __init__(self):
        self.warnings = []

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

        self.hoisted, self.renames, self.types = [], {}, {}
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
        return self.renames.get(t) or TYPES.get(t, t)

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
        members = [
            self.member(m) for m in node.child_by_field_name("body").named_children
        ]
        self.has_super = before
        head = "".join(l + "\n" for l in self.note_lines(notes)) + (
            "final " if "final" in words else ""
        )
        head += f"class {name}{self.type_params(node)}"
        if supers:
            head += ": " + ", ".join(supers)
        return f"{head} {self.block_of(members)}"

    def interface(self, node) -> str:
        raw = self.text(node.child_by_field_name("name"))
        name = self.renames.get(raw, raw)
        _, notes = self.modifiers(node)
        supers = self.type_list(self.child(node, "extends_interfaces"))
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
                    else self.field(m, False, static=True)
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

    def field(self, node, in_interface, static=False) -> str:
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
            if value:
                out.append(
                    f"{prefix}{kw} {name}: {declared} = {self.value(value, declared)}"
                )
            elif declared in DEFAULTS and "final" not in words:
                out.append(f"{prefix}var {name}: {declared} = {DEFAULTS[declared]}")
            elif "final" in words:
                out.append(f"{prefix}let {name}: {declared}")
            else:
                out.append(f"{prefix}var {name}: {declared}!")
        return "\n".join(out)

    def params(self, node) -> str:
        out = []
        for p in node.named_children if node else []:
            if p.type == "formal_parameter":
                name = self.name(p.child_by_field_name("name"))
                t = self.type(p.child_by_field_name("type"))
                self.types[name] = t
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
        saved = dict(self.types)
        is_init = node.type == "constructor_declaration"
        body = node.child_by_field_name("body")
        override = "@Override" in notes and self.has_super and not in_interface
        notes = self.note_lines(
            [n for n in notes if n != "@Override" and not n.startswith("@Nullable")]
        )

        head = ""
        if not in_interface:
            head += "private " if "private" in words else ""
            head += "static " if "static" in words else ""
            head += "override " if override else ""
        params = self.params(node.child_by_field_name("parameters"))
        throws = " throws" if self.child(node, "throws") else ""
        if is_init:
            head += f"init({params}){throws}"
        else:
            ret = self.type(node.child_by_field_name("type"))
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
        self.types = saved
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

    def stmt(self, n) -> str:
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
                f"return {self.expr(n.named_children[0])}"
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
            kw = "let" if "final" in words else "var"
            if value is None:
                out.append(
                    f"var {name}: {declared}" + ("" if declared in DEFAULTS else "!")
                )
                continue
            rhs = self.value(value, declared)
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
        if k in ("identifier", "type_identifier"):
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
            return self.text(n.child_by_field_name("operator")) + self.expr(
                n.child_by_field_name("operand")
            )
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
            return f"{self.type(n.named_children[0])}.self"
        if k == "lambda_expression":
            params = n.child_by_field_name("parameters")
            if params.type == "identifier":
                names = [self.name(params)]
            else:
                names = [
                    self.name(p.child_by_field_name("name") or p)
                    for p in params.named_children
                ]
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
        if obj is None:
            return f"{self.name(n.child_by_field_name('name'))}({', '.join(args)})"
        target = self.expr(obj)
        raw = self.text(obj)
        kind = self.types.get(target.replace("self.", ""), "")
        if raw in ("Log", "Timber", "AppLogger") or raw == "System.out":
            return f"print({', '.join(args)})"
        if name == "equals" and len(args) == 1:
            return f"{target} == {args[0]}"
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
