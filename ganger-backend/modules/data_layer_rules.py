# ganger-backend/modules/data_layer_rules.py
"""
Rule-based translation of the Android data layer:
  * Retrofit interfaces        -> URLSession async/await service (params, @Path, @Query, @Body, @Header)
  * Kotlin data classes / DTOs -> Codable structs (with CodingKeys for @SerializedName)
  * Room @Entity               -> SwiftData @Model class
  * Room @Dao                  -> Swift protocol (SQL kept as comments)
Anything else falls back to the generic Kotlin rules.
"""
import re
from modules.kotlin_rules import KotlinToSwift, convert_type, convert_data_class, split_top_level, find_matching_paren

HTTP = r"(GET|POST|PUT|DELETE|PATCH|HEAD)"


def _nil(d: str) -> str:
    d = re.sub(r"\bnull\b", "nil", d)
    return d


def _balanced_blocks(code: str, header_pat: str):
    """Yield (match, body) for `header { ... }` blocks using brace matching."""
    for m in re.finditer(header_pat, code):
        i = code.find("{", m.end() - 1)
        if i < 0:
            continue
        depth = 0
        for j in range(i, len(code)):
            depth += (code[j] == "{") - (code[j] == "}")
            if depth == 0:
                yield m, code[i + 1:j]
                break


