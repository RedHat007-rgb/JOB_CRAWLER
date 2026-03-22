import React, { useState } from "react";
import { jobAPI } from "../api";

const experienceLevels = ["Entry", "Mid", "Senior", "Executive", "Lead"];

export default function SalaryPrediction() {
  const [jobTitle, setJobTitle] = useState("");
  const [location, setLocation] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [prediction, setPrediction] = useState(null);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setIsLoading(true);
    setError("");

    try {
      const response = await jobAPI.predictSalary({
        job_title: jobTitle,
        location,
        experience_level: experienceLevel || undefined,
      });
      setPrediction(response.data);
    } catch (requestError) {
      setError(
        requestError?.response?.data?.detail ||
          "Salary prediction failed. Make sure there are jobs with salary data in the database.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <span className="panel-eyebrow">Compensation</span>
          <h2 className="panel-title">Estimate salary bands</h2>
          <p className="panel-subtext">
            Use historical job data already stored in your database to predict a
            likely salary range for a target role and location.
          </p>
        </div>
        <div className="inline-badge">Market calibration</div>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="form-grid">
          <div className="form-group field-span-5">
            <label htmlFor="salaryJobTitle">Job title</label>
            <input
              id="salaryJobTitle"
              className="input"
              type="text"
              value={jobTitle}
              onChange={(event) => setJobTitle(event.target.value)}
              placeholder="Senior Python developer"
              required
            />
          </div>

          <div className="form-group field-span-4">
            <label htmlFor="salaryLocation">Location</label>
            <input
              id="salaryLocation"
              className="input"
              type="text"
              value={location}
              onChange={(event) => setLocation(event.target.value)}
              placeholder="San Francisco or Remote"
              required
            />
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="salaryExperience">Experience level</label>
            <select
              id="salaryExperience"
              className="select"
              value={experienceLevel}
              onChange={(event) => setExperienceLevel(event.target.value)}
            >
              <option value="">Not specified</option>
              {experienceLevels.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="button-row">
          <button className="button" type="submit" disabled={isLoading}>
            {isLoading ? "Estimating..." : "Predict salary"}
          </button>
        </div>
      </form>

      {error ? <div className="error-banner">{error}</div> : null}

      {prediction ? (
        <div className="salary-result" style={{ marginTop: 24 }}>
          <div className="result-header">
            <div>
              <span className="panel-eyebrow">Prediction</span>
              <h3 className="result-title">{jobTitle}</h3>
            </div>
            <div className="confidence-pill">
              {Math.round(prediction.confidence * 100)}% confidence
            </div>
          </div>

          <div className="salary-grid">
            <div className="salary-card">
              <span className="stat-label">Minimum</span>
              <strong>
                ${Math.round(prediction.predicted_salary_min).toLocaleString()}
              </strong>
            </div>
            <div className="salary-card">
              <span className="stat-label">Maximum</span>
              <strong>
                ${Math.round(prediction.predicted_salary_max).toLocaleString()}
              </strong>
            </div>
            <div className="salary-card">
              <span className="stat-label">Midpoint</span>
              <strong>
                $
                {Math.round(
                  (prediction.predicted_salary_min +
                    prediction.predicted_salary_max) /
                    2,
                ).toLocaleString()}
              </strong>
            </div>
          </div>

          <div className="salary-band">
            <div className="band-track">
              <div className="band-fill" />
            </div>
            <div className="band-labels">
              <span>
                ${Math.round(prediction.predicted_salary_min).toLocaleString()}
              </span>
              <span>
                ${Math.round(prediction.predicted_salary_max).toLocaleString()}
              </span>
            </div>
          </div>

          <div className="subtle-grid">
            <div className="subtle-card">
              <span className="stat-label">Currency</span>
              <strong>{prediction.currency}</strong>
            </div>
            <div className="subtle-card">
              <span className="stat-label">Reference postings</span>
              <strong>{prediction.data_points.toLocaleString()}</strong>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
