# Compliance Shield - Hackathon Topic

## Proble statement (official)
### The Mission
The healthcare system loses billions to claim denials caused by simple documentation errors. Your task is to build a 'Compliance Shield' — an agent that acts as a firewall between the doctor and the insurer.

### Operational Blueprint
A sophisticated orchestrator that processes raw doctor dictations (audio/text) and standardizes them into valid HL7/FHIR formats. The agent must cross-reference these notes against a medical Data Set and, crucially, read complex Insurance Policy PDFs to verify coverage before a claim is ever submitted.

<br>
<hr>
<br>

## 🎯 Problem Analysis

**Core Challenge:** Reduce claim denials by catching documentation errors and coverage issues before submission.

**Key Pain Points:**
- Documentation inconsistencies
- Missing required information
- Procedures not covered by patient's policy
- Incorrect coding/formatting


# Health Insurance Claim Requirements

## PART 1: TYPICAL HEALTH INSURANCE CLAIM REQUIREMENTS
Standard Claim Submission Components
When submitting a health insurance claim, the insurance company typically requires:

### 1. PATIENT DEMOGRAPHICS 👤

```json
{
  "patient_full_name": "string (legal name)",
  "date_of_birth": "YYYY-MM-DD",
  "age": "integer",
  "gender": "M/F/Other",
  "patient_id_or_member_id": "string (insurance ID)",
  "social_security_number": "XXX-XX-XXXX (last 4 typically)",
  "contact_phone": "string",
  "contact_email": "string",
  "mailing_address": "string",
  "subscriber_relationship": "self" | "spouse" | "child" | "dependent"
}
```

Why needed: Identify correct patient in insurance database, prevent fraud, route claim

### 2. INSURANCE PLAN INFORMATION 🏥
```json
{
  "insurance_plan_name": "string (e.g., 'Aetna Medicare Advantage')",
  "group_number": "string",
  "policy_number": "string",
  "plan_type": "PPO" | "HMO" | "EPO" | "HDHP" | "Medicare" | "Medicaid",
  "effective_date": "YYYY-MM-DD",
  "termination_date": "YYYY-MM-DD or null",
  "subscriber_name": "string (if different from patient)",
  "employer_name": "string (if employer-sponsored)"
}
```

Why needed: Locate correct policy, verify coverage was active on date of service

### 3. PROVIDER INFORMATION 👨‍⚕️
```json
{
  "rendering_provider": {
    "npi": "string (10-digit National Provider ID)",
    "full_name": "string",
    "specialty": "string (e.g., 'Cardiology')",
    "facility_name": "string",
    "facility_address": "string",
    "facility_npi": "string",
    "tin": "string (Tax ID)"
  },
  "referring_provider": {
    "npi": "string (if applicable)",
    "full_name": "string"
  },
  "facility_type": "hospital" | "outpatient_clinic" | "ER" | "urgent_care" | "office"
}
```

Why needed: Verify in-network status, route payment, validate provider credentials

### 4. SERVICE DATES & LOCATION 📅
```json
{
  "date_of_service_start": "YYYY-MM-DD",
  "date_of_service_end": "YYYY-MM-DD (if multi-day)",
  "admission_date": "YYYY-MM-DD (if hospitalization)",
  "discharge_date": "YYYY-MM-DD (if hospitalization)",
  "length_of_stay": "integer (days)",
  "service_location": "inpatient" | "outpatient" | "emergency" | "telehealth",
  "facility_npi": "string"
}
```

Why needed: Verify benefit active on date, determine applicable deductibles/limits

### 5. DIAGNOSIS CODES 🔍
```json
{
  "diagnoses": [
    {
      "icd10_code": "string (e.g., 'I24.9')",
      "description": "string",
      "sequence": "primary" | "secondary" | "tertiary",
      "present_on_admission": true | false,
      "severity": "mild" | "moderate" | "severe" | "critical"
    }
  ],
  "primary_diagnosis": "string (ICD-10)",
  "secondary_diagnoses": ["array of ICD-10 codes"]
}
```

