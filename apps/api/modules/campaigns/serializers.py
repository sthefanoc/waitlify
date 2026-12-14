from datetime import date

from django.utils.text import slugify
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from modules.questionnaires.serializers import PublicQuestion

from .models import TRANSITIONS, Campaign, Status

PAGE_FIELDS = ("brand", "headline", "supporting_text", "cta", "theme", "centered", "show_countdown")


class PublicPageSerializer(serializers.ModelSerializer):
    questions = serializers.SerializerMethodField()
    launch_date = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = (*PAGE_FIELDS, "launch_date", "questions")
        read_only_fields = fields

    @extend_schema_field(PublicQuestion(many=True))
    def get_questions(self, obj):
        # Publication can change between the campaign and question reads.
        if not obj.public_key:
            return []
        rows = obj.questions.filter(
            campaign__status=Status.ACTIVE,
            campaign__public_key=obj.public_key,
            campaign__slug=obj.slug,
        )
        return PublicQuestion(rows, many=True).data

    def get_launch_date(self, obj) -> date | None:
        """Midnight UTC on this date. Hidden or unscheduled dates return null."""
        return obj.launch_date if obj.show_countdown else None


class CampaignSerializer(serializers.ModelSerializer):
    slug = serializers.CharField(
        max_length=80,
        help_text="Globally unique ASCII slug. "
        "Spaces and underscores become hyphens. Use lowercase letters and digits.",
    )
    publish = serializers.BooleanField(
        required=False,
        write_only=True,
        help_text="True publishes an active page. False revokes its link.",
    )
    transitions = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = (
            *PAGE_FIELDS,
            "public_path",
            "publish",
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
        if set(self.initial_data) - {
            *PAGE_FIELDS,
            "publish",
            "name",
            "slug",
            "description",
            "launch_date",
            "status",
        }:
            raise serializers.ValidationError("Unexpected or read-only field.")
        current = self.instance.status if self.instance else Status.DRAFT
        target = attrs.get("status", current)
        if target != current and (not self.instance or target not in TRANSITIONS[current]):
            raise serializers.ValidationError({"status": "This status change is not allowed."})
        for key in ("brand", "headline", "supporting_text", "cta"):
            if key in attrs and (
                not isinstance(self.initial_data[key], str) or any(c in attrs[key] for c in "<>")
            ):
                raise serializers.ValidationError({key: "Use plain text without angle brackets."})
        for key in ("publish", "show_countdown", "centered"):
            if key in attrs and type(self.initial_data[key]) is not bool:
                raise serializers.ValidationError({key: "Use true or false."})
        publish = attrs.pop("publish", None)
        if publish and target != Status.ACTIVE:
            raise serializers.ValidationError(
                {"publish": "Activate the campaign before publishing."}
            )
        if self.instance:
            attrs["public_key"] = self.instance.publication_key(attrs, publish)
        return attrs
