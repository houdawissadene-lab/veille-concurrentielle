"""Agents IA, avec un faux modèle et une fausse recherche : aucun réseau, aucun Ollama."""
import time

import pytest
from fastapi.testclient import TestClient

from src import pipeline
from src.acquisition import collector
from src.agents.evidence import Evidence
from src.agents.ollama import BadAnswer, ModelUnavailable
from src.agents.report_agent import ReportAgent
from src.agents.search_agent import SearchAgent, usable_terms
from src.common.models import RawDocument
from src.presentation import agent_jobs, api, services
from src.storage.database import Storage


class FakeModel:
    """Réponses préparées, rendues dans l'ordre ; une exception est levée."""
    name = "faux-modele"

    def __init__(self, *answers):
        self.answers, self.questions = list(answers), []

    def ask(self, instructions, question, schema):
        self.questions.append(question)
        answer = self.answers.pop(0) if self.answers else {}
        if isinstance(answer, Exception):
            raise answer
        return answer


def said(*pairs):
    return {"sentences": [{"source": s, "text": t} for s, t in pairs]}


SALES = Evidence("F1", "fait", "France, Ventes de café en grains : 1 916 tonnes, période 2026", "u1", "f1", "France")
WEIGHT = Evidence("F2", "fait", "Moka Plus, Poids : 2.5 kg", "u2", "f2", "Moka Plus")
GOOD = "En 2026, 1 916 tonnes de café en grains ont été vendues en France."


# =============== agent de rapport ===============

def test_invented_figure_is_refused_then_rewritten():
    model = FakeModel(said(("F1", "En 2026, les ventes de café en grains atteignent 2 500 tonnes en France.")), said(("F1", GOOD)))
    draft = ReportAgent(model, "Suivre le café", {2: [SALES]}).run()
    assert [(s.part, s.text, s.refs) for s in draft.statements] == [(2, GOOD, ["f1"])]
    assert "2500" in draft.rejected[0].reason
    assert draft.rejected[0].reason in model.questions[1]  # le refus est expliqué au modèle


def test_unknown_source_copy_and_repetition_do_not_enter_the_report():
    model = FakeModel(said(("F9", GOOD), ("F1", SALES.text), ("F1", GOOD), ("F1", GOOD)))
    kept, refused = ReportAgent(model, "", {}).write(2, [SALES])
    assert [s.text for s in kept] == [GOOD]
    assert [r.reason for r in refused] == ["aucune source réelle citée", "copie de la source au lieu d'une phrase"]


def test_unreadable_answer_leaves_the_part_empty():
    draft = ReportAgent(FakeModel(BadAnswer("illisible"), BadAnswer("illisible")), "", {2: [SALES], 5: []}).run()
    assert draft.statements == []


def test_summary_only_reuses_checked_sentences():
    article = Evidence("A1", "article", "Zeta ouvre une usine (Le Journal)", "u3", "u3", quote="Le Journal : « Zeta ouvre une usine »")
    model = FakeModel(said(("F1", GOOD), ("F2", "La Moka Plus pèse 2,5 kg."), ("A1", "Zeta va dominer le marché.")),
                      {"chosen": ["P2", "P9", "P1", "P2"]})
    draft = ReportAgent(model, "", {2: [SALES, WEIGHT, article]}).run()
    assert [s.text for s in draft.statements if s.part == 1] == ["La Moka Plus pèse 2,5 kg.", GOOD]
    assert draft.statements[-1].text == article.quote  # titre cité mot pour mot, pas reformulé


# =============== agent de recherche ===============

def doc(title):
    return RawDocument(source="Google News", url=f"https://example.org/{title}", title=title, content=title)


def agent(search, model=None, market=None, **kw):
    return SearchAgent(market or {"fr": ["café en grains"]}, ["Zeta"], {"fr": ["France"]}, "FR", 90, search=search, model=model, **kw)


MANY = [doc(f"Le café en grains progresse {i}") for i in range(6)]


