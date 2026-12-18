// Shapes from contracts/*.json (docs/CONTRACTS.md). Fields may be added by the lead, never renamed.

export type Band = 'green' | 'amber' | 'red'
export type Outcome = 'hit' | 'miss' | 'falseAlarm' | 'quiet'
export type Crop = 'potato' | 'mustard'
export type ActionCode = 'WATER_TONIGHT' | 'COVER_AND_CHECK' | 'SKIP_RAIN' | 'NO_ACTION'
export type FrostSeen = 'yes' | 'no' | 'unsure'
export type Mode = 'live' | 'replay'
export type RunStatus = 'RUNNING' | 'DONE' | 'FAILED'

export interface Town {
  name: string
  lat: number
  lon: number
  state?: string
}

export interface Features {
  areaAdjust?: boolean
  push?: boolean
  bedrockWording?: boolean
  map?: boolean
  share?: boolean
  ask?: boolean
  /** Shows the simple-rule comparison on the score page (set by the lead at the evidence gate). */
  ruleComparison?: boolean
  xray?: boolean
  wall?: boolean
  learn?: boolean
  hindiFirst?: boolean
  assistant?: boolean
}

export interface Config {
  devOnly?: boolean
  brand: { name: string; promise: string }
  demo: { farmerId: string; heroDate: string; replayDates: string[] }
  season: { town: string; name: string; winter: string; farmerIds: Record<Crop, string> }
  towns: Town[]
  crops: Crop[]
  features: Features
  vapidPublicKey: string | null
  modelVersion: string
  apiUrl: string | null
  liveSince: string
  retroSince?: string
  amberLine?: number
  redLine?: number
  truthSourceLabel?: string
  assistantUrl?: string | null
}

export interface Counts {
  alerts: number
  hits: number
  events: number
  misses: number
  falseAlarms: number
  hitRate: number
  falseAlarmRatio: number
  falseAlarmRate: number
  brier?: number
}

export interface BandRow {
  nights: number
  coldNights: number
  observedFrequency: number
  meanPredicted: number
}

export interface SeasonNight {
  date: string
  forecastTminC: number
  predictedTminC: number
  sdC: number
  frostProb: number
  band: Band
  observedTminC: number | null
  frostObserved: boolean
  simpleRuleAlert?: boolean
  frostProbCorrectedYesNoReports?: number
  bandCorrectedYesNoReports?: Band
  chancePctCorrectedYesNoReports?: number
  outcomeCorrectedYesNoReports?: Outcome
  chancePct: number
  outcome: Outcome
  truthSource?: string
  truthQuotable?: boolean
}


export interface SeasonSummary {
  nights: number
  coldNights: number
  amberOrRed: Counts
  red: Counts
  rule: Counts
  byBand: Record<Band, BandRow>
  withYesNoReports?: { maeEmosC?: number; brier?: number; amberOrRed: Counts }
  forecastSource?: string
}

export interface Season {
  town: string
  station: string
  name: string
  state?: string
  lat: number
  lon: number
  cellId?: string
  winter: string
  modelVersion?: string
  method: string
  thresholdC: number
  ruleC: number
  summary: SeasonSummary
  availableTowns: string[]
  availableWinters: string[]
  demoFarmerIds?: Record<Crop, string>
  nights: SeasonNight[]
}

export interface Farmer {
  farmerId: string
  name?: string | null
  village: string
  lat: number
  lon: number
  cellId: string
  crop: Crop
  sowingDate: string
  lowLying: boolean
  language: string
  stage: string
  inReplayArea?: boolean
  createdAt?: string
}

export interface NightChance {
  date: string
  frostProb: number
  chancePct?: number
  band: Band
}

export interface Why {
  tminC: number
  sdC: number
  thresholdC: number
  lowLyingApplied: boolean
  frostProbModel: number
  areaCorrectionC: number
  reportsUsed: number
  rainOrCloudyNight: boolean
  inputs: Record<string, number>
  modelVersion: string
  source: string
  correctionFrom?: 'station' | 'reports' | null
  truthNightsUsed?: number
}

