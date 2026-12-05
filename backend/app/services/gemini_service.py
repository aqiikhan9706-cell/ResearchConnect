import logging
import re

from google import genai
from google.genai import types
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.models.ai_match import AIProfileAnalysis
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.project import ResearchProject
from app.schemas.ai_match import AIAnalysisStructured, GeminiPairSemanticEval
from app.services.profile_service import parse_csv_items

logger = logging.getLogger(__name__)

# Domain semantic map for deterministic fallback when Gemini API is unavailable
_SEMANTIC_CLUSTERS: dict[str, set[str]] = {
    "sustainable chemistry": {
        "green chemistry",
        "environmentally friendly chemical processes",
        "eco-friendly chemistry",
        "catalysis",
        "clean synthesis",
        "biodegradable polymers",
        "renewable feedstocks",
        "chemical engineering",
    },
    "machine learning": {
        "artificial intelligence",
        "deep learning",
        "neural networks",
        "computer vision",
        "nlp",
        "natural language processing",
        "data science",
        "predictive modeling",
        "pytorch",
        "tensorflow",
    },
    "bioinformatics": {
        "computational biology",
        "genomics",
        "proteomics",
        "biomedical data",
        "molecular biology",
        "sequence analysis",
        "biostatistics",
    },
    "renewable energy": {
        "solar cells",
        "photovoltaics",
        "battery storage",
        "clean energy",
        "grid optimization",
        "hydrogen fuel",
        "sustainable power",
    },
    "cybersecurity": {
        "network security",
        "cryptography",
        "intrusion detection",
        "privacy",
        "secure systems",
        "vulnerability analysis",
    },
    "robotics": {
        "autonomous systems",
        "control theory",
        "embedded systems",
        "mechatronics",
        "ros",
        "computer vision",
    },
}


def _get_gemini_client() -> genai.Client | None:
    if not settings.is_gemini_configured:
        return None
    return genai.Client(api_key=settings.GEMINI_API_KEY.strip())


def _call_gemini_structured(prompt: str, schema_cls: type[BaseModel]) -> BaseModel | None:
    """Call Google Gemini API with structured JSON output validated by Pydantic."""
    client = _get_gemini_client()
    if client is None:
        return None

    try:
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema_cls,
                temperature=0.2,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            return None
        return schema_cls.model_validate_json(raw_text)
    except Exception as exc:
        logger.warning("Gemini API structured call failed; using deterministic fallback: %s", exc)
        return None


def _expand_semantic_terms(text: str) -> list[str]:
    lowered = text.lower()
    expanded: list[str] = []
    for canonical, related in _SEMANTIC_CLUSTERS.items():
        if canonical in lowered or any(term in lowered for term in related):
            expanded.append(canonical)
            for term in sorted(related):
                if term not in expanded:
                    expanded.append(term)
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9\+\-#]{2,}", lowered)
    stopwords = {
        "the", "and", "for", "with", "that", "this", "from", "into", "using",
        "research", "project", "student", "university", "department", "experience",
    }
    for tok in tokens:
        if tok not in stopwords and tok not in expanded:
            expanded.append(tok)
    return expanded[:25]


def _fallback_student_analysis(profile: StudentProfile) -> AIAnalysisStructured:
    skills = parse_csv_items(
        ", ".join(
            filter(
                None,
                [
                    profile.technical_skills_text,
                    profile.programming_skills_text,
                    profile.laboratory_skills_text,
                ],
            )
        )
    )
    interests = parse_csv_items(profile.research_interests_text)
    combined_text = " ".join(
        [
            profile.department or "",
            profile.degree_program or "",
            profile.research_interests_text or "",
            profile.previous_projects or "",
            profile.research_experience or "",
            profile.academic_biography or "",
        ]
    )
    keywords = _expand_semantic_terms(combined_text)
    strengths = []
    if skills:
        strengths.append(f"Demonstrates {len(skills)} documented technical/lab/programming skills.")
    if (profile.previous_projects or "").strip():
        strengths.append("Has prior hands-on academic or project work.")
    if (profile.research_experience or "").strip():
        strengths.append("Brings prior research exposure.")
    if not strengths:
        strengths.append("Profile initialized; add projects and skills for deeper assessment.")

    suggestions = []
    if len(skills) < 3:
        suggestions.append("Add more specific technical, programming, or laboratory skills.")
    if not (profile.research_interests_text or "").strip():
        suggestions.append("Specify clear research interests to improve semantic matching.")
    if not (profile.research_experience or "").strip():
        suggestions.append("Document coursework, lab work, or independent research experience.")
    if not suggestions:
        suggestions.append("Continue keeping publications, coursework, and availability current.")

    return AIAnalysisStructured(
        summary=(
            f"{profile.full_name} is a {profile.academic_level} student in "
            f"{profile.department or 'their department'} at {profile.university or 'their university'} "
            f"focusing on {', '.join(interests[:4]) or 'academic research'}. "
            "[Fallback deterministic summary — configure GEMINI_API_KEY for full AI synthesis.]"
        ),
        extracted_domains=interests[:10] or ([profile.department] if profile.department else []),
        extracted_skills=skills[:25],
        semantic_keywords=keywords[:20],
        strengths=strengths,
        skill_gaps_or_suggestions=suggestions,
        academic_readiness_level=profile.academic_level or "undergraduate",
    )


