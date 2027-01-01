import aiosmtplib
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType
from fastapi_mail.errors import ConnectionErrors

from .config import settings


class EmailDeliveryError(Exception):
    pass


mail_config = ConnectionConfig(
    MAIL_USERNAME=settings.mail_username,
    MAIL_PASSWORD=settings.mail_password,
    MAIL_FROM=settings.mail_from,
    MAIL_PORT=settings.mail_port,
    MAIL_SERVER=settings.mail_server,
    MAIL_FROM_NAME=settings.mail_from_name,
    MAIL_STARTTLS=settings.mail_starttls,
    MAIL_SSL_TLS=settings.mail_ssl_tls,
    USE_CREDENTIALS=bool(settings.mail_username and settings.mail_password),
    VALIDATE_CERTS=True,
)
fast_mail = FastMail(mail_config)


async def send_user_email(recipient: str, subject: str, body: str) -> None:
    message = MessageSchema(
        subject=subject,
        recipients=[recipient],
        body=body,
        subtype=MessageType.plain,
    )
    try:
        await fast_mail.send_message(message)
    except (ConnectionErrors, aiosmtplib.SMTPException) as error:
        raise EmailDeliveryError(
            "The notification email could not be delivered."
        ) from error
