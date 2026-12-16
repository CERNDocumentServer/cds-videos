# -*- coding: utf-8 -*-
#
# This file is part of CERN Document Server.
# Copyright (C) 2016, 2017, 2018 CERN.
#
# Invenio is free software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation; either version 2 of the
# License, or (at your option) any later version.
#
# Invenio is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Invenio; if not, write to the Free Software Foundation, Inc.,
# 59 Temple Place, Suite 330, Boston, MA 02D111-1307, USA.
"""Video JSON schema."""

from cds.modules.records.serializers.json import (
    CUSTOM_ALLOWED_ATTRS,
    CUSTOM_ALLOWED_CSS,
)
from invenio_jsonschemas import current_jsonschemas
from marshmallow import (
    Schema,
    ValidationError,
    fields,
    post_load,
    pre_load,
    validates,
    validates_schema,
)
from marshmallow.validate import Length, Range

from ...utils import timestamp_to_seconds
from ....deposit.api import Video
from ..fields.datetime import DateString
from .common import (
    AccessSchema,
    AdditionalTitlesSchema,
    AdditionalDescriptionsSchema,
    AlternateIdentifiersSchema,
    BucketSchema,
    ContributorSchema,
    CurationSchema,
    DepositSchema,
    ExternalSystemIdentifiersField,
    KeywordsSchema,
    LicenseSchema,
    OaiSchema,
    RelatedIdentifiersSchema,
    RelatedLinksSchema,
    SanitizedHTMLWithCSS,
    StrictKeysSchema,
    TitleSchema,
    TranslationsSchema,
)
from .doi import DOI


class _CDSSSchema(Schema):
    """CDS private metadata."""

    state = fields.Raw()
    extracted_metadata = fields.Raw()
    modified_by = fields.Int()

    @pre_load
    def remove_legacy_fields(self, data, **kwargs):
        """Remove legacy fields."""
        data.pop("current_user_mail", None)
        return data


class VideoDepositSchema(DepositSchema):
    """Project Deposit Schema."""

    id = fields.Str(required=True)


class CopyrightSchema(StrictKeysSchema):
    """Copyright schema."""

    holder = fields.Str()
    url = fields.Str()
    year = fields.Str()


class VideoFileSchema(StrictKeysSchema):
    """Video file schema."""

    bitrate = fields.Str()
    bucket = fields.Str()
    category = fields.Str()
    checksum = fields.Str()
    height = fields.Str()
    key = fields.Str()
    previewer = fields.Str()
    quality = fields.Str()
    size = fields.Integer()
    thumbnail = fields.Str()
    type = fields.Str()
    version_id = fields.Str()
    width = fields.Str()


class AcceleratorExperimentSchema(StrictKeysSchema):
    """Field accelerator_experiment."""

    project = fields.Str()
    study = fields.Str()
    experiment = fields.Str()
    accelerator = fields.Str()
    facility = fields.Str()


class PhysicalMediumSchema(StrictKeysSchema):
    """Field physical medium."""

    arrangement = fields.Str()
    bar_code = fields.Str()
    camera = fields.Str()
    copy_number = fields.Str()
    internal_note = fields.Str()
    location = fields.Str()
    medium_standard = fields.Str()
    note = fields.Str()
    sequence_number = fields.List(fields.Str, many=True)
    shelf = fields.Str()


class ChapterSchema(StrictKeysSchema):
    """A chapter of a video.

    The start of the chapter is given in ``seconds`` or as a ``timestamp``
    (``MM:SS`` or ``HH:MM:SS``), which wins when both are given.
    """

    seconds = fields.Integer(required=True, validate=Range(min=0))
    title = fields.Str(required=True, validate=Length(min=1))

    @pre_load
    def load_timestamp(self, data, **kwargs):
        """Use the ``timestamp`` for the ``seconds``."""
        if isinstance(data, dict) and "timestamp" in data:
            data = dict(data)
            timestamp = data.pop("timestamp")
            seconds = timestamp_to_seconds(timestamp)
            if seconds is None:
                raise ValidationError(
                    "Invalid time, use MM:SS or HH:MM:SS.", field_name="timestamp"
                )
            data["seconds"] = seconds
        if isinstance(data, dict) and isinstance(data.get("title"), str):
            data = dict(data, title=data["title"].strip())
        return data

    @validates_schema
    def validate_complete(self, data, **kwargs):
        """A chapter needs a time and a title, even in a partial save."""
        for field in ("seconds", "title"):
            if field not in data:
                raise ValidationError("Missing data for required field.", field)


class VideoSchema(StrictKeysSchema):
    """Video schema."""

    _access = fields.Nested(AccessSchema)
    _buckets = fields.Nested(BucketSchema)
    _cds = fields.Nested(_CDSSSchema, required=True)
    _deposit = fields.Nested(VideoDepositSchema, required=True)
    _oai = fields.Nested(OaiSchema)
    _project_id = fields.Str()
    accelerator_experiment = fields.Nested(AcceleratorExperimentSchema)
    agency_code = fields.Str()
    category = fields.Str()
    chapters = fields.Nested(ChapterSchema, many=True)
    contributors = fields.Nested(ContributorSchema, many=True, required=True)
    copyright = fields.Nested(CopyrightSchema)
    date = DateString(required=True)
    description = SanitizedHTMLWithCSS(
        attrs=CUSTOM_ALLOWED_ATTRS, css_styles=CUSTOM_ALLOWED_CSS, required=True
    )
    doi = DOI()
    duration = fields.Str()
    external_system_identifiers = fields.Nested(
        ExternalSystemIdentifiersField, many=True
    )
    featured = fields.Boolean()
    internal_note = fields.Str()
    internal_categories = fields.Raw()
    Press = fields.List(fields.Str, many=True)
    keywords = fields.Nested(KeywordsSchema, many=True)
    language = fields.Str()
    license = fields.Nested(LicenseSchema, many=True)
    note = fields.Str()
    publication_date = fields.Str()
    recid = fields.Number()
    legacy_recid = fields.Number()
    related_links = fields.Nested(RelatedLinksSchema, many=True)
    report_number = fields.List(fields.Str, many=True)
    schema = fields.Str(attribute="$schema", data_key="$schema")
    title = fields.Nested(TitleSchema, required=True)
    translations = fields.Nested(TranslationsSchema, many=True)
    type = fields.Str()
    vr = fields.Boolean()
    _curation = fields.Nested(CurationSchema)
    additional_titles = fields.List(fields.Nested(AdditionalTitlesSchema))
    additional_descriptions = fields.List(fields.Nested(AdditionalDescriptionsSchema))
    alternate_identifiers = fields.Nested(AlternateIdentifiersSchema, many=True)
    related_identifiers = fields.Nested(RelatedIdentifiersSchema, many=True)
    collections = fields.List(fields.Str, many=True)
    additional_languages = fields.List(fields.Str, many=True)

    # Preservation fields
    location = fields.Str()
    original_source = fields.Str()
    physical_medium = fields.Nested(PhysicalMediumSchema, many=True)

    @validates("chapters")
    def validate_chapters(self, chapters, **kwargs):
        """Validate that two chapters do not start at the same time."""
        seconds = [chapter["seconds"] for chapter in chapters]
        if len(seconds) != len(set(seconds)):
            raise ValidationError("Two chapters cannot start at the same time.")

    @post_load(pass_many=False)
    def post_load(self, data, **kwargs):
        """Post load."""
        if "chapters" in data:
            data["chapters"] = sorted(data["chapters"], key=lambda c: c["seconds"])
        data["$schema"] = current_jsonschemas.path_to_url(Video._schema)
        return data
