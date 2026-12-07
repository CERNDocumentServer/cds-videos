# -*- coding: utf-8 -*-
#
# This file is part of Invenio.
# Copyright (C) 2026 CERN.
#
# Invenio is free software; you can redistribute it
# and/or modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation; either version 2 of the
# License, or (at your option) any later version.
#
# Invenio is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Invenio; if not, write to the
# Free Software Foundation, Inc., 59 Temple Place, Suite 330, Boston,
# MA 02111-1307, USA.
#
# In applying this license, CERN does not
# waive the privileges and immunities granted to it by virtue of its status
# as an Intergovernmental Organization or submit itself to any jurisdiction.

"""Validation of the remote files that the workers download."""

import ipaddress
import socket
from urllib.parse import urlsplit

from flask import current_app

from .errors import InvalidDownloadURL


def validate_download_url(uri):
    """Check that the workers may download a remote file from ``uri``.

    The scheme must be http(s), the host must be listed in
    ``CDS_FLOWS_DOWNLOAD_ALLOWED_HOSTS`` and it must resolve only to public
    addresses, so that clients cannot make the workers reach internal services.

    :raises InvalidDownloadURL: if the URL is not allowed.
    """
    if not isinstance(uri, str):
        raise InvalidDownloadURL("Invalid URL.")
    try:
        parts = urlsplit(uri)
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        raise InvalidDownloadURL("Invalid URL.")

    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidDownloadURL("Only http and https URLs are allowed.")

    host = parts.hostname.lower()
    allowed_hosts = {
        h.lower() for h in current_app.config["CDS_FLOWS_DOWNLOAD_ALLOWED_HOSTS"]
    }
    if host not in allowed_hosts:
        raise InvalidDownloadURL("Downloads from {0} are not allowed.".format(host))

    try:
        addresses = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise InvalidDownloadURL("Cannot resolve {0}.".format(host))
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%")[0])
        if not ip.is_global:
            raise InvalidDownloadURL(
                "{0} resolves to a non-public address.".format(host)
            )
