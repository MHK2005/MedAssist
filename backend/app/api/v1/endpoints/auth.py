"""Authentication endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.ratelimit import rate_limit
from app.core.security import hash_password
from app.models.verification import TokenPurpose
from app.services import mail_service, token_service

from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    DoctorRegisterRequest,
    EmailIn,
    LoginRequest,
    OtpIn,
    PasswordResetIn,
    TokenIn,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserOut,
)
from app.services.auth_service import (
    CnicAlreadyRegistered,
    EmailAlreadyRegistered,
    InactiveAccount,
    InvalidCredentials,
    LicenseAlreadyRegistered,
    authenticate,
    get_user_by_email,
    get_user_by_id,
    register_doctor,
    register_patient,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens_for(user: User) -> tuple[str, str]:
    return (
        create_access_token(user.id, user.role.value),
        create_refresh_token(user.id, user.role.value),
    )


def _send_verification_email(db: Session, user: User) -> str | None:
    """Email a verification link. Returns the link only in development with
    no SMTP configured, so the flow can be tried without a mailbox."""
    settings = get_settings()
    raw = token_service.issue(db, user, TokenPurpose.EMAIL_VERIFY)
    link = f"{settings.FRONTEND_URL}/verify-email?token={raw}"
    sent = mail_service.send_email(
        user.email, "Verify your MedAssist email",
        f"Hello {user.full_name},\n\nConfirm your email address:\n{link}\n\n"
        "The link works for 24 hours. If you did not register, ignore this message.",
    )
    if not sent and settings.ENVIRONMENT == "development":
        return link
    return None


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit("register", 10, 3600))])
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a patient or a doctor.

    The body is discriminated on `role`. Doctor accounts are created
    unverified and stay out of patient-facing search until an admin
    verifies the licence.

    Admin accounts cannot be created here. They are seeded.
    """
    if get_user_by_email(db, payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    try:
        if isinstance(payload, DoctorRegisterRequest):
            user = register_doctor(db, payload)
        else:
            user = register_patient(db, payload)
    except LicenseAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This licence number is already registered.",
        ) from None
    except CnicAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An application with this CNIC already exists.",
        ) from None
    except EmailAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    access, refresh = _tokens_for(user)
    link = _send_verification_email(db, user)
    return AuthResponse(access_token=access, refresh_token=refresh,
                        user=UserOut.model_validate(user), dev_verification_link=link)


@router.post("/login", response_model=AuthResponse,
             dependencies=[Depends(rate_limit("login", 15, 60))])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Exchange email and password for a token pair and the user record."""
    try:
        user = authenticate(db, payload.email, payload.password)
    except InvalidCredentials:
        # Deliberately does not say which of the two was wrong.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        ) from None
    except InactiveAccount:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is disabled.",
        ) from None

    if payload.expect_role and user.role.value != payload.expect_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This is not a {payload.expect_role} account. Use the correct sign-in page.",
        )

    access, refresh = _tokens_for(user)
    return AuthResponse(access_token=access, refresh_token=refresh, user=UserOut.model_validate(user))


@router.post("/refresh", response_model=TokenPair)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    """Exchange a valid refresh token for a new pair."""
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    user = get_user_by_id(db, int(claims["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid.",
        )

    access, refresh = _tokens_for(user)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user with their role profile attached."""
    return UserOut.model_validate(current_user)



# --- email verification ------------------------------------------------------


@router.post("/email/send-verification", dependencies=[Depends(rate_limit("email-send", 5, 3600))])
def resend_verification(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict:
    if user.email_verified_at is not None:
        return {"already_verified": True, "dev_verification_link": None}
    return {"already_verified": False, "dev_verification_link": _send_verification_email(db, user),
            "email_configured": mail_service.email_configured()}


@router.post("/email/verify", dependencies=[Depends(rate_limit("email-verify", 20, 3600))])
def verify_email(payload: TokenIn, db: Session = Depends(get_db)) -> dict:
    user = token_service.consume(db, TokenPurpose.EMAIL_VERIFY, payload.token)
    if user is None:
        raise HTTPException(status_code=400, detail="This link is invalid or has expired.")
    user.email_verified_at = datetime.now(UTC)
    db.commit()
    return {"verified": True}


# --- password reset ----------------------------------------------------------


@router.post("/password/forgot", dependencies=[Depends(rate_limit("pw-forgot", 5, 3600))])
def forgot_password(payload: EmailIn, db: Session = Depends(get_db)) -> dict:
    """Always answers the same way, so it cannot be used to find out which
    emails are registered."""
    settings = get_settings()
    user = get_user_by_email(db, payload.email)
    dev_link = None
    if user is not None and user.is_active:
        raw = token_service.issue(db, user, TokenPurpose.PASSWORD_RESET)
        link = f"{settings.FRONTEND_URL}/reset-password?token={raw}"
        sent = mail_service.send_email(
            user.email, "Reset your MedAssist password",
            f"Reset your password (valid for 1 hour):\n{link}\n\nIf this was not you, ignore this.",
        )
        if not sent and settings.ENVIRONMENT == "development":
            dev_link = link
    return {"message": "If that email is registered, a reset link has been sent.",
            "dev_reset_link": dev_link}


@router.post("/password/reset", dependencies=[Depends(rate_limit("pw-reset", 10, 3600))])
def reset_password(payload: PasswordResetIn, db: Session = Depends(get_db)) -> dict:
    user = token_service.consume(db, TokenPurpose.PASSWORD_RESET, payload.token)
    if user is None:
        raise HTTPException(status_code=400, detail="This link is invalid or has expired.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"reset": True}


# --- phone verification ------------------------------------------------------


@router.get("/phone/status")
def phone_status(user: User = Depends(get_current_user)) -> dict:
    return {"available": mail_service.sms_configured(), "verified": user.phone_verified_at is not None}


@router.post("/phone/send-otp", dependencies=[Depends(rate_limit("otp-send", 5, 3600))])
def send_otp(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    if not mail_service.sms_configured():
        raise HTTPException(
            status_code=503,
            detail="Phone verification is not available: no SMS provider is configured.",
        )
    if not user.phone:
        raise HTTPException(status_code=422, detail="Add a phone number first.")
    code = token_service.issue(db, user, TokenPurpose.PHONE_OTP)
    mail_service.send_sms(user.phone, f"Your MedAssist code is {code}. It expires in 10 minutes.")
    return {"sent": True}


@router.post("/phone/verify-otp", dependencies=[Depends(rate_limit("otp-verify", 20, 3600))])
def verify_otp(
    payload: OtpIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict:
    if token_service.consume(db, TokenPurpose.PHONE_OTP, payload.code, user) is None:
        raise HTTPException(status_code=400, detail="That code is wrong or has expired.")
    user.phone_verified_at = datetime.now(UTC)
    db.commit()
    return {"verified": True}
