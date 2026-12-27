// SWE 645 HW3 - Student Survey | Author: Akarsh Reddy Sattu
// Survey form used for both creating a new survey and editing an existing one, with client-side validation.
import { useState } from "react";

export const LIKED = ["students", "location", "campus", "atmosphere", "dorm rooms", "sports"];
export const INTEREST = [
  ["friends", "Friends"], ["television", "Television"], ["internet", "Internet"], ["other", "Other"],
];
export const RECOMMEND = ["Very Likely", "Likely", "Unlikely"];

const today = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); // local date
};

const EMPTY = {
  first_name: "", last_name: "", street_address: "", city: "", state: "", zip: "",
  telephone: "", email: "", survey_date: today(),
  liked_most: [], interest_source: "", recommendation: "",
};

function validate(f) {
  const e = {};
  ["first_name", "last_name", "street_address", "city", "state", "zip", "telephone", "email", "survey_date"]
    .forEach((k) => { if (!String(f[k]).trim()) e[k] = "Required"; });
  if (f.zip && !/^\d{5}(-\d{4})?$/.test(f.zip)) e.zip = "Use 12345 or 12345-6789";
  if (f.telephone && !/^[\d\s()+-]{7,20}$/.test(f.telephone)) e.telephone = "Invalid phone number";
  if (f.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) e.email = "Invalid email";
  return e;
}

export default function SurveyForm({ initial, onSubmit, onCancel }) {
  const [form, setForm] = useState(initial ? { ...EMPTY, ...initial,
    interest_source: initial.interest_source ?? "", recommendation: initial.recommendation ?? "" } : EMPTY);
  const [errors, setErrors] = useState({});

  const set = (k) => (ev) => setForm({ ...form, [k]: ev.target.value });
  const toggleLiked = (opt) => setForm({
    ...form,
    liked_most: form.liked_most.includes(opt)
      ? form.liked_most.filter((x) => x !== opt) : [...form.liked_most, opt],
  });

  const submit = async (ev) => {
    ev.preventDefault();
    const e = validate(form);
    setErrors(e);
    if (Object.keys(e).length) return;
    const { id, ...rest } = form;
    const payload = {
      ...rest,
      interest_source: form.interest_source || null,
      recommendation: form.recommendation || null,
    };
    const ok = await onSubmit(payload);
    if (ok && !initial) { setForm({ ...EMPTY, survey_date: today() }); setErrors({}); }
  };

  const reset = () => { setForm(initial ? form : { ...EMPTY, survey_date: today() }); setErrors({}); };

  const input = (k, label, type = "text", extra = {}) => (
    <label className={errors[k] ? "invalid" : ""}>
      <span>{label} <span className="req">*</span></span>
      <input type={type} value={form[k]} onChange={set(k)} {...extra} />
      {errors[k] && <small>{errors[k]}</small>}
    </label>
  );

  return (
    <form className="card" onSubmit={submit} noValidate>
      <h2>{initial ? `Edit Survey #${initial.id}` : "Tell us about your campus visit"}</h2>

      <fieldset>
        <legend>Your details</legend>
        <div className="grid">
          {input("first_name", "First name")}
          {input("last_name", "Last name")}
          {input("street_address", "Street address")}
          {input("city", "City")}
          {input("state", "State", "text", { maxLength: 50 })}
          {input("zip", "Zip", "text", { maxLength: 10 })}
          {input("telephone", "Telephone", "tel")}
          {input("email", "Email", "email")}
          {input("survey_date", "Date of survey", "date")}
        </div>
      </fieldset>

      <fieldset>
        <legend>What did you like most about the campus?</legend>
        <div className="options">
          {LIKED.map((o) => (
            <label key={o} className="check">
              <input type="checkbox" checked={form.liked_most.includes(o)} onChange={() => toggleLiked(o)} />
              {o[0].toUpperCase() + o.slice(1)}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend>How did you become interested in the university?</legend>
        <div className="options">
          {INTEREST.map(([v, l]) => (
            <label key={v} className="check">
              <input type="radio" name="interest" value={v}
                checked={form.interest_source === v} onChange={set("interest_source")} />
              {l}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend>How likely are you to recommend this school?</legend>
        <select value={form.recommendation} onChange={set("recommendation")}>
          <option value="">-- Select --</option>
          {RECOMMEND.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
      </fieldset>

      <div className="actions">
        <button type="submit" className="primary">{initial ? "Save changes" : "Submit"}</button>
        {onCancel
          ? <button type="button" onClick={onCancel}>Cancel</button>
          : <button type="button" onClick={reset}>Reset</button>}
      </div>
    </form>
  );
}
