import React, { useEffect, useRef, useState } from "react";
import { crawlerAPI } from "../api";

const fallbackSources = [
  { id: "openai_ashby", label: "OpenAI Careers", hint: "Public Ashby board" },
  { id: "reddit_greenhouse", label: "Reddit Jobs", hint: "Public Greenhouse board" },
  { id: "datadog_greenhouse", label: "Datadog Jobs", hint: "Public Greenhouse board" },
  { id: "figma_greenhouse", label: "Figma Jobs", hint: "Public Greenhouse board" },
];

const jobTypeOptions = [
  { id: "full-time", label: "Full-time" },
  { id: "part-time", label: "Part-time" },
  { id: "contract", label: "Contract" },
  { id: "remote", label: "Remote-friendly" },
];

const experienceLevels = [
  { id: "", label: "Any level" },
  { id: "entry", label: "Entry" },
  { id: "mid", label: "Mid" },
  { id: "senior", label: "Senior" },
  { id: "lead", label: "Lead" },
];

function formatStatus(status) {
  switch (status) {
    case "queued":
      return "Queued";
    case "running":
      return "Running";
    case "stopping":
      return "Stopping";
    case "completed":
      return "Completed";
    case "failed":
      return "Failed";
    case "stopped":
      return "Stopped";
    default:
      return "Idle";
  }
}