class DataLayerTranslator:
    def __init__(self):
        self.warnings = []

    def translate(self, code: str, filename: str = "") -> dict:
        self.warnings = []
        code = code.replace("\r\n", "\n")
        parts = []
        used_swiftdata = False

        # --- Room entities (data class with @Entity) -> SwiftData @Model
        entity_names = set()
        for m in re.finditer(r"@Entity(?:\([^)]*\))?\s*(?:data\s+)?class\s+(\w+)\s*\(", code):
            close = find_matching_paren(code, m.end() - 1)
            parts.append(self._entity(m.group(1), code[m.end():close]))
            entity_names.add(m.group(1))
            used_swiftdata = True

        # --- plain data classes
        for m in re.finditer(r"(?<!@Entity\s)\bdata\s+class\s+(\w+)\s*\(", code):
            if m.group(1) in entity_names:
                continue
            pre = code[max(0, m.start() - 80):m.start()]
            if "@Entity" in pre.split("\n")[-1] or re.search(r"@Entity(?:\([^)]*\))?\s*$", pre):
                continue
            close = find_matching_paren(code, m.end() - 1)
            parts.append(convert_data_class(m.group(1), code[m.end():close]))

        # --- Retrofit / DAO interfaces
        for m, body in _balanced_blocks(code, r"(?:@Dao\s*)?\binterface\s+(\w+)[^{]*\{"):
            name = m.group(1)
            if re.search(rf"@{HTTP}\(", body):
                parts.append(self._retrofit(name, body, code))
            elif "@Dao" in code[max(0, m.start() - 20):m.end()] or re.search(r"@(?:Query|Insert|Delete|Update)\b", body):
                parts.append(self._dao(name, body))
                used_swiftdata = True

        if parts:
            header = f"// Source: {filename or 'DataLayer.kt'} (rule-based translation, review before shipping)\nimport Foundation\n"
            if used_swiftdata:
                header += "import SwiftData\n"
            return {"code": header + "\n" + "\n\n".join(parts) + "\n", "warnings": self.warnings}

        # Generic fallback (SharedPreferences wrappers, repositories, plain classes...)
        res = KotlinToSwift().translate(code, filename)
        out = res["code"]
        if "SharedPreferences" in code:
            out = out.replace("SharedPreferences", "UserDefaults")
            res["warnings"].append("SharedPreferences API (getString/putString/edit) must be mapped to UserDefaults calls manually.")
        res["code"] = out
        return res

    # ---------------------------------------------------------------- Room
    def _entity(self, name, raw_params):
        props, inits = [], []
        for p in split_top_level(raw_params):
            unique = "@PrimaryKey" in p
            p = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", p)
            m = re.match(r"^(?:val|var)\s+(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?$", p.strip(), re.S)
            if not m:
                continue
            pname, ptype, default = m.groups()
            t = convert_type(ptype)
            props.append(f"    {'@Attribute(.unique) ' if unique else ''}var {pname}: {t}")
            d = re.sub(r"\bnull\b", "nil", default.strip()) if default else ("nil" if t.endswith("?") else None)
            inits.append((pname, t, d))
        sig = ", ".join(f"{n}: {t}" + (f" = {d}" if d else "") for n, t, d in inits)
        body = "\n".join(f"        self.{n} = {n}" for n, _, _ in inits)
        return f"@Model\nfinal class {name} {{\n" + "\n".join(props) + f"\n\n    init({sig}) {{\n{body}\n    }}\n}}"

    def _dao(self, name, body):
        lines = []
        sql = None
        for raw in body.split("\n"):
            s = raw.strip()
            q = re.match(r'@Query\(\s*"(.*)"\s*\)', s)
            if q:
                sql = q.group(1); continue
            if re.match(r"@(?:Insert|Update|Delete)", s):
                continue
            fm = re.match(r"^(suspend\s+)?fun\s+(\w+)\s*\((.*)\)\s*(?::\s*(.+))?$", s)
            if fm:
                _, fname, params, ret = fm.groups()
                sw = ", ".join(self._param(p) for p in split_top_level(params))
                r = convert_type(ret) if ret else ""
                if sql:
                    lines.append(f"    // SQL: {sql}")
                    sql = None
                lines.append(f"    func {fname}({sw}) async throws" + (f" -> {r}" if r and r != "Void" else ""))
        self.warnings.append(f"{name}: Room DAO converted to a protocol; implement it with SwiftData ModelContext + FetchDescriptor.")
        return f"protocol {name} {{\n" + "\n".join(lines) + "\n}"

    # ------------------------------------------------------------- Retrofit
    def _param(self, p):
        p = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", p.strip())
        m = re.match(r"^(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?$", p, re.S)
        if not m:
            return p
        n, t, d = m.groups()
        return f"_ {n}: {convert_type(t)}" + (f" = {_nil(d)}" if d else "")

    def _retrofit(self, name, body, whole):
        base = re.search(r'(?:baseUrl\(|BASE_URL\s*=\s*)"([^"]+)"', whole)
        base_url = base.group(1) if base else "https://api.example.com/"
        if not base_url.endswith("/"):
            base_url += "/"
        if not base:
            self.warnings.append(f"{name}: base URL not found in file; using placeholder https://api.example.com/ - set it.")
        methods = []
        for m in re.finditer(rf'@{HTTP}\(\s*"([^"]*)"\s*\)\s*(?:@\w+(?:\([^)]*\))?\s*)*(suspend\s+)?fun\s+(\w+)\s*\(', body):
            verb, route, is_suspend, fname = m.group(1), m.group(2), m.group(3), m.group(4)
            close = find_matching_paren(body, m.end() - 1)
            params_raw = body[m.end():close]
            tail = re.match(r"\s*(?::\s*([^\n{@]+))?", body[close + 1:])
            ret = (tail.group(1) or "").strip() if tail else ""
            methods.append(self._retrofit_method(verb, route.lstrip("/"), fname, params_raw, ret))
        iface = (
            f"final class {name} {{\n"
            f'    private let baseURL = "{base_url}"\n'
            f"    private let session: URLSession\n"
            f"    private let decoder = JSONDecoder()\n"
            f"    private let encoder = JSONEncoder()\n\n"
            f"    init(session: URLSession = .shared) {{ self.session = session }}\n\n"
            + "\n\n".join(methods) + "\n}"
        )
        return iface

    def _retrofit_method(self, verb, route, fname, params_raw, ret):
        args, path_subs, queries, headers, body_param, fields = [], {}, [], [], None, []
        for p in split_top_level(params_raw):
            ann = re.findall(r"@(\w+)(?:\(\s*(?:value\s*=\s*)?\"([^\"]*)\"[^)]*\))?", p)
            clean = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", p).strip()
            pm = re.match(r"^(\w+)\s*:\s*(.+?)(?:\s*=\s*(.+))?$", clean, re.S)
            if not pm:
                continue
            pname, ptype, default = pm.groups()
            sw_t = convert_type(ptype)
            if sw_t.endswith("?") and not default:
                default = "nil"
            args.append(f"_ {pname}: {sw_t}" + (f" = {_nil(default)}" if default else ""))
            kind, key = (ann[0] + ("",))[:2] if ann else ("", "")
            key = key or pname
            if kind == "Path": path_subs[key] = pname
            elif kind == "Query": queries.append((key, pname, sw_t.endswith("?")))
            elif kind == "Header": headers.append((key, pname, sw_t.endswith("?")))
            elif kind == "Body": body_param = pname
            elif kind == "Field": fields.append((key, pname))
        for k, v in path_subs.items():
            route = route.replace("{" + k + "}", f"\\({v})")
        r = convert_type(ret) if ret else "Void"
        ret_clause = "" if r == "Void" else f" -> {r}"
        L = [f"    func {fname}({', '.join(args)}) async throws{ret_clause} {{",
             f'        {"var" if queries else "let"} components = URLComponents(string: baseURL + "{route}")!']
        if queries:
            L.append("        var query: [URLQueryItem] = []")
            for k, v, opt in queries:
                L.append(f'        if let value = {v} {{ query.append(URLQueryItem(name: "{k}", value: "\\(value)")) }}' if opt
                         else f'        query.append(URLQueryItem(name: "{k}", value: "\\({v})"))')
            L.append("        components.queryItems = query")
        L += ["        var request = URLRequest(url: components.url!)", f'        request.httpMethod = "{verb}"']
        for k, v, opt in headers:
            L.append(f'        if let value = {v} {{ request.setValue("\\(value)", forHTTPHeaderField: "{k}") }}' if opt
                     else f'        request.setValue("\\({v})", forHTTPHeaderField: "{k}")')
        if body_param:
            L += ['        request.setValue("application/json", forHTTPHeaderField: "Content-Type")',
                  f"        request.httpBody = try encoder.encode({body_param})"]
        elif fields:
            pairs = ", ".join(f'"{k}": "\\({v})"' for k, v in fields)
            L += ['        request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")',
                  f"        let form: [String: String] = [{pairs}]",
                  '        request.httpBody = form.map { "\\($0.key)=\\($0.value)" }.joined(separator: "&").data(using: .utf8)']
        L += ["        let (data, response) = try await session.data(for: request)",
              "        guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {",
              "            throw URLError(.badServerResponse)", "        }"]
        if r != "Void":
            L.append(f"        return try decoder.decode({r}.self, from: data)")
        else:
            L.append("        _ = data")
        L.append("    }")
        return "\n".join(L)
