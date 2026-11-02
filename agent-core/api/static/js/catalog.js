// How each MCP server and tool appears in the interface.

export const SERVERS = {
  infra: { name: "Infrastructure", logo: "terraform", suit: "spade" },
  code_intel: { name: "Code review", logo: "python", suit: "diamond" },
  cicd: { name: "Pipelines", logo: "githubactions", suit: "club" },
  observability: { name: "Monitoring", logo: "prometheus", suit: "heart" },
};

export const TOOLS = {
  terraform_plan: { server: "infra", label: "Planned changes" },
  terraform_apply: { server: "infra", label: "Applied changes" },
  terraform_destroy: { server: "infra", label: "Destroyed environment" },
  terraform_state_show: { server: "infra", label: "Read state" },
  analyze_repo: { server: "code_intel", label: "Scanned code" },
  analyze_diff: { server: "code_intel", label: "Reviewed diff" },
  get_refactor_suggestion: { server: "code_intel", label: "Looked for refactors" },
  trigger_pipeline: { server: "cicd", label: "Started pipeline" },
  get_pipeline_status: { server: "cicd", label: "Checked pipeline" },
  get_scan_report: { server: "cicd", label: "Read security scans" },
  query_metrics: { server: "observability", label: "Queried metrics" },
  get_alerts: { server: "observability", label: "Checked alerts" },
  get_alert_history: { server: "observability", label: "Read alert history" },
};

export const HAND = [
  { server: "infra", art: "infrastructure", prompt: "Plan the dev environment" },
  { server: "code_intel", art: "code-review", prompt: "Is this codebase secure?" },
  { server: "cicd", art: "pipelines", prompt: "How did the last pipeline run go?" },
  { server: "observability", art: "monitoring", prompt: "Are any alerts firing?" },
];
