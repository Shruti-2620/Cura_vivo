import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
import logging

logger = logging.getLogger("app.services.email")

class EmailService:
    @staticmethod
    def send_otp(to_email: str, otp_code: str) -> bool:
        """
        Send OTP to email address using SMTP.
        Falls back to console logging if credentials are not set.
        """
        smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_user = os.getenv("SMTP_USER")
        smtp_pass = os.getenv("SMTP_PASSWORD")
        
        # MOCK MODE: If credentials missing, log to console (Dev/Test)
        if not smtp_user or not smtp_pass:
            logger.warning("⚠️ SMTP credentials missing. Running in MOCK mode.")
            logger.info(f"📧 [MOCK EMAIL] To: {to_email} | OTP: {otp_code}")
            return True

        try:
            msg = MIMEMultipart()
            msg['From'] = smtp_user
            msg['To'] = to_email
            msg['Subject'] = "MedBro Verification Code"
            
            body = f"""
Hello,

Your verification code is: {otp_code}

This code is valid for 5 minutes.
If you did not request this code, please ignore this email.

Best regards,
MedBro Security Team
            """
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(smtp_user, smtp_pass)
            text = msg.as_string()
            server.sendmail(smtp_user, to_email, text)
            server.quit()
            logger.info(f"✅ OTP sent successfully to {to_email}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to send email to {to_email}: {e}")
            return False