def test_rules_only_widen_a_search_that_finds_too_little():
    plan = agent(lambda s: [] if '"France"' in s.query else MANY).run(["fr"])
    assert plan.model == ""
    technology = next(d for d in plan.domains if d.report_section == "technologie")
    assert not technology.use_geography
    result = next(r for r in plan.results if r.domain == technology.name)
    assert [t.relevant for t in result.tries] == [0, 6] and result.kept == 1 and result.verdict == "Gardée"


def test_a_proposal_that_finds_less_is_not_kept():
    model = FakeModel(*[{"terms": ["mot rare"]}] * 40)
    plan = agent(lambda s: [] if "mot rare" in s.query else MANY[:3], model).run(["fr"])
    assert model.questions and all("mot rare" not in d.terms["fr"] for d in plan.domains)


def test_a_better_proposal_is_kept():
    plan = agent(lambda s: MANY if "torréfaction" in s.query else [], FakeModel(*[{"terms": ["torréfaction"]}] * 40)).run(["fr"])
    technology = next(d for d in plan.domains if d.report_section == "technologie")
    assert "torréfaction" in technology.terms["fr"] and technology.use_geography


def test_market_words_do_not_dilute_the_other_domains():
    plan = agent(lambda s: [], FakeModel(*[{"terms": ["cafés en grains", "torréfaction"]}] * 40)).run(["fr"])
    assert not any("cafés en grains" in d.terms["fr"] for d in plan.domains if d.report_section != "marche")
    names = next(r for r in plan.results if r.domain == "Concurrents")
    assert all("torréfaction" not in t.query for t in names.tries)


def test_off_topic_articles_do_not_count():
    plan = agent(lambda s: [doc(f"Résultats du football {i}") for i in range(9)]).run(["fr"])
    assert {(t.read, t.relevant) for r in plan.results for t in r.tries} == {(9, 0)}
    assert {r.verdict for r in plan.results} == {"Aucun article pertinent : à revoir"}


def test_missing_language_is_translated_or_reported():
    model = FakeModel({"terms": ["coffee beans"]}, {"terms": ["France"]}, *[{"terms": []}] * 40)
    plan = agent(lambda s: MANY, model).run(["fr", "en"])
    assert {r.language for r in plan.results} == {"fr", "en"} and "à relire : coffee beans" in plan.notes[0]
    plan = agent(lambda s: MANY).run(["fr", "ar"])  # sans modèle, pas de traduction inventée
    assert {r.language for r in plan.results} == {"fr"} and "arabe" in plan.notes[0]


def test_ollama_stopping_midway_falls_back_to_rules():
    plan = agent(lambda s: MANY[:3], FakeModel(ModelUnavailable("Ollama ne répond plus."))).run(["fr"])
    assert plan.notes == ["Ollama ne répond plus. La suite a été faite avec les règles fixes."]
    assert {r.verdict for r in plan.results} == {"Gardée, mais peu d'articles"}


def test_a_refusing_service_is_not_insisted_on():
    calls = []

    def refuse(source):
        calls.append(source)
        raise collector.SourceUnavailable("Google News refuse")
    pauses = []
    plan = agent(refuse, wait=pauses.append).run(["fr"])
    assert len(calls) == 3 and pauses == [60, 60] and {r.verdict for r in plan.results} == {"Non essayée"}


def test_the_agent_resumes_after_a_pause():
    answers = iter([collector.SourceUnavailable("Google News refuse")])

    def search(source):
        if error := next(answers, None):
            raise error
        return MANY
    plan = agent(search, wait=lambda s: None).run(["fr"])
    assert {r.verdict for r in plan.results} == {"Gardée"} and plan.notes == []


def test_proposed_terms_are_cleaned():
    assert usable_terms(["  «café moulu» ", "café moulu", "a OR b", "قهوة", "une phrase beaucoup trop longue ici", 3, "Capsule"],
                        "fr", ["capsule"]) == ["café moulu"]


# =============== API ===============

@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "veille.json"
    monkeypatch.setattr(services, "Storage", lambda: Storage(path=path))
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=path))
    monkeypatch.setattr(api, "installed_models", lambda: None)
    return TestClient(api.app)


