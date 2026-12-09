from __future__ import annotations

from intelligence.evidence import MIN_PASS, score_answer

from .base import AgentOutput, Trace


class VerificationAgent:
    """Grades claimant answers against stored token digests. Never approves."""

    name = "verification"

    def run(self, *, checks: list[dict], answers: dict[int, str], secret: str) -> AgentOutput:
        results = []
        for c in checks:
            answer = answers.get(c["check_id"])
            if answer is None:
                results.append({"check_id": c["check_id"], "result": None, "score": None,
                                "matched_tokens": 0, "total_tokens": 0})
                continue
            score, matched, total = score_answer(answer, c["token_hashes"], c["salt"], secret)
            result = "pass" if total > 0 and score >= MIN_PASS else "fail"
            results.append({"check_id": c["check_id"], "result": result, "score": score,
                            "matched_tokens": matched, "total_tokens": total})
        graded = [r for r in results if r["result"] is not None]
        passed = sum(1 for r in graded if r["result"] == "pass")
        ratio = round(passed / len(graded), 4) if graded else None
        data = {"results": results, "pass_ratio": ratio, "passed": passed, "graded": len(graded)}
        traces = [Trace(self.name, "graded verification answers",
                        {"graded": len(graded), "passed": passed, "pass_ratio": ratio}, "admin")]
        return AgentOutput(data, traces)
