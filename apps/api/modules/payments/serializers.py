from rest_framework import serializers as s

from modules.questionnaires.serializers import Strict


class MinorUnits(s.IntegerField):
    def to_internal_value(self, data):
        if type(data) is not int:
            raise s.ValidationError("Use integer minor units.")
        return super().to_internal_value(data)


class Quote(Strict):
    amount = MinorUnits(min_value=50, max_value=999999)
    currency = s.ChoiceField(choices=["usd", "eur", "jpy"])

    def validate(self, attrs):
        if attrs["currency"] == "jpy" and attrs["amount"] < 100:
            raise s.ValidationError("Minimum 100 yen.")
        return attrs
