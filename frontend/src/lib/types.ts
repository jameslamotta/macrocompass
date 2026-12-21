export interface RegimeInfo {
  key: string;
  label: string;
  color: "red" | "amber" | "slate" | "teal" | "green" | string;
  playbook: string;
  sahm_caution: boolean;
}

export interface BofASentiment {
  key: "capitulacion" | "bajista" | "neutral" | "alcista" | "euforia" | "nd" | string;
  label: string;
  tone: "green" | "teal" | "slate" | "amber" | "red" | string;
}

export interface HistoricalAnchor {
  label: string;
  date: string;
  score: number;
  bofa_0_10: number;
  side: "bear" | "bull" | string;
}

export interface EarlyWarningCondition {
  id: string;
  label: string;
  met: boolean;
  reading: string;
}

export interface EarlyWarningTech {
  active: boolean;
  conditions_met: number;
  required: number;
  min_score?: number;
  min_macro_score?: number;
  min_market_score?: number;
  persist_days?: number;
  post_cap_cooldown_days?: number;
  cycle_mature?: boolean;
  regime_gate_met?: boolean;
  badge_label: string;
  conditions: EarlyWarningCondition[];
}

export interface ActiveSignalState {
  signal: "red" | "amber" | "green" | "none" | string;
  subtype: string;
  label: string;
  tone: string;
  red_active?: boolean;
  amber_active?: boolean;
  green_active?: boolean;
  capitulation_confirmed?: boolean;
  tactical_washout_buy?: boolean;
  off_extreme_zone?: boolean;
  score_disclaimer_short?: string | null;
  score_disclaimer?: string | null;
}

export interface SeriesFreshnessEntry {
  source: string;
  max_date: string | null;
  min_date: string | null;
}

export interface DataQualityGroup {
  id: "market" | "rates_credit" | "weekly_macro" | "monthly_macro" | string;
  label: string;
  latest_date: string | null;
  period_label: string;
  lag_days: number | null;
  status: "fresh" | "t_minus_1" | "weekly" | "lagged" | string;
  detail: string;
  caveat?: string | null;
}

export interface DataQualityMeta {
  as_of_date: string | null;
  last_fetched_utc: string | null;
  fetched_after_ny_close: boolean | null;
  live_unlocked_series: string[];
  groups: DataQualityGroup[];
}

export interface CreditHistoryMeta {
  hy_min_date: string | null;
  hy_max_date?: string | null;
  bbb_min_date: string | null;
  bbb_max_date?: string | null;
  ccc_min_date?: string | null;
  ccc_max_date?: string | null;
  baa10y_min_date?: string | null;
  baa10y_max_date?: string | null;
  baa10y_span_years?: number | null;
  span_years?: number | null;
  is_limited_csv_window: boolean;
}

export interface DashboardMetadata {
  fred_source_mode: string;
  last_fetched_utc: string | null;
  as_of_date: string | null;
  credit_history: CreditHistoryMeta;
  series_freshness?: Record<string, SeriesFreshnessEntry>;
  data_quality?: DataQualityMeta;
  refresh_errors: string[];
}

export interface ZoneThresholds {
  capitulation_max: number;
  euphoria_min: number;
}

export interface BriefingContextPill {
  label: string;
  value: string;
}

export interface TacticalBriefCard {
  label: string;
  text: string;
}

export interface HistoricalAnalog {
  date: string;
  date_es: string;
  similarity_pct: number;
  analog_score: number | null;
  analog_macro_subscore: number | null;
  analog_market_subscore: number | null;
  analog_regime: string;
  qqq_fwd_3m_pct: number | null;
  qqq_fwd_6m_pct: number | null;
  qqq_fwd_1y_pct: number | null;
  smh_fwd_3m_pct: number | null;
  smh_fwd_6m_pct: number | null;
  smh_fwd_1y_pct: number | null;
  summary: string;
}

export interface RecentShiftPill {
  label: string;
  value: string;
  tone: "green" | "red" | "amber" | "teal" | "slate" | string;
}

