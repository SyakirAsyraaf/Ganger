# ganger-backend/modules/project_index.py
"""
Project-wide knowledge for the per-file translators.

Translating one file at a time cannot answer questions that depend on OTHER files:
  * Does this method override a *class* method (needs `override`) or implement an interface (must not)?
  * Which identifiers are static constants of an ancestor type (need a `Type.` prefix in Swift)?
  * Where did a nested type go? (Swift protocols cannot be nested, so they are hoisted and renamed.)
  * Which parameters receive `null` somewhere (they must become Optionals)?
  * How many generic arguments does a raw type like `BaseViewModel` need?

Build it once from every source file, then pass it to the translators.
"""
import re

try:
    import tree_sitter
    import tree_sitter_java

    _JAVA = tree_sitter.Parser(tree_sitter.Language(tree_sitter_java.language()))
except Exception:
    _JAVA = None


def simple(name: str) -> str:
    """`a.b.Outer<T>.Inner` -> `Inner`."""
    name = re.sub(r"<.*>", "", name or "").strip()
    return name.split(".")[-1]


class ProjectIndex:
    def __init__(self):
        self.types = {}          # simple name -> info dict
        self.renames = {}        # "Outer.Inner" -> flattened Swift name
        self.null_params = set() # (method name, arity, position) that receive a null literal somewhere
        self.returns = {}        # method name -> set of declared return types
        self.throws = set()      # (method name, arity) declared with `throws`
        self._pending_super = [] # (class, arity, pos): super(...) calls with a null argument

    # ------------------------------------------------------------------ build
    def add_java(self, code: str):
        if _JAVA is None:
            return
        src = code.replace("\r\n", "\n").encode("utf-8")
        self._src = src
        self._walk(_JAVA.parse(src).root_node, [])

    def _t(self, node) -> str:
        return self._src[node.start_byte:node.end_byte].decode("utf-8", "replace") if node else ""

    def _walk(self, node, outer):
        k = node.type
        if k in ("class_declaration", "interface_declaration", "enum_declaration"):
            self._type(node, outer)
            name = self._t(node.child_by_field_name("name"))
            outer = outer + [(name, k)]
        elif k == "method_invocation":
            args = [a for a in node.child_by_field_name("arguments").named_children
                    if a.type not in ("line_comment", "block_comment")]
            for i, a in enumerate(args):
                if a.type == "null_literal":
                    self.null_params.add((self._t(node.child_by_field_name("name")), len(args), i))
        elif k == "explicit_constructor_invocation":
            args = [a for a in node.child_by_field_name("arguments").named_children
                    if a.type not in ("line_comment", "block_comment")]
            is_this = self._t(node).startswith("this")
            for i, a in enumerate(args):
                if a.type == "null_literal" and outer:
                    if is_this:
                        self.null_params.add((f"<init>:{outer[-1][0]}", len(args), i))
                    else:
                        self._pending_super.append((outer[-1][0], len(args), i))
        elif k == "object_creation_expression":
            args = [a for a in node.child_by_field_name("arguments").named_children
                    if a.type not in ("line_comment", "block_comment")]
            for i, a in enumerate(args):
                if a.type == "null_literal":
                    self.null_params.add(("<init>:" + simple(self._t(node.child_by_field_name("type"))), len(args), i))
        for c in node.named_children:
            self._walk(c, outer)

    def _type(self, node, outer):
        name = self._t(node.child_by_field_name("name"))
        kind = {"class_declaration": "class", "interface_declaration": "interface", "enum_declaration": "enum"}[node.type]
        sup = node.child_by_field_name("superclass")
        extends = simple(self._t(sup.named_children[0])) if sup and sup.named_children else None
        impls = []
        for field in ("interfaces",):
            n = node.child_by_field_name(field)
            if n:
                tl = next((c for c in n.named_children if c.type == "type_list"), n)
                impls += [simple(self._t(c)) for c in tl.named_children]
        for c in node.named_children:
            if c.type == "extends_interfaces":
                tl = next((x for x in c.named_children if x.type == "type_list"), c)
                impls += [simple(self._t(x)) for x in tl.named_children]
        tparams = []
        tp = node.child_by_field_name("type_parameters")
        if tp:
            for p in tp.named_children:
                ident = next((x for x in p.named_children if x.type in ("type_identifier", "identifier")), None)
                bound = next((x for x in p.named_children if x.type == "type_bound"), None)
                tparams.append((self._t(ident), simple(self._t(bound.named_children[0])) if bound and bound.named_children else None))
        info = {"kind": kind, "extends": extends, "implements": impls, "methods": {}, "ctors": [],
                "static_fields": set(), "static_methods": set(), "type_params": tparams,
                "outer": outer[-1][0] if outer else None}
        body = node.child_by_field_name("body")
        for m in (body.named_children if body else []):
            mods = next((x for x in m.named_children if x.type == "modifiers"), None)
            words = {c.type for c in mods.children if not c.is_named} if mods else set()
            if m.type in ("method_declaration", "constructor_declaration"):
                params = m.child_by_field_name("parameters")
                ptypes = tuple(self._t(p.child_by_field_name("type")) for p in (params.named_children if params else [])
                               if p.type == "formal_parameter")
                if m.type == "constructor_declaration":
                    info["ctors"].append(ptypes)
                else:
                    mname = self._t(m.child_by_field_name("name"))
                    info["methods"].setdefault(mname, []).append(ptypes)
                    self.returns.setdefault(mname, set()).add(simple(self._t(m.child_by_field_name("type"))) if "<" not in self._t(m.child_by_field_name("type")) else self._t(m.child_by_field_name("type")))
                    if any(c.type == "throws" for c in m.named_children):
                        self.throws.add((mname, len(ptypes)))
                    if "static" in words or kind == "interface" and m.child_by_field_name("body") is not None and "default" not in words:
                        info["static_methods"].add(mname)
            elif m.type in ("field_declaration", "constant_declaration"):
                if "static" in words or kind == "interface":
                    for d in m.named_children:
                        if d.type == "variable_declarator":
                            info["static_fields"].add(self._t(d.child_by_field_name("name")))
            elif m.type == "enum_constant":
                info["static_fields"].add(self._t(m.child_by_field_name("name")))
        self.types[name] = info
        # hoisting rules (Swift protocols cannot be nested; nothing nests inside a protocol)
        if outer:
            owner, owner_kind = outer[-1]
            if kind == "interface":
                self.renames[f"{owner}.{name}"] = f"{owner}_{name}"
                self.renames[name] = f"{owner}_{name}"
            elif owner_kind == "interface_declaration":
                self.renames[f"{owner}.{name}"] = name

    def add_kotlin(self, code: str):
        try:
            from modules.kotlin_ast import KotlinAstTranslator, _PARSER
        except Exception:
            return
        if _PARSER is None:
            return
        tr = KotlinAstTranslator().scan_only(code)
        self.k_sigs, self.k_suspend = getattr(self, "k_sigs", {}), getattr(self, "k_suspend", set())
        self.k_objects, self.k_ctors = getattr(self, "k_objects", set()), getattr(self, "k_ctors", set())
        self.k_renames, self.k_classes = getattr(self, "k_renames", {}), getattr(self, "k_classes", {})
        for k, v in tr.sigs.items():
            self.k_sigs.setdefault(k, []).extend(v)
        self.k_suspend |= tr.suspend_fns
        self.k_objects |= tr.objects
        self.k_ctors |= tr.ctor_names
        self.k_renames.update({k: v for k, v in tr.renames.items()})
        for c, ms in tr.class_methods.items():
            self.k_classes.setdefault(c, {"methods": set(), "super": tr.class_supers.get(c)})["methods"] |= ms

    # ------------------------------------------------------------------ queries
    def info(self, name):
        return self.types.get(simple(name))

    def ancestors(self, name, seen=None):
        """All known ancestors: (classes, interfaces, has_unknown_class_ancestor)."""
        seen = seen or set()
        classes, ifaces, unknown = [], [], False
        t = self.info(name)
        if not t:
            return classes, ifaces, True
        sup = t["extends"]
        if sup and sup not in seen:
            seen.add(sup)
            if self.info(sup):
                classes.append(sup)
                c, i, u = self.ancestors(sup, seen)
                classes += c; ifaces += i; unknown = unknown or u
            else:
                unknown = True
        for i in t["implements"]:
            if i in seen:
                continue
            seen.add(i)
            if self.info(i):
                ifaces.append(i)
                if self.info(i)["kind"] == "interface":
                    c, ii, u = self.ancestors(i, seen)
                    ifaces += ii
            # external interfaces never cause `override`
        return classes, ifaces, unknown

    def overrides_class_method(self, cls: str, method: str, arity: int):
        """True/False when decidable, None if a superclass is external (unknown)."""
        classes, ifaces, unknown = self.ancestors(cls)
        for c in classes:
            for sig in self.info(c)["methods"].get(method, []):
                if len(sig) == arity:
                    return True
        for i in ifaces:
            for sig in (self.info(i) or {}).get("methods", {}).get(method, []):
                if len(sig) == arity:
                    return False  # declared by a project interface: an implementation, not an override
        return None if unknown else False

    def overrides_ctor(self, cls: str, ptypes: tuple) -> bool:
        t = self.info(cls)
        sup = t and t["extends"]
        st = sup and self.info(sup)
        return bool(st and any(tuple(simple(x) for x in c) == tuple(simple(x) for x in ptypes) for c in st["ctors"]))

    def static_names(self, cls: str):
        """Static fields and methods visible in `cls` (own + inherited from known ancestors)."""
        fields, methods = set(), set()
        classes, ifaces, _ = self.ancestors(cls)
        for n in [simple(cls)] + classes + ifaces:
            t = self.info(n)
            if t:
                fields |= t["static_fields"]; methods |= t["static_methods"]
        return fields, methods

    def generic_fill(self, name: str, given: int):
        """Swift needs explicit generic arguments; Java allows raw types. Use the erasure bound."""
        t = self.info(name)
        if not t or not t["type_params"] or given >= len(t["type_params"]):
            return []
        return [(self.renames.get(b, b) if b else "Any") for _, b in t["type_params"][given:]]

    def param_nullable(self, method: str, arity: int, pos: int) -> bool:
        if self._pending_super:  # resolve super(...) null args against the superclass constructor
            for cls, ar, ps in self._pending_super:
                t = self.types.get(cls)
                if t and t["extends"]:
                    self.null_params.add((f"<init>:{t['extends']}", ar, ps))
            self._pending_super = []
        return (method, arity, pos) in self.null_params

    def throws_call(self, name: str, arity: int) -> bool:
        return (name, arity) in self.throws

    def return_kind(self, name: str):
        """Unambiguous project-wide return type of a method name, or None."""
        r = self.returns.get(name)
        return next(iter(r)) if r and len(r) == 1 else None
