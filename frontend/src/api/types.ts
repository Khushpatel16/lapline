// TypeScript mirrors of the backend Pydantic models. Kept in sync by hand;
// the shapes match app/models/*.py exactly.

export interface EventSummary {
  round_number: number;
  country: string;
  location: string;
  official_event_name: string;
  event_name: string;
  event_date: string | null;
  event_format: string | null;
  f1_api_support: boolean;
}

export interface SessionSummary {
  name: string;
  code: string;
  date: string | null;
}

export interface DriverInfo {
  driver_number: string;
  abbreviation: string;
  full_name: string;
  first_name: string | null;
  last_name: string | null;
  team_name: string | null;
  team_color: string | null;
  country_code: string | null;
  headshot_url: string | null;
}

export interface SessionMeta {
  year: number;
  event_name: string;
  session_name: string;
  session_code: string;
  circuit_name: string | null;
  country: string | null;
  date: string | null;
  total_laps: number | null;
  drivers: DriverInfo[];
}

export interface SessionResultRow {
  position: number;
  driver: string;
  full_name: string | null;
  team_name: string | null;
  team_color: string | null;
  grid_position: number | null;
  time_or_gap: string | null;
  status: string | null;
  points: number | null;
  best_lap_time: number | null;
}

export interface SessionResultsResponse {
  year: number;
  event_name: string;
  session_name: string;
  session_code: string;
  results: SessionResultRow[];
}

export interface SectorLeaderboardRow {
  driver: string;
  full_name: string | null;
  team_name: string | null;
  team_color: string | null;
  best_s1: number | null;
  best_s2: number | null;
  best_s3: number | null;
  theoretical_best: number | null;
  gap_to_session_best: number | null;
  purple_s1: boolean;
  purple_s2: boolean;
  purple_s3: boolean;
}

export interface SessionSectorResponse {
  year: number;
  event_name: string;
  session_name: string;
  session_code: string;
  purple_s1: number | null;
  purple_s2: number | null;
  purple_s3: number | null;
  session_theoretical_best: number | null;
  rows: SectorLeaderboardRow[];
}

export interface HealthResponse {
  status: "ok" | "degraded";
  version: string;
  fastf1_cache: string;
  response_cache_backend: string;
  cache_writable: boolean;
  prewarm_enabled: boolean;
  openf1_configured: boolean;
  openf1_authenticated: boolean;
}

export interface LapSummary {
  lap_number: number;
  driver: string;
  lap_time: number | null;
  sector1: number | null;
  sector2: number | null;
  sector3: number | null;
  compound: string | null;
  tyre_life: number | null;
  stint: number | null;
  is_personal_best: boolean;
  is_accurate: boolean;
  pit_in: boolean;
  pit_out: boolean;
  position: number | null;
  speed_trap: number | null;
}

export interface DriverRef {
  abbreviation: string;
  driver_number: string | null;
  full_name: string | null;
  team_name: string | null;
  team_color: string | null;
}

export interface DriverLaps {
  driver: DriverRef;
  fastest_lap_number: number | null;
  laps: LapSummary[];
}

export interface TelemetryChannels {
  driver: string;
  lap_number: number;
  lap_time: number | null;
  compound: string | null;
  distance: number[];
  speed: number[];
  throttle: number[];
  brake: number[];
  gear: number[];
  rpm: number[];
  drs: number[];
  drs_active: boolean[];
  time: number[];
  x: number[];
  y: number[];
}

export interface DeltaPoint {
  distance: number;
  delta: number;
}

export interface TrackSegment {
  index: number;
  points: [number, number][];
  winner: string;
  time_a: number;
  time_b: number;
  delta: number;
}

export interface CompareSummary {
  reference_lap_time: number | null;
  compare_lap_time: number | null;
  gap: number | null;
  reference_top_speed: number | null;
  compare_top_speed: number | null;
  reference_minisectors_won: number;
  compare_minisectors_won: number;
}

export interface CompareResponse {
  year: number;
  session_code: string;
  event_name: string;
  reference: TelemetryChannels;
  compare: TelemetryChannels;
  reference_driver: DriverRef;
  compare_driver: DriverRef;
  delta: DeltaPoint[];
  track_segments: TrackSegment[];
  minisector_count: number;
  summary: CompareSummary;
}

// --- Strategy ---
export interface StintInfo {
  driver: string;
  stint_number: number;
  compound: string;
  start_lap: number;
  end_lap: number;
  lap_count: number;
  avg_lap_time: number | null;
}

export interface DegradationPoint {
  tyre_life: number;
  lap_time: number;
  driver: string;
  lap_number: number;
}

export interface CompoundDegradation {
  compound: string;
  points: DegradationPoint[];
  slope: number | null;
  intercept: number | null;
  sample_size: number;
}

export interface PitStop {
  driver: string;
  lap: number;
  stationary_estimate: number | null;
  compound_before: string | null;
  compound_after: string | null;
}

export interface StintAnalysisResponse {
  year: number;
  session_code: string;
  event_name: string;
  total_laps: number | null;
  stints: StintInfo[];
  degradation: CompoundDegradation[];
  pit_stops: PitStop[];
  pit_loss_estimate: number | null;
}

export interface UndercutPair {
  driver_a: string;
  driver_b: string;
  a_pit_lap: number | null;
  b_pit_lap: number | null;
  net_gain_a: number | null;
  verdict: string;
}

