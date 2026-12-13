"""What a failed turn says under the message in Babelr: plain, with what to do."""
from babelr_organ.organ import failure_text


class _Err(Exception):
    def __init__(self, msg, status_code=None):
        super().__init__(msg)
        self.status_code = status_code


class APIConnectionError(Exception):
    pass


def test_a_refused_key_says_which_setting():
    raw = "Error code: 401 - {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}}"
    text = failure_text(_Err(raw, 401))
    assert "ANTHROPIC_API_KEY" in text and "{" not in text


def test_out_of_credit_rate_limit_overload_and_network():
    assert "credit" in failure_text(_Err("Your credit balance is too low", 400))
    assert "429" in failure_text(_Err("Error code: 429", 429))
    assert "529" in failure_text(_Err("Error code: 529 - overloaded_error", 529))
    assert "reach the model" in failure_text(APIConnectionError("Connection error."))


def test_anything_else_keeps_its_first_line_capped():
    text = failure_text(ValueError("something odd\nwith a second line " + "x" * 300))
    assert text == "something odd"
    assert len(failure_text(ValueError("y" * 500))) == 120
    assert failure_text(ValueError("")) == "the turn didn't run"