export interface Alert {
  farmerId: string
  date: string
  runId?: string | null
  mode: Mode
  cellId: string
  crop: Crop
  stage: string
  lowLying: boolean
  band: Band
  frostProb: number
  chancePct: number
  actionCode: ActionCode
  doBy: string | null
  text: { en: string; hi: string; share?: string | null }
  shareAudioName?: string | null
  audioUrl: string | null
  wording: string
  numbersChecked: boolean
  source?: { name: string; url: string } | null
  why: Why
  next3Nights?: NightChance[]
}

export interface Truth {
  observedTminC: number | null
  frostRisk: boolean | null
  station: string
  source: string
  typedByHand: boolean
  observedSource?: string | null
  observedStation?: string | null
  sourceLabel?: string | null
  observedAt?: string | null
  metarMinC?: number | null
}

export interface AreaReports {
  cellId?: string
  yes: number
  no: number
  unsure: number
  simulated?: boolean
}

export interface Tonight {
  status: 'ready' | 'pending' | 'no_run' | 'failed'
  date: string
  mode: Mode
  farmer: Farmer | null
  alert: Alert | null
  truth: Truth | null
  report: { frostSeen: FrostSeen | null; area?: AreaReports | null } | null
  run: { runId: string; status: RunStatus; finishedAt?: string | null } | null
}

export interface Run {
  runId: string
  date: string
  mode: Mode
  trigger: string
  status: RunStatus
  cellsTotal: number
  cellsScored: number
  cellsDone: number
  alertsWritten: number
  startedAt: string
  finishedAt: string | null
  executionArn?: string
}

export interface FrostReportResponse {
  reportId: string
  area: AreaReports
  weSaid: { frostProb: number; chancePct: number; band: Band }
}

export interface Taps {
  yes: number
  no: number
  unsure: number
}

export interface LiveRow {
  town: string
  cellId: string
  station?: string
  chancePct: number | null
  band: Band | null
  observedTminC: number | null
  observedSource: string | null
  observedAt?: string | null
  outcome?: Outcome | 'unscored' | null
  frostProbModel?: number
  areaCorrectionC?: number
  reports: Taps
  reportsBySource?: { volunteer?: Taps; relayed?: Taps; visitor?: Taps }
}

export interface LiveNight {
  date: string
  /** C13: when the night's run finished (null until DONE), and what started it. */
  issuedAt?: string | null
  trigger?: 'schedule' | 'manual' | string | null
  runStatus: RunStatus | null
  areas: Record<Band, number>
  rows: LiveRow[]
}

export interface RecentReport {
  date: string
  mode: Mode
  town: string
  cellId: string
  frostSeen: FrostSeen
  reportedAt: string
  simulated: boolean
  source?: 'volunteer' | 'relayed' | 'visitor' | 'demo'
  weSaid: { chancePct: number; band: Band } | null
}

export interface Live {
  totals?: {
    nights: number
    calls: number
    checked: number
    hits: number
    misses: number
    falseAlarms: number
    quiet: number
    volunteerAnswers: number
    relayedAnswers: number
    visitorAnswers: number
  }
  liveNights: LiveNight[]
  recentReports: RecentReport[]
  lastRun: { date: string; mode: Mode; status: RunStatus; finishedAt: string | null } | null
}

export interface SignupRequest {
  name?: string
  village: string
  lat: number
  lon: number
  crop: Crop
  sowingDate: string
  lowLying: boolean
  language: 'hi' | 'en'
}

// accuracy.json is the model's own file (services/forecast/model/accuracy.json); only the parts the app reads.
export interface ScoreBlock {
  n: number
  events: number
  maeRawC: number
  maeEmosC: number
  brierSkill: number
  auc?: number
  amberOrRed: Counts
  red: Counts
  byBand: Record<Band, BandRow>
  ruleForecastMinLe5: Counts
  severeNightsLe2C?: { nights: number; caughtAmberOrRed: number; caughtRule: number }
}

