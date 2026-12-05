import re
from sqlalchemy.orm import Session

from app.models.ai_match import AIProfileAnalysis, Match
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.project import ResearchProject
from app.services.gemini_service import (
    _expand_semantic_terms,
    evaluate_semantic_pair,
)
from app.services.profile_service import parse_csv_items

# Deterministic hybrid scoring weights (must sum to 1.0)
WEIGHT_RESEARCH_FIELD = 0.30
WEIGHT_SKILLS = 0.25
WEIGHT_INTERESTS = 0.20
WEIGHT_ACADEMIC = 0.15
WEIGHT_AVAILABILITY = 0.10

_LEVEL_RANK = {
    "any": 0,
    "undergraduate": 1,
    "masters": 2,
    "phd": 3,
    "postdoc": 4,
}


def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-zA-Z0-9\+\#\-]{2,}", (text or "").lower()))
    stopwords = {
        "and", "the", "for", "with", "that", "this", "from", "into", "using", "based",
        "research", "study", "project", "skills", "experience", "university", "department",
    }
    return tokens - stopwords


def _jaccard_percent(set_a: set[str], set_b: set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    union = set_a | set_b
    if not union:
        return 0.0
    overlap = len(set_a & set_b)
    # Use a softer denominator (min length + union blend) so concise queries aren't unfairly penalized
    min_len = min(len(set_a), len(set_b))
    soft_score = (overlap / min_len) * 70.0 + (overlap / len(union)) * 30.0
    return round(min(100.0, soft_score), 1)


def _get_cached_analysis(db: Session, entity_type: str, entity_id: int) -> AIProfileAnalysis | None:
    return (
        db.query(AIProfileAnalysis)
        .filter(
            AIProfileAnalysis.entity_type == entity_type,
            AIProfileAnalysis.entity_id == entity_id,
        )
        .first()
    )


def _student_skill_list(student: StudentProfile) -> list[str]:
    return parse_csv_items(
        ", ".join(
            filter(
                None,
                [
                    student.technical_skills_text,
                    student.programming_skills_text,
                    student.laboratory_skills_text,
                ],
            )
        )
    )


def _evaluate_eligibility_for_project(
    student: StudentProfile, project: ResearchProject
) -> tuple[bool, list[str], float, str]:
    """Check mandatory eligibility separately and calculate academic compatibility score (0-100)."""
    reasons: list[str] = []
    passed = True

    req_level = (project.required_academic_level or "any").lower()
    stu_level = (student.academic_level or "undergraduate").lower()
    req_rank = _LEVEL_RANK.get(req_level, 0)
    stu_rank = _LEVEL_RANK.get(stu_level, 1)

    if req_level != "any" and stu_rank < req_rank:
        passed = False
        reasons.append(
            f"Requires academic level '{req_level}' or higher (student is '{stu_level}')."
        )

    if project.min_cgpa is not None:
        if student.cgpa is None:
            passed = False
            reasons.append(f"Minimum CGPA of {project.min_cgpa:.2f} required (student CGPA not provided).")
        elif student.cgpa < project.min_cgpa:
            passed = False
            reasons.append(
                f"Minimum CGPA of {project.min_cgpa:.2f} required (student CGPA is {student.cgpa:.2f})."
            )

    if not student.is_available:
        passed = False
        reasons.append("Student profile is currently marked unavailable for new projects.")
    elif student.availability_hours_per_week < project.weekly_hours_expected:
        reasons.append(
            f"Student has {student.availability_hours_per_week} hrs/week vs {project.weekly_hours_expected} hrs/week expected."
        )

    # Deterministic academic score (0-100)
    level_score = 100.0 if (req_level == "any" or stu_rank >= req_rank) else max(25.0, 100.0 - (req_rank - stu_rank) * 30.0)
    cgpa_score = 75.0
    if student.cgpa is not None:
        if project.min_cgpa is not None and project.min_cgpa > 0:
            cgpa_score = 100.0 if student.cgpa >= project.min_cgpa else max(20.0, (student.cgpa / project.min_cgpa) * 80.0)
        else:
            cgpa_score = min(100.0, (student.cgpa / 4.0) * 100.0)

    exp_bonus = 10.0 if (student.research_experience or "").strip() or (student.previous_projects or "").strip() else 0.0
    academic_score = round(min(100.0, 0.55 * level_score + 0.35 * cgpa_score + exp_bonus), 1)

    if passed and not reasons:
        reasons.append("Meets all mandatory academic and availability requirements.")
        compat_label = f"Eligible ({stu_level.title()})"
    elif passed:
        compat_label = f"Eligible with time-commitment note ({stu_level.title()})"
    else:
        compat_label = f"Eligibility check flagged ({stu_level.title()})"

    return passed, reasons, academic_score, compat_label


def _compute_availability_score(student: StudentProfile, expected_hours: int = 10) -> float:
    if not student.is_available:
        return 0.0
    if expected_hours <= 0:
        return 100.0
    ratio = student.availability_hours_per_week / expected_hours
    return round(min(100.0, max(20.0, ratio * 100.0)), 1)


def compute_student_project_match(
    db: Session,
    student: StudentProfile,
    project: ResearchProject,
    use_gemini: bool = True,
) -> Match:
    """Compute and persist a hybrid deterministic + Gemini AI match between a student and project."""
    student_skills = _student_skill_list(student)
    project_skills = parse_csv_items(project.required_skills_text)

    stu_skill_norm = {s.lower(): s for s in student_skills}
    proj_skill_norm = {s.lower(): s for s in project_skills}

    exact_matched = [proj_skill_norm[k] for k in proj_skill_norm if k in stu_skill_norm]
    missing_skills = [proj_skill_norm[k] for k in proj_skill_norm if k not in stu_skill_norm]

    # Deterministic skill score
    if proj_skill_norm:
        det_skills_score = round((len(exact_matched) / len(proj_skill_norm)) * 100.0, 1)
    else:
        det_skills_score = 70.0 if stu_skill_norm else 40.0

    # Semantic tokens from student & project + cached AI analyses
    stu_ai = _get_cached_analysis(db, "student", student.id)
    proj_ai = _get_cached_analysis(db, "project", project.id)

    stu_field_tokens = _tokenize(
        f"{student.department} {student.degree_program} {student.research_interests_text}"
    ) | set(t.lower() for t in _expand_semantic_terms(student.research_interests_text))
    if stu_ai:
        stu_field_tokens |= {t.lower() for t in (stu_ai.extracted_domains + stu_ai.semantic_keywords)}

    proj_field_tokens = _tokenize(
        f"{project.research_field} {project.title} {project.description}"
    ) | set(t.lower() for t in _expand_semantic_terms(f"{project.research_field} {project.description}"))
    if proj_ai:
        proj_field_tokens |= {t.lower() for t in (proj_ai.extracted_domains + proj_ai.semantic_keywords)}

    det_field_score = _jaccard_percent(stu_field_tokens, proj_field_tokens)

    stu_interest_tokens = _tokenize(
        f"{student.research_interests_text} {student.previous_projects} {student.academic_biography}"
    ) | set(t.lower() for t in _expand_semantic_terms(student.research_interests_text))
    proj_interest_tokens = _tokenize(
        f"{project.title} {project.research_field} {project.description}"
    ) | set(t.lower() for t in _expand_semantic_terms(f"{project.research_field} {project.description}"))

    det_interest_score = _jaccard_percent(stu_interest_tokens, proj_interest_tokens)

    elig_passed, elig_reasons, academic_score, academic_compat = _evaluate_eligibility_for_project(
        student, project
    )
    availability_score = _compute_availability_score(student, project.weekly_hours_expected)

    used_ai = False
    fallback_label: str | None = None
    ai_explanation = ""
    interest_compat_label = (
        "Strong thematic alignment" if det_interest_score >= 65
        else "Moderate thematic overlap" if det_interest_score >= 35
        else "Exploratory fit"
    )
    final_matching_skills = list(exact_matched)
    final_missing_skills = list(missing_skills)

    field_score = det_field_score
    interests_score = det_interest_score
    skills_score = det_skills_score

    if use_gemini:
        student_payload = {
            "name": student.full_name,
            "department": student.department,
            "degree_program": student.degree_program,
            "academic_level": student.academic_level,
            "research_interests": student.research_interests_text,
            "skills": student_skills,
            "previous_projects": student.previous_projects,
            "research_experience": student.research_experience,
        }
        target_payload = {
            "title": project.title,
            "research_field": project.research_field,
            "required_skills": project_skills,
            "required_academic_level": project.required_academic_level,
            "description": project.description,
        }
        sem_eval, fallback_reason = evaluate_semantic_pair(student_payload, target_payload, "research project")
        if sem_eval is not None:
            used_ai = True
            # Blend Gemini semantic similarity with deterministic overlap (deterministic stays anchored)
            field_score = round(0.45 * det_field_score + 0.55 * sem_eval.semantic_field_similarity, 1)
            interests_score = round(0.45 * det_interest_score + 0.55 * sem_eval.semantic_interest_similarity, 1)
            # Merge semantic matched skills without losing exact matches
            for sk in sem_eval.semantic_matched_skills:
                if sk not in final_matching_skills:
                    final_matching_skills.append(sk)
            if proj_skill_norm:
                matched_lower = {m.lower() for m in final_matching_skills}
                skills_score = round(
                    min(100.0, (len(matched_lower & set(proj_skill_norm)) / len(proj_skill_norm)) * 100.0),
                    1,
                )
            if sem_eval.missing_skills:
                final_missing_skills = sem_eval.missing_skills
            interest_compat_label = sem_eval.research_interest_compatibility or interest_compat_label
            if sem_eval.academic_compatibility:
                academic_compat = sem_eval.academic_compatibility
            ai_explanation = sem_eval.explanation
        else:
            fallback_label = fallback_reason
    else:
        fallback_label = "Deterministic Matching Mode"

    if not ai_explanation:
        ai_explanation = (
            f"Deterministic hybrid score computed across research field ({field_score}%), "
            f"skills ({skills_score}%), interests ({interests_score}%), academic fit ({academic_score}%), "
            f"and availability ({availability_score}%). "
            + (
                f"Matched skills: {', '.join(final_matching_skills)}. "
                if final_matching_skills
                else "No exact skill overlap detected yet. "
            )
            + (
                f"Missing skills to develop: {', '.join(final_missing_skills)}."
                if final_missing_skills
                else ""
            )
        )

    overall_score = round(
        WEIGHT_RESEARCH_FIELD * field_score
        + WEIGHT_SKILLS * skills_score
        + WEIGHT_INTERESTS * interests_score
        + WEIGHT_ACADEMIC * academic_score
        + WEIGHT_AVAILABILITY * availability_score,
        1,
    )

    match = (
        db.query(Match)
        .filter(
            Match.match_type == "student_project",
            Match.student_id == student.id,
            Match.project_id == project.id,
        )
        .first()
    )
    if match is None:
        match = Match(
            match_type="student_project",
            student_id=student.id,
            project_id=project.id,
            researcher_id=project.researcher_id,
            overall_score=overall_score,
            research_field_score=field_score,
            skills_score=skills_score,
            interests_score=interests_score,
            academic_score=academic_score,
            availability_score=availability_score,
            eligibility_passed=elig_passed,
            eligibility_reasons=elig_reasons,
            matching_skills=final_matching_skills,
            missing_skills=final_missing_skills,
            research_interest_compatibility=interest_compat_label[:255],
            academic_compatibility=academic_compat[:255],
            ai_explanation=ai_explanation,
            used_ai=used_ai,
            fallback_label=fallback_label,
        )
        db.add(match)
    else:
        match.researcher_id = project.researcher_id
        match.overall_score = overall_score
        match.research_field_score = field_score
        match.skills_score = skills_score
        match.interests_score = interests_score
        match.academic_score = academic_score
        match.availability_score = availability_score
        match.eligibility_passed = elig_passed
        match.eligibility_reasons = elig_reasons
        match.matching_skills = final_matching_skills
        match.missing_skills = final_missing_skills
        match.research_interest_compatibility = interest_compat_label[:255]
        match.academic_compatibility = academic_compat[:255]
        match.ai_explanation = ai_explanation
        match.used_ai = used_ai
        match.fallback_label = fallback_label

    db.commit()
    db.refresh(match)
    return match


def compute_student_researcher_match(
    db: Session,
    student: StudentProfile,
    researcher: ResearcherProfile,
    use_gemini: bool = True,
) -> Match:
    """Compute and persist a hybrid match between a student and a researcher."""
    student_skills = _student_skill_list(student)
    res_skills = parse_csv_items(researcher.technical_skills_text)

    stu_skill_norm = {s.lower(): s for s in student_skills}
    res_skill_norm = {s.lower(): s for s in res_skills}

    exact_matched = [res_skill_norm[k] for k in res_skill_norm if k in stu_skill_norm]
    missing_skills = [res_skill_norm[k] for k in res_skill_norm if k not in stu_skill_norm]

    det_skills_score = (
        round((len(exact_matched) / len(res_skill_norm)) * 100.0, 1)
        if res_skill_norm
        else (70.0 if stu_skill_norm else 40.0)
    )

    stu_ai = _get_cached_analysis(db, "student", student.id)
    res_ai = _get_cached_analysis(db, "researcher", researcher.id)

    stu_tokens = _tokenize(
        f"{student.department} {student.research_interests_text}"
    ) | set(t.lower() for t in _expand_semantic_terms(student.research_interests_text))
    if stu_ai:
        stu_tokens |= {t.lower() for t in (stu_ai.extracted_domains + stu_ai.semantic_keywords)}

    res_tokens = _tokenize(
        f"{researcher.department} {researcher.research_specialization} {researcher.research_interests_text}"
    ) | set(
        t.lower()
        for t in _expand_semantic_terms(
            f"{researcher.research_specialization} {researcher.research_interests_text}"
        )
    )
    if res_ai:
        res_tokens |= {t.lower() for t in (res_ai.extracted_domains + res_ai.semantic_keywords)}

    det_field_score = _jaccard_percent(stu_tokens, res_tokens)
    det_interest_score = _jaccard_percent(
        _tokenize(student.research_interests_text) | set(t.lower() for t in _expand_semantic_terms(student.research_interests_text)),
        _tokenize(f"{researcher.research_specialization} {researcher.research_interests_text}")
        | set(t.lower() for t in _expand_semantic_terms(f"{researcher.research_specialization} {researcher.research_interests_text}")),
    )

    academic_score = 80.0 if (student.cgpa is None or student.cgpa >= 3.0) else 65.0
    if (student.research_experience or "").strip():
        academic_score = min(100.0, academic_score + 15.0)
    availability_score = _compute_availability_score(student, 10) if researcher.accepting_students else 30.0
    elig_passed = student.is_available and researcher.accepting_students
    elig_reasons = (
        ["Both student and researcher are open to collaboration."]
        if elig_passed
        else ["One party is not currently marked available for new collaborations."]
    )

    used_ai = False
    fallback_label: str | None = None
    ai_explanation = ""
    field_score = det_field_score
    interests_score = det_interest_score
    skills_score = det_skills_score
    final_matching_skills = list(exact_matched)
    final_missing_skills = list(missing_skills)
    interest_compat_label = (
        "Strong domain synergy" if det_interest_score >= 65
        else "Moderate overlap" if det_interest_score >= 35
        else "Exploratory mentorship fit"
    )
    academic_compat = f"Student ({student.academic_level.title()}) / {researcher.designation or 'Researcher'}"

    if use_gemini:
        student_payload = {
            "name": student.full_name,
            "department": student.department,
            "academic_level": student.academic_level,
            "research_interests": student.research_interests_text,
            "skills": student_skills,
            "research_experience": student.research_experience,
        }
        target_payload = {
            "name": researcher.full_name,
            "designation": researcher.designation,
            "institution": researcher.institution,
            "department": researcher.department,
            "specialization": researcher.research_specialization,
            "research_interests": researcher.research_interests_text,
            "technical_skills": res_skills,
        }
        sem_eval, fallback_reason = evaluate_semantic_pair(student_payload, target_payload, "researcher profile")
        if sem_eval is not None:
            used_ai = True
            field_score = round(0.45 * det_field_score + 0.55 * sem_eval.semantic_field_similarity, 1)
            interests_score = round(0.45 * det_interest_score + 0.55 * sem_eval.semantic_interest_similarity, 1)
            for sk in sem_eval.semantic_matched_skills:
                if sk not in final_matching_skills:
                    final_matching_skills.append(sk)
            if sem_eval.missing_skills:
                final_missing_skills = sem_eval.missing_skills
            interest_compat_label = sem_eval.research_interest_compatibility or interest_compat_label
            academic_compat = sem_eval.academic_compatibility or academic_compat
            ai_explanation = sem_eval.explanation
        else:
            fallback_label = fallback_reason
    else:
        fallback_label = "Deterministic Matching Mode"

    if not ai_explanation:
        ai_explanation = (
            f"Deterministic alignment with {researcher.full_name} ({researcher.research_specialization or researcher.department}): "
            f"field similarity {field_score}%, skills {skills_score}%, interests {interests_score}%."
        )

    overall_score = round(
        WEIGHT_RESEARCH_FIELD * field_score
        + WEIGHT_SKILLS * skills_score
        + WEIGHT_INTERESTS * interests_score
        + WEIGHT_ACADEMIC * academic_score
        + WEIGHT_AVAILABILITY * availability_score,
        1,
    )

    match = (
        db.query(Match)
        .filter(
            Match.match_type == "student_researcher",
            Match.student_id == student.id,
            Match.researcher_id == researcher.id,
        )
        .first()
    )
    if match is None:
        match = Match(
            match_type="student_researcher",
            student_id=student.id,
            project_id=None,
            researcher_id=researcher.id,
            overall_score=overall_score,
            research_field_score=field_score,
            skills_score=skills_score,
            interests_score=interests_score,
            academic_score=academic_score,
            availability_score=availability_score,
            eligibility_passed=elig_passed,
            eligibility_reasons=elig_reasons,
            matching_skills=final_matching_skills,
            missing_skills=final_missing_skills,
            research_interest_compatibility=interest_compat_label[:255],
            academic_compatibility=academic_compat[:255],
            ai_explanation=ai_explanation,
            used_ai=used_ai,
            fallback_label=fallback_label,
        )
        db.add(match)
    else:
        match.overall_score = overall_score
        match.research_field_score = field_score
        match.skills_score = skills_score
        match.interests_score = interests_score
        match.academic_score = academic_score
        match.availability_score = availability_score
        match.eligibility_passed = elig_passed
        match.eligibility_reasons = elig_reasons
        match.matching_skills = final_matching_skills
        match.missing_skills = final_missing_skills
        match.research_interest_compatibility = interest_compat_label[:255]
        match.academic_compatibility = academic_compat[:255]
        match.ai_explanation = ai_explanation
        match.used_ai = used_ai
        match.fallback_label = fallback_label

    db.commit()
    db.refresh(match)
    return match
