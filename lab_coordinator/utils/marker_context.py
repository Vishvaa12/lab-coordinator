from __future__ import annotations


MARKER_CONTEXT: dict[str, dict] = {
    "HbA1c": {
        "what_it_measures": "HbA1c measures average blood sugar over 2-3 months.",
        "high_implication": "High values may suggest blood sugar is running elevated.",
        "low_implication": "Low values are rarely a concern, but may indicate low blood sugar episodes.",
    },
    "LDL Cholesterol": {
        "what_it_measures": 'LDL Cholesterol measures "bad" cholesterol.',
        "high_implication": "High values may suggest increased risk for heart disease.",
        "low_implication": "Low values are generally positive.",
    },
    "eGFR": {
        "what_it_measures": "eGFR measures how well kidneys filter waste.",
        "high_implication": "High values may suggest normal to excellent kidney function.",
        "low_implication": "Low values may suggest kidneys may not be filtering as well as expected.",
    },
    "Hemoglobin": {
        "what_it_measures": "Hemoglobin measures oxygen-carrying protein in red blood cells.",
        "high_implication": "High values may suggest possible dehydration or blood disorder.",
        "low_implication": "Low values may suggest possible anemia.",
    },
    "TSH": {
        "what_it_measures": "TSH measures thyroid-stimulating hormone.",
        "high_implication": "High values may suggest thyroid may be underactive.",
        "low_implication": "Low values may suggest thyroid may be overactive.",
    },
}

JARGON_MAP: dict[str, str] = {
    "eGFR": "kidney filtration rate",
    "HbA1c": "blood sugar average (HbA1c)",
    "LDL Cholesterol": "bad cholesterol (LDL)",
    "TSH": "thyroid hormone level (TSH)",
    "ref_range": "normal range",
}

MARKER_CLUSTER: dict[str, str] = {
    "HbA1c": "metabolic",
    "LDL Cholesterol": "lipid",
    "eGFR": "renal",
    "Hemoglobin": "blood",
    "TSH": "thyroid",
}
