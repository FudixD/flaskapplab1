from threading import Thread

from flask import current_app, render_template, url_for
from flask_mail import Message

from app import db, mail
from app.users.models import Notification

TEXTS = {
    "follow": "підписується на вас",
    "like": "вподобав(-ла) ваш пост",
    "comment": "прокоментував(-ла) ваш пост",
    "reply": "відповів(-ла) на ваш коментар",
}
EMAIL_KINDS = ("follow", "comment", "reply")


def notification_url(notification):
    if notification.post_id:
        return url_for("posts.detail_post", id=notification.post_id)
    return url_for("users.public_profile", username=notification.actor.username)


def _deliver(app, message):
    with app.app_context():
        try:
            mail.send(message)
        except Exception:
            app.logger.exception("Не вдалося надіслати лист")


def send_email(user, subject, **context):
    app = current_app._get_current_object()
    message = Message(subject=subject, recipients=[user.email])
    message.body = render_template("email/notification.txt", user=user, **context)

    if app.testing:
        mail.send(message)
    elif app.config["MAIL_SERVER"]:
        Thread(target=_deliver, args=(app, message), daemon=True).start()
    else:
        app.logger.info("Лист (MAIL_SERVER не задано)\nКому: %s\nТема: %s\n%s", user.email, subject, message.body)


def notify(recipient, actor, kind, post=None):
    if recipient is None or recipient.id == actor.id:
        return

    if kind in ("follow", "like"):
        exists = db.session.scalar(
            db.select(Notification.id).filter_by(
                user_id=recipient.id, actor_id=actor.id, kind=kind, post_id=post.id if post else None
            )
        )
        if exists:
            return

    notification = Notification(
        user_id=recipient.id, actor_id=actor.id, kind=kind, post_id=post.id if post else None
    )
    db.session.add(notification)
    db.session.commit()

    if kind in EMAIL_KINDS and recipient.profile.email_notifications:
        if post:
            link = url_for("posts.detail_post", id=post.id, _external=True)
        else:
            link = url_for("users.public_profile", username=actor.username, _external=True)
        send_email(recipient, "Нове сповіщення", actor=actor, text=TEXTS[kind], post=post, link=link)
