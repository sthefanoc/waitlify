import hashlib
import json

from rest_framework.exceptions import ValidationError

from .models import Question
from .serializers import OwnerQuestion


def snapshot(rows):
    questions = OwnerQuestion(rows, many=True).data
    revision = hashlib.sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest()
    return {"revision": revision, "questions": questions}


def replace(campaign, rows, questions):
    """Caller holds the campaign lock until commit."""
    remaining = {q.id: q for q in rows}
    for position, fields in enumerate(questions):
        pk = fields.pop("id", None)
        current = remaining.pop(pk, None)
        if pk and current is None:
            raise ValidationError({"detail": "Unknown or repeated question."})
        if current and current.kind == fields["kind"]:
            for key, value in fields.items():
                setattr(current, key, value)
            current.position = position
            current.save()
        else:
            if current:
                current.delete()
            Question.objects.create(campaign=campaign, position=position, **fields)
    campaign.questions.filter(pk__in=remaining).delete()
    return snapshot(campaign.questions.all())
