"""Request and response models for authentication."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.constants import SPECIALTIES
from app.schemas.doctor import AvailabilitySlotIn, ConsultationType, validate_schedule
from app.models.user import UserRole

Password = Annotated[str, Field(min_length=8, max_length=72)]


class _BaseRegister(BaseModel):
    email: EmailStr
    password: Password
    full_name: Annotated[str, Field(min_length=2, max_length=120)]
    phone: Annotated[str | None, Field(default=None, max_length=32)]

    @field_validator("password")
    @classmethod
    def _password_has_variety(cls, value: str) -> str:
        if value.isdigit() or value.isalpha():
            raise ValueError("Password must contain both letters and numbers.")
        return value


class PatientRegisterRequest(_BaseRegister):
    role: Literal["patient"] = "patient"
    date_of_birth: date | None = None
    gender: Annotated[str | None, Field(default=None, max_length=20)]
    city: Annotated[str | None, Field(default=None, max_length=80)]


class DoctorRegisterRequest(_BaseRegister):
    """The four-step doctor application, sent in one request.

    Documents (CNIC front and back, PMDC certificate, degree, profile
    picture, specialization certificate) are uploaded right after
    registration. The application cannot be reviewed until they are present.
    """

    role: Literal["doctor"] = "doctor"
    phone: Annotated[str, Field(min_length=10, max_length=32)]
    full_name: Annotated[str, Field(min_length=3, max_length=120)]
    surname: Annotated[str | None, Field(default=None, max_length=60)]
    specialty: str
    #: The PMDC registration number.
    license_number: Annotated[str, Field(min_length=3, max_length=60)]
    cnic: str
    degree: Literal["MBBS", "BDS"]
    university: Annotated[str, Field(min_length=3, max_length=160)]
    graduation_year: Annotated[int, Field(ge=1960)]
    postgraduate_qualifications: Annotated[str | None, Field(default=None, max_length=600)]
    additional_certifications: Annotated[str | None, Field(default=None, max_length=600)]
    additional_specialties: Annotated[str | None, Field(default=None, max_length=200)]
    previous_affiliations: Annotated[str | None, Field(default=None, max_length=600)]
    hospital_name: Annotated[str | None, Field(default=None, max_length=160)]
    clinic_address: Annotated[str | None, Field(default=None, max_length=300)]
    languages: Annotated[str | None, Field(default=None, max_length=160)]
    bio: Annotated[str | None, Field(default=None, max_length=2000)]
    experience_years: Annotated[int | None, Field(default=None, ge=0, le=70)]
    consultation_type: ConsultationType
    consultation_fee: Annotated[Decimal, Field(ge=0, le=1_000_000)]
    city: Annotated[str | None, Field(default=None, max_length=80)]
    availability: Annotated[list[AvailabilitySlotIn], Field(min_length=1, max_length=40)]
    accept_terms: bool
    accept_privacy: bool
    declare_accurate: bool
    authorize_verification: bool

    @field_validator("password")
    @classmethod
    def _strong_password(cls, value: str) -> str:
        if not (re.search(r"[a-z]", value) and re.search(r"[A-Z]", value) and re.search(r"\d", value)):
            raise ValueError("Use an uppercase letter, a lowercase letter and a number.")
        return value

    @field_validator("phone")
    @classmethod
    def _phone_shape(cls, value: str) -> str:
        digits = re.sub(r"[\s\-()]", "", value)
        if not re.fullmatch(r"(\+92|0092|0)?3\d{9}", digits):
            raise ValueError("Enter a Pakistani mobile number, for example 0300 1234567.")
        return digits

    @field_validator("specialty")
    @classmethod
    def _known_specialty(cls, value: str) -> str:
        normalised = value.strip().lower()
        if normalised not in SPECIALTIES:
            raise ValueError(f"Specialty must be one of: {', '.join(SPECIALTIES)}")
        return normalised

    @field_validator("cnic")
    @classmethod
    def _cnic_has_13_digits(cls, value: str) -> str:
        digits = re.sub(r"\D", "", value)
        if len(digits) != 13:
            raise ValueError("A CNIC has 13 digits, for example 12345-1234567-1.")
        return digits

    @field_validator("graduation_year")
    @classmethod
    def _graduation_not_in_future(cls, value: int) -> int:
        if value > date.today().year:
            raise ValueError("Graduation year cannot be in the future.")
        return value

    @model_validator(mode="after")
    def _cross_checks(self) -> DoctorRegisterRequest:
        if not (self.accept_terms and self.accept_privacy and self.declare_accurate
                and self.authorize_verification):
            raise ValueError(
                "Accept the terms, the privacy policy, the accuracy declaration and the "
                "verification authorisation to apply."
            )
        # A specialty needs a specialist qualification. A general physician
        # does not.
        if self.specialty != "general_medicine" and not (
            self.postgraduate_qualifications or "").strip():
            raise ValueError(
                "A specialist needs a postgraduate qualification (for example FCPS, MD, MS, "
                "MRCP). Choose General medicine if you hold only an MBBS."
            )
        if self.consultation_type in ("in_clinic", "both") and not (
            (self.hospital_name or "").strip() and (self.clinic_address or "").strip()
            and (self.city or "").strip()
        ):
            raise ValueError(
                "In-clinic consultation needs the clinic or hospital name, address and city."
            )
        validate_schedule(self.availability, self.consultation_type, complete=True)
        return self


# Discriminated on `role`, so one endpoint accepts either shape and
# FastAPI reports which variant failed validation.
RegisterRequest = Annotated[
    PatientRegisterRequest | DoctorRegisterRequest,
    Field(discriminator="role"),
]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    #: Optional. The doctor login page sends "doctor" so a patient account is
    #: not signed in through it.
    expect_role: Literal["patient", "doctor", "admin"] | None = None


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: Annotated[str, Field(min_length=6, max_length=200)]


class PasswordResetIn(BaseModel):
    token: Annotated[str, Field(min_length=10, max_length=200)]
    new_password: Password

    @field_validator("new_password")
    @classmethod
    def _variety(cls, value: str) -> str:
        if value.isdigit() or value.isalpha():
            raise ValueError("Password must contain both letters and numbers.")
        return value


class OtpIn(BaseModel):
    code: Annotated[str, Field(min_length=6, max_length=6, pattern=r"^\d{6}$")]


class RefreshRequest(BaseModel):
    refresh_token: str


class PatientProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date_of_birth: date | None
    gender: str | None
    city: str | None


class DoctorProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    specialty: str
    license_number: str
    bio: str | None
    experience_years: int | None
    consultation_fee: Decimal | None
    city: str | None
    is_verified: bool
    application_status: str
    rejection_reason: str | None = None
    degree: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    hospital_name: str | None = None
    clinic_address: str | None = None
    languages: str | None = None
    #: Only the last four digits ever leave the server.
    cnic_last4: str | None = None
    public_id: str | None = None
    consultation_type: str | None = None
    postgraduate_qualifications: str | None = None
    reverify_reason: str | None = None

    @field_validator("application_status", mode="before")
    @classmethod
    def _status_value(cls, value: object) -> object:
        return getattr(value, "value", value)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: UserRole
    full_name: str
    phone: str | None
    is_active: bool
    email_verified_at: datetime | None = None
    phone_verified_at: datetime | None = None
    patient_profile: PatientProfileOut | None = None
    doctor_profile: DoctorProfileOut | None = None


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"


class AuthResponse(TokenPair):
    user: UserOut
    #: Development only, and only when no SMTP server is configured: the
    #: email-verification link, so the flow can be tried without a mailbox.
    dev_verification_link: str | None = None
