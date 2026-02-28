"""
Medical code lookup module for ICD-10, ICD-11, CPT, SNOMED CT, LOINC, and RxNorm.

Provides individual lookup functions against public APIs (NLM, WHO, SNOMED browser)
and a local CPT dictionary, with fuzzy matching for typos and synonyms.

Example usage (standalone)::

    from crewaiapp.tools.code_lookup import lookup_icd10, lookup_all, crossmap

    # Single system lookup
    result = lookup_icd10("diabetes mellitus type 2")
    # {"entity": "Type 2 diabetes mellitus without complications",
    #  "code": "E11.9", "system": "ICD-10", "confidence": 0.95}

    # All systems at once
    result = lookup_all("hypertension")
    # {"entity": "hypertension", "ICD10": "I10", "SNOMED": "38341003", ...}

    # Cross-map between systems
    result = crossmap("E11.9", source="ICD10", target="SNOMED")

Example usage (CrewAI agent)::

    from crewaiapp.tools.code_lookup import CodeLookupTool

    code_tool = CodeLookupTool()

    @agent
    def medical_coder(self) -> Agent:
        return Agent(
            config=self.agents_config['medical_coder'],
            tools=[code_tool],
            verbose=True,
        )
"""

import difflib
import json
import logging
from typing import Optional, Type

import requests
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

API_TIMEOUT = 5  # seconds per request


# ======================================================================
# Local CPT dictionary (~200 common codes)
# ======================================================================

