from rest_framework import serializers as s

from .models import CHOICES, KINDS, LIMIT, TEXT


class Strict(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict) or data.keys() - self.fields.keys():
            raise s.ValidationError({"detail": "Expected an object with known fields only."})
        return super().to_internal_value(data)


class Plain(s.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str) or "<" in data or ">" in data:
            self.fail("invalid")
        return super().to_internal_value(data)


class PublicQuestion(Strict):
    kind = s.ChoiceField(choices=KINDS)
    label = Plain(max_length=120)
    description = Plain(max_length=500, allow_blank=True, default="")
    required = s.BooleanField(default=False)
    options = s.ListField(child=Plain(max_length=80), max_length=12, default=list)


class OwnerQuestion(PublicQuestion):
    id = s.UUIDField(required=False)
    max_length = s.IntegerField(min_value=1, max_value=2000, allow_null=True, default=None)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            if not isinstance(data.get("id", ""), str):
                raise s.ValidationError({"id": "Expected a UUID string."})
            if type(data.get("required", False)) is not bool:
                raise s.ValidationError({"required": "Expected true or false."})
            if data.get("max_length") is not None and type(data["max_length"]) is not int:
                raise s.ValidationError({"max_length": "Expected an integer."})
            if not isinstance(data.get("options", []), list):
                raise s.ValidationError({"options": "Expected a list."})
        return super().to_internal_value(data)

    def validate(self, data):
        kind, options, limit = data["kind"], data["options"], data["max_length"]
        if kind in CHOICES:
            if len(options) < 2 or len(set(map(str.casefold, options))) != len(options):
                raise s.ValidationError({"options": "Provide 2-12 unique choices."})
        elif options:
            raise s.ValidationError({"options": "Only choice questions accept options."})
        if kind in TEXT:
            if limit and limit > TEXT[kind]:
                raise s.ValidationError({"max_length": f"Maximum is {TEXT[kind]}."})
            data["max_length"] = limit or TEXT[kind]
        elif limit is not None:
            raise s.ValidationError({"max_length": "Only text questions accept a character limit."})
        return data


class Document(Strict):
    revision = s.RegexField(r"^[a-f0-9]{64}$")
    questions = OwnerQuestion(many=True, max_length=LIMIT)

    def to_internal_value(self, data):
        try:
            return super().to_internal_value(data)
        except s.ValidationError as error:
            # The shared client reads a top-level detail for nested field errors.
            if isinstance(error.detail, dict):
                errors = error.detail.get("questions", [])
                if isinstance(errors, list):
                    for number, fields in enumerate(errors, 1):
                        if isinstance(fields, dict) and fields:
                            field = next(iter(fields))
                            error.detail["detail"] = f"Check question {number} ({field})."
                            break
            raise
