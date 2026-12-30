from rest_framework import serializers


class JalaliDateTimeField(serializers.DateTimeField):
    """ISO datetime; the frontend converts to Jalali for display."""


class ChoiceDisplayField(serializers.Field):
    def __init__(self, **kwargs):
        kwargs["read_only"] = True
        super().__init__(**kwargs)

    def to_representation(self, value):
        return value

    def get_attribute(self, instance):
        getter = getattr(instance, f"get_{self.source}_display", None)
        return getter() if getter else None