CPT_CODES: dict[str, str] = {
    # --- Evaluation & Management ---
    "99202": "Office or other outpatient visit, new patient, straightforward MDM",
    "99203": "Office or other outpatient visit, new patient, low level MDM",
    "99204": "Office or other outpatient visit, new patient, moderate level MDM",
    "99205": "Office or other outpatient visit, new patient, high level MDM",
    "99211": "Office or other outpatient visit, established patient, may not require physician",
    "99212": "Office or other outpatient visit, established patient, straightforward MDM",
    "99213": "Office or other outpatient visit, established patient, low level MDM",
    "99214": "Office or other outpatient visit, established patient, moderate level MDM",
    "99215": "Office or other outpatient visit, established patient, high level MDM",
    "99221": "Initial hospital inpatient care, straightforward or low level MDM",
    "99222": "Initial hospital inpatient care, moderate level MDM",
    "99223": "Initial hospital inpatient care, high level MDM",
    "99231": "Subsequent hospital inpatient care, straightforward or low level MDM",
    "99232": "Subsequent hospital inpatient care, moderate level MDM",
    "99233": "Subsequent hospital inpatient care, high level MDM",
    "99238": "Hospital discharge day management, 30 minutes or less",
    "99239": "Hospital discharge day management, more than 30 minutes",
    "99281": "Emergency department visit, self-limited or minor problem",
    "99282": "Emergency department visit, low to moderate severity",
    "99283": "Emergency department visit, moderate severity",
    "99284": "Emergency department visit, high severity",
    "99285": "Emergency department visit, immediate significant threat",
    "99304": "Initial nursing facility care, straightforward or low level MDM",
    "99305": "Initial nursing facility care, moderate level MDM",
    "99306": "Initial nursing facility care, high level MDM",
    "99381": "Initial comprehensive preventive visit, infant (under 1 year)",
    "99382": "Initial comprehensive preventive visit, early childhood (1-4 years)",
    "99383": "Initial comprehensive preventive visit, late childhood (5-11 years)",
    "99384": "Initial comprehensive preventive visit, adolescent (12-17 years)",
    "99385": "Initial comprehensive preventive visit, adult (18-39 years)",
    "99386": "Initial comprehensive preventive visit, adult (40-64 years)",
    "99387": "Initial comprehensive preventive visit, adult (65 years and older)",
    "99391": "Periodic comprehensive preventive visit, infant (under 1 year)",
    "99392": "Periodic comprehensive preventive visit, early childhood (1-4 years)",
    "99393": "Periodic comprehensive preventive visit, late childhood (5-11 years)",
    "99394": "Periodic comprehensive preventive visit, adolescent (12-17 years)",
    "99395": "Periodic comprehensive preventive visit, adult (18-39 years)",
    "99396": "Periodic comprehensive preventive visit, adult (40-64 years)",
    "99397": "Periodic comprehensive preventive visit, adult (65 years and older)",
    # --- Anesthesia ---
    "00100": "Anesthesia for procedures on salivary glands",
    "00300": "Anesthesia for procedures on head, neck, and posterior trunk",
    "00400": "Anesthesia for procedures on integumentary system of extremities",
    # --- Surgery: Integumentary ---
    "10021": "Fine needle aspiration biopsy without imaging guidance, first lesion",
    "10060": "Incision and drainage of abscess, simple or single",
    "10061": "Incision and drainage of abscess, complicated or multiple",
    "10120": "Incision and removal of foreign body, subcutaneous tissues, simple",
    "10160": "Puncture aspiration of abscess, hematoma, bulla, or cyst",
    "11000": "Debridement of extensive eczematous or infected skin",
    "11042": "Debridement of subcutaneous tissue, first 20 sq cm",
    "11100": "Biopsy of skin, subcutaneous tissue, single lesion",
    "11102": "Tangential biopsy of skin, single lesion",
    "11104": "Punch biopsy of skin, single lesion",
    "11200": "Removal of skin tags, up to and including 15 lesions",
    "11300": "Shaving of epidermal or dermal lesion, trunk/arms/legs, 0.5 cm or less",
    "11400": "Excision benign lesion, trunk/arms/legs, 0.5 cm or less",
    "11600": "Excision malignant lesion, trunk/arms/legs, 0.5 cm or less",
    "12001": "Simple repair of superficial wounds, 2.5 cm or less",
    "12002": "Simple repair of superficial wounds, 2.6 to 7.5 cm",
    "12011": "Simple repair of superficial wounds, face/ears/eyelids/nose/lips, 2.5 cm or less",
    "13100": "Repair of complex wound, trunk, 1.1 to 2.5 cm",
    "15002": "Surgical preparation for skin substitute graft, trunk/arms/legs, first 100 sq cm",
    "15100": "Split-thickness autograft, trunk/arms/legs, first 100 sq cm",
    "17000": "Destruction of premalignant lesion, first lesion",
    "17110": "Destruction of benign lesions, up to 14 lesions",
    # --- Surgery: Musculoskeletal ---
    "20000": "Incision of soft tissue abscess, superficial",
    "20005": "Incision of soft tissue abscess, deep",
    "20220": "Biopsy of bone, trocar or needle, superficial",
    "20225": "Biopsy of bone, trocar or needle, deep",
    "20520": "Removal of foreign body in muscle or tendon sheath, simple",
    "20600": "Arthrocentesis aspiration and/or injection, small joint",
    "20605": "Arthrocentesis aspiration and/or injection, intermediate joint",
    "20610": "Arthrocentesis aspiration and/or injection, major joint or bursa",
    "23120": "Claviculectomy, partial",
    "27130": "Arthroplasty, acetabular and proximal femoral prosthetic replacement (total hip replacement)",
    "27236": "Open treatment of femoral fracture, proximal end, neck, internal fixation",
    "27447": "Arthroplasty, knee, condyle and plateau (total knee replacement)",
    "27570": "Manipulation of knee joint under general anesthesia",
    "27750": "Closed treatment of tibial shaft fracture without manipulation",
    "27752": "Closed treatment of tibial shaft fracture with manipulation",
    # --- Surgery: Cardiovascular ---
    "33208": "Insertion of new or replacement of permanent pacemaker with transvenous electrodes",
    "33249": "Insertion or replacement of permanent implantable defibrillator system",
    "33405": "Replacement of aortic valve with cardiopulmonary bypass",
    "33426": "Mitral valve valvuloplasty",
    "33533": "Coronary artery bypass, single arterial graft",
    "33534": "Coronary artery bypass, two arterial grafts",
    "36000": "Introduction of needle or intracatheter into vein",
    "36400": "Venipuncture under age 3, femoral or jugular vein",
    "36410": "Venipuncture, age 3 years or older",
    "36415": "Collection of venous blood by venipuncture",
    "36556": "Insertion of non-tunneled centrally inserted central venous catheter, age 5 or older",
    "36620": "Arterial catheterization or cannulation for sampling, monitoring, or transfusion",
    # --- Surgery: Digestive ---
    "42820": "Tonsillectomy and adenoidectomy, under age 12",
    "42821": "Tonsillectomy and adenoidectomy, age 12 or over",
    "43235": "Esophagogastroduodenoscopy, diagnostic, including biopsy",
    "43239": "Esophagogastroduodenoscopy with biopsy, single or multiple",
    "43249": "Esophagogastroduodenoscopy with dilation of esophagus",
    "44950": "Appendectomy",
    "44960": "Appendectomy for ruptured appendix with abscess",
    "44970": "Laparoscopy, appendectomy",
    "45378": "Colonoscopy, diagnostic",
    "45380": "Colonoscopy with biopsy, single or multiple",
    "45385": "Colonoscopy with removal of polyps by snare technique",
    "47562": "Laparoscopic cholecystectomy",
    "47563": "Laparoscopic cholecystectomy with cholangiography",
    "49505": "Repair of inguinal hernia, age 5 or older, reducible",
    "49507": "Repair of inguinal hernia, age 5 or older, incarcerated or strangulated",
    "49650": "Laparoscopic repair of inguinal hernia",
    # --- Surgery: Urinary ---
    "50590": "Lithotripsy, extracorporeal shock wave",
    "51702": "Insertion of temporary indwelling bladder catheter, simple",
    "52000": "Cystourethroscopy",
    "52601": "Transurethral electrosurgical resection of prostate (TURP)",
    "55700": "Biopsy of prostate, needle or punch",
    # --- Surgery: OB/GYN ---
    "57460": "Colposcopy with loop electrode biopsy of cervix",
    "58100": "Endometrial sampling (biopsy)",
    "58150": "Total abdominal hysterectomy",
    "58571": "Laparoscopic total hysterectomy, uterus 250g or less",
    "58661": "Laparoscopy with removal of adnexal structures (oophorectomy)",
    "59400": "Routine obstetric care including antepartum, delivery, and postpartum care",
    "59510": "Routine obstetric care after previous cesarean delivery",
    "59610": "Routine obstetric care for vaginal delivery after previous cesarean",
    # --- Surgery: Eye/Ear ---
    "65855": "Trabeculoplasty by laser surgery",
    "66821": "Discission of secondary membranous cataract, laser surgery (YAG)",
    "66984": "Extracapsular cataract removal with insertion of intraocular lens prosthesis",
    "69210": "Removal of impacted cerumen (earwax), unilateral",
    # --- Radiology ---
    "70553": "MRI brain without contrast, then with contrast",
    "71046": "Radiologic exam of chest, 2 views",
    "71250": "CT thorax without contrast",
    "71260": "CT thorax with contrast",
    "71275": "CT angiography of chest",
    "72148": "MRI lumbar spine without contrast",
    "72193": "CT pelvis with contrast",
    "73721": "MRI any joint of lower extremity without contrast",
    "74177": "CT abdomen and pelvis with contrast",
    "74178": "CT abdomen and pelvis without contrast, then with contrast",
    "76700": "Ultrasound of abdomen, complete",
    "76805": "Ultrasound, pregnant uterus, after first trimester",
    "76856": "Ultrasound of pelvis, nonobstetric, complete",
    "77065": "Diagnostic mammography, unilateral",
    "77066": "Diagnostic mammography, bilateral",
    "77067": "Screening mammography, bilateral",
    "77080": "DXA bone density study, axial skeleton",
    "78452": "Myocardial perfusion imaging (SPECT), multiple studies",
    # --- Pathology & Lab ---
    "80048": "Basic metabolic panel",
    "80050": "General health panel",
    "80053": "Comprehensive metabolic panel",
    "80061": "Lipid panel",
    "81001": "Urinalysis with microscopy, automated",
    "81003": "Urinalysis, automated without microscopy",
    "82947": "Glucose, quantitative, blood (except reagent strip)",
    "83036": "Hemoglobin A1c",
    "84443": "Thyroid stimulating hormone (TSH)",
    "85025": "Complete blood count (CBC) with differential, automated",
    "85027": "Complete blood count (CBC) without differential, automated",
    "85610": "Prothrombin time (PT)",
    "85730": "Partial thromboplastin time (PTT)",
    "86580": "Tuberculosis skin test (Mantoux)",
    "87070": "Culture, bacterial, any source except urine, blood, or stool",
    "87086": "Culture, bacterial, urine, quantitative",
    "87491": "Chlamydia trachomatis, amplified probe technique",
    "87591": "Neisseria gonorrhoeae, amplified probe technique",
    "87804": "Influenza virus assay with direct optical observation",
    "87880": "Streptococcus group A, direct optical observation",
    "88305": "Level IV surgical pathology, gross and microscopic examination",
    # --- Medicine ---
    "90471": "Immunization administration, first vaccine",
    "90472": "Immunization administration, each additional vaccine",
    "90658": "Influenza virus vaccine, trivalent, split virus",
    "90707": "Measles, mumps, rubella (MMR) vaccine",
    "90715": "Tetanus, diphtheria, pertussis (Tdap) vaccine",
    "90832": "Psychotherapy, 30 minutes",
    "90834": "Psychotherapy, 45 minutes",
    "90837": "Psychotherapy, 60 minutes",
    "90847": "Family psychotherapy with patient present",
    "92004": "Comprehensive ophthalmological exam, new patient",
    "92012": "Ophthalmological exam, intermediate, established patient",
    "92014": "Comprehensive ophthalmological exam, established patient",
    "92507": "Treatment of speech, language, voice, communication",
    "93000": "Electrocardiogram, 12-lead, with interpretation and report",
    "93010": "Electrocardiogram, 12-lead, interpretation and report only",
    "93015": "Cardiovascular stress test using treadmill or bicycle",
    "93306": "Echocardiography, transthoracic, with Doppler and color flow",
    "93452": "Left heart catheterization",
    "93458": "Catheter placement in coronary arteries for angiography",
    "94010": "Spirometry (lung function test)",
    "94060": "Bronchodilation responsiveness, spirometry pre and post",
    "94375": "Respiratory flow volume loop",
    "94640": "Pressurized or nonpressurized inhalation treatment (nebulizer)",
    "94760": "Noninvasive ear or pulse oximetry for oxygen saturation",
    "95004": "Percutaneous allergy skin tests, each",
    "95810": "Polysomnography, sleep study, 6 or more hours",
    "96372": "Therapeutic injection, subcutaneous or intramuscular",
    "96374": "Therapeutic IV push, single or initial substance",
    "96413": "Chemotherapy administration, IV infusion, up to 1 hour",
    "97110": "Therapeutic exercises to develop strength, endurance, flexibility",
    "97140": "Manual therapy techniques (mobilization, manipulation)",
    "97161": "Physical therapy evaluation, low complexity",
    "97162": "Physical therapy evaluation, moderate complexity",
    "97163": "Physical therapy evaluation, high complexity",
    "97530": "Therapeutic activities, direct patient contact",
    "99024": "Postoperative follow-up visit, included in surgical package",
    "99070": "Supplies and materials provided by physician over and above those normally included",
}

