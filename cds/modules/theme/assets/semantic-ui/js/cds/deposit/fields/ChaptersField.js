/*
 * This file is part of CDS.
 * Copyright (C) 2026 CERN.
 *
 * CDS is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the
 * Free Software Foundation; either version 2 of the License, or (at your
 * option) any later version.
 */

/**
 * Chapters of a video: a start time and a title each. The time is typed as
 * ``MM:SS`` or ``HH:MM:SS`` (``timestamp``) and sent with its ``seconds``.
 */

import React from "react";
import PropTypes from "prop-types";
import _toPath from "lodash/toPath";

import { ArrayField } from "./ArrayField";
import { TextField } from "./BasicFields";
import { FormGroup } from "./FormGroup";
import { useDepositField, useReadonly } from "./formContext";

/** ``MM:SS`` or ``HH:MM:SS`` to seconds, ``NaN`` if not a time. */
export function timestampToSeconds(value) {
  const text = String(value ?? "").trim();
  if (!/^\d{1,2}(?::\d{1,2}){1,2}$/.test(text)) return NaN;
  return text.split(":").reduce((total, part) => total * 60 + Number(part), 0);
}

/** Seconds to ``M:SS`` or ``H:MM:SS``, as the chapters of the video page. */
export function secondsToTimestamp(value) {
  const total = Math.floor(Number(value));
  if (!Number.isFinite(total) || total < 0) return "";
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = String(total % 60).padStart(2, "0");
  return hours > 0
    ? `${hours}:${String(minutes).padStart(2, "0")}:${seconds}`
    : `${minutes}:${seconds}`;
}

/* The start time of a chapter: writes ``timestamp`` and ``seconds`` */
function ChapterTimeField({ path }) {
  const { value, error, setValue } = useDepositField(
    path,
    `${path}.timestamp`
  );
  const disabled = useReadonly();
  const chapter = value || {};
  const text = chapter.timestamp ?? secondsToTimestamp(chapter.seconds);
  return (
    <FormGroup
      label="Start time"
      required
      error={error}
      description="MM:SS or HH:MM:SS"
    >
      <input
        type="text"
        name={`${_toPath(path).join("-")}-timestamp`}
        className="cds-form-control"
        placeholder="0:00"
        value={text}
        disabled={disabled}
        onChange={(e) => {
          const seconds = timestampToSeconds(e.target.value);
          setValue({
            ...chapter,
            timestamp: e.target.value,
            seconds: Number.isNaN(seconds) ? undefined : seconds,
          });
        }}
      />
    </FormGroup>
  );
}

ChapterTimeField.propTypes = { path: PropTypes.string.isRequired };

export function ChaptersField() {
  return (
    <ArrayField
      name="chapters"
      label="Chapters"
      add="Add chapter"
      inline
      minItems={0}
      description="The chapters are shown under the video and in the player, with a frame of the video at their start."
      renderItem={(path) => (
        <div className="cds-row">
          <div className="cds-col-sm-3">
            <ChapterTimeField path={path} />
          </div>
          <div className="cds-col-sm-9">
            <TextField
              name={`${path}.title`}
              label="Title"
              required
              placeholder="e.g. Introduction"
            />
          </div>
        </div>
      )}
    />
  );
}
