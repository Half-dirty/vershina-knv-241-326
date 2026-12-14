import logging
from django.dispatch import Signal, receiver
from .models import Event

rejected = Signal()
logger = logging.getLogger('club')


@receiver(rejected)
def record_rejection(sender, user, code, message, object_ref='', **kwargs):
    Event.objects.create(user=user if user.is_authenticated else None, code=code,
                         message=message[:300], object_ref=object_ref[:100])
    logger.warning('%s %s', code, object_ref)
