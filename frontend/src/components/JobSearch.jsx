import React, { useEffect, useState } from "react";
import { jobAPI } from "../api";

const jobTypes = [
  "Full-time",
  "Part-time",
  "Contract",
  "Freelance",
  "Internship",
  "Remote",
];

const experienceLevels = ["Entry", "Mid", "Senior", "Executive", "Lead"];

const sortOptions = [
  { value: "posted_at", label: "Newest first" },
  { value: "relevance", label: "Best title match" },
  { value: "salary_max", label: "Highest salary" },
];

function formatLocation(location) {
  if (!location) {
    return "Location unavailable";
  }

  return [location.city, location.state, location.country]
    .filter(Boolean)
    .join(", ");
}

function trimDescription(description) {
  if (!description) {
    return "No description available for this posting yet.";
  }

  if (description.length <= 220) {
    return description;
  }

  return `${description.slice(0, 217)}...`;
}

export default function JobSearch({ onJobsLoaded }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [location, setLocation] = useState("");
  const [jobType, setJobType] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [salaryMax, setSalaryMax] = useState("");
  const [sortBy, setSortBy] = useState("posted_at");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [results, setResults] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [hasSearched, setHasSearched] = useState(false);
  const [hasBootstrapped, setHasBootstrapped] = useState(false);

  const executeSearch = async (page = 1, options = {}) => {
    const { preserveFilters = true } = options;
    setIsLoading(true);
    setError("");

    try {
      const params = {
        query: preserveFilters ? searchQuery || undefined : undefined,
        location: preserveFilters ? location || undefined : undefined,
        job_type: preserveFilters ? jobType || undefined : undefined,
        experience_level: preserveFilters ? experienceLevel || undefined : undefined,
        salary_min:
          preserveFilters && salaryMin ? parseFloat(salaryMin) : undefined,
        salary_max:
          preserveFilters && salaryMax ? parseFloat(salaryMax) : undefined,
        sort_by: sortBy,
        skip: (page - 1) * 20,
        limit: 20,
      };

      Object.keys(params).forEach((key) => {
        if (params[key] === undefined || params[key] === "") {
          delete params[key];
        }
      });

      const response = await jobAPI.search(params);
      setResults(response.data);
      setCurrentPage(page);
      setHasSearched(true);
      setHasBootstrapped(true);
      onJobsLoaded?.(response.data.total ?? 0);
    } catch (requestError) {
      setError(
        requestError?.response?.data?.detail ||
          "Search failed. Make sure the backend is running and seeded with jobs.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleSearch = async (event) => {
    event.preventDefault();
    await executeSearch(1);
  };

  const handleReset = () => {
    setSearchQuery("");
    setLocation("");
    setJobType("");
    setExperienceLevel("");
    setSalaryMin("");
    setSalaryMax("");
    setSortBy("posted_at");
    setCurrentPage(1);
    setError("");
    setHasSearched(false);
    executeSearch(1, { preserveFilters: false });
  };

  useEffect(() => {
    if (hasSearched) {
      executeSearch(currentPage);
    }
  }, [currentPage]);

  useEffect(() => {
    if (!hasBootstrapped) {
      executeSearch(1, { preserveFilters: false });
    }
  }, [hasBootstrapped]);

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <span className="panel-eyebrow">Discovery</span>
          <h2 className="panel-title">Search your indexed opportunities</h2>
          <p className="panel-subtext">
            Slice by title, location, job type, seniority, salary, and sort
            order without leaving the workspace.
          </p>
        </div>
        <div className="inline-badge">Structured filters</div>
      </div>

      <form onSubmit={handleSearch}>
        <div className="form-grid">
          <div className="form-group field-span-6">
            <label htmlFor="searchQuery">Job title or keywords</label>
            <input
              id="searchQuery"
              className="input"
              type="text"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Python developer, ML engineer, product designer"
            />
          </div>

          <div className="form-group field-span-6">
            <label htmlFor="searchLocation">Location</label>
            <input
              id="searchLocation"
              className="input"
              type="text"
              value={location}
              onChange={(event) => setLocation(event.target.value)}
              placeholder="Remote, San Francisco, London"
            />
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="jobType">Job type</label>
            <select
              id="jobType"
              className="select"
              value={jobType}
              onChange={(event) => setJobType(event.target.value)}
            >
              <option value="">All job types</option>
              {jobTypes.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="experienceLevel">Experience level</label>
            <select
              id="experienceLevel"
              className="select"
              value={experienceLevel}
              onChange={(event) => setExperienceLevel(event.target.value)}
            >
              <option value="">Any level</option>
              {experienceLevels.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="salaryMin">Minimum salary</label>
            <input
              id="salaryMin"
              className="input"
              type="number"
              value={salaryMin}
              onChange={(event) => setSalaryMin(event.target.value)}
              placeholder="80000"
            />
          </div>

          <div className="form-group field-span-3">
            <label htmlFor="salaryMax">Maximum salary</label>
            <input
              id="salaryMax"
              className="input"
              type="number"
              value={salaryMax}
              onChange={(event) => setSalaryMax(event.target.value)}
              placeholder="250000"
            />
          </div>

          <div className="form-group field-span-4">
            <label htmlFor="sortBy">Sort by</label>
            <select
              id="sortBy"
              className="select"
              value={sortBy}
              onChange={(event) => setSortBy(event.target.value)}
            >
              {sortOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="button-row">
          <button className="button" type="submit" disabled={isLoading}>
            {isLoading ? "Searching jobs..." : "Search jobs"}
          </button>
          <button className="ghost-button" type="button" onClick={handleReset}>
            Clear filters
          </button>
        </div>
      </form>

      {error ? <div className="error-banner">{error}</div> : null}

      {results ? (
        <div className="results-shell" style={{ marginTop: 24 }}>
          <div className="section-header-row">
            <div>
              <span className="panel-eyebrow">Results</span>
              <h3 className="result-title">
                {results.total.toLocaleString()} matching jobs
              </h3>
              <p className="muted-text" style={{ marginTop: 8 }}>
                Showing the newest jobs stored in your database.
              </p>
            </div>
            <div className="chip">
              Page {results.page} of {Math.max(1, Math.ceil(results.total / 20))}
            </div>
          </div>

          {results.jobs.length === 0 ? (
            <div className="empty-state">
              No jobs matched these filters yet. Try broadening the title,
              location, or salary range.
            </div>
          ) : (
            <div className="jobs-list">
              {results.jobs.map((job) => (
                <article key={job.id} className="job-card">
                  <div className="job-card-header">
                    <div>
                      <h4 className="job-title">{job.title}</h4>
                      <p className="job-company">{job.company?.name || "Unknown company"}</p>
                      <div className="meta-row">
                        <span className="source-pill">{job.source}</span>
                        <span className="chip">{formatLocation(job.location)}</span>
                        {job.job_type ? <span className="chip">{job.job_type}</span> : null}
                        {job.experience_level ? (
                          <span className="chip">{job.experience_level}</span>
                        ) : null}
                      </div>
                    </div>
                    {(job.salary_min || job.salary_max) && (
                      <div className="match-pill">
                        {job.salary_min
                          ? `$${Math.round(job.salary_min).toLocaleString()}`
                          : "Salary"}
                        {job.salary_max
                          ? ` - $${Math.round(job.salary_max).toLocaleString()}`
                          : ""}
                      </div>
                    )}
                  </div>

                  <p className="job-description">
                    {trimDescription(job.description)}
                  </p>

                  <div className="actions-row">
                    {job.source_url ? (
                      <a
                        className="apply-link"
                        href={job.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Open job posting
                      </a>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
          )}

          {results.total > 20 ? (
            <div className="pagination">
              <button
                className="pagination-button"
                type="button"
                onClick={() => setCurrentPage((page) => Math.max(1, page - 1))}
                disabled={currentPage === 1 || isLoading}
              >
                Previous
              </button>
              <span className="pagination-summary">
                Showing {(currentPage - 1) * 20 + 1}-
                {Math.min(currentPage * 20, results.total)} of {results.total}
              </span>
              <button
                className="pagination-button"
                type="button"
                onClick={() => setCurrentPage((page) => page + 1)}
                disabled={currentPage * 20 >= results.total || isLoading}
              >
                Next
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
