"""
CODEfender - Hlavní spouštěcí skript
Spustí Gradio webové rozhraní
"""

import sys
from pathlib import Path

# Přidej codefender/ do Python path
codefender_dir = Path(__file__).parent / "codefender"
sys.path.insert(0, str(codefender_dir))

# Import a spuštění aplikace
from app_gradio import demo, CRT_CSS
import gradio as gr

if __name__ == "__main__":
    print("🛡️  CODEfender - Bezpečnostní analýza kódu")
    print("=" * 50)
    print()
    demo.launch(
        server_name="127.0.0.1",
        server_port=8080,
        share=False,
        show_error=True,
        theme=gr.themes.Monochrome(),
        css=CRT_CSS
    )