Why needed: Justify medical necessity, apply coverage rules, determine payment

### 6. PROCEDURE CODES & SERVICES 🏨
```json
{
  "procedures": [
    {
      "cpt_code": "string (e.g., '93024')",
      "description": "string",
      "quantity": "integer",
      "units": "string (e.g., 'per procedure', 'per 15 min')",
      "date_performed": "YYYY-MM-DD",
      "modifiers": ["array of CPT modifiers if needed"]
    }
  ],
  "hcpcs_codes": ["array of HCPCS codes if applicable"],
  "revenue_codes": ["array if hospital claim"]
}
```

Why needed: Verify covered services, calculate payment rates, check quantity limits

### 7. CHARGES & FINANCIAL DETAILS 💰
```json
{
  "charges": [
    {
      "procedure_code": "string",
      "charge_amount": "float",
      "quantity": "integer",
      "total_charge": "float",
      "units_of_service": "integer"
    }
  ],
  "total_charges": "float (sum of all charges)",
  "submitted_amount": "float (what provider wants paid)",
  "patient_responsibility": "float (copay/deductible paid by patient)",
  "other_insurance_payment": "float (if coordination of benefits)"
}
```

Why needed: Determine payment amount, apply deductible/copay, handle balance billing

### 8. CLINICAL DOCUMENTATION 📄
```json
{
  "operative_report": "string or file (for surgery)",
  "discharge_summary": "string (for hospitalization)",
  "progress_notes": "array of clinical notes",
  "lab_results": "array of lab findings",
  "imaging_reports": "array of imaging results",
  "procedure_reports": "array of procedure details",
  "pathology_report": "string (if applicable)",
  "medication_list": "array of medications prescribed",
  "physician_statement": "string (justification if needed)"
}
```

Why needed: Support medical necessity, verify diagnoses, justify procedures

### 9. PRIOR AUTHORIZATION DETAILS ✅
```json
{
  "preauth_number": "string (if obtained)",
  "preauth_status": "approved" | "pending" | "not_required",
  "preauth_date": "YYYY-MM-DD",
  "preauth_expiration": "YYYY-MM-DD",
  "request_dates": {
    "requested_date": "YYYY-MM-DD",
    "approved_date": "YYYY-MM-DD",
    "valid_through": "YYYY-MM-DD"
  }
}
```

Why needed: Verify proper pre-approval obtained, avoid automatic denial

### 10. SUPPORTING DOCUMENTATION 📋
```json
{
  "superbill": "file (itemized service list from provider)",
  "ub04_form": "file (hospital claim form CMS1450)",
  "cms1500_form": "file (physician claim form)",
  "explanation_of_benefits_prior_insurance": "file (if coordination of benefits)",
  "accident_report": "file (if injury claim)",
  "workers_comp_info": "file (if workers comp involved)",
  "coordination_of_benefits": "file (if multiple insurances)"
}
```

Why needed: Standardized claim formats, additional claim context

### 11. APPEAL/SPECIAL CIRCUMSTANCES ⚠️
```json
{
  "claim_is_appeal": boolean,
  "original_claim_number": "string (if appeal)",
  "reason_for_appeal": "string",
  "original_denial_reason": "string",
  "additional_documentation": "array of supporting files",
  "expedited_review_requested": boolean,
  "special_circumstances": "string (e.g., 'out_of_network', 'emergency')"
}
```

Why needed: Process appeals, understand claim exceptions

