"""Tests for the rule-based checker and input validation. Needs only Python itself."""
import json
import unittest

from app import checker
from app.checker import (
    InputProblem, LIKELY_PHISHING, NO_STRONG_WARNING, POSSIBLE_SPAM,
    MAX_MESSAGE_LENGTH, check_message, parse_check_request,
)
from app.content import examples, quiz


def ids(result):
    return {s["id"] for s in result["signals"]}


class DetectionTests(unittest.TestCase):
    def test_every_builtin_example_gets_its_expected_category(self):
        for example in examples():
            with self.subTest(example=example["id"]):
                result = check_message(example["message"])
                self.assertEqual(result["category"], example["expected_category"], result["signals"])

    def test_code_request_with_urgency_is_likely_phishing(self):
        result = check_message("This is support. Reply with the 6-digit code right now to keep your account.")
        self.assertEqual(result["category"], LIKELY_PHISHING)
        self.assertIn("asks_code", ids(result))

    def test_delivery_fee_with_link_is_likely_phishing(self):
        result = check_message("Parcel on hold. Pay a customs fee within 12 hours at http://track-parcel-fee.example")
        self.assertEqual(result["category"], LIKELY_PHISHING)

    def test_single_keyword_is_not_phishing(self):
        for text in ["Please call me urgently when you are free.", "You won the quiz night, well done!", "Your refund policy is on our website."]:
            with self.subTest(text=text):
                self.assertNotEqual(check_message(text)["category"], LIKELY_PHISHING)

    def test_link_alone_is_not_phishing(self):
        result = check_message("Here are the photos from Sunday: https://photos.example/album/12")
        self.assertEqual(result["category"], NO_STRONG_WARNING)
        self.assertIn("has_link", ids(result))

    def test_genuine_code_message_is_not_flagged_as_a_request(self):
        result = check_message("Your code is 482913. Do not share this code with anyone.")
        self.assertEqual(result["category"], NO_STRONG_WARNING)
        self.assertNotIn("asks_code", ids(result))
        self.assertIn("standard_code_message", ids(result))

    def test_entering_a_code_on_a_website_is_not_a_request_to_share_it(self):
        result = check_message("Enter 482913 on the website to finish signing in.")
        self.assertNotIn("asks_code", ids(result))

    def test_promotional_message_is_possible_spam(self):
        result = check_message("Flash sale! 50% off everything with promo code FUN50. Reply STOP to unsubscribe.")
        self.assertEqual(result["category"], POSSIBLE_SPAM)
        self.assertIn("promo_language", ids(result))

    def test_shortened_link_and_bare_ip_link_are_noticed(self):
        short = check_message("See this: bit.ly/abc123")
        self.assertIn("url_shortener", ids(short))
        ip = check_message("Check http://203.0.113.9/login now")
        self.assertIn("suspicious_url", ids(ip))

    def test_email_address_is_not_treated_as_a_link(self):
        self.assertNotIn("has_link", ids(check_message("Write to help@example.com for help.")))

    def test_normal_bank_fraud_check_is_not_flagged(self):
        result = check_message(
            "Example Bank: did you spend 4,500 at Example Store? Reply YES or NO. "
            "We will never ask for your PIN or password."
        )
        self.assertEqual(result["category"], NO_STRONG_WARNING)

    def test_quiz_answers_agree_with_the_checker(self):
        for q in quiz()["questions"]:
            with self.subTest(question=q["id"]):
                category = check_message(q["message"])["category"]
                if q["answer"] == "genuine":
                    self.assertEqual(category, NO_STRONG_WARNING)
                else:
                    self.assertNotEqual(category, NO_STRONG_WARNING)

    def test_result_has_the_documented_shape(self):
        result = check_message("Urgent: pay the fee at http://secure-pay-now.example")
        for key in ("category", "category_label", "risk_score", "score_band", "score_explanation",
                    "summary", "signals", "next_steps", "disclaimer"):
            self.assertIn(key, result)
        self.assertTrue(0 <= result["risk_score"] <= 100)
        self.assertTrue(result["next_steps"])
        for signal in result["signals"]:
            self.assertTrue(signal["label"] and signal["explanation"])

    def test_summary_never_promises_safety(self):
        summary = check_message("See you at lunch tomorrow!")["summary"].lower()
        self.assertIn("does not mean it is safe", summary)

    def test_odd_input_does_not_crash(self):
        for text in ["!!!", "💥" * 50, "a\n\n\tb", "<script>alert(1)</script> urgent", "https://" , "x" * MAX_MESSAGE_LENGTH]:
            with self.subTest(text=text[:20]):
                self.assertIn("category", check_message(text))

    def test_same_input_gives_same_result(self):
        text = "Congratulations! You won a prize. Claim at http://claim-prize.example"
        self.assertEqual(check_message(text), check_message(text))

    def test_checking_writes_no_log_records(self):
        with self.assertNoLogs():
            check_message("Secret text 12345 should never be logged")


class ValidationTests(unittest.TestCase):
    def body(self, obj):
        return json.dumps(obj).encode()

    def problem(self, raw):
        with self.assertRaises(InputProblem) as caught:
            parse_check_request(raw)
        return caught.exception

    def test_valid_message_is_returned(self):
        self.assertEqual(parse_check_request(self.body({"message": "hello"})), "hello")

    def test_empty_and_blank_messages_are_rejected(self):
        for value in ["", "   ", "\n\t"]:
            self.assertEqual(self.problem(self.body({"message": value})).code, "empty_message")

    def test_length_limit_boundary(self):
        self.assertEqual(len(parse_check_request(self.body({"message": "a" * MAX_MESSAGE_LENGTH}))), MAX_MESSAGE_LENGTH)
        error = self.problem(self.body({"message": "a" * (MAX_MESSAGE_LENGTH + 1)}))
        self.assertEqual((error.status, error.code), (413, "message_too_long"))

    def test_malformed_requests_are_rejected(self):
        cases = [b"not json", b"", b"\xff\xfe", b"[]", b'"text"', b"{}", self.body({"msg": "x"}),
                 self.body({"message": 123}), self.body({"message": None}), self.body({"message": ["a"]})]
        for raw in cases:
            with self.subTest(raw=raw[:15]):
                error = self.problem(raw)
                self.assertEqual((error.status, error.code), (400, "invalid_request"))

    def test_huge_body_is_rejected(self):
        error = self.problem(b"x" * (checker.MAX_BODY_BYTES + 1))
        self.assertEqual(error.status, 413)

    def test_errors_never_contain_the_users_text(self):
        marker = "UNIQUE-SECRET-MARKER"
        errors = [self.problem(self.body({"message": marker + "a" * MAX_MESSAGE_LENGTH})),
                  self.problem(self.body({"message": 5, "extra": marker}))]
        for error in errors:
            self.assertNotIn(marker, error.message)


if __name__ == "__main__":
    unittest.main()