def _fallback_researcher_analysis(profile: ResearcherProfile) -> AIAnalysisStructured:
    skills = parse_csv_items(profile.technical_skills_text)
    interests = parse_csv_items(
        ", ".join(filter(None, [profile.research_specialization, profile.research_interests_text]))
    )
    combined_text = " ".join(
        [
            profile.department or "",
            profile.research_specialization or "",
            profile.research_interests_text or "",
            profile.publications or "",
            profile.research_experience or "",
        ]
    )
    keywords = _expand_semantic_terms(combined_text)
    return AIAnalysisStructured(
        summary=(
            f"{profile.full_name} ({profile.designation or 'Researcher'}) at "
            f"{profile.institution or 'their institution'} specializes in "
            f"{profile.research_specialization or ', '.join(interests[:3]) or 'academic research'}. "
            "[Fallback deterministic summary — configure GEMINI_API_KEY for full AI synthesis.]"
        ),
        extracted_domains=interests[:10],
        extracted_skills=skills[:25],
        semantic_keywords=keywords[:20],
        strengths=[
            f"Active investigator in {profile.research_specialization or profile.department or 'research'}."
        ],
        skill_gaps_or_suggestions=[
            "Publish detailed project skill requirements to attract well-aligned students."
        ],
        academic_readiness_level="principal_investigator",
    )


def _fallback_project_analysis(project: ResearchProject) -> AIAnalysisStructured:
    skills = parse_csv_items(project.required_skills_text)
    combined_text = " ".join(
        [project.title, project.research_field, project.description, project.required_skills_text]
    )
    keywords = _expand_semantic_terms(combined_text)
    return AIAnalysisStructured(
        summary=(
            f"Project '{project.title}' in {project.research_field} requires "
            f"{', '.join(skills[:5]) or 'relevant domain background'}. "
            "[Fallback deterministic summary — configure GEMINI_API_KEY for full AI synthesis.]"
        ),
        extracted_domains=[project.research_field],
        extracted_skills=skills[:25],
        semantic_keywords=keywords[:20],
        strengths=[f"Structured project targeting {project.required_academic_level} researchers."],
        skill_gaps_or_suggestions=[
            "Ensure required skills and expected weekly commitment remain up to date."
        ],
        academic_readiness_level=project.required_academic_level or "any",
    )


def upsert_ai_analysis(
    db: Session,
    entity_type: str,
    entity_id: int,
    structured: AIAnalysisStructured,
    source: str,
    model_name: str | None,
) -> AIProfileAnalysis:
    """Persist structured AI analysis in PostgreSQL."""
    record = (
        db.query(AIProfileAnalysis)
        .filter(
            AIProfileAnalysis.entity_type == entity_type,
            AIProfileAnalysis.entity_id == entity_id,
        )
        .first()
    )
    raw_dict = structured.model_dump()
    if record is None:
        record = AIProfileAnalysis(
            entity_type=entity_type,
            entity_id=entity_id,
            summary=structured.summary,
            extracted_domains=structured.extracted_domains,
            extracted_skills=structured.extracted_skills,
            semantic_keywords=structured.semantic_keywords,
            strengths=structured.strengths,
            skill_gaps_or_suggestions=structured.skill_gaps_or_suggestions,
            academic_readiness_level=structured.academic_readiness_level,
            source=source,
            model_name=model_name,
            raw_structured_json=raw_dict,
        )
        db.add(record)
    else:
        record.summary = structured.summary
        record.extracted_domains = structured.extracted_domains
        record.extracted_skills = structured.extracted_skills
        record.semantic_keywords = structured.semantic_keywords
        record.strengths = structured.strengths
        record.skill_gaps_or_suggestions = structured.skill_gaps_or_suggestions
        record.academic_readiness_level = structured.academic_readiness_level
        record.source = source
        record.model_name = model_name
        record.raw_structured_json = raw_dict

    db.commit()
    db.refresh(record)
    return record


