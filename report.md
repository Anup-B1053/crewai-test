```json
{
  "upstream_scores": {
    "coding_score": 72,
    "medical_logic_score": 34,
    "insurance_coverage_score": 50
  },
  "weighted_calculation": {
    "medical_logic_weighted": 0.4 * 34,
    "insurance_weighted": 0.3 * 50,
    "coding_weighted": 0.3 * 72,
    "final_compliance_score": 0.4 * 34 + 0.3 * 50 + 0.3 * 72
  },
  "final_risk_classification": "MODERATE",
  "critical_override_applied": false,
  "manual_review_required": true,
  "actionable_recommendations": [
    {
      "source_module": "coding",
      "rule_id": "DP-01",
      "recommendation": "Provide ICD-10 codes for the diagnoses and procedure."
    },
    {
      "source_module": "medical_logic",
      "rule_id": "MN-01",
      "recommendation": "Verify medical necessity of the procedure based on the diagnoses mentioned."
    },
    {
      "source_module": "insurance",
      "rule_id": "IC-01",
      "recommendation": "Identify relevant policy clauses for the procedure and ensure documentation requirements are met."
    }
  ],
  "audit_trace": {
    "referenced_rule_ids": ["DP-01", "MN-01", "DC-01", "DOC-01", "IC-01"]
  },
  "overall_confidence_score": 0.7
}
```