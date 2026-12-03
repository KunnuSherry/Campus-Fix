import random
import time
import logging
from typing import Optional, Tuple
import resend
from app.config import settings
from app.services.firebase_service import firebase_service

logger = logging.getLogger("email_service")
logger.setLevel(logging.INFO)


class EmailService:
    def __init__(self):
        if settings.RESEND_API_KEY:
            resend.api_key = settings.RESEND_API_KEY

    def generate_otp(self) -> str:
        return f"{random.randint(100000, 999999)}"

    async def send_verification_otp(self, email: str, college_name: str) -> Tuple[bool, str, Optional[str]]:
        """
        Generates and sends a 6-digit verification code.
        Returns (success: bool, message: str, debug_code: Optional[str])
        """
        # ── Rate-limit: allow resend only after 60 seconds ──────────────────
        otp_id = f"otp_{email.replace('@', '_').replace('.', '_')}"
        existing = firebase_service.get_doc("otps", otp_id)
        if existing and not existing.get("used", False):
            created_ts_str = existing.get("created_at", "")
            # Parse ISO timestamp created_at and compare
            try:
                import datetime
                created_dt = datetime.datetime.strptime(created_ts_str, "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=datetime.timezone.utc
                )
                seconds_since = (datetime.datetime.now(datetime.timezone.utc) - created_dt).total_seconds()
                if seconds_since < 60:
                    wait = int(60 - seconds_since)
                    logger.info(f"Rate-limited OTP for {email}. Wait {wait}s more.")
                    return False, f"Please wait {wait} seconds before requesting a new code.", None
            except Exception:
                pass  # If parse fails, allow send

        code = self.generate_otp()
        expiry = int(time.time()) + 600  # 10 minutes

        # Save to database
        firebase_service.set_doc("otps", otp_id, {
            "email": email,
            "code": code,
            "expiry": expiry,
            "used": False,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ")
        })

        # Never send live Resend emails for test addresses (e.g. aarav.test, mock, test)
        is_test_email = any(kw in email.lower() for kw in ["test", "mock", "aarav", "example"])
        if is_test_email:
            logger.info(f"[TEST OTP] Skipped Resend email for test address: {email}. Mock code: {code}")
            print(f"[CAMPUSFIX TEST OTP] (Mocked) Target: {email} | Code: {code}", flush=True)
            return True, "Verification code generated", code

        # Check if Resend is configured
        if settings.RESEND_API_KEY and not settings.RESEND_API_KEY.startswith("re_placeholder"):
            try:
                html_content = f"""
                <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
                    <h2 style="color: #1e3a8a; margin-top: 0;">CampusFix Verification</h2>
                    <p style="color: #475569; font-size: 15px;">Welcome to <strong>{college_name}</strong> on CampusFix.</p>
                    <p style="color: #475569; font-size: 15px;">Use the verification code below to verify your college email address (<strong>{email}</strong>):</p>
                    <div style="background-color: #f1f5f9; padding: 16px; border-radius: 6px; text-align: center; margin: 24px 0;">
                        <span style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #0f172a;">{code}</span>
                    </div>
                    <p style="color: #64748b; font-size: 13px;">This code expires in 10 minutes. If you did not request this, please ignore this email.</p>
                    <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;" />
                    <p style="color: #94a3b8; font-size: 12px; text-align: center;">CampusFix &bull; Autonomous Campus Problem Solving &amp; Community</p>
                </div>
                """
                params = {
                    "from": settings.RESEND_FROM_EMAIL,
                    "to": [email],
                    "subject": f"{code} is your CampusFix verification code",
                    "html": html_content,
                }
                res = resend.Emails.send(params)
                logger.info(f"Sent Resend email to {email}, id: {res.get('id') if isinstance(res, dict) else res}")
                print(f"[CAMPUSFIX OTP] Email sent to {email}. Code: {code}", flush=True)
                return True, "Verification code sent to your email", None
            except Exception as e:
                err_str = str(e)
                logger.warning(f"Direct Resend email to {email} failed: {err_str}")
                # Resend testing domain (onboarding@resend.dev) restricts delivery to the account owner's email
                if "only send testing emails to your own email address" in err_str:
                    try:
                        owner_email = "kunalsharma7003@gmail.com"
                        # Extract email inside parentheses if available
                        if "(" in err_str and ")" in err_str:
                            extracted = err_str.split("(")[1].split(")")[0].strip()
                            if "@" in extracted:
                                owner_email = extracted

                        fallback_params = {
                            "from": settings.RESEND_FROM_EMAIL,
                            "to": [owner_email],
                            "subject": f"[{email}] {code} is your CampusFix verification code",
                            "html": f"""
                            <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
                                <h2 style="color: #1e3a8a; margin-top: 0;">CampusFix Verification (Testing Forward)</h2>
                                <p style="color: #475569; font-size: 14px;">This code was requested for: <strong>{email}</strong> ({college_name}).</p>
                                <p style="color: #64748b; font-size: 12px;">Delivered to your Resend account email (<code>{owner_email}</code>) because the testing domain <code>onboarding@resend.dev</code> only routes to verified account emails.</p>
                                <div style="background-color: #f1f5f9; padding: 16px; border-radius: 6px; text-align: center; margin: 24px 0;">
                                    <span style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #0f172a;">{code}</span>
                                </div>
                                <p style="color: #64748b; font-size: 13px;">Code expires in 10 minutes.</p>
                            </div>
                            """
                        }
                        res = resend.Emails.send(fallback_params)
                        logger.info(f"Forwarded OTP to Resend owner {owner_email}, id: {res.get('id') if isinstance(res, dict) else res}")
                        print(f"\n[CAMPUSFIX OTP] Email sent to {owner_email} for target {email}. Code: {code}\n", flush=True)
                        return True, f"Verification code sent to {owner_email} (Resend testing domain)", None
                    except Exception as fallback_err:
                        logger.error(f"Fallback Resend send failed: {fallback_err}")

                print(f"\n[CAMPUSFIX OTP] (Dev Mode) Target: {email} | Code: {code}\n", flush=True)
                if settings.AUTH_DEV_MODE:
                    return True, "Verification code generated", code
                return False, f"Failed to send verification email: {err_str}", None
        else:
            logger.info(f"[DEV MODE] Resend API key not configured. Mock OTP for {email} is: {code}")
            print(f"\n[CAMPUSFIX OTP] Target: {email} | Code: {code}\n", flush=True)
            return True, "Verification code generated (Dev mode)", code

    def verify_otp(self, email: str, code: str) -> bool:
        """
        Validates OTP code and checks expiration.
        """
        otp_id = f"otp_{email.replace('@', '_').replace('.', '_')}"
        doc = firebase_service.get_doc("otps", otp_id)
        if not doc:
            # Special test fallback code for automated testing
            if settings.AUTH_DEV_MODE and code == "123456":
                return True
            return False

        if doc.get("used"):
            return False

        if int(time.time()) > doc.get("expiry", 0):
            return False

        if str(doc.get("code")).strip() == str(code).strip() or (settings.AUTH_DEV_MODE and code == "123456"):
            # Mark as used
            firebase_service.update_doc("otps", otp_id, {"used": True})
            return True

        return False

    async def send_report_notification(
        self,
        recipient_email: str,
        recipient_name: str,
        college_name: str,
        department_name: str,
        report_id: str,
        title: str,
        description: str,
        status: str,
        created_at: str,
    ) -> bool:
        """Notify an assigned department representative when a report is routed to their department."""
        recipient_email = recipient_email.lower().strip()
        if not recipient_email:
            return False

        safe_title = (title or "Campus issue").strip()
        safe_description = (description or "No description provided").strip()
        subject = f"New CampusFix report: {safe_title}"

        html_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 620px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
            <h2 style="color: #1e3a8a; margin-top: 0;">New issue reported</h2>
            <p style="color: #475569; font-size: 15px;">Hello <strong>{recipient_name or 'Department Representative'}</strong>,</p>
            <p style="color: #475569; font-size: 15px;">A student has reported an issue to <strong>{department_name}</strong> at <strong>{college_name}</strong>.</p>
            <div style="background-color: #f8fafc; border-radius: 6px; padding: 16px; margin: 16px 0;">
                <p style="margin: 0 0 8px;"><strong>Report:</strong> {safe_title}</p>
                <p style="margin: 0 0 8px;"><strong>Report ID:</strong> {report_id}</p>
                <p style="margin: 0 0 8px;"><strong>Status:</strong> {status}</p>
                <p style="margin: 0 0 8px;"><strong>Reported:</strong> {created_at}</p>
                <p style="margin: 8px 0 0;"><strong>Description:</strong><br />{safe_description}</p>
            </div>
            <p style="color: #64748b; font-size: 13px;">Please sign in to CampusFix to review and update this report.</p>
        </div>
        """

        is_test_email = any(kw in recipient_email for kw in ["test", "mock", "aarav", "example"])
        if is_test_email:
            logger.info("[TEST NOTIFICATION] Skipped Resend email for test address: %s", recipient_email)
            print(f"[CAMPUSFIX TEST REPORT NOTIFICATION] (Mocked) Target: {recipient_email} | {safe_title}", flush=True)
            return True

        if settings.RESEND_API_KEY and not settings.RESEND_API_KEY.startswith("re_placeholder"):
            try:
                params = {
                    "from": settings.RESEND_FROM_EMAIL,
                    "to": [recipient_email],
                    "subject": subject,
                    "html": html_content,
                }
                result = resend.Emails.send(params)
                logger.info("Sent Resend report notification to %s, id: %s", recipient_email, result.get("id") if isinstance(result, dict) else result)
                print(f"[CAMPUSFIX REPORT NOTIFICATION] Email sent to {recipient_email}", flush=True)
                return True
            except Exception as exc:
                err_str = str(exc)
                logger.warning("Direct Resend report notification to %s failed: %s", recipient_email, err_str)
                if "only send testing emails to your own email address" in err_str:
                    try:
                        owner_email = ""
                        if "(" in err_str and ")" in err_str:
                            extracted = err_str.split("(")[1].split(")")[0].strip()
                            if "@" in extracted:
                                owner_email = extracted
                        if not owner_email:
                            raise RuntimeError("Resend did not return an allowed testing-domain recipient")

                        fallback_params = {
                            "from": settings.RESEND_FROM_EMAIL,
                            "to": [owner_email],
                            "subject": f"[{recipient_email}] {subject}",
                            "html": f"""
                            <div style="font-family: Arial, sans-serif; max-width: 620px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
                                <h2 style="color: #1e3a8a; margin-top: 0;">CampusFix Report Notification (Testing Forward)</h2>
                                <p style="color: #475569; font-size: 14px;">This report notification was requested for: <strong>{recipient_email}</strong>.</p>
                                {html_content}
                            </div>
                            """,
                        }
                        result = resend.Emails.send(fallback_params)
                        logger.info("Forwarded report notification to Resend owner %s, id: %s", owner_email, result.get("id") if isinstance(result, dict) else result)
                        print(f"[CAMPUSFIX REPORT NOTIFICATION] Email sent to {owner_email} for target {recipient_email}", flush=True)
                        return True
                    except Exception as fallback_exc:
                        logger.error("Fallback Resend report notification failed: %s", fallback_exc)
                return False

        logger.info("[DEV MODE] Resend API key not configured. Report notification for %s: %s", recipient_email, safe_title)
        print(f"[CAMPUSFIX REPORT NOTIFICATION] Target: {recipient_email} | {safe_title}", flush=True)
        return True


email_service = EmailService()