export interface UndercutResponse {
  year: number;
  session_code: string;
  event_name: string;
  pairs: UndercutPair[];
}

export interface CompoundModel {
  compound: string;
  base_pace: number;
  deg_rate: number;
  sample_size: number;
  r_squared: number | null;
}

export interface StrategyModel {
  year: number;
  session_code: string;
  event_name: string;
  total_laps: number;
  compounds: CompoundModel[];
  fuel_effect_per_lap: number;
  pit_loss: number;
  base_lap_noise: number;
  reference_lap_time: number | null;
}

export interface StintPlan {
  compound: string;
  laps: number;
}

export interface StrategyPlan {
  name: string;
  stints: StintPlan[];
}

export interface StrategyRequest {
  year: number;
  session_code: string;
  event: string;
  strategies: StrategyPlan[];
  iterations: number;
  seed: number | null;
  pit_loss_override: number | null;
  lap_noise_override: number | null;
}

export interface HistogramBin {
  edge_low: number;
  edge_high: number;
  count: number;
}

export interface StrategyResult {
  name: string;
  stops: number;
  stint_summary: StintPlan[];
  mean_time: number;
  median_time: number;
  std_time: number;
  p10: number;
  p90: number;
  best_time: number;
  worst_time: number;
  histogram: HistogramBin[];
  delta_to_best: number;
}

export interface SimulationResponse {
  model: StrategyModel;
  iterations: number;
  seed: number | null;
  results: StrategyResult[];
  best_strategy: string;
}

// --- Live ---
export interface LiveSession {
  session_key: number;
  meeting_key: number;
  session_name: string;
  session_type: string | null;
  date_start: string | null;
  date_end: string | null;
  location: string | null;
  country_name: string | null;
  year: number | null;
}

export interface LiveDriverState {
  driver_number: number;
  abbreviation: string | null;
  full_name: string | null;
  team_name: string | null;
  team_color: string | null;
  position: number | null;
  gap_to_leader: number | string | null;
  interval: number | string | null;
  last_lap_time: number | null;
  current_lap: number | null;
  compound: string | null;
  tyre_age: number | null;
  pit_stops: number;
  position_change: number | null;
  is_pit_out_lap: boolean;
  speed: number | null;
  drs: number | null;
  x: number | null;
  y: number | null;
}

export interface LiveWeather {
  air_temperature: number | null;
  track_temperature: number | null;
  humidity: number | null;
  rainfall: number | null;
  wind_speed: number | null;
}

export interface RaceControlState {
  category: string | null;
  flag: string | null;
  message: string;
  lap_number: number | null;
  timestamp: string | null;
}

export type InsightSeverity = "critical" | "high" | "medium" | "info";

export interface LiveInsight {
  id: string;
  kind: string;
  severity: InsightSeverity;
  title: string;
  summary: string;
  confidence: number;
  driver_numbers: number[];
  evidence: string[];
  action: string | null;
}

export interface RejoinProjection {
  driver_number: number;
  current_position: number | null;
  projected_position: number | null;
  pit_loss_seconds: number;
  rejoins_between: number[];
  traffic_risk: "low" | "medium" | "high";
}

export interface LiveIntelligence {
  headline: string;
  generated_at: string;
  insights: LiveInsight[];
  rejoin_projections: RejoinProjection[];
  battles_detected: number;
  data_quality: "high" | "medium" | "limited";
  model_version: string;
  disclaimer: string;
}

export interface LiveSnapshot {
  session_key: number;
  session_name: string | null;
  timestamp: string;
  source_timestamp: string | null;
  lap_number: number | null;
  phase: string;
  drivers: LiveDriverState[];
  weather: LiveWeather | null;
  race_control: RaceControlState | null;
  intelligence: LiveIntelligence | null;
}

export interface GapHistoryPoint {
  timestamp: string;
  driver_number: number;
  gap_to_leader: number | null;
}

export interface LiveWhatIfRequest {
  session_key: number;
  driver_number: number;
  pit_in_laps: number;
  compound: string | null;
  assumed_pit_loss: number | null;
}

export interface LiveWhatIfResponse {
  driver_number: number;
  current_position: number | null;
  projected_rejoin_position: number | null;
  pit_in_laps: number;
  compound: string | null;
  estimated_time_loss: number;
  traffic_risk: "low" | "medium" | "high";
  rejoins_between: number[];
  verdict: string;
  confidence: number;
  assumptions: string[];
}

// --- Accounts / durable workspaces ---
export interface User {
  id: number;
  email: string;
  display_name: string;
  role: "user" | "admin";
  favorite_driver: string | null;
  disabled: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AuthResponse {
  user: User;
  csrf_token: string;
  expires_at: string | null;
}

export interface WorkspacePayload {
  name: string;
  route: string;
  year: number | null;
  event: string | null;
  session_code: string | null;
  state: Record<string, unknown>;
}

export interface SavedWorkspace extends WorkspacePayload {
  id: number;
  created_at: string;
  updated_at: string;
}

export interface AdminOverview {
  users: number;
  admins: number;
  active_sessions: number;
  saved_workspaces: number;
  new_users_7d: number;
}

export interface AdminUser extends User {
  saved_workspaces: number;
  active_sessions: number;
}
