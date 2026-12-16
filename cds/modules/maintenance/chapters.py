# -*- coding: utf-8 -*-
#
# This file is part of CDS.
# Copyright (C) 2026 CERN.
#
# CDS is free software; you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation; either version 2 of the License, or (at your
# option) any later version.

"""Move the chapters written in the descriptions of videos to ``chapters``."""

from flask import current_app
from invenio_db import db
from invenio_indexer.api import RecordIndexer
from invenio_jsonschemas import current_jsonschemas
from invenio_records.models import RecordMetadata

from cds.modules.deposit.api import Video
from cds.modules.records.utils import split_chapters_from_description


def _move(record):
    """Move the chapters of a record or deposit, ``True`` if it changed."""
    if record.get("chapters"):
        return False
    description, chapters = split_chapters_from_description(
        record.get("description", "")
    )
    if not chapters:
        return False
    record["description"] = description
    record["chapters"] = chapters
    return True


def video_deposit_ids():
    """UUIDs of all the video deposits."""
    schema = current_jsonschemas.path_to_url(Video._schema)
    query = (
        db.session.query(RecordMetadata.id)
        .filter(RecordMetadata.json["$schema"].astext == schema)
        .order_by(RecordMetadata.created)
    )
    return [id_ for (id_,) in query]


def move_video_chapters(deposit_id, dry_run=False):
    """Move the chapters of the description of a video deposit and record.

    The published record is updated in place (no new publication, so no new
    frames, DOI or project update), and the deposit follows it: when the
    deposit was in sync with the record, it stays so.

    :param deposit_id: the UUID of the video deposit.
    :param dry_run: only find what would change.
    :returns: ``(changed, chapters)``: if the deposit or record changed, and
        the chapters found.
    """
    deposit = Video.get_record(deposit_id)
    record = None
    in_sync = False
    if deposit["_deposit"].get("pid"):
        _, record = deposit.fetch_published()
        in_sync = deposit["_deposit"]["pid"].get("revision_id") == record.revision_id

    deposit_changed = _move(deposit)
    record_changed = record is not None and _move(record)
    chapters = (record if record_changed else deposit).get("chapters", [])
    changed = deposit_changed or record_changed
    if dry_run or not changed:
        return changed, chapters

    if record_changed:
        record.commit()
        db.session.flush()
        if in_sync:
            deposit["_deposit"]["pid"]["revision_id"] = record.revision_id
            deposit_changed = True
        else:
            current_app.logger.warning(
                "Video deposit %s was not in sync with its record: "
                "the next publish will merge them.",
                deposit_id,
            )
    if deposit_changed:
        deposit.commit()
    db.session.commit()
    if record_changed:
        RecordIndexer().index(record)
    return changed, chapters
