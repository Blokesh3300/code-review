import os
import smtplib
import asyncio
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from backend.utils.logger import logger

async def send_email(to_email: str, subject: str, html_content: str):
    """
    Sends an email using SMTP configured via environment variables.
    Runs in a background thread using asyncio.to_thread to avoid blocking the event loop.
    """
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = os.getenv("SMTP_PORT")
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "no-reply@projectreviewer.com")
    smtp_use_tls = os.getenv("SMTP_TLS", "true").lower() == "true"
    smtp_use_ssl = os.getenv("SMTP_SSL", "false").lower() == "true"

    env_mode = os.getenv("ENV_MODE", "development").lower()
    
    # Check for missing config
    if not (smtp_host and smtp_port and smtp_user and smtp_password):
        if env_mode == "production":
            logger.critical("PRODUCTION ERROR: SMTP parameters are missing. Cannot dispatch email!")
            raise ValueError("SMTP configuration parameters missing in production mode.")
        else:
            logger.info(
                f"\n" + "="*80 + 
                f"\n[DEV/TEST MOCK EMAIL] Dispatching email to: {to_email}"
                f"\nSubject: {subject}"
                f"\nContent:\n{html_content}\n" + 
                "="*80 + "\n"
            )
            return

    def _send():
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = smtp_from
            msg["To"] = to_email

            part = MIMEText(html_content, "html")
            msg.attach(part)

            # Establish Connection
            if smtp_use_ssl:
                server = smtplib.SMTP_SSL(smtp_host, int(smtp_port), timeout=10)
            else:
                server = smtplib.SMTP(smtp_host, int(smtp_port), timeout=10)

            server.ehlo()

            # Start TLS if required
            if smtp_use_tls and not smtp_use_ssl:
                server.starttls()
                server.ehlo()

            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)

            server.sendmail(smtp_from, [to_email], msg.as_string())
            server.quit()
            logger.info(f"Successfully dispatched SMTP email to {to_email}")
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}", exc_info=True)
            raise e

    await asyncio.to_thread(_send)
