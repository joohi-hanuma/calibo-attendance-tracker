from app.extensions import db
from app.models import Notification, TrainerBatch, User


def notify_user(user_id: int, title: str, message: str, category: str = 'info', link: str | None = None):
    if not user_id:
        return None
    notif = Notification(
        user_id=user_id,
        title=title[:150],
        message=message,
        category=category[:40],
        link=link,
    )
    db.session.add(notif)
    return notif


def notify_admins(title: str, message: str, category: str = 'info', link: str | None = None):
    admins = User.query.filter_by(role='admin', is_active=True).all()
    for admin in admins:
        notify_user(admin.id, title, message, category=category, link=link)


def notify_batch_trainers(batch_id: int, title: str, message: str, category: str = 'info', link: str | None = None):
    assignments = TrainerBatch.query.filter_by(batch_id=batch_id, is_active=True).all()
    seen = set()
    for tb in assignments:
        if tb.trainer and tb.trainer.status == 'active' and tb.trainer.user and tb.trainer.user.is_active:
            uid = tb.trainer.user_id
            if uid not in seen:
                seen.add(uid)
                notify_user(uid, title, message, category=category, link=link)
