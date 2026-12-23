from types import SimpleNamespace

import generation_pipeline


class FakeGroq:
    def __init__(self, api_key, response_text, captured):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create)
        )
        self._response_text = response_text
        self._captured = captured

    def _create(self, **kwargs):
        self._captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self._response_text))]
        )


def test_general_question_uses_llm_when_no_policy_evidence(monkeypatch):
    captured = {}
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        generation_pipeline,
        "Groq",
        lambda api_key: FakeGroq(
            api_key,
            "General information (not official North Star Bank policy): Compound interest earns interest on prior interest.",
            captured,
        ),
    )
    monkeypatch.setattr(generation_pipeline, "retrieve_policy_chunks", lambda *args, **kwargs: [])

    result = generation_pipeline.answer_customer_question("What is compound interest?")

    assert result["answer"] == "Compound interest earns interest on prior interest."
    assert result["citations"] == []
    assert result["evidence"] == []
    user_message = captured["messages"][1]["content"]
    assert "What is compound interest?" in user_message
    assert "(No policy evidence was retrieved.)" in user_message
    system_prompt = captured["messages"][0]["content"]
    assert "Do not add a disclaimer or label to general answers" in system_prompt


def test_prompt_keeps_unanswered_bank_policy_questions_grounded(monkeypatch):
    captured = {}
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        generation_pipeline,
        "Groq",
        lambda api_key: FakeGroq(api_key, generation_pipeline.NO_ANSWER, captured),
    )

    answer = generation_pipeline.generate_grounded_answer(
        "What fee applies to my account?",
        [],
    )

    system_prompt = captured["messages"][0]["content"]
    assert answer == generation_pipeline.NO_ANSWER
    assert "Never fill gaps with general knowledge" in system_prompt
    assert "clearly general knowledge" in system_prompt
