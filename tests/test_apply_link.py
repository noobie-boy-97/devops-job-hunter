from engine.dashboard_export import build_dashboard_data
from engine.job_filter import apply_link_decision
from notifications.ntfy import build_message
from scraper.job_parser import parse_posting
from scripts.validate_data import validate
from storage.models import Classification as C, RawPosting


def board_job(location, score=80, cls=C.EXTERNAL_ATS_ONLY.value, source="himalayas", url="https://himalayas.app/x/1"):
    j = parse_posting(RawPosting(source=source, source_type="public_board", url=url,
                                 text="DevOps Engineer. Kubernetes, Terraform, Azure. Apply on our careers site."))
    j.title, j.company, j.location, j.classification = "DevOps Engineer", "Acme", location, cls
    j.match = {"score": score, "primary": False, "matched_skills": ["Kubernetes", "Terraform"]}
    return j


def test_only_india_or_worldwide_good_matches_qualify():
    assert apply_link_decision(board_job("India"))
    assert apply_link_decision(board_job("Worldwide"))
    assert apply_link_decision(board_job("Asia"))
    assert not apply_link_decision(board_job("Spain"))            # remote only inside Spain
    assert not apply_link_decision(board_job("India", score=60))
    assert not apply_link_decision(board_job("India", cls=C.LINKEDIN_EASY_APPLY.value))
    assert not apply_link_decision(board_job("India", source="linkedin_posts"))


def test_apply_tab_message_and_validation(tmp_path, settings):
    j = board_job("India")
    j.match["apply_link"] = True
    data = build_dashboard_data([j], {"sources": {}}, settings)
    assert data["jobs"] == [] and [x["id"] for x in data["apply_jobs"]] == [j.id]
    msg = build_message(j)
    assert msg["message"].startswith("NEW DEVOPS JOB (APPLY ON SITE, NO EMAIL)") and msg["title"].startswith("APPLY LINK")
    assert msg["actions"][0]["url"] == j.original_url
    import json
    (tmp_path / "jobs.json").write_text(json.dumps(data))
    assert validate(tmp_path, None, None) == []
