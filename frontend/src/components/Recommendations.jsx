import React, { useState } from "react";
import { jobAPI } from "../api";

function formatLocation(location) {
  if (!location) {
    return "Location unavailable";
  }

  return [location.city, location.state, location.country]
    .filter(Boolean)
    .join(", ");
}

export default function Recommendations() {
  const [skills, setSkills] = useState("");
  const [experience, setExperience] = useState("");
  const [desiredRoles, setDesiredRoles] = useState("");
  const [desiredLocation, setDesiredLocation] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [recommendations, setRecommendations] = useState(null);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setIsLoading(true);
    setError("");

    try {
      const payload = {
        skills: skills
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        experience_years: parseInt(experience, 10) || 0,
        desired_roles: desiredRoles
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        desired_locations: desiredLocation
          ? desiredLocation
              .split(",")
              .map((value) => value.trim())
              .filter(Boolean)
          : [],
        salary_min: salaryMin ? parseInt(salaryMin, 10) : undefined,
      };

      const response = await jobAPI.getRecommendations(payload);
      setRecommendations(response.data);
    } catch (requestError) {
      setError(
        requestError?.response?.data?.detail ||
          "Recommendations failed. The backend may still be warming up or missing job data.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <span className="panel-eyebrow">Personalization</span>
          <h2 className="panel-title">Get recommendation-ranked roles</h2>
          <p className="panel-subtext">
            Feed in skills, years of experience, target roles, and salary goals
            to surface the best matches in your database.
          </p>
        </div>
        <div className="inline-badge">AI-assisted matching</div>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="form-grid">
          <div className="form-group field-span-6">
            <label htmlFor="skills">Skills</label>
            <input
              id="skills"
              className="input"
              type="text"
              value={skills}
              onChange={(event) => setSkills(event.target.value)}
              placeholder="Python, React, AWS, SQL, Kubernetes"
            />
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="experience">Years of experience</label>
            <input
              id="experience"
              className="input"
              type="number"
              min="0"
              max="60"
              value={experience}
              onChange={(event) => setExperience(event.target.value)}
              placeholder="5"
            />
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="salaryMinTarget">Minimum salary</label>
            <input
              id="salaryMinTarget"
              className="input"
              type="number"
              value={salaryMin}
              onChange={(event) => setSalaryMin(event.target.value)}
              placeholder="160000"
            />
          </div>

          <div className="form-group field-span-6">
            <label htmlFor="desiredRoles">Desired roles</label>
            <input
              id="desiredRoles"
              className="input"
              type="text"
              value={desiredRoles}
              onChange={(event) => setDesiredRoles(event.target.value)}
              placeholder="Staff engineer, platform engineer, ML engineer"
            />
          </div>

          <div className="form-group field-span-6">
            <label htmlFor="desiredLocation">Desired locations</label>
            <input
              id="desiredLocation"
              className="input"
              type="text"
              value={desiredLocation}
              onChange={(event) => setDesiredLocation(event.target.value)}
              placeholder="Remote, San Francisco, New York"
            />
          </div>
        </div>

        <div className="button-row">
          <button className="button" type="submit" disabled={isLoading}>
            {isLoading ? "Calculating matches..." : "Generate recommendations"}
          </button>
        </div>
      </form>

      {error ? <div className="error-banner">{error}</div> : null}

      {recommendations ? (
        <div className="results-shell" style={{ marginTop: 24 }}>
          <div className="section-header-row">
            <div>
              <span className="panel-eyebrow">Ranked results</span>
              <h3 className="result-title">
                {recommendations.total.toLocaleString()} top matches
              </h3>
            </div>
            <div className="chip">Match scoring</div>
          </div>

          {recommendations.profile_summary ? (
            <div className="profile-summary">{recommendations.profile_summary}</div>
          ) : null}

          {recommendations.recommendations.length === 0 ? (
            <div className="empty-state">
              No jobs matched your profile yet. Try broader roles, more general
              skills, or a lower salary floor.
            </div>
          ) : (
            <div className="recommendations-list">
              {recommendations.recommendations.map((recommendation) => (
                <article
                  key={recommendation.job.id}
                  className="recommendation-card"
                >
                  <div className="match-score">
                    <strong>
                      {(recommendation.match_score * 100).toFixed(0)}%
                    </strong>
                    <span>Match</span>
                  </div>

                  <div>
                    <div className="recommendation-head">
                      <div>
                        <h4 className="job-title">{recommendation.job.title}</h4>
                        <p className="job-company">
                          {recommendation.job.company?.name || "Unknown company"}
                        </p>
                      </div>
                      <div className="match-pill">{recommendation.job.source}</div>
                    </div>

                    <div className="match-meta">
                      <span className="chip">
                        {formatLocation(recommendation.job.location)}
                      </span>
                      {recommendation.job.job_type ? (
                        <span className="chip">{recommendation.job.job_type}</span>
                      ) : null}
                      {(recommendation.job.salary_min ||
                        recommendation.job.salary_max) && (
                        <span className="chip">
                          {recommendation.job.salary_min
                            ? `$${Math.round(recommendation.job.salary_min).toLocaleString()}`
                            : "Salary"}
                          {recommendation.job.salary_max
                            ? ` - $${Math.round(
                                recommendation.job.salary_max,
                              ).toLocaleString()}`
                            : ""}
                        </span>
                      )}
                    </div>

                    {recommendation.match_explanation ? (
                      <p className="recommendation-explanation">
                        {recommendation.match_explanation}
                      </p>
                    ) : null}

                    <div className="actions-row">
                      {recommendation.job.source_url ? (
                        <a
                          className="apply-link"
                          href={recommendation.job.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          Open job posting
                        </a>
                      ) : null}
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
