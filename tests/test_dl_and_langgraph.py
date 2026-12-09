"""Deep Learning (OpenCLIP, Sentence-Transformers, Fusion MLP, GNN) and LangGraph workflow tests."""
from datetime import datetime

import pytest

from agents.graph import GraphAgent
from agents.supervisor import Supervisor
from intelligence.checkpoints import list_checkpoints, load_checkpoint_metadata
from intelligence.evaluation import evaluate_ranking_metrics
from intelligence.gnn import load_gnn_engine
from intelligence.pipeline import ItemView, evaluate_pair
from intelligence.scoring import load_fusion_model, load_weights
from intelligence.text import build_text_encoder
from intelligence.training import build_synthetic_benchmark, train_fusion_model, train_synthetic_gnn
from intelligence.visual import build_visual_encoder, multi_image_similarity

from .conftest import png_bytes


def test_sentence_transformer_real_model_semantic_similarity():
    enc, status = build_text_encoder(True, "all-MiniLM-L6-v2")
    assert status["mode"] == "model"
    assert enc.is_model is True

    sim_related = enc.similarity("crimson backpack lost near library", "red rucksack found by library")
    sim_unrelated = enc.similarity("crimson backpack lost near library", "silver MacBook laptop charger")
    assert sim_related > sim_unrelated
    assert 0.0 <= sim_related <= 1.0


def test_openclip_real_model_visual_and_cross_modal():
    enc, status = build_visual_encoder(True, "ViT-B-32", "laion2b_s34b_b79k")
    assert status["mode"] == "model"
    assert enc.is_model is True

    dark1 = enc.signature(png_bytes((20, 20, 20), size=(64, 64)))
    dark2 = enc.signature(png_bytes((25, 24, 22), size=(64, 64)))
    bright_red = enc.signature(png_bytes((240, 20, 20), size=(64, 64)))
    assert len(dark1.embedding) == 512
    assert len(dark1.hist) == 64
    assert enc.similarity(dark1, dark2) > enc.similarity(dark1, bright_red)

    cm = enc.cross_modal_similarity("bright red square", bright_red)
    assert 0.0 <= cm <= 1.0

    multi = multi_image_similarity([dark1, bright_red], [dark2], enc)
    assert multi >= enc.similarity(dark1, dark2)


def test_fusion_training_checkpoint_and_evaluation(tmp_path):
    samples = build_synthetic_benchmark(seed=7, n_queries=40, candidates_per_query=5)
    ckpt = tmp_path / "fusion_test.pt"
    out = train_fusion_model(samples, ckpt, provenance="synthetic_benchmark", epochs=40)
    assert ckpt.is_file()
    meta = load_checkpoint_metadata(ckpt)
    assert meta is not None
    assert meta["provenance"] == "synthetic_benchmark"
    assert meta["validation_metrics"]["roc_auc"] >= 0.85

    listed = list_checkpoints(tmp_path)
    assert len(listed) == 1 and listed[0]["file"] == "fusion_test.pt"

    fusion = load_fusion_model(str(ckpt))
    assert fusion is not None
    high = fusion.predict(
        {"visual": 0.9, "text": 0.9, "category": 1.0, "location": 1.0, "time": 0.9, "attributes": 0.9, "graph": 0.8},
        {},
    )
    low = fusion.predict(
        {"visual": 0.1, "text": 0.1, "category": 0.0, "location": 0.1, "time": 0.1, "attributes": 0.0, "graph": 0.0},
        {},
    )
    assert high > low


def test_gnn_training_checkpoint_and_graph_agent(tmp_path):
    ckpt = tmp_path / "gnn_test.pt"
    res = train_synthetic_gnn(ckpt, epochs=40)
    assert ckpt.is_file()
    assert res["metadata"]["validation_metrics"]["accuracy"] >= 0.6

    engine, status = load_gnn_engine(str(ckpt))
    assert status["mode"] == "model" and engine.is_model is True

    edges = [
        {"src": "report:1", "dst": "location:5", "relation": "reported_at"},
        {"src": "report:2", "dst": "location:5", "relation": "reported_at"},
        {"src": "report:1", "dst": "event:3", "relation": "occurred_on"},
        {"src": "report:2", "dst": "event:3", "relation": "occurred_on"},
    ]
    out = GraphAgent().run("report:1", edges, candidate_key="report:2", gnn_engine=engine)
    assert out.data["co_located_reports"] == 1
    assert 0.0 <= out.data["graph_score"] <= 1.0
    assert out.data["model"].startswith("gnn:")


def test_langgraph_matching_supervisor_connects_all_agents(tmp_path):
    ckpt = tmp_path / "fusion_lg.pt"
    train_fusion_model(build_synthetic_benchmark(seed=9, n_queries=30), ckpt, epochs=30)
    fusion = load_fusion_model(str(ckpt))
    vis_enc, _ = build_visual_encoder(False, "", "")
    txt_enc, _ = build_text_encoder(False, "")
    gnn_engine, _ = load_gnn_engine("")
    weights = load_weights(None)

    lost = ItemView(
        1, "wallets_cards", 5, "north", datetime(2025, 1, 10, 9),
        "black leather wallet Fossil", vis_enc.signature(png_bytes((20, 20, 20))),
    )
    found_good = ItemView(
        2, "wallets_cards", 5, "north", datetime(2025, 1, 10, 12),
        "black leather wallet Fossil", vis_enc.signature(png_bytes((22, 22, 22))),
    )
    found_bad = ItemView(
        3, "electronics", 9, "south", datetime(2025, 1, 12, 12),
        "red Sony headphones", vis_enc.signature(png_bytes((240, 20, 20))),
    )

    wf = Supervisor().run_matching(
        lost_view=lost,
        lost_meta={"location_id": 5, "zone": "north", "occurred_at": datetime(2025, 1, 10, 9)},
        candidates=[
            {"found_view": found_good, "found_meta": {"location_id": 5, "zone": "north", "occurred_at": datetime(2025, 1, 10, 12)}},
            {"found_view": found_bad, "found_meta": {"location_id": 9, "zone": "south", "occurred_at": datetime(2025, 1, 12, 12)}},
        ],
        edges=[
            {"src": "report:1", "dst": "location:5", "relation": "reported_at"},
            {"src": "report:2", "dst": "location:5", "relation": "reported_at"},
        ],
        node_meta={},
        weights=weights,
        visual_encoder=vis_enc,
        text_encoder=txt_enc,
        fusion=fusion,
        gnn_engine=gnn_engine,
    )

    ranked = wf["ranked_results"]
    assert len(ranked) == 2
    assert ranked[0]["found_report_id"] == 2
    assert ranked[0]["result"].score > ranked[1]["result"].score
    agents_seen = {t.agent for t in wf["traces"]}
    assert {"vision", "description", "location_time", "graph", "matching", "supervisor"}.issubset(agents_seen)


def test_evaluate_ranking_metrics_computes_mrr_and_recall():
    m = evaluate_ranking_metrics([1, 0, 0, 1, 0], [0.9, 0.4, 0.2, 0.3, 0.8], query_groups=["q1", "q1", "q1", "q2", "q2"])
    assert m["roc_auc"] is not None
    assert m["mrr"] == pytest.approx(0.75)  # (1/1 + 1/2) / 2
    assert m["recall_at_1"] == 0.5
    assert m["recall_at_5"] == 1.0
