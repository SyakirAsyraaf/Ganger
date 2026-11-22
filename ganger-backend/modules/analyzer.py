import os

class Analyzer:
    """
    Classifies Android project files into categories
    for the Android-to-iOS migration pipeline.
    """

    UI_XML_DIRS = {
        "layout",
        "layout-land",
        "layout-port",
    }

    RESOURCE_XML_DIRS = {
        "drawable",
        "mipmap",
        "values",
        "menu",
        "navigation",
        "anim",
        "animator",
        "color",
        "xml",
        "font",
    }

    LOGIC_EXTENSIONS = {".kt", ".java"}

    def classify_file(self, filepath):
        """
        Return a category based on the file extension,
        filename, and Android resource directory.
        """

        filepath = os.path.normpath(filepath)
        filename = os.path.basename(filepath).lower()
        extension = os.path.splitext(filename)[1].lower()

        parts = {part.lower() for part in filepath.split(os.sep)}

        # Application configuration
        if filename == "androidmanifest.xml":
            return "CONFIG"

        # UI layout XML files
        if extension == ".xml" and parts & self.UI_XML_DIRS:
            return "UI"

        # Other Android XML resources
        if extension == ".xml" and parts & self.RESOURCE_XML_DIRS:
            return "RESOURCE"

        # Kotlin and Java source files
        if extension in self.LOGIC_EXTENSIONS:
            return "LOGIC"

        # Build and dependency configuration
        if filename in {
            "build.gradle",
            "build.gradle.kts",
            "settings.gradle",
            "settings.gradle.kts",
            "gradle.properties",
        }:
            return "BUILD_CONFIG"

        return "UNKNOWN"
