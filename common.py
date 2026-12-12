"""Shared constants: grade names, general follow-up guidance, notes shown in the UI and the PDF."""
GRADES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative DR"]

ADVICE = [
    "No signs of diabetic retinopathy detected. Continue routine annual screening and keep blood sugar and blood pressure well controlled.",
    "Mild changes. Repeat retinal screening in about 6-12 months and optimise blood sugar and blood pressure control.",
    "Moderate changes. Referral to an ophthalmologist for assessment is advised, with repeat screening in about 3-6 months.",
    "Severe changes with a high risk of progression. Prompt referral to an ophthalmologist is recommended.",
    "Sight-threatening disease. Urgent ophthalmology referral is recommended.",
]

DISCLAIMER = ("Decision-support tool built for an academic mini project. It is not a medical device and does not replace "
              "an examination by a qualified clinician.")

# Shown next to the clinical-factor chart. The current model was trained without real clinical data.
# After retraining with a real dataset that has clinical values, set this to "".
CLINICAL_NOTE = ("Clinical-factor effects are illustrative: the current model was trained without real clinical data, "
                 "so the grade is driven by the image.")