def analyze_student_profile(db: Session, profile: StudentProfile) -> AIProfileAnalysis:
    """Analyze a student profile using Gemini AI (with deterministic fallback)."""
    prompt = f"""
You are an academic research advisor AI. Analyze this university student's profile and return structured JSON.
Identify semantic research domains, normalized skills, related semantic keywords (e.g., if the student studies
"environmentally friendly chemical processes", include "sustainable chemistry", "green chemistry"),
academic strengths, and actionable missing skills or improvement suggestions.

Student Profile:
- Name: {profile.full_name}
- University: {profile.university}
- Department: {profile.department}
- Degree Program: {profile.degree_program}
- Academic Level: {profile.academic_level}
- CGPA: {profile.cgpa}
- Research Interests: {profile.research_interests_text}
- Technical Skills: {profile.technical_skills_text}
- Programming Skills: {profile.programming_skills_text}
- Laboratory Skills: {profile.laboratory_skills_text}
- Previous Projects: {profile.previous_projects}
- Research Experience: {profile.research_experience}
- Academic Biography: {profile.academic_biography}
"""
    ai_result = _call_gemini_structured(prompt, AIAnalysisStructured)
    if isinstance(ai_result, AIAnalysisStructured):
        return upsert_ai_analysis(
            db, "student", profile.id, ai_result, source="gemini", model_name=settings.GEMINI_MODEL
        )
    fallback = _fallback_student_analysis(profile)
    return upsert_ai_analysis(
        db, "student", profile.id, fallback, source="deterministic_fallback", model_name=None
    )


def analyze_researcher_profile(db: Session, profile: ResearcherProfile) -> AIProfileAnalysis:
    """Analyze a researcher profile using Gemini AI (with deterministic fallback)."""
    prompt = f"""
You are an academic research advisor AI. Analyze this researcher/professor profile and return structured JSON.
Extract semantic research domains, normalized technical skills, related semantic keywords to improve student
discovery across differing phrasing, key lab strengths, and suggestions for student collaboration alignment.

Researcher Profile:
- Name: {profile.full_name}
- Institution: {profile.institution}
- Department: {profile.department}
- Designation: {profile.designation}
- Research Specialization: {profile.research_specialization}
- Research Interests: {profile.research_interests_text}
- Technical Skills: {profile.technical_skills_text}
- Publications: {profile.publications}
- Research Experience: {profile.research_experience}
- Collaboration Preferences: {profile.collaboration_preferences}
"""
    ai_result = _call_gemini_structured(prompt, AIAnalysisStructured)
    if isinstance(ai_result, AIAnalysisStructured):
        return upsert_ai_analysis(
            db, "researcher", profile.id, ai_result, source="gemini", model_name=settings.GEMINI_MODEL
        )
    fallback = _fallback_researcher_analysis(profile)
    return upsert_ai_analysis(
        db, "researcher", profile.id, fallback, source="deterministic_fallback", model_name=None
    )


def analyze_project(db: Session, project: ResearchProject) -> AIProfileAnalysis:
    """Analyze a research project using Gemini AI (with deterministic fallback)."""
    prompt = f"""
You are an academic research advisor AI. Analyze this research project and return structured JSON.
Extract core and adjacent research domains, normalized required skills, semantic keywords (so students using
related terminology can match), project highlights, and skill preparation tips for applicants.

Research Project:
- Title: {project.title}
- Research Field: {project.research_field}
- Institution: {project.institution}
- Department: {project.department}
- Required Academic Level: {project.required_academic_level}
- Required Skills: {project.required_skills_text}
- Required Experience: {project.required_experience}
- Description: {project.description}
"""
    ai_result = _call_gemini_structured(prompt, AIAnalysisStructured)
    if isinstance(ai_result, AIAnalysisStructured):
        return upsert_ai_analysis(
            db, "project", project.id, ai_result, source="gemini", model_name=settings.GEMINI_MODEL
        )
    fallback = _fallback_project_analysis(project)
    return upsert_ai_analysis(
        db, "project", project.id, fallback, source="deterministic_fallback", model_name=None
    )


def evaluate_semantic_pair(
    student_payload: dict, target_payload: dict, target_type: str
) -> tuple[GeminiPairSemanticEval | None, str | None]:
    """Ask Gemini to evaluate semantic alignment and produce a grounded explanation."""
    if not settings.is_gemini_configured:
        return None, "Deterministic Fallback Mode (GEMINI_API_KEY not configured)"

    prompt = f"""
You are an academic collaboration matching assistant.
Compare the student profile against the {target_type} below.
Evaluate semantic similarity carefully even when exact keywords differ (for example,
"environmentally friendly chemical processes" aligns strongly with "sustainable chemistry" or "green chemistry").
Do NOT claim the score is a probability of acceptance or success. Base your explanation strictly on the provided facts.

Student Profile:
{student_payload}

Target {target_type}:
{target_payload}
"""
    result = _call_gemini_structured(prompt, GeminiPairSemanticEval)
    if isinstance(result, GeminiPairSemanticEval):
        return result, None
    return None, "Deterministic Fallback Mode (Gemini AI temporarily unavailable)"
