"""Test importů pro CODEfender"""

print("🔍 Testuji importy...")
print()

try:
    import chainlit as cl
    print("✅ Chainlit - OK")
except Exception as e:
    print(f"❌ Chainlit - CHYBA: {e}")

try:
    from agent.state import AgentState, SecurityFinding
    print("✅ Agent State - OK")
except Exception as e:
    print(f"❌ Agent State - CHYBA: {e}")

try:
    from agent.tools.static_analysis import analyze_file
    print("✅ Static Analysis - OK")
except Exception as e:
    print(f"❌ Static Analysis - CHYBA: {e}")

try:
    from agent.tools.llm_review import create_analysis_prompt
    print("✅ LLM Review - OK")
except Exception as e:
    print(f"❌ LLM Review - CHYBA: {e}")

try:
    from agent.graph import analyze_code
    print("✅ Agent Graph - OK")
except Exception as e:
    print(f"❌ Agent Graph - CHYBA: {e}")

print()
print("🎯 Test dokončen!")
