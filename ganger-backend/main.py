import time
from modules.analyzer import Analyzer
from modules.static_mapper import StaticMapper
from modules.ai_translator import AITranslator
from modules.generator import Generator
from modules.reporter import Reporter

# ⚠️ GET A FREE KEY FROM openrouter.ai

def run_pipeline():
    print("🚀 Starting Ganger Migration Pipeline...\n")
    
    # Initialize Pipeline Components
    analyzer = Analyzer()
    mapper = StaticMapper()
    translator = AITranslator(api_key=OPENROUTER_API_KEY)
    generator = Generator()
    reporter = Reporter()

    # --- INPUT FILES ---
    # 1. Android XML Layout
    sample_xml = """<?xml version="1.0" encoding="utf-8"?>
    <LinearLayout xmlns:android="http://schemas.android.com/apk/res/android">
        <TextView android:text="Welcome to Ganger" />
        <Button android:text="Login" />
    </LinearLayout>
    """
    
    # 2. Android Kotlin Logic
    sample_kotlin = """
    var loginCount: Int = 0
    fun performLogin() {
        loginCount += 1
        println("User logged in")
    }
    """

    start_time = time.time()

    # STEP 1: ANALYZER
    print("🔍 Analyzing files...")
    ui_type = analyzer.classify_file("layout.xml")
    logic_type = analyzer.classify_file("ViewModel.kt")

    # STEP 2: STATIC MAPPER (UI)
    print("📐 Mapping UI via JSON rules...")
    swiftui_code = mapper.map_ui(sample_xml)

    # STEP 3: AI TRANSLATOR (Logic - 100% Free)
    swift_logic_code = translator.translate_logic(sample_kotlin)

    # STEP 4: GENERATOR (Jinja2)
    print("⚙️ Generating final Swift file...")
    final_swift_file = generator.generate_swift_file(
        view_name="LoginView",
        ui_code=swiftui_code,
        logic_code=swift_logic_code
    )

    duration = time.time() - start_time

    # STEP 5: REPORTER (Pandas)
    reporter.log_migration("LoginModule", "SUCCESS", duration)
    
    # --- OUTPUT RESULTS ---
    print("\n✅ --- FINAL GENERATED CODE ---")
    print(final_swift_file)
    
    reporter.generate_report()

if __name__ == "__main__":
    run_pipeline()