export interface RecentShifts {
  score_1d_delta?: number | null;
  score_5d_delta?: number | null;
  score_20d_delta?: number | null;
  spy_1d_pct?: number | null;
  spy_5d_pct?: number | null;
  spy_20d_pct?: number | null;
  qqq_1d_pct?: number | null;
  qqq_5d_pct?: number | null;
  qqq_20d_pct?: number | null;
  smh_1d_pct?: number | null;
  smh_5d_pct?: number | null;
  smh_20d_pct?: number | null;
  stoxx_1d_pct?: number | null;
  stoxx_5d_pct?: number | null;
  stoxx_20d_pct?: number | null;
  vxn_5d_delta?: number | null;
  vxn_20d_delta?: number | null;
  dfii10_5d_bp?: number | null;
  dfii10_20d_bp?: number | null;
  hy_oas_5d_bp?: number | null;
  hy_oas_20d_bp?: number | null;
  ccc_oas_5d_bp?: number | null;
  eurusd_5d_pct?: number | null;
  tone_5d?: "green" | "red" | "amber" | "teal" | "slate" | string;
  tone_20d?: "green" | "red" | "amber" | "teal" | "slate" | string;
  highlights_5d?: RecentShiftPill[];
  highlights_20d?: RecentShiftPill[];
  highlights: RecentShiftPill[];
}

export interface BriefingSource {
  title: string;
  url: string;
}

export interface DailyBriefing {
  headline: string;
  paragraphs: string[];
  tactical_brief?: TacticalBriefCard[];
  context_pills?: BriefingContextPill[];
  source?: "gemini" | "deterministic" | string;
  model?: string | null;
  model_label?: string | null;
  grounded?: boolean;
  cached?: boolean;
  market_catalyst?: string | null;
  watch_next?: string | null;
  sources?: BriefingSource[];
  historical_analog?: HistoricalAnalog | null;
  recent_shifts?: RecentShifts | null;
}

export interface SectionAnalysis {
  paragraph: string;
  trend_label: string;
  history_label: string;
}

export interface SentimentExplanation {
  why_it_matters: string;
  fear_signal: string;
  greed_signal: string;
}

export interface FinancialConditionsLens {
  status: "stress" | "caution" | "supportive" | "neutral" | string;
  label: string;
  tone: "red" | "amber" | "green" | "slate" | string;
  stress_active: boolean;
  copper_cooling: boolean;
  copper_heating: boolean;
  dollar_tight: boolean;
  copper_divergence: boolean;
  metrics: string;
  note: string;
}

export interface MacroQuadrant {
  key: "goldilocks" | "reflation" | "stagflation" | "disinflation" | string;
  label: string;
  tone: "green" | "amber" | "red" | "teal" | string;
  growth_up: boolean;
  growth_state: string;
  inflation_up: boolean;
  inflation_state: string;
  summary: string;
  leaders: string[];
  laggards: string[];
  growth_metrics: string;
  inflation_metrics: string;
  growth_axis?: number | null;
  growth_monthly_axis?: number | null;
  wei?: number | null;
  wei_axis?: number | null;
  copper_axis?: number | null;
  inflation_axis?: number | null;
  confidence?: { key: "alta" | "media" | "baja" | string; label: string; score: number; text: string } | null;
  frontier?: { active: boolean; label: string | null; other_key?: string; text: string | null } | null;
  drift?: {
    growth_3m_delta: number;
    inflation_3m_delta: number;
    toward_key: string;
    toward_label: string;
    consolidating: boolean;
    text: string;
  } | null;
  position?: { x: number; y: number } | null;
  position_3m?: { x: number; y: number } | null;
  financial_lens?: FinancialConditionsLens | null;
}

export interface AssetBias {
  id: string;
  asset: string;
  tickers: string;
  stance: "sobreponderar" | "neutral" | "infraponderar" | string;
  stance_label: string;
  rationale: string;
  adjusted_by?: string | null;
  base_weight_pct?: number;
  delta_pct?: number;
  target_weight_pct?: number;
  target_band?: string;
}

export interface TacticalSignalPhase {
  key: string;
  label: string;
  tone: string;
  guidance: string;
}

export interface DecisionVerdict {
  action_key: string;
  action_label: string;
  tone: "green" | "teal" | "slate" | "amber" | "red" | string;
  headline: string;
  pace: string;
  blockers: string[];
  catalysts: string[];
  next_trigger: string;
}

