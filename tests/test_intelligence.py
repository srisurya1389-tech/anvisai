from datetime import datetime

import pytest

from agents.critic import CriticAgent
from agents.supervisor import Supervisor, triage_confidence
from intelligence.attributes import attribute_similarity, extract_attributes
from intelligence.evidence import build_token_hashes, question_is_safe, score_answer
from intelligence.features import category_compatibility, location_compatibility, time_compatibility
from intelligence.pipeline import ItemView, evaluate_pair
from intelligence.scoring import DEFAULT_WEIGHTS, WeightError, baseline_score, load_weights
from intelligence.text import text_similarity
from intelligence.visual import FallbackVisualEncoder

from .conftest import png_bytes


def test_weights_are_normalised_and_overridable():
    w = load_weights(None)
    assert pytest.approx(sum(w.values())) == 1.0
    w2 = load_weights('{"visual": 0.0}')
    assert w2["visual"] == 0.0 and pytest.approx(sum(w2.values())) == 1.0


def test_invalid_weights_are_rejected():
    with pytest.raises(WeightError):
        load_weights('{"unknown": 1}')
    with pytest.raises(WeightError):
        load_weights('{"visual": -1}')
    with pytest.raises(WeightError):
        load_weights("not json")


def test_baseline_score_is_weighted_sum():
    w = load_weights(None)
    full = {k: 1.0 for k in DEFAULT_WEIGHTS}
    assert baseline_score(full, w) == 1.0
    assert baseline_score({k: 0.0 for k in DEFAULT_WEIGHTS}, w) == 0.0


def test_category_location_time_features():
    assert category_compatibility("bags", "bags") == 1.0
    assert category_compatibility("bags", "clothing") == 0.5  # same family
    assert category_compatibility("bags", "electronics") == 0.0
    assert location_compatibility(1, None, 1, None) == 1.0
    assert location_compatibility(1, "north", 2, "south") == 0.1
    lost = datetime(2025, 1, 10, 9)
    assert time_compatibility(lost, datetime(2025, 1, 10, 12))[0] > 0.7
    assert time_compatibility(lost, datetime(2025, 1, 1))[0] == 0.0  # found before loss


def test_text_similarity_uses_synonyms():
    assert text_similarity("black leather purse", "black leather wallet") > 0.5
    assert text_similarity("", "anything") == 0.0


def test_attribute_contradictions_reduce_score():
    lost = extract_attributes("black wallet by Fossil, serial 884421")
    found = extract_attributes("red wallet by Fossil, serial 110099")
    score, matches, contradictions = attribute_similarity(lost, found)
    assert any("colour" in c for c in contradictions)
    assert any("digits" in c for c in contradictions)
    assert any("brand: fossil" in m for m in matches)


def test_pair_evaluation_is_transparent_and_penalised():
    w = load_weights(None)
    enc = FallbackVisualEncoder()
    same_img = enc.signature(png_bytes((30, 30, 30)))
    lost = ItemView(1, "wallets_cards", 5, "north", datetime(2025, 1, 10, 9),
                    "black leather wallet Fossil", same_img)
    good = ItemView(2, "wallets_cards", 5, "north", datetime(2025, 1, 10, 12),
                    "black leather wallet found near library", same_img)
    bad = ItemView(3, "wallets_cards", 5, "north", datetime(2025, 1, 10, 12),
                   "red leather wallet Samsung", png_bytes((250, 10, 10)) and enc.signature(png_bytes((250, 10, 10))))
    r_good = evaluate_pair(lost, good, w, enc)
    r_bad = evaluate_pair(lost, bad, w, enc)
    assert r_good.scoring_source == "baseline"
    assert r_good.visual_source == enc.name
    assert r_good.score > r_bad.score
    assert r_bad.contradictions
    assert any("not proof of ownership" in e for e in r_good.explanation)


def test_fallback_visual_similarity_orders_images():
    enc = FallbackVisualEncoder()
    a = enc.signature(png_bytes((20, 20, 20)))
    b = enc.signature(png_bytes((25, 22, 20)))
    c = enc.signature(png_bytes((240, 40, 40)))
    assert enc.similarity(a, b) > enc.similarity(a, c)


def test_safe_question_rules():
    assert question_is_safe("What is printed on the inside of the coin pocket?", "blue fox sticker")[0]
    ok, reason = question_is_safe("Is the sticker a blue fox?", "blue fox sticker")
    assert not ok and "private answer" in reason
    assert not question_is_safe("short?", "blue")[0]


def test_answer_scoring_uses_salted_digests():
    secret = "test-secret"
    hashes = build_token_hashes("blue fox sticker", "salt-a", secret)
    assert score_answer("blue fox sticker", hashes, "salt-a", secret)[0] == 1.0
    assert score_answer("blue fox", hashes, "salt-a", secret)[0] == pytest.approx(0.8, abs=0.01)  # F1 of P=1, R=2/3
    assert score_answer("blue", hashes, "salt-a", secret)[0] < 0.75  # a single word is not enough
    assert score_answer("blue fox sticker", hashes, "salt-b", secret)[0] == 0.0  # wrong salt
    assert all("blue" not in h and "fox" not in h for h in hashes)  # no plaintext stored


def test_triage_confidence_is_bounded_and_not_ownership():
    assert 0.0 <= triage_confidence(1.0, 1.0, 0) <= 1.0
    assert triage_confidence(0.9, 0.0, 3) == 0.0
    assert triage_confidence(0.9, None, 0) == pytest.approx(0.45)


def test_critic_escalates_claimant_who_is_finder_and_never_approves():
    out = CriticAgent().run({"claimant_id": 7, "finder_id": 7, "contradictions": [], "pass_ratio": 1.0})
    assert "claimant_is_finder" in out.data["flags"]
    assert out.data["recommendation"] == "escalate_to_admin"
    assert "approve" not in str(out.data["recommendation"]).lower()


def test_supervisor_evaluation_never_returns_an_approval():
    sup = Supervisor()
    checks = [{"check_id": 1, "salt": "s", "token_hashes": build_token_hashes("blue fox", "s", "k")}]
    res = sup.evaluate(checks=checks, answers={1: "blue fox"}, secret="k", contradictions=[],
                       match_score=0.8, claimant_id=2, finder_id=3,
                       prior_claims_same_item=0, claims_last_24h=1)
    assert res["next_status"] in ("awaiting_admin_review", "escalated")
    assert "approved" not in res
