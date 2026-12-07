# -*- coding: utf-8 -*-
#
# This file is part of CDS.
# Copyright (C) 2026 CERN.
#
# CDS is free software; you can redistribute it
# and/or modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation; either version 2 of the
# License, or (at your option) any later version.
#
# CDS is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with CDS; if not, write to the
# Free Software Foundation, Inc., 59 Temple Place, Suite 330, Boston,
# MA 02111-1307, USA.
#
# In applying this license, CERN does not
# waive the privileges and immunities granted to it by virtue of its status
# as an Intergovernmental Organization or submit itself to any jurisdiction.

"""Access checks of the flow creation endpoint."""

import json
import socket
import uuid
from io import BytesIO

import mock
import pytest
from flask import url_for
from invenio_db import db
from invenio_files_rest.models import ObjectVersion
from invenio_oauth2server.models import Token

from cds.modules.flows.errors import InvalidDownloadURL
from cds.modules.flows.models import FlowMetadata
from cds.modules.flows.remote import validate_download_url


def _token(user_id):
    """Create a personal access token for a user."""
    with db.session.begin_nested():
        token = Token.create_personal(
            "test-flows-{0}".format(user_id),
            user_id,
            scopes=["flows:flow"],
            is_internal=True,
        ).access_token
    db.session.commit()
    return token


def _post_flow(api_app, token, json_headers, payload):
    """POST a payload to the flow list endpoint."""
    with api_app.test_request_context():
        url = url_for("cds_flows.flow_list", access_token=token)
    with api_app.test_client() as client:
        return client.post(url, headers=json_headers, data=json.dumps(payload))


def _payload(video, **kwargs):
    """Build a valid flow payload for a video deposit."""
    payload = dict(
        deposit_id=video["_deposit"]["id"],
        bucket_id=str(video.files.bucket.id),
        key="test.mp4",
        version_id=str(uuid.uuid4()),
    )
    payload.update(kwargs)
    return payload


def test_flow_create_other_users_deposit(api_app, api_project, users, json_headers):
    """A user with upload access cannot start a flow on someone else's video."""
    _, video_1, _ = api_project

    resp = _post_flow(api_app, _token(users[1]), json_headers, _payload(video_1))

    assert resp.status_code == 403
    assert FlowMetadata.query.count() == 0


def test_flow_create_unknown_deposit(api_app, api_project, access_token, json_headers):
    """An unknown deposit is rejected."""
    _, video_1, _ = api_project

    payload = _payload(video_1, deposit_id="does-not-exist")
    resp = _post_flow(api_app, access_token, json_headers, payload)

    assert resp.status_code == 404


def test_flow_create_foreign_bucket(
    api_app, api_project, bucket, access_token, json_headers
):
    """The bucket must be the bucket of the deposit."""
    _, video_1, _ = api_project

    payload = _payload(video_1, bucket_id=str(bucket.id))
    resp = _post_flow(api_app, access_token, json_headers, payload)

    assert resp.status_code == 400
    assert FlowMetadata.query.count() == 0


def test_flow_create_foreign_version(
    api_app, api_project, bucket, access_token, json_headers
):
    """The file must be in the bucket of the deposit."""
    _, video_1, _ = api_project
    other_file = ObjectVersion.create(bucket, "other.mp4", stream=BytesIO(b"x"))
    db.session.commit()

    for version_id in (str(other_file.version_id), "not-a-uuid"):
        payload = _payload(video_1, version_id=version_id)
        resp = _post_flow(api_app, access_token, json_headers, payload)
        assert resp.status_code == 400

    assert FlowMetadata.query.count() == 0


@pytest.mark.parametrize("uri", ["missing", None, ""])
def test_flow_create_uploaded_file(
    api_app, db, api_project, access_token, json_headers, uri
):
    """The upload UI request (version_id, no uri) still starts the flow."""
    _, video_1, _ = api_project
    bucket = video_1.files.bucket
    master = ObjectVersion.create(bucket, "test.mp4", stream=BytesIO(b"x"))
    db.session.commit()

    payload = _payload(
        video_1,
        # the same UUID written differently is accepted
        bucket_id=str(bucket.id).upper(),
        version_id=str(master.version_id),
    )
    if uri != "missing":
        payload["uri"] = uri

    with mock.patch("cds.modules.flows.views.FlowService") as service, mock.patch(
        "cds.modules.flows.views.make_response", return_value=("", 201)
    ), mock.patch("cds.modules.flows.views.validate_download_url") as validate:
        resp = _post_flow(api_app, access_token, json_headers, payload)

    assert resp.status_code == 201
    service.return_value.run.assert_called_once_with()
    validate.assert_not_called()
    flow = FlowMetadata.query.one()
    assert flow.payload["version_id"] == str(master.version_id)
    assert not flow.payload.get("uri")


def _resolve_to(ip):
    """Mock DNS resolution to the given IP."""
    return mock.patch(
        "cds.modules.flows.remote.socket.getaddrinfo",
        return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))],
    )


@pytest.mark.parametrize(
    "uri,ip",
    [
        ("file:///etc/passwd", "93.184.216.34"),
        ("ftp://videos.example.org/a.mp4", "93.184.216.34"),
        ("https://other.example.org/a.mp4", "93.184.216.34"),
        ("http://127.0.0.1:8080/internal", "127.0.0.1"),
        ("https://videos.example.org/a.mp4", "127.0.0.1"),
        ("https://videos.example.org/a.mp4", "10.0.0.5"),
        ("https://videos.example.org/a.mp4", "169.254.169.254"),
        ("https://videos.example.org:99999/a.mp4", "93.184.216.34"),
        (None, "93.184.216.34"),
    ],
)
def test_validate_download_url_rejects(app, uri, ip):
    """Only allowed hosts that resolve to public addresses are accepted."""
    app.config["CDS_FLOWS_DOWNLOAD_ALLOWED_HOSTS"] = ["videos.example.org"]
    with _resolve_to(ip), pytest.raises(InvalidDownloadURL):
        validate_download_url(uri)


def test_validate_download_url_accepts(app):
    """An allowed host resolving to a public address is accepted."""
    app.config["CDS_FLOWS_DOWNLOAD_ALLOWED_HOSTS"] = ["Videos.Example.org"]
    with _resolve_to("93.184.216.34"):
        validate_download_url("https://videos.example.org/a.mp4")


def test_flow_create_rejects_internal_uri(
    api_app, api_project, access_token, json_headers
):
    """A remote download from a host that is not allowed is rejected."""
    _, video_1, _ = api_project

    payload = _payload(
        video_1, version_id=None, uri="http://127.0.0.1:8080/internal"
    )
    resp = _post_flow(api_app, access_token, json_headers, payload)

    assert resp.status_code == 400
    assert FlowMetadata.query.count() == 0