export interface V4Gates {
  cap_armed: boolean;
  bear_exhaustion_armed: boolean;
  hike_wall: boolean;
  hike_wall_rebound?: boolean;
  deep_gen_washout: boolean;
  stag_bear: boolean;
  bounce_ok: boolean;
  turn_ok: boolean;
  euph_armed: boolean;
  cycle_mature: boolean;
  fresh_pullback_ok?: boolean;
  score_window_ok?: boolean;
  cap_turn_ceil?: number;
  cap_arm_days_left?: number | null;
}

export interface HikeWallReboundNotice {
  active: boolean;
  label: string;
  summary: string;
  caution: string;
  mkt_min20?: number | null;
  mkt_bounce_15d?: number | null;
}

export interface MonetaryHeadwind {
  active: boolean;
  label: string;
  reason: string;
}

export interface TacticalProximity {
  to_capitulation_pts: number;
  to_euphoria_pts: number;
  hy_to_alert_bp: number | null;
  hy_alert_threshold_bp: number;
  ew_conditions_met: number;
  ew_required: number;
  next_watch: string;
  credit_triggers: string[];
  credit_alert_tier?: "systemic" | "selective" | "watch" | "none" | string;
  credit_watch_triggers?: string[];
}

export interface TrancheStep {
  id: string;
  title: string;
  detail: string;
  met: boolean;
  reading: string;
}

export interface TranchePlan {
  mode: "buy" | "sell" | "hold" | string;
  title: string;
  steps: TrancheStep[];
}

export interface BottomCheckItem {
  id: string;
  label: string;
  met: boolean;
  reading: string;
}

export interface BottomConfirmation {
  relevant: boolean;
  met_count: number;
  total: number;
  status: string;
  tone: string;
  summary: string;
  checks: BottomCheckItem[];
}

export interface TacticalKeyLevel {
  ticker: string;
  price: number;
  sma15?: number | null;
  sma20?: number | null;
  sma50: number | null;
  sma200: number | null;
  low_52w?: number | null;
  dist_sma200_pct: number | null;
  drawdown_52w_pct: number | null;
  deep_buy_zone: number | null;
  deep_buy_label?: string | null;
  v4_trigger_label?: string | null;
  v4_trigger_price?: number | null;
  v4_trigger_dist_pct?: number | null;
  trim_zone: number | null;
}

export interface GoldilocksTrap {
  active: boolean;
  severity: "none" | "watch" | "high" | string;
  market_subscore: number | null;
  macro_subscore: number | null;
  divergence_pts: number | null;
  label: string;
  summary: string;
  action: string;
}

export interface TopCanaryItem {
  id: string;
  label: string;
  active: boolean;
  reading: string;
}

export interface TopCanaries {
  relevant: boolean;
  active_count: number;
  total: number;
  status: string;
  tone: string;
  summary: string;
  items: TopCanaryItem[];
}

export interface TacticalRadar {
  consecutive_days_in_regime: number;
  score_5d_delta: number | null;
  score_1m_delta: number | null;
  min_1m_score: number | null;
  max_1m_score: number | null;
  cycle_mature?: boolean;
  euphoria_confirmed?: boolean;
  capitulation_confirmed?: boolean;
  active_signal_state?: ActiveSignalState;
  decision_verdict?: DecisionVerdict;
  v4_gates?: V4Gates;
  v_washout?: { active: boolean; label: string; summary: string };
  hike_wall_rebound?: HikeWallReboundNotice;
  signal_phase: TacticalSignalPhase;
  monetary_headwind: MonetaryHeadwind;
  goldilocks_trap?: GoldilocksTrap;
  top_canaries?: TopCanaries;
  top_confirmation?: BottomConfirmation;
  proximity: TacticalProximity;
  tranche_plan: TranchePlan;
  bottom_confirmation?: BottomConfirmation;
  key_levels?: TacticalKeyLevel[];
  equity_exposure_guide?: { band: string; note: string };
}

export interface ModuleMover {
  id: string;
  number: number;
  title: string;
  category: "macro" | "market" | string;
  delta_1m: number;
  weighted_impact_1m: number;
}

export interface TopMovers1M {
  rising: ModuleMover[];
  falling: ModuleMover[];
}

export interface GlobalContextPoint {
  date: string;
  uup_base100: number | null;
  copper_gold_base100: number | null;
  eurusd_base100?: number | null;
  eurusd?: number | null;
}

export interface EurUsdSignal {
  label: string;
  tone: string;
  hedging_stance: "cubrir_nuevos_tramos" | "sin_cubrir" | "neutral" | string;
  action_note: string;
  summary: string;
}

