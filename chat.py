#!/usr/bin/env python3

from __future__ import annotations

import sys
from typing import List, Tuple

from closira_workflow import create_workflow


class ClosiraChat:
    def __init__(self):
        self.workflow = create_workflow()
        self.stage = "intro"

    def _welcome_lines(self) -> List[str]:
        return [
            "Closira support chat",
            "Type 'summary' to generate a handoff note.",
            "Type 'exit' to end the session.",
        ]

    def _summary_text(self) -> str:
        summary = self.workflow.generate_summary()
        lines = [
            "=" * 72,
            "Conversation summary",
            "=" * 72,
            f"Customer intent: {summary.customer_intent}",
        ]

        if summary.key_details:
            lines.append("Key details:")
            for key, value in summary.key_details.items():
                lines.append(f"- {key}: {value}")

        if summary.sop_gaps_identified:
            lines.append("SOP gaps:")
            for gap in summary.sop_gaps_identified:
                lines.append(f"- {gap}")

        lines.extend(
            [
                f"Recommended next action: {summary.recommended_next_action}",
                f"Escalation triggered: {'yes' if summary.escalation_triggered else 'no'}",
            ]
        )

        if summary.escalation_reason:
            lines.append(f"Escalation reason: {summary.escalation_reason}")

        lines.append("=" * 72)
        return "\n".join(lines)

    def _escalation_text(self) -> str:
        reason = self.workflow.escalation_reason.value if self.workflow.escalation_reason else "customer request"
        return f"Escalating to a human agent. Reason: {reason}"

    def _process_qualification(self, customer_message: str) -> List[str]:
        outputs: List[str] = []
        current = self.workflow.lead_qualification()

        if not current.get("question"):
            self.stage = "faq"
            outputs.append("Thanks, I have the qualification details I need.")
            return outputs

        self.workflow.store_qualification_response(current["field"], customer_message)
        next_question = self.workflow.lead_qualification()
        if next_question.get("question"):
            outputs.append(next_question["question"])
        else:
            self.stage = "faq"
            outputs.append("Thanks, I have the qualification details I need.")

        return outputs

    def process_customer_input(self, customer_message: str) -> Tuple[List[str], bool]:
        message = customer_message.strip()
        lower = message.lower()
        outputs: List[str] = []

        if lower in {"exit", "quit", "bye", "goodbye"}:
            outputs.append(self._summary_text())
            return outputs, False

        if lower == "summary":
            outputs.append(self._summary_text())
            return outputs, True

        self.workflow.add_to_history("user", message)

        if self.stage in {"intro", "faq"}:
            faq_response = self.workflow.faq_answering(message)
            self.workflow.add_to_history("assistant", faq_response["answer"])
            outputs.append(faq_response["answer"])

            if self.workflow.detect_escalation(message, faq_response):
                outputs.append(self._escalation_text())
                outputs.append(self._summary_text())
                return outputs, False

            if self.stage == "intro" and faq_response["confidence"] >= 0.8:
                self.stage = "qualification"
                next_question = self.workflow.lead_qualification()
                if next_question.get("question"):
                    outputs.append(next_question["question"])
                else:
                    self.stage = "faq"

            return outputs, True

        if self.stage == "qualification":
            outputs.extend(self._process_qualification(message))
            return outputs, True

        return outputs, True

    def reset_session(self):
        self.workflow.reset()
        self.stage = "intro"

    def _run_cli(self):
        print("=" * 72)
        for line in self._welcome_lines():
            print(line)
        print("=" * 72)
        print("Assistant: Hi, welcome to Closira. How can I help?")

        while True:
            try:
                customer_message = input("You: ")
            except (EOFError, KeyboardInterrupt):
                print()
                print(self._summary_text())
                return

            if not customer_message.strip():
                continue

            assistant_messages, should_continue = self.process_customer_input(customer_message)
            for assistant_message in assistant_messages:
                if assistant_message.startswith("=" * 72):
                    print("\n" + assistant_message)
                elif assistant_message.startswith("Escalating to a human agent."):
                    print(f"\n{assistant_message}")
                else:
                    print(f"Assistant: {assistant_message}")

            if not should_continue:
                return

    def _run_gui(self):
        import tkinter as tk
        from tkinter import scrolledtext

        root = tk.Tk()
        root.title("Closira Support Chat")
        root.geometry("900x680")
        root.minsize(760, 560)
        root.configure(bg="#e9e2d3")

        header = tk.Frame(root, bg="#1f3b4d", padx=20, pady=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="Closira Support",
            bg="#1f3b4d",
            fg="#ffffff",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text="A small chat window for clinic support questions",
            bg="#1f3b4d",
            fg="#d8e6ef",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(3, 0))

        body = tk.Frame(root, bg="#e9e2d3", padx=18, pady=18)
        body.pack(fill="both", expand=True)

        card = tk.Frame(body, bg="#fffdf8", highlightbackground="#d7d0c4", highlightthickness=1)
        card.pack(fill="both", expand=True)

        chat_log = scrolledtext.ScrolledText(
            card,
            wrap="word",
            state="disabled",
            bg="#fffdf8",
            fg="#21303f",
            font=("Segoe UI", 10),
            padx=14,
            pady=14,
            relief="flat",
            borderwidth=0,
        )
        chat_log.pack(fill="both", expand=True)

        controls = tk.Frame(body, bg="#e9e2d3")
        controls.pack(fill="x", pady=(14, 0))

        input_entry = tk.Entry(
            controls,
            font=("Segoe UI", 11),
            relief="solid",
            borderwidth=1,
            bg="#ffffff",
            fg="#21303f",
        )
        input_entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 10))

        send_button = tk.Button(
            controls,
            text="Send",
            command=lambda: on_send(),
            bg="#1f3b4d",
            fg="#ffffff",
            activebackground="#163140",
            activeforeground="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        )
        send_button.pack(side="left")

        toolbar = tk.Frame(body, bg="#e9e2d3")
        toolbar.pack(fill="x", pady=(10, 0))

        status_var = tk.StringVar(value="Ready")
        summary_button = tk.Button(
            toolbar,
            text="Summary",
            command=lambda: show_summary(),
            bg="#ffffff",
            fg="#1f3b4d",
            activebackground="#f0ede6",
            activeforeground="#1f3b4d",
            relief="solid",
            borderwidth=1,
            padx=14,
            pady=6,
        )
        summary_button.pack(side="left")

        reset_button = tk.Button(
            toolbar,
            text="Reset",
            command=lambda: reset_chat(),
            bg="#ffffff",
            fg="#1f3b4d",
            activebackground="#f0ede6",
            activeforeground="#1f3b4d",
            relief="solid",
            borderwidth=1,
            padx=14,
            pady=6,
        )
        reset_button.pack(side="left", padx=(10, 0))

        status_label = tk.Label(
            toolbar,
            textvariable=status_var,
            bg="#e9e2d3",
            fg="#5d6c79",
            font=("Segoe UI", 9),
        )
        status_label.pack(side="right")

        def append_message(sender: str, text: str):
            chat_log.configure(state="normal")
            if sender == "system":
                chat_log.insert("end", f"{text}\n\n")
            else:
                prefix = "You" if sender == "user" else "Closira"
                chat_log.insert("end", f"{prefix}: {text}\n\n")
            chat_log.see("end")
            chat_log.configure(state="disabled")

        def set_input_state(enabled: bool):
            state = "normal" if enabled else "disabled"
            input_entry.configure(state=state)
            send_button.configure(state=state)

        def clear_chat():
            chat_log.configure(state="normal")
            chat_log.delete("1.0", "end")
            chat_log.configure(state="disabled")

        def seed_conversation():
            for line in self._welcome_lines():
                append_message("system", line)
            append_message("assistant", "Hi, welcome to Closira. How can I help you today?")

        def show_summary():
            append_message("system", self._summary_text())
            status_var.set("Summary generated")

        def reset_chat():
            self.reset_session()
            clear_chat()
            seed_conversation()
            set_input_state(True)
            input_entry.delete(0, "end")
            input_entry.focus_set()
            status_var.set("Session reset")

        def on_send():
            if input_entry.cget("state") == "disabled":
                return

            message = input_entry.get().strip()
            if not message:
                return

            append_message("user", message)
            input_entry.delete(0, "end")

            assistant_messages, should_continue = self.process_customer_input(message)
            for assistant_message in assistant_messages:
                if assistant_message.startswith("=" * 72):
                    append_message("system", assistant_message)
                elif assistant_message.startswith("Escalating to a human agent."):
                    append_message("system", assistant_message)
                else:
                    append_message("assistant", assistant_message)

            if should_continue:
                status_var.set("Ready")
            else:
                set_input_state(False)
                status_var.set("Session ended")

        def on_enter(event):
            on_send()
            return "break"

        def on_close():
            root.destroy()

        input_entry.bind("<Return>", on_enter)
        root.protocol("WM_DELETE_WINDOW", on_close)

        seed_conversation()
        input_entry.focus_set()
        root.mainloop()

    def run(self):
        try:
            self._run_gui()
        except Exception:
            self._run_cli()


def main():
    chat = ClosiraChat()
    chat.run()


if __name__ == "__main__":
    sys.exit(main())
