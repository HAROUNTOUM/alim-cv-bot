"""Unit tests for Intent Router across English, French, and Arabic."""

from pathlib import Path
import pytest
from app.intent_router import IntentRouter

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
router = IntentRouter(config_path=CONFIG_DIR / "intents.json")

def test_contact_intent_multilingual():
    assert router.route("How can I contact Abdelalim?", lang="en") == "contact"
    assert router.route("What is his email address?", lang="en") == "contact"
    assert router.route("Comment puis-je le contacter pour un entretien ?", lang="fr") == "contact"
    assert router.route("كيف يمكنني التواصل معه عبر البريد؟", lang="ar") == "contact"
    assert router.route("أريد توظيف عبد العليم", lang="ar") == "contact"

def test_projects_intent_multilingual():
    assert router.route("Show me his recent projects", lang="en") == "projects"
    assert router.route("Did he build DZTabib or AgroGold?", lang="en") == "projects"
    assert router.route("Quels sont ses projets et realisations ?", lang="fr") == "projects"
    assert router.route("ما هي أبرز مشاريع وأعمال عبد العليم؟", lang="ar") == "projects"

def test_skills_intent_multilingual():
    assert router.route("What programming languages and frameworks does he use?", lang="en") == "skills"
    assert router.route("Does he know FastAPI and Docker?", lang="en") == "skills"
    assert router.route("Quelles sont ses competences en backend ?", lang="fr") == "skills"
    assert router.route("ما هي مهارات وتقنيات الذكاء الاصطناعي لديه؟", lang="ar") == "skills"

def test_experience_intent_multilingual():
    assert router.route("Tell me about his work experience at Ericsson", lang="en") == "experience"
    assert router.route("Quel est son parcours chez Doctome ?", lang="fr") == "experience"
    assert router.route("ما هي خبرته المهنية السابقة؟", lang="ar") == "experience"

def test_education_intent_multilingual():
    assert router.route("Where did he go to university?", lang="en") == "education"
    assert router.route("What degree is he pursuing at ESTIN?", lang="en") == "education"
    assert router.route("Quelle est sa formation a l'universite ?", lang="fr") == "education"
    assert router.route("ما هي شهاداته وتكوينه الدراسي؟", lang="ar") == "education"

def test_about_intent_multilingual():
    assert router.route("Who is Abdelalim Toum?", lang="en") == "about"
    assert router.route("Qui est Abdelalim ?", lang="fr") == "about"
    assert router.route("من هو عبد العليم طوم؟", lang="ar") == "about"

def test_off_topic_no_intent():
    assert router.route("Who won the World Cup in 1998?", lang="en") is None
    assert router.route("Quelle est la météo à Paris ?", lang="fr") is None
    assert router.route("كم يساوي محيط الدائرة؟", lang="ar") is None