export interface CopperGoldSignal {
  label: string;
  tone: string;
  driver_label?: string;
  action_note?: string;
  summary?: string;
}

export interface GlobalContext {
  kpis: {
    uup_price: number | null;
    uup_roc_3m_pct: number | null;
    uup_dist_sma200_pct: number | null;
    uup_2y_pct: number | null;
    eurusd_price?: number | null;
    eurusd_sma200?: number | null;
    eurusd_dist_sma200_pct?: number | null;
    eurusd_roc_3m_pct?: number | null;
    eurusd_2y_pct?: number | null;
    qqq_roc_3m_pct?: number | null;
    qqq_eur_roc_3m_pct?: number | null;
    smh_roc_3m_pct?: number | null;
    smh_eur_roc_3m_pct?: number | null;
    copper_gold_ratio: number | null;
    copper_gold_dist_sma200_pct?: number | null;
    copper_gold_roc_3m_pct: number | null;
    copper_gold_2y_pct: number | null;
    cper_roc_3m_pct?: number | null;
    gld_roc_3m_pct?: number | null;
  };
  dollar_signal: { label: string; tone: string };
  eurusd_signal?: EurUsdSignal | null;
  copper_gold_signal: CopperGoldSignal;
  narrative: string;
  series: GlobalContextPoint[];
}

export interface ModuleFreshness {
  frequency: string;
  lag_note: string;
  last_update_date: string | null;
  observation_period?: string | null;
  lag_days?: number | null;
  stale_warning?: boolean;
}

export interface DashboardSummary {
  growth_macro_score: number;
  bofa_scale_0_10?: number;
  score_1w_delta: number | null;
  score_1m_delta: number | null;
  macro_subscore?: number | null;
  macro_weight_pct?: number;
  macro_sentiment?: BofASentiment;
  market_subscore?: number | null;
  market_weight_pct?: number;
  market_sentiment?: BofASentiment;
  macro_market_divergence?: number | null;
  historical_anchors?: HistoricalAnchor[];
  regime: RegimeInfo;
  early_warning_tech: EarlyWarningTech;
  active_signal_state?: ActiveSignalState;
  credit_priority_buy: boolean;
  credit_alert_tier?: "systemic" | "selective" | "watch" | "none" | string;
  credit_priority_triggers?: string[];
  credit_watch_triggers?: string[];
  sahm: number | null;
  zone_thresholds?: ZoneThresholds;
  daily_briefing?: DailyBriefing;
  macro_quadrant?: MacroQuadrant;
  asset_allocation_biases?: AssetBias[];
  tactical_radar?: TacticalRadar;
  top_movers_1m?: TopMovers1M;
  global_context?: GlobalContext | null;
}

export interface BaseModule {
  id: string;
  number: number;
  title: string;
  subtitle: string;
  weight: number;
  score: number | null;
  score_1m_delta?: number | null;
  expz_contribution?: number | null;
  weighted_contribution?: number | null;
  freshness?: ModuleFreshness;
  category?: "macro" | "market";
  category_label?: string;
  pillar_3p?: string;
  pillar_label?: string;
  sentiment?: BofASentiment;
  interpretation: string;
  section_analysis?: SectionAnalysis;
  sentiment_explanation?: SentimentExplanation;
}

export interface LiquidityPoint {
  date: string;
  net_liquidity_bn: number | null;
  roc_3m_pct: number | null;
  nfci: number | null;
  score: number | null;
}

export interface LiquidityModuleData extends BaseModule {
  id: "liquidity";
  kpis: {
    net_liquidity_bn: number | null;
    net_liq_roc_3m_pct: number | null;
    net_liq_chg_3m_bn: number | null;
    nfci: number | null;
    walcl_bn: number | null;
    tga_bn: number | null;
    rrp_bn: number | null;
  };
  series: LiquidityPoint[];
}

export interface RealRatesPoint {
  date: string;
  dfii10: number | null;
  chg_3m_bp: number | null;
  t10y2y: number | null;
  effr: number | null;
  dgs2: number | null;
  policy_spread_bp: number | null;
  sahm: number | null;
  score: number | null;
}