@pytest.fixture
def ids(client):
    settings = {"name": "Café", "goal": "Suivre le café", "keywords": ["café en grains"], "competitors": ["Zeta"],
                "geography": {"fr": ["France"]}}
    ids = {"project_id": client.post("/api/projects", json=settings).json()["id"]}
    fact = {"subject": "France", "metric": "Ventes de café en grains", "value": "1916", "unit": "tonnes", "period": "2026",
            "source_name": "Institut", "source_url": "https://example.org/a", "category": "marche",
            "collected_on": "2026-12-01", "confidence": "elevee"}
    assert client.post("/api/facts", params=ids, json=fact).status_code < 300
    return ids


def finished(client, ids):
    for _ in range(200):
        data = client.get("/api/agents", params=ids).json()
        if data["job"]["state"] != "en cours":
            return data
        time.sleep(0.02)
    raise AssertionError("agent trop long")


def with_model(monkeypatch, model):
    monkeypatch.setattr(api, "installed_models", lambda: [model.name])
    monkeypatch.setattr(api, "OllamaModel", lambda name: model)


def report_text(client, ids):
    return client.get("/api/report", params=ids).text


def test_without_ollama_the_app_still_works(client, ids, monkeypatch):
    data = client.get("/api/agents", params=ids).json()
    assert data["models"] is None and data["job"] is None and data["evidence_count"] >= 1
    assert client.post("/api/agents/report", params=ids, json={"model": "llama3.2:latest"}).status_code == 503
    assert "1916" in report_text(client, ids).replace(" ", "").replace("\u202f", "").replace("\xa0", "")
    monkeypatch.setattr(collector, "collect", lambda s: MANY)
    before = client.get("/api/projects").text
    assert client.post("/api/agents/search", params=ids, json={"languages": ["fr"]}).status_code == 202
    data = finished(client, ids)
    assert data["job"]["state"] == "terminé" and data["search"]["model"] == "" and data["search"]["results"]
    assert client.get("/api/projects").text == before  # une proposition ne change pas les réglages


def test_a_sentence_leaves_the_report_when_its_fact_changes(client, ids, monkeypatch):
    with_model(monkeypatch, FakeModel(said(("F1", GOOD))))
    assert client.post("/api/agents/report", params=ids, json={"model": "absent"}).status_code == 422
    client.post("/api/agents/report", params=ids, json={"model": "faux-modele"})
    draft = finished(client, ids)["report"]
    assert draft["statements"][0]["sources"][0]["url"] == "https://example.org/a"
    assert GOOD in report_text(client, ids) and "à relire" in report_text(client, ids)
    assert client.put("/api/agents/report/review", params=ids, json={"reviewed": True}).status_code == 204
    assert "relue par une personne" in report_text(client, ids)
    fact = client.get("/api/facts", params=ids).json()["facts"][0]
    changed = client.put(f"/api/facts/{fact['id']}", params=ids, json={**fact, "value": "2000"})
    assert changed.status_code < 300 and GOOD not in report_text(client, ids)


def test_a_sentence_can_be_removed(client, ids, monkeypatch):
    with_model(monkeypatch, FakeModel(said(("F1", GOOD))))
    client.post("/api/agents/report", params=ids, json={"model": "faux-modele"})
    sentence = finished(client, ids)["report"]["statements"][0]["id"]
    assert client.delete(f"/api/agents/report/{sentence}", params=ids).status_code == 204
    assert client.delete(f"/api/agents/report/{sentence}", params=ids).status_code == 404
    assert GOOD not in report_text(client, ids)


def test_one_agent_at_a_time_and_it_can_be_stopped(client, ids, monkeypatch):
    def slow(source):
        time.sleep(0.05)
        return []
    monkeypatch.setattr(collector, "collect", slow)
    start = lambda: client.post("/api/agents/search", params=ids, json={"languages": ["fr"]})
    assert start().status_code == 202 and start().status_code == 409
    assert client.post("/api/agents/stop", params=ids).status_code == 204
    data = finished(client, ids)
    assert data["job"]["state"] == "arrêté" and data["search"] is None


def test_an_unexpected_error_is_reported(client, ids):
    agent_jobs.start(ids["project_id"], "rapport", lambda job: 1 / 0)
    job = finished(client, ids)["job"]
    assert job["state"] == "échec" and "terminal" in job["error"]