## 🎯 COMPREHENSIVE CLAIM SUBMISSION CHECKLIST
```plaintext
PATIENT INFORMATION
☐ Full legal name
☐ Date of birth
☐ Member/Policy ID
☐ Contact information
☐ Relationship to subscriber (if different)

INSURANCE INFORMATION
☐ Plan name
☐ Group number
☐ Policy/Member ID
☐ Plan effective dates
☐ Subscriber information (if different)

PROVIDER INFORMATION
☐ Rendering provider NPI
☐ Provider name, specialty
☐ Facility name and NPI
☐ Facility tax ID
☐ In-network verification

SERVICE DATES
☐ Date(s) of service
☐ Admission/discharge (if inpatient)
☐ Service location type
☐ Length of stay (if applicable)

DIAGNOSES
☐ Primary diagnosis (ICD-10)
☐ Secondary diagnoses (ICD-10)
☐ Present on admission flags
☐ Diagnosis severity levels

PROCEDURES/SERVICES
☐ CPT codes with quantities
☐ HCPCS codes (if applicable)
☐ Date each service performed
☐ Modifiers (if needed)

CHARGES
☐ Individual procedure charges
☐ Total charges
☐ Patient responsibility
☐ Coordination of benefits (if any)

CLINICAL DOCUMENTATION
☐ Operative/discharge summary
☐ Progress notes
☐ Lab results supporting diagnosis
☐ Imaging reports
☐ Procedure reports
☐ Medication list

PRE-AUTHORIZATION
☐ Pre-auth number (if obtained)
☐ Pre-auth approval dates
☐ Authorization limits

SUPPORTING FORMS
☐ CMS1500 or UB04 form completed
☐ Superbill from provider
☐ Any required attachments

SPECIAL CIRCUMSTANCES
☐ Emergency indicator (if applicable)
☐ Workers comp info (if applicable)
☐ Appeal indicators (if resubmission)
```

<br>
<br>
<br>

# PART 2: WHAT POLICY ANALYZER ACTUALLY NEEDS
Key Insight: Policy Analyzer needs FAR LESS than a full claim submission
The Policy Analyzer's job is NOT to process full claims — it's to verify coverage BEFORE submission

## MINIMAL POLICY ANALYZER REQUIREMENTS

What POLICY ANALYZER AGENT MUST Have:
```json
{
  "claim_codes_to_verify": {
    "diagnoses": [
      {
        "icd10_code": "I24.9",
        "description": "Acute coronary syndrome"
      }
    ],
    "procedures": [
      {
        "cpt_code": "93024",
        "description": "ECG"
      },
      {
        "cpt_code": "99291",
        "description": "Critical care"
      }
    ]
  },
  "patient_demographics": {
    "age": 58,
    "gender": "male",
    "location": "in_network_facility" | "out_of_network"
  },
  "service_info": {
    "date_of_service": "YYYY-MM-DD",
    "service_type": "emergency" | "inpatient" | "outpatient",
    "insurance_plan_name": "Aetna Medicare Advantage 2024"
  },
  "insurance_policy_pdf": "base64_encoded_pdf or file_path"
}
```

That's it. It doesn't need the full claim.


## COMPARISON TABLE: Claim Submission vs Policy Analyzer
```plaintext
Information	Full Claim    Policy Analyzer
Patient name	✅ REQUIRED	❌ Not needed
Member ID	✅ REQUIRED	❌ Not needed
Insurance plan name	✅ REQUIRED	✅ REQUIRED (to identify policy)
Diagnosis codes (ICD-10)	✅ REQUIRED	✅ REQUIRED (to match coverage)
Procedure codes (CPT)	✅ REQUIRED	✅ REQUIRED (to match coverage)
Service date	✅ REQUIRED	✅ REQUIRED (to verify active coverage)
Charges/amounts	✅ REQUIRED	❌ Not needed
Clinical notes	✅ REQUIRED	❌ Not needed
Operative reports	✅ REQUIRED	❌ Not needed
Lab results	✅ REQUIRED	❌ Not needed
Provider NPI	✅ REQUIRED	❌ Optional (maybe for in-network check)
Patient age/gender	✅ REQUIRED	✅ REQUIRED (age/gender limitations)
Service location	✅ REQUIRED	✅ REQUIRED (in-network vs out)
Insurance policy PDF	❌ Not submitted	✅ REQUIRED (to verify coverage)
Pre-auth number	✅ Required (if obtained)	❌ Not in input, but in output
```