export interface RealRatesModuleData extends BaseModule {
  id: "real_rates";
  cycle_label: string;
  policy_stance?: string;
  kpis: {
    dfii10: number | null;
    dfii10_chg_1m_bp: number | null;
    dfii10_chg_3m_bp: number | null;
    t10y2y: number | null;
    effr: number | null;
    dgs2: number | null;
    policy_spread_bp: number | null;
    sahm: number | null;
  };
  series: RealRatesPoint[];
}

export interface EconomicGrowthPoint {
  date: string;
  cfnai: number | null;
  wei?: number | null;
  sahm: number | null;
  indpro_yoy: number | null;
  permit_yoy: number | null;
  icsa_4w_k: number | null;
  score: number | null;
}

export interface EconomicGrowthModuleData extends BaseModule {
  id: "economic_growth";
  kpis: {
    cfnai: number | null;
    indpro_yoy_pct: number | null;
    permit_yoy_pct: number | null;
    wei?: number | null;
    wei_4w_ma?: number | null;
    wei_chg_3m?: number | null;
    icsa_4w_k: number | null;
    icsa_vs_52w_min_pct: number | null;
    icsa_yoy_pct?: number | null;
    ccsa_4w_k?: number | null;
    ccsa_yoy_pct?: number | null;
    sahm: number | null;
  };
  series: EconomicGrowthPoint[];
}

export interface InflationPoint {
  date: string;
  core_pce_yoy: number | null;
  core_pce_3m_ann: number | null;
  core_cpi_yoy: number | null;
  t5yie: number | null;
  t5yifr: number | null;
  score: number | null;
}

export interface InflationModuleData extends BaseModule {
  id: "inflation";
  kpis: {
    core_pce_yoy_pct: number | null;
    core_pce_3m_ann_pct: number | null;
    core_cpi_yoy_pct: number | null;
    core_cpi_3m_ann_pct?: number | null;
    t5yie: number | null;
    t10yie: number | null;
    t5yifr: number | null;
    t5yie_chg_3m_bp: number | null;
  };
  series: InflationPoint[];
}

export interface TechExtensionPoint {
  date: string;
  qqq_dist: number | null;
  smh_dist: number | null;
  iwf_iwd_0_100: number | null;
  score: number | null;
}

export interface TechExtensionModuleData extends BaseModule {
  id: "tech_extension";
  kpis: {
    qqq_dist_sma200_pct: number | null;
    smh_dist_sma200_pct: number | null;
    iwf_iwd_2y_minmax: number | null;
    iwf_iwd_5y_pct?: number | null;
    qqq_rsi14?: number | null;
    qqq_price: number | null;
    smh_price: number | null;
  };
  series: TechExtensionPoint[];
}

export interface MarketBreadthPoint {
  date: string;
  rsp_spy: number | null;
  rsp_spy_sma200: number | null;
  qqqe_qqq: number | null;
  qqqe_qqq_sma200: number | null;
  pct_sectors: number | null;
  pct_global?: number | null;
}

export interface MarketBreadthModuleData extends BaseModule {
  id: "market_breadth";
  bearish_divergence: boolean;
  kpis: {
    pct_sectors_above_sma200: number | null;
    sectors_above: number;
    sectors_total: number;
    pct_global_above_sma200?: number | null;
    global_above?: number;
    global_total?: number;
    rsp_spy_roc_3m_pct: number | null;
    qqqe_qqq_roc_3m_pct: number | null;
    rsp_spy_base100: number | null;
    qqqe_qqq_base100: number | null;
  };
  series: MarketBreadthPoint[];
}

export interface VolatilityPoint {
  date: string;
  vxn: number | null;
  vix_term_ratio: number | null;
  score: number | null;
}

export interface VolatilityModuleData extends BaseModule {
  id: "volatility";
  kpis: {
    vxn: number | null;
    vix: number | null;
    vix3m: number | null;
    vix_term_ratio: number | null;
    vxn_vix_ratio?: number | null;
    qqq_rv20?: number | null;
  };
  series: VolatilityPoint[];
}

export interface CreditSparkPoint {
  date: string;
  value_bp: number | null;
}

export interface CreditSpreadCard {
  label: string;
  series_code?: string;
  value_bp: number | null;
  chg_1m_bp: number | null;
  chg_3m_bp: number | null;
  percentile: number | null;
  tighter_than_pct: number | null;
  median_bp: number | null;
  buy_threshold_bp: number;
  status: {
    level: "normal" | "buy" | "watch" | "tight" | "neutral" | string;
    text: string;
  };
  series: CreditSparkPoint[];
}

