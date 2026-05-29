from src.main import load_history

def test_history():
    history = load_history()
    assert isinstance(history, list)
