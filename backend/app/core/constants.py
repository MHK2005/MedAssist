"""Fixed vocabularies used across the application."""

# Doctor specialties.
#
# Held as a constrained list rather than free text so that the Phase 4
# search filter groups reliably. Free text produces "Cardiology",
# "cardiology" and "Cardiologist" as three different filter values.
#
# Stored as a plain string column with validation at the API boundary,
# not a database enum, because altering a Postgres enum in a migration is
# more painful than it is worth at this scale.
SPECIALTIES: tuple[str, ...] = (
    "cardiology",
    "dermatology",
    "endocrinology",
    "ent",
    "gastroenterology",
    "general_medicine",
    "gynecology",
    "neurology",
    "oncology",
    "ophthalmology",
    "orthopedics",
    "pediatrics",
    "psychiatry",
    "pulmonology",
    "urology",
)

SPECIALTY_LABELS: dict[str, str] = {
    "cardiology": "Cardiology",
    "dermatology": "Dermatology",
    "endocrinology": "Endocrinology",
    "ent": "ENT",
    "gastroenterology": "Gastroenterology",
    "general_medicine": "General medicine",
    "gynecology": "Gynecology",
    "neurology": "Neurology",
    "oncology": "Oncology",
    "ophthalmology": "Ophthalmology",
    "orthopedics": "Orthopedics",
    "pediatrics": "Pediatrics",
    "psychiatry": "Psychiatry",
    "pulmonology": "Pulmonology",
    "urology": "Urology",
}