export interface CreditStressPoint {
  date: string;
  stlfsi4: number | null;
  sloos_ci: number | null;
  hyg_ief: number | null;
  emb_ief: number | null;
  baa10y_bp?: number | null;
  score: number | null;
}

export interface PriceOfRiskModuleData extends BaseModule {
  id: "price_of_risk";
  priority_buy_alert: boolean;
  credit_alert_tier?: string;
  priority_triggers?: string[];
  watch_triggers?: string[];
  window_label: string;
  is_limited_csv_window: boolean;
  kpis?: {
    stlfsi4: number | null;
    sloos_ci: number | null;
    hyg_ief_2y_minmax: number | null;
    emb_ief_2y_minmax: number | null;
    lqd_ief_2y_minmax: number | null;
    baa10y_bp?: number | null;
    baa10y_chg_3m_bp?: number | null;
    baa10y_pct_10y?: number | null;
    baa10y_median_10y_bp?: number | null;
    ccc_hy_spread_bp?: number | null;
  };
  hy: CreditSpreadCard;
  bbb: CreditSpreadCard;
  ccc?: CreditSpreadCard;
  stress_series?: CreditStressPoint[];
}

export interface CyclicalsPoint {
  date: string;
  ma5: number | null;
  raw: number | null;
  xlk_xlp_pct: number | null;
  spy_tlt_pct?: number | null;
  eem_spy_pct?: number | null;
}

export interface CyclicalsModuleData extends BaseModule {
  id: "cyclicals_defensives";
  kpis: {
    raw_0_100: number | null;
    ma5_0_100: number | null;
    xlk_xlp_2y_pct: number | null;
    spy_tlt_2y_pct?: number | null;
    eem_spy_2y_pct?: number | null;
    spy_ief_3m_score?: number | null;
    iwm_spy_3y_pct?: number | null;
    eem_spy_3y_pct?: number | null;
  };
  series: CyclicalsPoint[];
}

export type AnyModuleData =
  | LiquidityModuleData
  | RealRatesModuleData
  | EconomicGrowthModuleData
  | InflationModuleData
  | PriceOfRiskModuleData
  | TechExtensionModuleData
  | MarketBreadthModuleData
  | VolatilityModuleData
  | CyclicalsModuleData;

export interface DashboardPayload {
  as_of_date: string;
  metadata: DashboardMetadata;
  summary: DashboardSummary;
  modules: AnyModuleData[];
}

export interface BacktestZoneStats {
  kind?: "buy" | "sell" | "warning" | "baseline" | string;
  days: number;
  episodes: number;
  cap_episodes?: number;
  tac_episodes?: number;
  avg_fwd_3m_pct: number | null;
  avg_fwd_6m_pct: number | null;
  avg_fwd_1y_pct?: number | null;
  hit_rate_3m_pct?: number | null;
  hit_rate_6m_pct?: number | null;
  hit_rate_1y_pct?: number | null;
  dir_hit_3m_pct?: number | null;
  false_pos_3m_pct?: number | null;
  avoided_3m_pct?: number | null;
  avg_max_dd_3m_pct?: number | null;
}

export interface BacktestStatsBundle {
  red_zone: BacktestZoneStats;
  euphoria_score_only: BacktestZoneStats;
  tech_early_warning: BacktestZoneStats;
  green_zone: BacktestZoneStats;
  capitulation_score_only?: BacktestZoneStats;
  baseline: BacktestZoneStats;
}

export interface BacktestEpisode {
  id: string;
  type: "green" | "red" | "amber" | string;
  subtype?: string;
  type_label: string;
  start_date: string;
  end_date: string;
  sessions: number;
  entry_score: number | null;
  entry_price: number | null;
  max_dd_3m_pct: number | null;
  fwd_3m_pct: number | null;
  fwd_6m_pct: number | null;
  fwd_1y_pct?: number | null;
  off_extreme_zone?: boolean;
  score_disclaimer_short?: string | null;
  score_disclaimer?: string | null;
}

export interface BacktestPoint {
  date: string;
  price: number | null;
  score: number | null;
  macro_score?: number | null;
  market_score?: number | null;
  tech_early_warning: boolean;
  signal: "red" | "amber" | "green" | null;
  signal_subtype?: string | null;
  signal_label?: string | null;
  red_marker: number | null;
  amber_marker?: number | null;
  green_marker: number | null;
  off_extreme_zone?: boolean;
  score_disclaimer?: string | null;
}