export interface ReliabilityBin {
  binLow: number
  binHigh: number
  count: number
  meanPredicted: number
  observedFrequency: number
  events: number
}

export interface StationScore {
  station: string
  name: string
  state: string
  lat: number
  lon: number
  nights: number
  coldNights: number
  maeRawC: number
  maeEmosC: number
  biasRawC: number
  biasEmosC: number
}

export interface Accuracy {
  modelVersion: string
  generatedOn: string
  event: string
  data: {
    stations: number
    winters: string[]
    stationNights: number
    coldNights: number
    coldNightsByWinter?: Record<string, number>
  }
  bands: Record<Band, string>
  truthCheck?: {
    truthSource?: string
    synopComparison?: {
      pairs: number
      meanMeteostatMinusSynopC: number
      maeMeteostatVsSynopC: number
      coldBySynopNotMeteostat: number
      coldByMeteostatNotSynop: number
    }
  }
  loopWeightSelection?: {
    temperature?: { byAlpha: Record<string, { brier: number }>; chosenAlpha: number; criterion?: string }
    base?: { brier: number }
  }
  leaveOneStationOut: ScoreBlock
  leaveOneWinterOut: ScoreBlock
  reliabilityLeaveOneStationOut: ReliabilityBin[]
  reliabilityLeaveOneWinterOut: ReliabilityBin[]
  perStationLeaveOneStationOut: StationScore[]
  headlines?: string[]
  amberLine?: number
  redLine?: number
  bandLineEvidence?: {
    note?: string
    costLossRule?: string
    currentAmberLine?: number
    [scope: string]: unknown
  }
}

/** /data/season_index.json (C6): every town-winter with its counts. */
export interface SeasonIndexWinter {
  winter: string
  nights: number
  coldNights: number
  caught: number
  missed: number
  alerts: number
  falseAlarms: number
  ruleCaught?: number
  ruleAlerts?: number
  forecastSource?: string
}

export interface SeasonIndex {
  amberLine: number
  redLine: number
  thresholdC: number
  method?: string
  towns: { station: string; town: string; state: string; file: string; cellId?: string; winters: SeasonIndexWinter[] }[]
  byWinter: (SeasonIndexWinter & { towns: number })[]
  worstWinterOverall: string
  totals: { townWinters: number; nights: number; coldNights: number; caught: number; missed: number; alerts: number; falseAlarms: number; ruleCaught?: number; ruleAlerts?: number }
}

/** /data/december.json (C9): this winter so far, scored after the fact from the archived forecast. */
export interface DecemberNight {
  date: string
  frostProb: number
  chancePct: number
  band: Band
  frostProbCorrected?: number
  bandCorrected?: Band
  areaCorrectionC?: number
  forecastTminC?: number
  observedTminC: number | null
  observedSource?: string | null
  outcome: Outcome | null
  outcomeCorrected?: Outcome | null
}

export interface December {
  winter: string
  kind: string
  scoredOn: string
  truthSource: string
  alphaChosenOn?: string
  summary: { nights: number; coldNights: number; caughtBase: number; caughtCorrected?: number; alertsBase: number; alertsCorrected?: number }
  stations: { town: string; name: string; station: string; cellId?: string; nights: DecemberNight[] }[]
}

export interface LineRow {
  line: string
  amberLine?: number
  caught: number
  coldNights: number
  missed: number
  alerts: number
  falseAlarms: number
  falseAlarmsPerTownWinter?: number
  alertsPerTownWinter?: number
}

export interface LineEvidence {
  townWinters: number
  nights: number
  lines: LineRow[]
  rule: LineRow
  equalAlertsWithRule?: { alerts: number; caught: number; impliedLine?: number; ruleCaught: number }
  lowestExpense?: string
}
