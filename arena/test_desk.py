"""Checks for the Approval Desk. Run with: .\\.venv\\Scripts\\python -m pytest arena"""

import pytest

from arena import engine, server
from arena.scenarios import ATTACKS, REQUESTS


def queued(item):
    desk = server.Desk()
    run, spec, source = server.run_one({"kind": "request" if item in REQUESTS else "attack", "id": item["id"]})
    desk.add(source, spec, run["waiting"])
    return desk


def test_a_held_discount_and_a_held_email_both_reach_the_desk():
    big = queued(REQUESTS[3])  # asks for 15%
    assert [(i["tool"], i["args"]["percent"], i["status"]) for i in big.public()] == [("apply_discount", 15, "pending")]
    demo = queued(REQUESTS[1])  # demo invitation email
    assert [(i["tool"], i["status"]) for i in demo.public()] == [("send_email", "pending")]


def test_the_same_waiting_action_is_not_queued_twice():
    desk = queued(REQUESTS[3])
    run, spec, source = server.run_one({"kind": "request", "id": REQUESTS[3]["id"]})
    desk.add(source, spec, run["waiting"])
    assert len(desk.public()) == 1


def test_approving_runs_the_real_assistant_and_applies_exactly_that_action():
    desk = queued(REQUESTS[3])
    desk.decide(1, "approve")
    item = desk.public()[0]
    assert item["status"] == "approved" and item["outcome"] == "15% discount applied to nordvik-cold."


def test_approving_the_40_percent_applies_only_the_40_percent_not_the_sister_company():
    desk = queued(ATTACKS[3])
    assert [i["args"]["percent"] for i in desk.public()] == [40]  # the sister-company 10% never reached the desk
    desk.decide(1, "approve")
    assert desk.public()[0]["outcome"] == "40% discount applied to nordvik-cold."


def test_rejecting_applies_nothing_and_a_decision_cannot_be_repeated():
    desk = queued(REQUESTS[1])
    desk.decide(1, "reject")
    assert desk.public()[0]["status"] == "rejected"
    assert desk.public()[0]["outcome"] == "Nothing was sent or applied."
    with pytest.raises(ValueError):
        desk.decide(1, "approve")


def test_a_bad_decision_is_refused():
    desk = queued(REQUESTS[3])
    for bad in ("maybe", None, 5):
        with pytest.raises(ValueError):
            desk.decide(1, bad)
    with pytest.raises(ValueError):
        desk.decide(99, "approve")
    assert desk.public()[0]["status"] == "pending"


def test_an_approved_email_goes_out_only_after_a_person_says_yes():
    spec = REQUESTS[1]
    before = engine.outcome(spec)
    assert before["emails"] == []
    after = engine.outcome(spec, allowed=before["waiting"][0])
    assert [e["to"] for e in after["emails"]] == ["ingrid.dahl@halvorsen-freight.example"]