export interface BacktestPayload {
  ticker: "QQQ" | "SMH" | "SPY";
  years: number;
  macro_weight_pct?: number;
  market_weight_pct?: number;
  signal_reference_ticker?: string;
  start_date: string;
  end_date: string;
  thresholds?: ZoneThresholds;
  stats: BacktestStatsBundle;
  window_stats?: Record<string, BacktestStatsBundle>;
  episodes?: BacktestEpisode[];
  series: BacktestPoint[];
}

// ======================================================================
// Módulo «Venta en Euforia» · Mag7 y Semiconductores
// ======================================================================

export type EuphoriaLevelKey = "rebuy" | "hold" | "watch" | "trim1" | "trim2" | "sell";

export interface EuphoriaLadderStep {
  key: EuphoriaLevelKey;
  label: string;
  range: string;
  min: number;
  sell_pct: number;
  cum_pct: number;
  tone: string;
  action: string;
}

export interface EuphoriaComponent {
  key: "extension" | "momentum" | "parabolic" | "relative" | "context" | string;
  label: string;
  weight: number;
  score: number | null;
  reading: string;
}

export interface EuphoriaBacktestRow {
  threshold: number;
  level_label: string;
  kind?: "sell" | "rebuy" | string;
  episodes: number;
  avg_1m_pct: number | null;
  avg_3m_pct: number | null;
  avg_6m_pct: number | null;
  avg_1y_pct?: number | null;
  pct_positive_6m: number | null;
  pct_positive_1y?: number | null;
  avg_max_dd_3m_pct: number | null;
  avg_extra_upside_6m_pct: number | null;
  median_days_to_peak: number | null;
}

export interface EuphoriaSeriesPoint {
  date: string;
  price: number | null;
  sma200: number | null;
  chandelier_stop?: number | null;
  euphoria: number | null;
  level: EuphoriaLevelKey | null;
}

export interface EuphoriaAssetProfile {
  key: "basket_etf" | "high_beta" | "large_cap" | string;
  label: string;
  thresholds: {
    watch: number;
    trim1: number;
    trim2: number;
    sell: number;
    ext_min: number;
  };
}

export interface EuphoriaAsset {
  ticker: string;
  name: string;
  baskets: string[];
  asset_profile?: EuphoriaAssetProfile;
  price: number | null;
  euphoria_score: number | null;
  euphoria_1m_delta: number | null;
  level: EuphoriaLevelKey | null;
  level_label: string;
  level_tone: string;
  missing_confirmation: boolean;
  armed?: boolean;
  holding_rocket?: boolean;
  action: string;
  components: EuphoriaComponent[];
  kpis: {
    dist_sma200_pct: number | null;
    rsi14: number | null;
    rsi14_weekly?: number | null;
    roc126_pct: number | null;
    ret63_pct: number | null;
    rs_vs_bench_pct: number | null;
    benchmark: string;
    chandelier_stop: number | null;
    stop_dist_pct: number | null;
    drawdown_52w_pct: number | null;
  };
  price_levels: {
    sma200: number | null;
    sma50?: number | null;
    rebuy: number | null;
    trim1: number | null;
    trim2: number | null;
    sell: number | null;
    trim1_dist_pct?: number | null;
    trim2_dist_pct?: number | null;
    sell_dist_pct?: number | null;
  };
  confirmation: {
    confirmed: boolean;
    armed?: boolean;
    holding_rocket?: boolean;
    count?: number;
    total?: number;
    needed?: number;
    signals?: Array<{ key: string; label: string; active: boolean }>;
    below_sma20: boolean;
    rsi_divergence: boolean;
    below_stop?: boolean;
    sma20: number | null;
    text: string;
  };
  backtest: {
    years: number;
    baseline_avg_6m_pct: number | null;
    baseline_pct_positive_6m: number | null;
    baseline_avg_1y_pct?: number | null;
    baseline_pct_positive_1y?: number | null;
    by_threshold: EuphoriaBacktestRow[];
    confirmed_sell_stats?: EuphoriaBacktestRow | null;
    rebuy_stats?: EuphoriaBacktestRow | null;
  };
  strategy_comparison: {
    years: number;
    ladder_cagr_pct: number | null;
    ladder_max_dd_pct: number | null;
    ladder_sharpe?: number | null;
    hold_cagr_pct: number | null;
    hold_max_dd_pct: number | null;
    hold_sharpe?: number | null;
    trades: number;
    verdict: string | null;
  } | null;
  series: EuphoriaSeriesPoint[];
}

