from django.utils.text import slugify
from django.utils.translation import gettext
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.models import Profile, display_name

from media.files import sign_link

from .models import Checklist, ChecklistDocument, ChecklistEntry, ChecklistNote, ChecklistTemplate

MAX_SECTIONS = 30
MAX_ITEMS = 200
MAX_OPTIONS = 12
KINDS = ("tick", "choice", "value")
# Items that read and write a field of the archer's profile instead of keeping their own answer.
PROFILE_FIELDS = {"dominant_eye": Profile.Hand.values, "dominant_hand": Profile.Hand.values}


class ChecklistItemSerializer(serializers.Serializer):
    key = serializers.CharField(max_length=40, required=False, help_text="Made by the server for a new item; stays the same afterwards")
    title = serializers.CharField(max_length=150)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    kind = serializers.ChoiceField(choices=KINDS, default="tick")
    options = serializers.ListField(child=serializers.CharField(max_length=40), required=False, default=list, help_text="The choices of a `choice` item")
    field = serializers.ChoiceField(choices=list(PROFILE_FIELDS), required=False, help_text="A `choice` item that is this field of the archer's profile")

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("An item needs a title"))
        return value

    def validate(self, attrs):
        if attrs["kind"] != "choice":
            attrs.pop("field", None)
            attrs["options"] = []
        elif "field" in attrs:
            attrs["options"] = PROFILE_FIELDS[attrs["field"]]
        else:
            options = [o.strip() for o in attrs["options"] if o.strip()]
            if len(options) < 2 or len(options) > MAX_OPTIONS or len(set(options)) != len(options):
                raise serializers.ValidationError({"options": gettext("A choice needs between 2 and %(n)s different options") % {"n": MAX_OPTIONS}})
            attrs["options"] = options
        return attrs


class ChecklistSectionSerializer(serializers.Serializer):
    key = serializers.CharField(max_length=40, required=False)
    title = serializers.CharField(max_length=150)
    text = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="", help_text="Shown above the items, e.g. reference values")
    items = ChecklistItemSerializer(many=True, required=False, default=list)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("A section needs a title"))
        return value


def _new_key(title, taken, fallback):
    base = (slugify(title).replace("-", "_") or fallback)[:30]
    key, n = base, 2
    while key in taken:
        key, n = f"{base}_{n}", n + 1
    return key


def clean_sections(sections, used=()):
    """The sections as stored, and every key the template has used so far. A new section or item gets a key made from its
    title; a key given by the app must be one the template had (it is how an item keeps its identity) and not appear twice."""
    if len(sections) > MAX_SECTIONS:
        raise serializers.ValidationError({"sections": gettext("A checklist can have %(n)s sections at most") % {"n": MAX_SECTIONS}})
    if sum(len(s["items"]) for s in sections) > MAX_ITEMS:
        raise serializers.ValidationError({"sections": gettext("A checklist can have %(n)s items at most") % {"n": MAX_ITEMS}})
    used = set(used)
    given = [s["key"] for s in sections if s.get("key")] + [i["key"] for s in sections for i in s["items"] if i.get("key")]
    if len(given) != len(set(given)) or any(k not in used for k in given):
        raise serializers.ValidationError({"sections": gettext("The checklist changed meanwhile; open it again")})
    taken = used | set(given)
    clean = []
    for s in sections:
        skey = s.get("key") or _new_key(s["title"], taken, "section")
        taken.add(skey)
        items = []
        for i in s["items"]:
            ikey = i.get("key") or _new_key(i["title"], taken, "item")
            taken.add(ikey)
            item = {"key": ikey, "title": i["title"], "description": i["description"].strip(), "kind": i["kind"]}
            if i["kind"] == "choice":
                item["options"] = i["options"]
                if "field" in i:
                    item["field"] = i["field"]
            items.append(item)
        clean.append({"key": skey, "title": s["title"], "text": s["text"].strip(), "items": items})
    return clean, sorted(taken)


def items_of(sections):
    return {i["key"]: i for s in sections for i in s["items"]}


class ChecklistItemViewSerializer(serializers.Serializer):
    """An item as the server sends it: always with its key."""

    key = serializers.CharField()
    title = serializers.CharField()
    description = serializers.CharField()
    kind = serializers.ChoiceField(choices=KINDS)
    options = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    field = serializers.ChoiceField(choices=list(PROFILE_FIELDS), required=False)


class ChecklistSectionViewSerializer(serializers.Serializer):
    key = serializers.CharField()
    title = serializers.CharField()
    text = serializers.CharField()
    items = ChecklistItemViewSerializer(many=True)


def document_url(request, document) -> str:
    """A link that opens the PDF for an hour, for whoever asks (a new browser tab cannot send the sign-in header)."""
    return request.build_absolute_uri(f"/api/checklist-documents/{document.pk}/file/?token={sign_link(document.pk, request.user.pk)}")


class ChecklistDocumentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(help_text="Opens for an hour; the file route also takes the sign-in header")

    class Meta:
        model = ChecklistDocument
        fields = ["id", "name", "size", "url"]

    def get_url(self, document) -> str:
        request = self.context.get("request")
        return document_url(request, document) if request else ""


class ChecklistDocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField(help_text="A PDF, at most 10 MB")


class ChecklistTemplateSerializer(serializers.ModelSerializer):
    sections = ChecklistSectionViewSerializer(many=True, read_only=True)
    pdf = ChecklistDocumentSerializer(read_only=True, allow_null=True, help_text="The club's PDF, or null")

    class Meta:
        model = ChecklistTemplate
        fields = ["id", "team", "name", "description", "badge", "pdf", "sections", "created_at", "updated_at"]
        extra_kwargs = {"badge": {"help_text": "The team's badge offered when a list is complete, or null"}}


class ChecklistTemplateWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    description = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    sections = ChecklistSectionSerializer(many=True)
    badge = serializers.IntegerField(required=False, allow_null=True, help_text="A badge of the same team, or null; left out keeps it")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("A checklist needs a name"))
        return value


class ChecklistStarterSerializer(serializers.Serializer):
    """A checklist that ships with Fletchr, as the editor starts from it: sections and items without keys (the team's copy
    gets its own)."""

    key = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField()
    sections = ChecklistSectionSerializer(many=True)


class ChecklistEntrySerializer(serializers.ModelSerializer):
    ticked_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ChecklistEntry
        fields = ["item", "done", "value", "ticked_by", "ticked_by_name", "ticked_at"]

    def get_ticked_by_name(self, entry) -> str:
        return display_name(entry.ticked_by) if entry.ticked_by else ""


class ChecklistNoteSerializer(serializers.ModelSerializer):
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ChecklistNote
        fields = ["section", "remarks", "work_on", "updated_by", "updated_by_name", "updated_at"]

    def get_updated_by_name(self, note) -> str:
        return display_name(note.updated_by) if note.updated_by else ""


class ChecklistSerializer(serializers.ModelSerializer):
    """A list with its answers. An item that is a profile field shows the profile's value, also when it was set elsewhere."""

    sections = ChecklistSectionViewSerializer(many=True, read_only=True)
    entries = serializers.SerializerMethodField()
    notes = ChecklistNoteSerializer(many=True, read_only=True)
    archer_name = serializers.SerializerMethodField()
    assigned_by_name = serializers.SerializerMethodField()
    done = serializers.SerializerMethodField(help_text="Items answered")
    total = serializers.SerializerMethodField(help_text="Items in the list")
    pdf = ChecklistDocumentSerializer(read_only=True, allow_null=True, help_text="The template's PDF when the list was assigned, or null")

    class Meta:
        model = Checklist
        fields = [
            "uid", "team", "archer", "archer_name", "template", "name", "description", "pdf", "sections", "entries", "notes",
            "assigned_by", "assigned_by_name", "created_at", "updated_at", "finished_at", "done", "total",
        ]

    def _entries(self, checklist):
        profile = checklist.archer.profile
        rows = []
        items = items_of(checklist.sections)
        for entry in checklist.entries.all():
            item = items.get(entry.item)
            if item is None:
                continue
            row = ChecklistEntrySerializer(entry).data
            if "field" in item:
                row["value"] = getattr(profile, item["field"])
                row["done"] = bool(row["value"])
            rows.append(row)
        return rows

    @extend_schema_field(ChecklistEntrySerializer(many=True))
    def get_entries(self, checklist):
        return self._entries(checklist)

    def get_archer_name(self, checklist) -> str:
        return display_name(checklist.archer)

    def get_assigned_by_name(self, checklist) -> str:
        return display_name(checklist.assigned_by) if checklist.assigned_by else ""

    def get_done(self, checklist) -> int:
        return sum(1 for e in self._entries(checklist) if e["done"] or e["value"])

    def get_total(self, checklist) -> int:
        return len(items_of(checklist.sections))


class ChecklistAssignSerializer(serializers.Serializer):
    template = serializers.PrimaryKeyRelatedField(queryset=ChecklistTemplate.objects.all())
    archer = serializers.IntegerField()


class ChecklistEntryWriteSerializer(serializers.Serializer):
    done = serializers.BooleanField(required=False, default=False)
    value = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    ticked_at = serializers.DateTimeField(required=False, help_text="When the coach ticked it on the phone; now when left out")


class ChecklistNoteWriteSerializer(serializers.Serializer):
    remarks = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    work_on = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")


class ChecklistFinishSerializer(serializers.Serializer):
    finished = serializers.BooleanField()
