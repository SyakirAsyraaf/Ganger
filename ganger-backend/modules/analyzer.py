import os

class Analyzer:
    """
    Separates files into UI (XML) and Logic (Kotlin/Java).
    In a full production app, you would use tree-sitter here to extract ASTs.
    """
    def classify_file(self, filepath):
        _, ext = os.path.splitext(filepath)
        if ext == '.xml':
            return 'UI'
        elif ext in ['.kt', '.java']:
            return 'LOGIC'
        return 'UNKNOWN'