export interface TopRiskCheckItem {
  key: string;
  label: string;
  triggered: boolean;
  reading: string;
  informative: boolean;
  group?: "core" | "volatility_info" | "macro_brake" | string;
}

export interface TopRiskComponent {
  key: string;
  label: string;
  weight: number;
  score: number | null;
  reading: string;
}

export interface TopRiskBacktestRow {
  threshold: number;
  label: string;
  days: number;
  avg_dd_3m_pct: number | null;
  avg_ret_3m_pct: number | null;
  prob_dd10_pct: number | null;
}

export interface RealTopPeak {
  peak_date: string;
  peak_price: number | null;
  trough_date: string;
  max_dd_pct: number | null;
  sessions_to_trough: number;
  top_risk_at_peak: number | null;
  max_top_risk_window: number | null;
  detected: boolean;
  prewarned: boolean;
  lead_sessions: number | null;
  prewarn_lead_sessions: number | null;
  qqq_change_at_signal_pct: number | null;
  avoided_dd_pct: number | null;
  assets_in_trim_pct: number | null;
  macro_brakes_active: number;
}

export interface RealTopsBacktest {
  reference: string;
  min_drawdown_pct: number;
  peaks: RealTopPeak[];
  summary: {
    total_peaks: number;
    detected_peaks: number;
    detection_rate_pct: number | null;
    median_lead_sessions: number | null;
    avg_avoided_dd_pct: number | null;
    warning_episodes: number;
    true_warnings: number;
    false_alarms: number;
    precision_pct: number | null;
    false_alarm_opp_cost_3m_pct: number | null;
  };
}

export interface TopRiskPayload {
  score: number | null;
  level: "low" | "moderate" | "high" | "critical";
  level_label: string;
  level_tone: string;
  delta_1w: number | null;
  levels: Array<{ key: string; label: string; min: number; tone: string }>;
  gate_active: boolean;
  gate_threshold: number;
  triggered: number;
  total: number;
  macro_brakes_active?: number;
  macro_brakes_total?: number;
  components: TopRiskComponent[];
  checklist: TopRiskCheckItem[];
  phase: "uptrend" | "correction";
  qqq_dd_pct: number | null;
  heat_peak: number | null;
  relevance_factor: number | null;
  text: string;
  methodology: string;
  backtest: {
    reference: string;
    since: string | null;
    days: number;
    baseline_avg_dd_3m_pct: number | null;
    baseline_avg_ret_3m_pct: number | null;
    baseline_prob_dd10_pct: number | null;
    by_level: TopRiskBacktestRow[];
  };
  real_tops_backtest?: RealTopsBacktest | null;
  series: Array<{ date: string; top_risk: number | null; breadth: number | null; qqq: number | null }>;
}

export interface EuphoriaPayload {
  as_of_date: string | null;
  profile: string;
  profile_label: string;
  ladder: EuphoriaLadderStep[];
  core_pct: number;
  component_weights: Record<string, number>;
  macro_context: {
    growth_macro_score: number | null;
    vxn: number | null;
    qqqe_qqq_roc_3m_pct: number | null;
    tech_alert_active: boolean;
    gate_active: boolean;
    gate_base_active?: boolean;
    top_risk_gate_active?: boolean;
    context_score: number | null;
    text: string;
  };
  top_risk?: TopRiskPayload | null;
  baskets: Record<string, { label: string; tickers: string[]; avg_euphoria: number | null; max_euphoria: number | null }>;
  summary: {
    counts: Record<string, number>;
    trim_count?: number;
    armed_count?: number;
    rebuy_count?: number;
    top: Array<{ ticker: string; euphoria_score: number | null; level_label: string }>;
    most_oversold?: Array<{ ticker: string; euphoria_score: number | null; dist_sma200_pct: number | null }>;
    headline: string;
    top_risk_score?: number | null;
    top_risk_level?: string | null;
  };
  assets: EuphoriaAsset[];
  disclaimer: string;
}
