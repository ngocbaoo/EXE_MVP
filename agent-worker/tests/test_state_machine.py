from app.state_machine import TurnTakingStateMachine


def test_state_machine_happy_path():
    machine = TurnTakingStateMachine()
    assert machine.state == "connecting"

    machine.on_start_listening()
    assert machine.state == "listening"

    machine.on_candidate_speaking()
    assert machine.state == "candidate_speaking"

    machine.on_thinking()
    assert machine.state == "thinking"

    machine.on_ai_speaking()
    assert machine.state == "ai_speaking"

    machine.on_start_listening()
    assert machine.state == "listening"


def test_state_machine_interrupt_and_error():
    machine = TurnTakingStateMachine()
    machine.on_start_listening()
    machine.on_thinking()
    machine.on_ai_speaking()
    assert machine.state == "ai_speaking"

    machine.on_interrupt()
    assert machine.state == "interrupting"

    machine.on_error("network_timeout")
    assert machine.state == "error"
    assert machine.last_error == "network_timeout"
