from django.utils.text import slugify
from rest_framework import serializers

from .models import TRANSITIONS, Campaign, Status


class CampaignSerializer(serializers.ModelSerializer):
    slug = serializers.CharField(
        max_length=80,
        help_text="Globally unique ASCII slug. "
        "Spaces and underscores become hyphens. Use lowercase letters and digits.",
    )
    transitions = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "launch_date",
            "status",
            "created_at",
            "updated_at",
            "transitions",
        )

    def get_transitions(self, obj) -> list[str]:
        return list(TRANSITIONS[obj.status])

    def validate_slug(self, value):
        normalized = slugify(value.replace("_", "-"))
        if not normalized or len(normalized) > 80:
            raise serializers.ValidationError(
                "Enter a slug with 1-80 ASCII letters or digits and hyphens."
            )
        return normalized

    def validate(self, attrs):
        if set(self.initial_data) - {"name", "slug", "description", "launch_date", "status"}:
            raise serializers.ValidationError("Unexpected or read-only field.")
        current = self.instance.status if self.instance else Status.DRAFT
        target = attrs.get("status", current)
        if target != current and (not self.instance or target not in TRANSITIONS[current]):
            raise serializers.ValidationError({"status": "This status change is not allowed."})
        return attrs