export default function CrawlerPanel() {
  const [status, setStatus] = useState("idle");
  const [jobsScraped, setJobsScraped] = useState(0);
  const [jobsDeduplicated, setJobsDeduplicated] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [availableSources, setAvailableSources] = useState(fallbackSources);
  const [restrictedSources, setRestrictedSources] = useState([]);
  const [selectedSources, setSelectedSources] = useState(fallbackSources.map((source) => source.id));
  const [jobKeywords, setJobKeywords] = useState("software engineer, machine learning, product");
  const [locations, setLocations] = useState("remote, san francisco, new york");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [selectedJobTypes, setSelectedJobTypes] = useState(["full-time", "remote"]);

  const pollingIntervalRef = useRef(null);
  const stopRequestedRef = useRef(false);

  const syncStatus = async () => {
    try {
      const response = await crawlerAPI.getStatus();
      const data = response.data;
      setStatus(data.status || "idle");
      setJobsScraped(data.jobs_scraped || 0);
      setJobsDeduplicated(data.jobs_deduplicated || 0);
      if (data.status !== "stopping") {
        stopRequestedRef.current = false;
      }

      if (!["queued", "running", "stopping"].includes(data.status) && pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
    } catch (requestError) {
      setError(
        requestError?.response?.data?.detail ||
          "Unable to fetch crawler status right now.",
      );
    }
  };

  useEffect(() => {
    syncStatus();
    crawlerAPI
      .getSources()
      .then((response) => {
        const supported = response.data?.supported_sources || fallbackSources;
        setAvailableSources(supported);
        setRestrictedSources(response.data?.restricted_sources || []);
        setSelectedSources(supported.map((source) => source.id));
      })
      .catch(() => {
        setAvailableSources(fallbackSources);
        setSelectedSources(fallbackSources.map((source) => source.id));
      });

    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (["queued", "running", "stopping"].includes(status) && !pollingIntervalRef.current) {
      pollingIntervalRef.current = setInterval(syncStatus, 2500);
    }

    if (!["queued", "running", "stopping"].includes(status) && pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
    }
  }, [status]);

  const handleSourceChange = (sourceId) => {
    setSelectedSources((current) =>
      current.includes(sourceId)
        ? current.filter((value) => value !== sourceId)
        : [...current, sourceId],
    );
  };

  const handleJobTypeChange = (jobType) => {
    setSelectedJobTypes((current) =>
      current.includes(jobType)
        ? current.filter((value) => value !== jobType)
        : [...current, jobType],
    );
  };

  const startCrawler = async () => {
    if (isLoading || ["queued", "running", "stopping"].includes(status)) {
      return;
    }

    setIsLoading(true);
    setError("");

    try {
      const response = await crawlerAPI.start({
        sources: selectedSources,
        job_keywords: jobKeywords
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        locations: locations
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        experience_level: experienceLevel || null,
        job_types: selectedJobTypes,
        description: "Triggered from the modernized dashboard UI",
      });

      if (response.data?.status === "queued") {
        setStatus("queued");
      }
      await syncStatus();
    } catch (requestError) {
      setError(
        requestError?.response?.data?.detail ||
          "Crawler start failed. Check backend, Celery, Redis, and database services.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  const stopCrawler = async () => {
    if (isLoading || !["queued", "running", "stopping"].includes(status)) {
      return;
    }

    if (status === "stopping" || stopRequestedRef.current) {
      return;
    }

    setIsLoading(true);
    setError("");
    stopRequestedRef.current = true;

    try {
      await crawlerAPI.stop({
        description: "Stopped from the dashboard",
      });
      setStatus("stopping");
      await syncStatus();
    } catch (requestError) {
      stopRequestedRef.current = false;
      setError(
        requestError?.response?.data?.detail ||
          "Stop request failed. The crawler may still finish the current batch.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <span className="panel-eyebrow">Source ingestion</span>
          <h2 className="panel-title">Run a live crawl</h2>
          <p className="panel-subtext">
            Pull fresh roles from real public career pages, track ingestion
            progress, and push results into your searchable jobs database.
          </p>
        </div>
        <div className={`status-pill ${status}`}>{formatStatus(status)}</div>
      </div>

      <div className="insight-grid">
        <div className="content-card">
          <span className="stat-label">Jobs scraped</span>
          <div className="stat-value">{jobsScraped.toLocaleString()}</div>
          <p className="insight-text">Inserted into the database this session.</p>
        </div>
        <div className="content-card">
          <span className="stat-label">Duplicates filtered</span>
          <div className="stat-value">{jobsDeduplicated.toLocaleString()}</div>
          <p className="insight-text">Skipped because they already existed.</p>
        </div>
        <div className="content-card">
          <span className="stat-label">Live sources</span>
          <div className="stat-value">{selectedSources.length}</div>
          <p className="insight-text">Curated public boards selected for this run.</p>
        </div>
      </div>

      <div className="form-grid">
        <div className="form-group field-span-6">
          <label htmlFor="crawlerKeywords">Job keywords</label>
          <input
            id="crawlerKeywords"
            className="input"
            type="text"
            value={jobKeywords}
            onChange={(event) => setJobKeywords(event.target.value)}
            disabled={isLoading || ["queued", "running", "stopping"].includes(status)}
            placeholder="software engineer, machine learning, data"
          />
          <span className="field-help">
            Comma-separated keywords matched against live job titles and metadata.
          </span>
        </div>

        <div className="form-group field-span-6">
          <label htmlFor="crawlerLocations">Target locations</label>
          <input
            id="crawlerLocations"
            className="input"
            type="text"
            value={locations}
            onChange={(event) => setLocations(event.target.value)}
            disabled={isLoading || ["queued", "running", "stopping"].includes(status)}
            placeholder="remote, san francisco, new york"
          />
          <span className="field-help">
            Filters live postings by city, region, country, or remote terms.
          </span>
        </div>

        <div className="form-group field-span-4">
          <label htmlFor="crawlerExperience">Experience level</label>
          <select
            id="crawlerExperience"
            className="select"
            value={experienceLevel}
            onChange={(event) => setExperienceLevel(event.target.value)}
            disabled={isLoading || ["queued", "running", "stopping"].includes(status)}
          >
            {experienceLevels.map((level) => (
              <option key={level.id || "any"} value={level.id}>
                {level.label}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group field-span-8">
          <label>Job type filters</label>
          <div className="checkbox-grid">
            {jobTypeOptions.map((type) => (
              <label key={type.id} className="toggle-card">
                <input
                  type="checkbox"
                  checked={selectedJobTypes.includes(type.id)}
                  onChange={() => handleJobTypeChange(type.id)}
                  disabled={isLoading || ["queued", "running", "stopping"].includes(status)}
                />
                <span className="toggle-copy">
                  <strong>{type.label}</strong>
                  <span>Applied during live parsing</span>
                </span>
              </label>
            ))}
          </div>
        </div>

        <div className="form-group field-span-12">
          <label>Sources</label>
          <div className="checkbox-grid">
            {availableSources.map((source) => (
              <label key={source.id} className="toggle-card">
                <input
                  type="checkbox"
                  checked={selectedSources.includes(source.id)}
                  onChange={() => handleSourceChange(source.id)}
                  disabled={isLoading || ["queued", "running", "stopping"].includes(status)}
                />
                <span className="toggle-copy">
                  <strong>{source.label}</strong>
                  <span>{source.hint}</span>
                </span>
              </label>
            ))}
          </div>
        </div>

        {restrictedSources.length > 0 ? (
          <div className="form-group field-span-12">
            <label>Platforms that need dedicated connectors</label>
            <div className="checkbox-grid">
              {restrictedSources.map((source) => (
                <div key={source.id} className="toggle-card">
                  <span className="toggle-copy">
                    <strong>{source.label}</strong>
                    <span>{source.hint}</span>
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </div>

      <div className="button-row">
        <button
          className="button"
          type="button"
          onClick={startCrawler}
          disabled={isLoading || ["queued", "running", "stopping"].includes(status) || selectedSources.length === 0}
        >
          {isLoading && !["queued", "running", "stopping"].includes(status)
            ? "Starting crawl..."
            : "Start continuous crawl"}
        </button>
        <button
          className="danger-button"
          type="button"
          onClick={stopCrawler}
          disabled={isLoading || !["queued", "running"].includes(status) || stopRequestedRef.current}
        >
          Stop crawl
        </button>
        <button
          className="ghost-button"
          type="button"
          onClick={syncStatus}
          disabled={isLoading}
        >
          Refresh status
        </button>
      </div>

      <div className="status-note">
        This now runs as a continuous crawl over the supported public sources
        until you stop it. Some sites throttle aggressively, so a stop request
        may finish the current in-flight batch before ending.
      </div>

      {error ? <div className="error-banner">{error}</div> : null}
    </section>
  );
}
