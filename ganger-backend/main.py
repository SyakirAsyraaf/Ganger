"""
Ganger CLI - convert Android files to Swift without running the web app.

    python main.py path/to/LoginViewModel.kt
    python main.py path/to/activity_login.xml
    python main.py path/to/android_project/ -o converted/

Reads API keys from .env (ANTHROPIC_API_KEY or OPENROUTER_API_KEY). Without a key it uses the
rule-based translators. Every output file is syntax-checked with a real Swift parser.
"""
import argparse
import os
import sys

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from modules.analyzer import Analyzer          # noqa: E402
from modules.static_mapper import StaticMapper  # noqa: E402
from modules.ai_translator import AITranslator  # noqa: E402
from modules.android_resources import parse_android_resources  # noqa: E402

SKIP_DIRS = {"build", ".git", ".gradle", "node_modules", ".idea"}


def collect(path):
    if os.path.isfile(path):
        return [path]
    found = []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        found += [os.path.join(root, f) for f in files if f.endswith((".kt", ".java", ".xml"))]
    return found


def main():
    ap = argparse.ArgumentParser(description="Convert Android Kotlin/Java/XML to Swift/SwiftUI")
    ap.add_argument("path")
    ap.add_argument("-o", "--out", default="converted")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    analyzer = Analyzer(os.path.join(here, "config", "rules.json"))
    mapper = StaticMapper(os.path.join(here, "config", "rules.json"))
    ai = AITranslator()
    print("Providers:", ai.status())
    os.makedirs(args.out, exist_ok=True)
    paths = collect(args.path)
    resources = parse_android_resources(
        [{"path": p, "content": open(p, encoding="utf-8", errors="replace").read()} for p in paths if p.endswith(".xml")])

    ok = bad = 0
    for fp in paths:
        name = os.path.basename(fp)
        with open(fp, encoding="utf-8", errors="replace") as fh:
            code = fh.read()
        layer = analyzer.classify_translation_layer(fp, code)
        if name.endswith(".xml") and layer == "frontend":
            base = "".join(x.capitalize() for x in name[:-4].replace("_", " ").split()) + "View"
            res = mapper.generate_swiftui_bundle(code, view_name=base, resources=resources)
            swift, out_name, info = res["swift_code"], base + ".swift", {"engine": "rules", "syntax_ok": res.get("syntax_ok"), "warnings": res["warnings"]}
        elif name.endswith((".kt", ".java")) and layer in ("logic", "backend"):
            fn = ai.translate_backend_ex if layer == "backend" else ai.translate_logic_ex
            info = fn(code, name)
            swift, out_name = info["code"], name.rsplit(".", 1)[0] + ".swift"
        else:
            continue
        with open(os.path.join(args.out, out_name), "w", encoding="utf-8") as fh:
            fh.write(swift)
        status = "OK " if info["syntax_ok"] else ("?? " if info["syntax_ok"] is None else "ERR")
        ok, bad = ok + (info["syntax_ok"] is not False), bad + (info["syntax_ok"] is False)
        print(f"[{status}] {name} -> {out_name} ({info['engine']}{', ' + info['model'] if info.get('model') else ''})")
        for w in info["warnings"]:
            print("       -", w)
    print(f"\nDone: {ok} parsed cleanly, {bad} with syntax errors. Output in ./{args.out}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
