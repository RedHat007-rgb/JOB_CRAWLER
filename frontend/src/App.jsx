import React, { useEffect, useMemo, useState } from "react";
import "./App.css";
import CrawlerPanel from "./components/CrawlerPanel";
import JobSearch from "./components/JobSearch";
import Recommendations from "./components/Recommendations";
import SalaryPrediction from "./components/SalaryPrediction";
import { crawlerAPI, jobAPI } from "./api";

const tabs = [
  {
    id: "crawler",
    label: "Live Crawl",
    eyebrow: "Source ingestion",
    description: "Trigger real job collection from public career pages.",
  },
  {
    id: "search",
    label: "Smart Search",
    eyebrow: "Discovery",
    description: "Filter the database with fast, structured search controls.",
  },
  {
    id: "recommendations",
    label: "AI Matches",
    eyebrow: "Personalization",
    description: "Rank jobs against your skills, roles, and salary targets.",
  },
  {
    id: "salary",
    label: "Salary Intel",
    eyebrow: "Compensation",
    description: "Estimate likely salary bands from similar postings.",
  },
];

function App() {
  const [activeTab, setActiveTab] = useState("crawler");
  const [totalJobs, setTotalJobs] = useState(0);
  const [apiHealth, setApiHealth] = useState("checking");

  useEffect(() => {
    let isMounted = true;

    const bootstrap = async () => {
      try {
        const [healthResponse, jobsResponse] = await Promise.all([
          crawlerAPI.health(),
          jobAPI.search({ limit: 1 }),
        ]);

        if (!isMounted) {
          return;
        }

        setApiHealth(
          healthResponse.data?.status === "healthy" ? "online" : "degraded",
        );
        setTotalJobs(jobsResponse.data?.total ?? 0);
      } catch (error) {
        if (isMounted) {
          setApiHealth("offline");
        }
      }
    };

    bootstrap();

    return () => {
      isMounted = false;
    };
  }, []);

  const activeTabMeta = useMemo(
    () => tabs.find((tab) => tab.id === activeTab) ?? tabs[0],
    [activeTab],
  );

  return (
    <div className="app-shell">
      <div className="app-bg app-bg-top" />
      <div className="app-bg app-bg-bottom" />

      <header className="hero">
        <div className="hero-copy">
          <span className="eyebrow">Modern recruiting intelligence</span>
          <h1>Turn your job scraper into a polished live market dashboard.</h1>
          <p className="hero-text">
            Collect from public career pages, search fast, generate AI-backed
            recommendations, and estimate salary ranges inside one responsive
            workspace.
          </p>

          <div className="hero-highlights">
            <div className="metric-card">
              <span className="metric-label">Jobs indexed</span>
              <strong>{totalJobs.toLocaleString()}</strong>
            </div>
            <div className="metric-card">
              <span className="metric-label">API status</span>
              <strong className={`status-text status-${apiHealth}`}>
                {apiHealth}
              </strong>
            </div>
            <div className="metric-card">
              <span className="metric-label">Focus mode</span>
              <strong>{activeTabMeta.label}</strong>
            </div>
          </div>
        </div>

        <aside className="hero-panel">
          <div className="hero-panel-glow" />
          <p className="hero-panel-title">Platform snapshot</p>
          <ul className="snapshot-list">
            <li>Live public-job ingestion from curated company career boards</li>
            <li>Responsive workspace with a shared modern design system</li>
            <li>Fallback-safe recommendations and crawler progress tracking</li>
          </ul>
        </aside>
      </header>

      <section className="tab-shell">
        <nav className="tab-list" aria-label="Primary navigation">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={`tab-button ${activeTab === tab.id ? "is-active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
              type="button"
            >
              <span className="tab-eyebrow">{tab.eyebrow}</span>
              <span className="tab-label">{tab.label}</span>
            </button>
          ))}
        </nav>

        <div className="tab-summary">
          <span className="eyebrow">{activeTabMeta.eyebrow}</span>
          <p>{activeTabMeta.description}</p>
        </div>
      </section>

      <main className="page-content">
        {activeTab === "crawler" && <CrawlerPanel />}
        {activeTab === "search" && <JobSearch onJobsLoaded={setTotalJobs} />}
        {activeTab === "recommendations" && <Recommendations />}
        {activeTab === "salary" && <SalaryPrediction />}
      </main>
    </div>
  );
}

export default App;
