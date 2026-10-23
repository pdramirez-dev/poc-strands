from src.agent.prompt import SYSTEM_PROMPT


def test_prompt_forbids_buy_sell_and_mentions_disclaimer():
    p = SYSTEM_PROMPT.lower()
    assert "asesoría financiera" in p
    assert "nunca" in p and "compra" in p and "vende" in p


def test_prompt_requires_tools_for_figures_and_error_reporting():
    p = SYSTEM_PROMPT.lower()
    assert "herramienta" in p
    assert "error" in p
