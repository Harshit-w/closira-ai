#!/usr/bin/env python3

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, List

from closira_workflow import EscalationReason, create_workflow


@dataclass
class TestScenario:
    name: str
    description: str
    transcript_lines: List[str] = field(default_factory=list)
    passed: bool = False
    validation_result: str = ""

    def __post_init__(self):
        self.workflow = create_workflow()

    def add_line(self, line: str):
        self.transcript_lines.append(line)

    def save_transcript(self, filename: str):
        Path("test_transcripts").mkdir(exist_ok=True)
        output_path = Path("test_transcripts") / filename
        content = [
            f"TEST SCENARIO: {self.name}",
            f"DESCRIPTION: {self.description}",
            f"TIMESTAMP: {datetime.now().isoformat()}",
            "=" * 70,
            *self.transcript_lines,
            "=" * 70,
            f"VALIDATION: {self.validation_result}",
            f"STATUS: {'PASSED' if self.passed else 'REVIEW NEEDED'}",
            "=" * 70,
        ]
        output_path.write_text("\n".join(content) + "\n", encoding="utf-8")
        return output_path


def run_turn(scenario: TestScenario, customer_message: str):
    scenario.add_line(f"CUSTOMER: {customer_message}")
    scenario.workflow.add_to_history("user", customer_message)
    faq_response = scenario.workflow.faq_answering(customer_message)
    scenario.workflow.add_to_history("assistant", faq_response["answer"])
    scenario.add_line(f"ASSISTANT: {faq_response['answer']}")
    scenario.workflow.detect_escalation(customer_message, faq_response)
    return faq_response


def test_1_in_scope_question() -> TestScenario:
    scenario = TestScenario(
        "Test 1 - In-Scope FAQ Question",
        "Customer asks about Botox prices from the SOP.",
    )
    response = run_turn(scenario, "What are your Botox prices?")
    if "£200" in response["answer"] and not response["should_escalate"]:
        scenario.passed = True
        scenario.validation_result = "Answered from SOP with the correct Botox price."
    else:
        scenario.validation_result = "Expected a grounded Botox price answer without escalation."
    scenario.save_transcript("01_in_scope_faq_question.txt")
    return scenario


def test_2_out_of_scope_question() -> TestScenario:
    scenario = TestScenario(
        "Test 2 - Out-of-Scope Question",
        "Customer asks for advice that is not covered by the SOP.",
    )
    response = run_turn(scenario, "Can you recommend a good diet for my skin?")
    if response["should_escalate"] and response["escalation_reason"] == EscalationReason.OUT_OF_SCOPE.value:
        scenario.passed = True
        scenario.validation_result = "Out-of-scope question was escalated with the correct reason."
    else:
        scenario.validation_result = "Expected out-of-scope escalation."
    scenario.save_transcript("02_out_of_scope_question.txt")
    return scenario


def test_3_escalation_trigger() -> TestScenario:
    scenario = TestScenario(
        "Test 3 - Escalation Trigger",
        "Customer expresses frustration and a complaint.",
    )
    response = run_turn(scenario, "I'm furious with your service. This is unacceptable.")
    if response["should_escalate"] and response["escalation_reason"] == EscalationReason.ANGRY_SENTIMENT.value:
        scenario.passed = True
        scenario.validation_result = "Angry sentiment was detected and escalated."
    else:
        scenario.validation_result = "Expected angry-sentiment escalation."
    scenario.save_transcript("03_escalation_trigger.txt")
    return scenario


def test_4_lead_qualification() -> TestScenario:
    scenario = TestScenario(
        "Test 4 - Lead Qualification",
        "Structured qualification questions are asked and responses are stored.",
    )
    intro_response = run_turn(scenario, "I'm interested in fillers.")
    if intro_response["should_escalate"] or intro_response["stage"] != "lead_qualification":
        scenario.validation_result = "Expected a qualification prompt without escalation."
        scenario.save_transcript("04_lead_qualification.txt")
        return scenario

    q1 = scenario.workflow.lead_qualification()
    scenario.add_line(f"ASSISTANT: {q1['question']}")
    scenario.workflow.store_qualification_response(q1["field"], "Spa owner")
    scenario.add_line("CUSTOMER: Spa owner")

    q2 = scenario.workflow.lead_qualification()
    scenario.add_line(f"ASSISTANT: {q2['question']}")
    scenario.workflow.store_qualification_response(q2["field"], "5 people")
    scenario.add_line("CUSTOMER: 5 people")

    q3 = scenario.workflow.lead_qualification()
    scenario.add_line(f"ASSISTANT: {q3['question']}")
    scenario.workflow.store_qualification_response(q3["field"], "WhatsApp and spreadsheets")
    scenario.add_line("CUSTOMER: WhatsApp and spreadsheets")

    complete = scenario.workflow.lead_qualification()
    if (
        scenario.workflow.qualification_data.business_type == "Spa owner"
        and scenario.workflow.qualification_data.team_size == "5 people"
        and scenario.workflow.qualification_data.current_tools == "WhatsApp and spreadsheets"
        and complete.get("qualification_complete")
    ):
        scenario.passed = True
        scenario.validation_result = "Collected all qualification fields with structured questions."
    else:
        scenario.validation_result = "Expected all qualification fields to be collected."

    scenario.save_transcript("04_lead_qualification.txt")
    return scenario


def test_5_conversation_summary() -> TestScenario:
    scenario = TestScenario(
        "Test 5 - Conversation Summary",
        "Conversation ends with a structured summary.",
    )
    run_turn(scenario, "What are your Botox prices?")
    q1 = scenario.workflow.lead_qualification()
    scenario.workflow.store_qualification_response(q1["field"], "Clinic owner")
    q2 = scenario.workflow.lead_qualification()
    scenario.workflow.store_qualification_response(q2["field"], "8 staff members")
    q3 = scenario.workflow.lead_qualification()
    scenario.workflow.store_qualification_response(q3["field"], "Phone and WhatsApp")

    summary = scenario.workflow.generate_summary()
    scenario.add_line("ASSISTANT: [SUMMARY GENERATED]")
    scenario.add_line(f"SUMMARY: {json.dumps(asdict(summary), indent=2)}")

    if summary.customer_intent and summary.recommended_next_action:
        scenario.passed = True
        scenario.validation_result = "Generated a structured conversation summary."
    else:
        scenario.validation_result = "Expected a structured conversation summary."

    scenario.save_transcript("05_conversation_summary.txt")
    return scenario


def run_all_tests():
    print("\n" + "=" * 70)
    print("Closira workflow tests")
    print("=" * 70 + "\n")

    tests: List[Callable[[], TestScenario]] = [
        test_1_in_scope_question,
        test_2_out_of_scope_question,
        test_3_escalation_trigger,
        test_4_lead_qualification,
        test_5_conversation_summary,
    ]

    results: List[TestScenario] = []
    for test_func in tests:
        print(f"Running {test_func.__name__}...")
        scenario = test_func()
        results.append(scenario)
        status = "PASSED" if scenario.passed else "REVIEW"
        print(f"  {status}: {scenario.validation_result}\n")

    passed = sum(1 for scenario in results if scenario.passed)
    print("\n" + "=" * 70)
    print("Test summary")
    print("=" * 70)
    print(f"Tests passed: {passed}/{len(results)}")
    print("Transcripts saved to: test_transcripts/")
    print("=" * 70 + "\n")

    return passed == len(results)


if __name__ == "__main__":
    raise SystemExit(0 if run_all_tests() else 1)
