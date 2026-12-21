"use client";

// The profile form. Used for a draft read from a résumé and for editing the saved profile.
// The backend validates everything again; this form only helps to type it right.

import { useState } from "react";

import { ListField } from "@/components/ListField";
import type { CandidateProfile, Education, Experience, SkillEntry } from "@/lib/types";

const SENIORITY = ["intern", "junior", "mid", "senior", "lead", "principal"];
const LEVELS = ["beginner", "intermediate", "advanced", "expert"];
const DATE_HINT = "YYYY or YYYY-MM";

function numberOrNull(text: string): number | null {
  return text.trim() === "" ? null : Number(text);
}

type Props = {
  initial: CandidateProfile;
  saving: boolean;
  submitLabel: string;
  onSave: (profile: CandidateProfile) => void;
  onCancel?: () => void;
};

export function ProfileEditor({ initial, saving, submitLabel, onSave, onCancel }: Props) {
  const [profile, setProfile] = useState<CandidateProfile>(initial);
  const set = <K extends keyof CandidateProfile>(key: K, value: CandidateProfile[K]) =>
    setProfile((current) => ({ ...current, [key]: value }));

  function update<T>(key: "skills" | "experience" | "education", index: number, value: T) {
    const list = [...(profile[key] as T[])];
    list[index] = value;
    set(key, list as never);
  }
  function remove(key: "skills" | "experience" | "education", index: number) {
    set(key, (profile[key] as unknown[]).filter((_, i) => i !== index) as never);
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSave(profile);
      }}
    >
      <fieldset>
        <legend>What you are looking for</legend>
        <ListField
          id="titles"
          label="Job titles you want"
          value={profile.target_titles}
          onChange={(v) => set("target_titles", v)}
          placeholder="Data analyst, Junior data engineer"
        />
        <div className="grid">
          <div className="field">
            <label htmlFor="seniority">Seniority</label>
            <select
              id="seniority"
              value={profile.seniority ?? ""}
              onChange={(e) => set("seniority", e.target.value || null)}
            >
              <option value="">Not stated</option>
              {SENIORITY.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="years">Years of experience</label>
            <input
              id="years"
              type="number"
              min={0}
              max={60}
              step={0.5}
              value={profile.years_experience ?? ""}
              onChange={(e) => set("years_experience", numberOrNull(e.target.value))}
            />
          </div>
          <ListField
            id="profile-locations"
            label="Where you want to work"
            value={profile.locations}
            onChange={(v) => set("locations", v)}
          />
          <div className="field">
            <label htmlFor="profile-remote">Workplace</label>
            <select
              id="profile-remote"
              value={profile.remote_preference ?? ""}
              onChange={(e) =>
                set("remote_preference", (e.target.value || null) as CandidateProfile["remote_preference"])
              }
            >
              <option value="">No preference stated</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">On-site</option>
            </select>
          </div>
        </div>
      </fieldset>

      <fieldset>
        <legend>Skills</legend>
        {profile.skills.length === 0 && <p className="hint">No skills yet.</p>}
        {profile.skills.map((skill, index) => (
          <div className="row skill-row" key={index}>
            <input
              aria-label={`Skill ${index + 1}`}
              value={skill.name}
              required
              maxLength={200}
              onChange={(e) => update<SkillEntry>("skills", index, { ...skill, name: e.target.value })}
            />
            <select
              aria-label={`Level of skill ${index + 1}`}
              value={skill.level ?? ""}
              onChange={(e) =>
                update<SkillEntry>("skills", index, { ...skill, level: e.target.value || null })
              }
            >
              <option value="">Level not stated</option>
              {LEVELS.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
            <input
              aria-label={`Years of skill ${index + 1}`}
              type="number"
              min={0}
              max={60}
              step={0.5}
              placeholder="years"
              value={skill.years ?? ""}
              onChange={(e) =>
                update<SkillEntry>("skills", index, { ...skill, years: numberOrNull(e.target.value) })
              }
            />
            <button type="button" className="danger" onClick={() => remove("skills", index)}>
              Remove<span className="visually-hidden"> skill {skill.name}</span>
            </button>
          </div>
        ))}
        <button
          type="button"
          className="secondary"
          onClick={() => set("skills", [...profile.skills, { name: "" }])}
        >
          Add a skill
        </button>
      </fieldset>

      <fieldset>
        <legend>Experience</legend>
        {profile.experience.length === 0 && <p className="hint">No jobs yet.</p>}
        {profile.experience.map((job, index) => (
          <div className="card" key={index}>
            <div className="grid">
              <div className="field">
                <label htmlFor={`exp-title-${index}`}>Job title</label>
                <input
                  id={`exp-title-${index}`}
                  value={job.title}
                  required
                  maxLength={200}
                  onChange={(e) =>
                    update<Experience>("experience", index, { ...job, title: e.target.value })
                  }
                />
              </div>
              <div className="field">
                <label htmlFor={`exp-company-${index}`}>Company</label>
                <input
                  id={`exp-company-${index}`}
                  value={job.company ?? ""}
                  maxLength={200}
                  onChange={(e) =>
                    update<Experience>("experience", index, { ...job, company: e.target.value || null })
                  }
                />
              </div>
              <div className="field">
                <label htmlFor={`exp-start-${index}`}>Start</label>
                <input
                  id={`exp-start-${index}`}
                  value={job.start ?? ""}
                  placeholder={DATE_HINT}
                  pattern="(19|20)\d\d(-(0[1-9]|1[0-2]))?"
                  onChange={(e) =>
                    update<Experience>("experience", index, { ...job, start: e.target.value || null })
                  }
                />
              </div>
              <div className="field">
                <label htmlFor={`exp-end-${index}`}>End</label>
                <input
                  id={`exp-end-${index}`}
                  value={job.end ?? ""}
                  placeholder={DATE_HINT}
                  pattern="(19|20)\d\d(-(0[1-9]|1[0-2]))?"
                  disabled={job.current}
                  onChange={(e) =>
                    update<Experience>("experience", index, { ...job, end: e.target.value || null })
                  }
                />
              </div>
            </div>
            <div className="row">
              <label className="inline">
                <input
                  type="checkbox"
                  checked={job.current ?? false}
                  onChange={(e) =>
                    update<Experience>("experience", index, {
                      ...job,
                      current: e.target.checked,
                      end: e.target.checked ? null : job.end,
                    })
                  }
                />
                I work here now
              </label>
              <button type="button" className="danger" onClick={() => remove("experience", index)}>
                Remove<span className="visually-hidden"> job {job.title}</span>
              </button>
            </div>
          </div>
        ))}
        <button
          type="button"
          className="secondary"
          onClick={() => set("experience", [...profile.experience, { title: "" }])}
        >
          Add a job
        </button>
      </fieldset>

      <fieldset>
        <legend>Education and certificates</legend>
        {profile.education.map((school, index) => (
          <div className="row" key={index}>
            {(["degree", "field", "institution"] as const).map((key) => (
              <input
                key={key}
                aria-label={`${key} ${index + 1}`}
                placeholder={key}
                maxLength={200}
                value={school[key] ?? ""}
                onChange={(e) =>
                  update<Education>("education", index, { ...school, [key]: e.target.value || null })
                }
                style={{ flex: "1 1 10rem", width: "auto" }}
              />
            ))}
            <button type="button" className="danger" onClick={() => remove("education", index)}>
              Remove<span className="visually-hidden"> education {index + 1}</span>
            </button>
          </div>
        ))}
        <p>
          <button
            type="button"
            className="secondary"
            onClick={() => set("education", [...profile.education, { degree: "" }])}
          >
            Add education
          </button>
        </p>
        <ListField
          id="certifications"
          label="Certificates"
          value={profile.certifications}
          onChange={(v) => set("certifications", v)}
        />
      </fieldset>

      <div className="row">
        <button type="submit" disabled={saving}>
          {saving ? "Saving…" : submitLabel}
        </button>
        {onCancel && (
          <button type="button" className="secondary" onClick={onCancel} disabled={saving}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

/** Empty strings are what an untouched text box holds; the backend wants "not stated". */
export function cleanProfile(profile: CandidateProfile): CandidateProfile {
  const text = (value: string | null | undefined) => (value && value.trim() ? value.trim() : null);
  return {
    ...profile,
    skills: profile.skills.filter((s) => s.name.trim()).map((s) => ({ ...s, name: s.name.trim() })),
    experience: profile.experience
      .filter((job) => job.title.trim())
      .map((job) => ({
        ...job,
        title: job.title.trim(),
        company: text(job.company),
        start: text(job.start),
        end: job.current ? null : text(job.end),
      })),
    education: profile.education
      .map((s) => ({ degree: text(s.degree), field: text(s.field), institution: text(s.institution) }))
      .filter((s) => s.degree || s.field || s.institution),
  };
}

export const EMPTY_PROFILE: CandidateProfile = {
  target_titles: [],
  seniority: null,
  years_experience: null,
  skills: [],
  experience: [],
  education: [],
  certifications: [],
  locations: [],
  remote_preference: null,
  salary_floor: null,
  salary_currency: null,
  excluded_keywords: [],
};