## DETAILED: What Policy Analyzer Extracts from Policy PDF
It reads the insurance policy PDF and extracts:

```json
{
  "policy_coverage_rules": [
    {
      "code": "I24.9",
      "coverage_status": "COVERED",
      "coverage_percentage": 80,
      "patient_responsibility": 20,
      "deductible_applies": true,
      "copay": null,
      "coinsurance": "20%",
      "out_of_pocket_max": "\$6,700",
      "policy_section": "Section 5.2.1",
      "special_conditions": "Emergency cardiac conditions covered at 80%"
    },
    {
      "code": "99291",
      "coverage_status": "COVERED_WITH_PREAUTH",
      "coverage_percentage": 70,
      "patient_responsibility": 30,
      "preauth_required": true,
      "preauth_deadline": "Within 24 hours of admission",
      "preauth_contact": "1-800-XXX-XXXX",
      "required_documentation": [
        "Troponin levels",
        "EKG interpretation",
        "Physician statement of medical necessity"
      ],
      "policy_section": "Section 7.1 - ICU/Critical Care"
    }
  ],
  "exclusions": [
    {
      "exclusion_type": "experimental_treatment",
      "description": "Experimental procedures not covered",
      "applies_to_codes": ["93050", "93051"]
    }
  ],
  "step_therapy_rules": [
    {
      "service": "Cardiac catheterization",
      "required_prior_approval": "Must attempt medical management first",
      "documentation_needed": "Failure of medical therapy"
    }
  ],
  "frequency_limits": [
    {
      "code": "93024",
      "limit": "1 per hospitalization",
      "time_period": "per_admission"
    }
  ]
}
```


💾 SAMPLE DATA PACKAGE FOR POLICY ANALYZER
Minimal input file (what actually needs to be passed):

```json
{
  "claim_metadata": {
    "claim_id": "CLM_20240115_001",
    "processing_timestamp": "2024-01-15T14:32:00Z"
  },
  "patient_context": {
    "age": 58,
    "gender": "male"
  },
  "service_context": {
    "date_of_service": "2024-01-15",
    "service_location": "emergency_department",
    "admission_type": "emergency"
  },
  "insurance_context": {
    "plan_name": "Aetna Medicare Advantage 2024",
    "effective_date": "2024-01-01",
    "policy_pdf_base64": "JVBERi0xLjQKJeLj..."  // or file path
  },
  "codes_to_verify": {
    "diagnoses": [
      {
        "icd10": "I24.9",
        "description": "Unspecified complication following acute MI"
      },
      {
        "icd10": "I10",
        "description": "Essential hypertension"
      },
      {
        "icd10": "E11.9",
        "description": "Type 2 diabetes without complications"
      }
    ],
    "procedures": [
      {
        "cpt": "93024",
        "description": "Electrocardiogram"
      },
      {
        "cpt": "99291",
        "description": "Critical care evaluation"
      }
    ]
  }
}
```

## 🎯 PRACTICAL EXAMPLE: What's Actually Passed to Policy Analyzer
Scenario: Billing team processes claim for 58M with ACS presenting to ER 

WHAT GETS PASSED TO AGENT 4:

```json
{
  "claim_id": "CLM_20240115_001",
  "patient_age": 58,
  "patient_gender": "male",
  "service_date": "2024-01-15",
  "service_type": "emergency",
  "insurance_plan": "Aetna Medicare Advantage 2024",
  
  "diagnoses_to_verify": [
    {"code": "I24.9", "description": "Acute coronary syndrome"},
    {"code": "I10", "description": "Hypertension"},
    {"code": "E11.9", "description": "Type 2 diabetes"}
  ],
  
  "procedures_to_verify": [
    {"code": "93024", "description": "EKG"},
    {"code": "99291", "description": "Critical care"}
  ],
  
  "policy_pdf_path": "/policies/Aetna_MA_2024.pdf"
}
```

What Agent 4 RETURNS:

```json
{
  "coverage_decisions": [
    {
      "code": "I24.9",
      "coverage_status": "COVERED",
      "coverage_percentage": 80
    },
    {
      "code": "99291",
      "coverage_status": "COVERED_WITH_PREAUTH",
      "preauth_required": true,
      "preauth_deadline": "Within 24 hours"
    }
  ],
  "preauth_required": [
    {
      "code": "99291",
      "contact": "1-800-XXX-XXXX",
      "required_docs": ["Troponin", "EKG"]
    }
  ]
}
```

⚠️ COMMON MISCONCEPTION
WRONG: "We need to collect full claim data before using Policy Analyzer"

RIGHT: "We only need diagnosis/procedure codes + plan name + policy PDF"


# 📊 AGENT-BY-AGENT: WHAT EACH NEEDS

## Agent 1 (Parser) Needs:
```plaintext
INPUT:
- Raw doctor dictation (audio transcript or text)

DOES NOT NEED:
- Insurance info
- Patient identification
- Claim financial details
- Provider credentials
```

## Agent 2 (Coder) Needs:
```plaintext
INPUT:
- Parsed clinical entities from Agent 1
  (diagnoses, procedures, findings, labs)

DOES NOT NEED:
- Insurance info
- Patient identification
- Charges or financial data
- Claim numbers
```

## Agent 3 (Validator) Needs:
```plaintext
INPUT:
- Parsed clinical data (Agent 1)
- Coded diagnoses/procedures (Agent 2)
- Patient demographics (age, gender)

DOES NOT NEED:
- Insurance information
- Charges or costs
- Provider information
- Service dates (for validation purposes)
```

## Agent 4 (Policy Analyzer) Needs:
```plaintext
INPUT:
- Diagnosis codes (ICD-10) from Agent 2
- Procedure codes (CPT) from Agent 2
- Patient age/gender from Agent 1
- Service type/date from Agent 1
- Insurance plan name from Agent 1
- Insurance policy PDF

DOES NOT NEED:
- Patient name/MRN
- Provider information
- Clinical documentation
- Charges or amounts
- Operative reports
- Lab values
```

## Agent 5 (Report Generator) Needs:
```plaintext
INPUT:
- All outputs from Agents 1-4

DOES NOT NEED:
- Any additional patient data
- Any additional insurance data
- Any additional clinical data
```




🔄 DATA FLOW DIAGRAM: What Moves Where

```text
┌─────────────────────┐
│  Doctor Dictation   │
│  (audio/text)       │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│   AGENT 1: Parser   │
│  Extracts:          │
│  - Diagnoses        │
│  - Procedures       │
│  - Demographics     │
│  - Service type     │
└──────────┬──────────┘
           │
        ┌──┴──────────────────────┐
        │                         │
        ▼                         ▼
    ┌────────────┐           ┌──────────────┐
    │  AGENT 2   │           │  AGENT 3     │
    │  (Coder)   │           │  (Validator) │
    │ Assigns    │           │  Checks      │
    │ ICD-10/CPT │           │  logic       │
    └──────┬─────┘           └──────┬───────┘
           │                        │
           └──────────┬─────────────┘
                      │
                      ▼
         ┌──────────────────────────┐
         │    AGENT 4: Policy       │
         │    Analyzer              │
         │                          │
         │  INPUT NEEDED:           │
         │  + ICD-10 codes          │
         │  + CPT codes             │
         │  + Patient age/gender    │
         │  + Service date/type     │
         │  + Insurance plan name   │
         │  + Policy PDF ⭐         │
         │                          │
         │  DOESN'T NEED:           │
         │  ✗ Patient name          │
         │  ✗ MRN/ID                
         │  ✗ Charges               │
         │  ✗ Clinical notes        │
         │  ✗ Provider info         │
         └──────────┬───────────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │   AGENT 5: Report    │
         │   Generator          │
         │                      │
         │   Outputs:           │
         │   ✅ Ready to submit │
         │   🟡 Conditional     │
         │   ❌ Don't submit    │
         └──────────────────────┘

```