# Reverse index: description -> code for fuzzy matching
_CPT_DESC_TO_CODE: dict[str, str] = {desc.lower(): code for code, desc in CPT_CODES.items()}


# ======================================================================
# ICD-10 lookup (NLM Clinical Tables API)
# ======================================================================

def lookup_icd10(term: str) -> dict:
    """Look up ICD-10-CM code by clinical term or description.

    Uses the NLM Clinical Tables API which supports partial matching
    and handles common synonyms.

    Args:
        term: Clinical term, diagnosis, or description (e.g. "diabetes mellitus type 2").

    Returns:
        Dict with keys: entity, code, system, confidence, source.
    """
    try:
        resp = requests.get(
            "https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search",
            params={"sf": "code,name", "terms": term, "maxList": 5},
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        # Response format: [total_count, codes_list, extra, display_strings_list]
        total = data[0]
        if total == 0 or not data[3]:
            return _empty_result(term, "ICD-10")

        # data[3] is a list of [code, description] pairs
        code, display = data[3][0]
        confidence = 1.0 if total == 1 else round(0.95 - (0.05 * min(total - 1, 5)), 2)

        return {
            "entity": display,
            "code": code,
            "system": "ICD-10",
            "confidence": confidence,
            "source": "api",
            "alternatives": [{"code": c, "display": d} for c, d in data[3][1:5]],
        }
    except Exception as e:
        logger.warning("ICD-10 lookup failed for '%s': %s", term, e)
        return _error_result(term, "ICD-10", str(e))


# ======================================================================
# ICD-11 lookup (WHO API)
# ======================================================================

def lookup_icd11(term: str) -> dict:
    """Look up ICD-11 code via WHO's ICD-11 coding tool API.

    Args:
        term: Clinical term or diagnosis description.

    Returns:
        Dict with keys: entity, code, system, confidence, source.
    """
    try:
        resp = requests.get(
            "https://id.who.int/icd/release/11/2024-01/mms/search",
            params={"q": term, "subtreesFilter": "", "flatResults": "true"},
            headers={
                "Accept": "application/json",
                "API-Version": "v2",
                "Accept-Language": "en",
            },
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        entities = data.get("destinationEntities", [])
        if not entities:
            return _empty_result(term, "ICD-11")

        top = entities[0]
        # Extract code from theCode field or the title
        code = top.get("theCode", "")
        title = top.get("title", term)
        score = top.get("score", 0)
        confidence = round(min(score / 100, 1.0), 2) if score else 0.7

        return {
            "entity": title,
            "code": code,
            "system": "ICD-11",
            "confidence": confidence,
            "source": "api",
            "alternatives": [
                {"code": e.get("theCode", ""), "display": e.get("title", "")}
                for e in entities[1:5]
            ],
        }
    except Exception as e:
        logger.warning("ICD-11 lookup failed for '%s': %s", term, e)
        return _error_result(term, "ICD-11", str(e))


# ======================================================================
# SNOMED CT lookup (SNOMED browser API)
# ======================================================================

def lookup_snomed(term: str) -> dict:
    """Look up SNOMED CT concept by clinical term.

    Uses the SNOMED International browser API (Snowstorm) which supports
    synonym matching and partial terms.

    Args:
        term: Clinical term or description.

    Returns:
        Dict with keys: entity, code, system, confidence, source.
    """
    try:
        resp = requests.get(
            "https://browser.ihtsdotools.org/snowstorm/snomed-ct/browser/MAIN/descriptions",
            params={"term": term, "active": "true", "limit": 5, "conceptActive": "true"},
            headers={"Accept": "application/json"},
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        items = data.get("items", [])
        if not items:
            return _empty_result(term, "SNOMED")

        top = items[0]
        concept = top.get("concept", {})
        concept_id = concept.get("conceptId", "")
        display = concept.get("fsn", {}).get("term", top.get("term", term))
        confidence = 0.95 if len(items) == 1 else 0.85

        return {
            "entity": display,
            "code": concept_id,
            "system": "SNOMED",
            "confidence": confidence,
            "source": "api",
            "alternatives": [
                {
                    "code": i.get("concept", {}).get("conceptId", ""),
                    "display": i.get("concept", {}).get("fsn", {}).get("term", ""),
                }
                for i in items[1:5]
            ],
        }
    except Exception as e:
        logger.warning("SNOMED lookup failed for '%s': %s", term, e)
        return _error_result(term, "SNOMED", str(e))


# ======================================================================
# LOINC lookup (NLM Clinical Tables API)
# ======================================================================

def lookup_loinc(term: str) -> dict:
    """Look up LOINC code for laboratory tests and clinical observations.

    Uses the NLM Clinical Tables API for LOINC.

    Args:
        term: Lab test or observation name (e.g. "hemoglobin A1c").

    Returns:
        Dict with keys: entity, code, system, confidence, source.
    """
    try:
        resp = requests.get(
            "https://clinicaltables.nlm.nih.gov/api/loinc_items/v3/search",
            params={"terms": term, "maxList": 5},
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        total = data[0]
        if total == 0 or not data[1]:
            return _empty_result(term, "LOINC")

        # data[1] is a list of LOINC numbers, data[3] is display info
        code = data[1][0]
        display = data[3][0][0] if data[3] and data[3][0] else term
        confidence = 1.0 if total == 1 else round(0.90 - (0.05 * min(total - 1, 5)), 2)

        return {
            "entity": display,
            "code": code,
            "system": "LOINC",
            "confidence": confidence,
            "source": "api",
            "alternatives": [
                {"code": data[1][i], "display": data[3][i][0] if data[3][i] else ""}
                for i in range(1, min(len(data[1]), 5))
            ],
        }
    except Exception as e:
        logger.warning("LOINC lookup failed for '%s': %s", term, e)
        return _error_result(term, "LOINC", str(e))


# ======================================================================
# RxNorm lookup (RxNav API)
# ======================================================================

def lookup_rxnorm(term: str) -> dict:
    """Look up RxNorm code for medications and drugs.

    Uses the NLM RxNav API with approximate matching for typo tolerance.

    Args:
        term: Drug or medication name (e.g. "metformin").

    Returns:
        Dict with keys: entity, code, system, confidence, source.
    """
    try:
        resp = requests.get(
            "https://rxnav.nlm.nih.gov/REST/approximateTerm.json",
            params={"term": term, "maxEntries": 5},
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        candidates = (
            data.get("approximateGroup", {}).get("candidate", [])
        )
        if not candidates:
            return _empty_result(term, "RxNorm")

        top = candidates[0]
        rxcui = top.get("rxcui", "")
        # Score can be a float string like "11.204872131347656"
        try:
            score = float(top.get("score", "0"))
        except (ValueError, TypeError):
            score = 0.0
        confidence = round(min(score / 100, 1.0), 2) if score else 0.7

        # Fetch the display name for the RxCUI
        display = _rxnorm_name(rxcui) or term

        return {
            "entity": display,
            "code": rxcui,
            "system": "RxNorm",
            "confidence": confidence,
            "source": "api",
            "alternatives": [
                {"code": c.get("rxcui", ""), "display": _rxnorm_name(c.get("rxcui", "")) or ""}
                for c in candidates[1:5]
            ],
        }
    except Exception as e:
        logger.warning("RxNorm lookup failed for '%s': %s", term, e)
        return _error_result(term, "RxNorm", str(e))


def _rxnorm_name(rxcui: str) -> Optional[str]:
    """Fetch the preferred name for an RxNorm concept (RxCUI)."""
    if not rxcui:
        return None
    try:
        resp = requests.get(
            f"https://rxnav.nlm.nih.gov/REST/rxcui/{rxcui}/properties.json",
            timeout=API_TIMEOUT,
        )
        resp.raise_for_status()
        props = resp.json().get("properties", {})
        return props.get("name")
    except Exception:
        return None


# ======================================================================
# CPT lookup (local dictionary + fuzzy matching)
# ======================================================================

def lookup_cpt(term: str) -> dict:
    """Look up CPT code from the local curated dictionary.

    Uses difflib fuzzy matching to handle typos, abbreviations, and
    partial descriptions.

    Args:
        term: Procedure description or CPT code (e.g. "colonoscopy" or "45378").

    Returns:
        Dict with keys: entity, code, system, confidence, source.
    """
    # Direct code lookup
    if term.strip() in CPT_CODES:
        return {
            "entity": CPT_CODES[term.strip()],
            "code": term.strip(),
            "system": "CPT",
            "confidence": 1.0,
            "source": "local",
            "alternatives": [],
        }

    # Fuzzy match against descriptions
    term_lower = term.lower()
    descriptions = list(_CPT_DESC_TO_CODE.keys())

    # Strategy 1: Substring matching (handles "colonoscopy" in
    # "colonoscopy, diagnostic")
    substring_matches = [
        desc for desc in descriptions if term_lower in desc
    ]
    if substring_matches:
        best = min(substring_matches, key=len)
        code = _CPT_DESC_TO_CODE[best]
        return {
            "entity": CPT_CODES[code],
            "code": code,
            "system": "CPT",
            "confidence": 0.90,
            "source": "local",
            "alternatives": [
                {"code": _CPT_DESC_TO_CODE[d], "display": CPT_CODES[_CPT_DESC_TO_CODE[d]]}
                for d in substring_matches[:5]
                if d != best
            ],
        }

    # Strategy 2: Word overlap scoring (handles "office visit" matching
    # descriptions containing both words)
    # Filter out very short/common words to avoid false matches
    stop_words = {"a", "an", "the", "of", "or", "and", "in", "for", "to", "with", "by", "on", "at"}
    term_words = set(term_lower.split()) - stop_words
    if len(term_words) >= 1:
        scored = []
        for desc in descriptions:
            desc_words = set(desc.split()) - stop_words
            overlap = len(term_words & desc_words)
            # Require at least 2 word overlap, or all term words must match
            if overlap >= 2 or (overlap >= 1 and overlap == len(term_words)):
                score = overlap / max(len(term_words), 1)
                scored.append((score, desc))
        if scored:
            scored.sort(key=lambda x: -x[0])
            best_score, best_desc = scored[0]
            code = _CPT_DESC_TO_CODE[best_desc]
            return {
                "entity": CPT_CODES[code],
                "code": code,
                "system": "CPT",
                "confidence": round(best_score * 0.85, 2),
                "source": "local",
                "alternatives": [
                    {"code": _CPT_DESC_TO_CODE[d], "display": CPT_CODES[_CPT_DESC_TO_CODE[d]]}
                    for _, d in scored[1:5]
                ],
            }

    # Strategy 3: difflib fuzzy matching for typos
    close = difflib.get_close_matches(term_lower, descriptions, n=5, cutoff=0.4)
    if close:
        best = close[0]
        code = _CPT_DESC_TO_CODE[best]
        ratio = difflib.SequenceMatcher(None, term_lower, best).ratio()
        return {
            "entity": CPT_CODES[code],
            "code": code,
            "system": "CPT",
            "confidence": round(ratio, 2),
            "source": "local",
            "alternatives": [
                {"code": _CPT_DESC_TO_CODE[d], "display": CPT_CODES[_CPT_DESC_TO_CODE[d]]}
                for d in close[1:5]
            ],
        }

    return _empty_result(term, "CPT")


# ======================================================================
# Unified lookup across all systems
# ======================================================================

def lookup_all(term: str, systems: Optional[list[str]] = None) -> dict:
    """Look up a clinical term across all supported code systems.

    Args:
        term: Clinical term, diagnosis, procedure, or drug name.
        systems: Optional list of systems to query. Defaults to all.
                 Valid values: "ICD10", "ICD11", "SNOMED", "CPT", "LOINC", "RxNorm".

    Returns:
        Combined dict with codes from each requested system.
    """
    all_systems = systems or ["ICD10", "ICD11", "SNOMED", "CPT", "LOINC", "RxNorm"]

    lookup_map = {
        "ICD10": lookup_icd10,
        "ICD11": lookup_icd11,
        "SNOMED": lookup_snomed,
        "CPT": lookup_cpt,
        "LOINC": lookup_loinc,
        "RxNorm": lookup_rxnorm,
    }

    result: dict = {"entity": term}

    for system in all_systems:
        func = lookup_map.get(system.upper())
        if func is None:
            result[system] = None
            continue
        lookup = func(term)
        result[system] = lookup.get("code")

    return result


# ======================================================================
# Cross-mapping between code systems
# ======================================================================

def crossmap(code: str, source: str, target: str) -> dict:
    """Map a code from one system to another.

    Uses the source system to find the clinical concept, then looks it up
    in the target system.

    Args:
        code: The source code (e.g. "E11.9").
        source: Source system ("ICD10", "SNOMED", "CPT", "LOINC", "RxNorm").
        target: Target system to map into.

    Returns:
        Dict with the mapped code and metadata.

    Example::

        crossmap("E11.9", "ICD10", "SNOMED")
        # Finds "Type 2 diabetes mellitus" via ICD-10, then looks up in SNOMED
    """
    # Step 1: Resolve the source code to a clinical description
    source_upper = source.upper()
    entity = _resolve_entity_from_code(code, source_upper)
    if not entity:
        return {
            "source_code": code,
            "source_system": source_upper,
            "target_system": target.upper(),
            "target_code": None,
            "entity": None,
            "error": f"Could not resolve code '{code}' in {source_upper}",
        }

    # Step 2: Look up the entity in the target system
    target_upper = target.upper()
    lookup_map = {
        "ICD10": lookup_icd10,
        "ICD11": lookup_icd11,
        "SNOMED": lookup_snomed,
        "CPT": lookup_cpt,
        "LOINC": lookup_loinc,
        "RxNorm": lookup_rxnorm,
    }

    func = lookup_map.get(target_upper)
    if func is None:
        return {
            "source_code": code,
            "source_system": source_upper,
            "target_system": target_upper,
            "target_code": None,
            "entity": entity,
            "error": f"Unknown target system: {target_upper}",
        }

    target_result = func(entity)
    return {
        "source_code": code,
        "source_system": source_upper,
        "target_system": target_upper,
        "target_code": target_result.get("code"),
        "entity": entity,
        "confidence": target_result.get("confidence", 0.0),
    }


def _resolve_entity_from_code(code: str, system: str) -> Optional[str]:
    """Resolve a code to its human-readable entity name."""
    if system == "ICD10":
        # Use NLM API to look up code directly
        try:
            resp = requests.get(
                "https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search",
                params={"sf": "code,name", "terms": code, "maxList": 1},
                timeout=API_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            if data[0] > 0 and data[3]:
                return data[3][0][1]  # description
        except Exception:
            pass
    elif system == "CPT":
        if code in CPT_CODES:
            return CPT_CODES[code]
    elif system == "RXNORM":
        return _rxnorm_name(code)
    elif system == "SNOMED":
        try:
            resp = requests.get(
                f"https://browser.ihtsdotools.org/snowstorm/snomed-ct/browser/MAIN/concepts/{code}",
                headers={"Accept": "application/json"},
                timeout=API_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("fsn", {}).get("term")
        except Exception:
            pass
    return None


# ======================================================================
# Helpers
# ======================================================================

def _empty_result(term: str, system: str) -> dict:
    return {
        "entity": term,
        "code": None,
        "system": system,
        "confidence": 0.0,
        "source": "none",
        "alternatives": [],
    }


def _error_result(term: str, system: str, error: str) -> dict:
    return {
        "entity": term,
        "code": None,
        "system": system,
        "confidence": 0.0,
        "source": "error",
        "error": error,
        "alternatives": [],
    }


# ======================================================================
# CrewAI BaseTool wrapper
# ======================================================================

class CodeLookupToolInput(BaseModel):
    """Input schema for CodeLookupTool."""

    term: str = Field(
        ...,
        description=(
            "Clinical term, diagnosis, procedure, drug name, or existing code "
            "to look up. Examples: 'diabetes mellitus type 2', 'colonoscopy', "
            "'metformin', 'E11.9'."
        ),
    )
    systems: list[str] = Field(
        default=["ICD10", "ICD11", "SNOMED", "CPT", "LOINC", "RxNorm"],
        description=(
            "Code systems to search. Valid values: ICD10, ICD11, SNOMED, CPT, "
            "LOINC, RxNorm. Defaults to all systems."
        ),
    )


class CodeLookupTool(BaseTool):
    """Looks up standardized medical codes (ICD-10, SNOMED, CPT, LOINC, RxNorm)
    for clinical terms, diagnoses, procedures, and medications.

    Queries public medical terminology APIs and a local CPT dictionary.
    Supports fuzzy matching for typos and synonyms.
    """

    name: str = "medical_code_lookup"
    description: str = (
        "Looks up standardized medical codes for a clinical term. "
        "Returns ICD-10, ICD-11, SNOMED CT, CPT, LOINC, and RxNorm codes "
        "with confidence scores. Use this to validate or find the correct "
        "medical code for a diagnosis, procedure, lab test, or medication."
    )
    args_schema: Type[BaseModel] = CodeLookupToolInput

    def _run(self, term: str, systems: Optional[list[str]] = None) -> str:
        result = lookup_all(term, systems)
        return json.dumps(result, indent=2)
