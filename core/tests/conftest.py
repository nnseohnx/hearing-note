"""모든 시험에 함께 걸리는 안전장치."""
import pytest


@pytest.fixture(autouse=True)
def _never_call_real_claude_for_math(monkeypatch):
    """시험에서는 수식 뜻 고르기(math_context.py)가 실제 Claude를 부르지 않게 막는다. (요금·인터넷 없이 돌아가게)

    내 컴퓨터에 .env 가 있으면 시험 중에도 진짜 키가 환경변수에 들어와 있을 수 있다. 그래서 키를 지우는 것에 기대지 않고
    부르는 함수 자체를 막아 둔다. 막힌 호출이 한 번이라도 있었으면 그 시험은 실패한다.
    Claude의 답이 필요한 시험은 monkeypatch 로 _ask_claude 를 가짜 함수로 다시 바꿔서 쓴다.
    """
    import app.services.math_context as mc
    blocked = []

    def block(prompt):
        blocked.append(prompt)
        raise AssertionError("시험에서 실제 Claude를 부르려고 했습니다.")
    monkeypatch.setattr(mc, "_ask_claude", block)
    yield
    assert not blocked, ("시험에서 수식 뜻 고르기가 실제 Claude를 부르려고 했습니다. "
                         "키를 지우거나(monkeypatch.delenv) _ask_claude 를 가짜 함수로 바꿔 주세요.")
