export type PracticeMode = 'free_speech' | 'interview' | 'presentation' | 'daily';

export type AppRoute =
  | 'dashboard'
  | 'evaluate'
  | 'practice'
  | 'analytics'
  | 'history'
  | 'learning'
  | 'settings'
  | 'results';

export interface EvaluationScores {
  overall: number;
  fluency: number;
  clarity: number;
  vocabulary: number;
  delivery: number;
  grammar: number;
  confidence?: number;
  pronunciation?: number | null;
  content?: number | null;
}

export interface SentenceCorrection {
  original: string;
  corrected: string;
  reason: string;
}

export interface VocabularyAlternative {
  word: string;
  alternatives: string[];
  context_tip?: string;
}

export interface EvaluationFeedback {
  summary: string;
  overallAssessment?: string;
  strengths: string[];
  improvements: string[];
  suggestions: string[];
  sentenceCorrections: SentenceCorrection[];
  vocabularyAlternatives: VocabularyAlternative[];
  naturalRewrites: string[];
  practiceRecommendations: string[];
}

export interface AcousticMetrics {
  measured: boolean;
  reason?: string;
  durationSeconds?: number;
  speakingDurationSeconds?: number;
  silenceDurationSeconds?: number;
  speechRatio?: number;
  pauseCount?: number;
  longPauseCount?: number;
  avgPauseDurationSeconds?: number;
  maxPauseDurationSeconds?: number;
  pauseEvents?: Array<{ startSec: number; durationSec: number; isLong: boolean }>;
  energyIndex?: number;
  energyLabel?: string;
  dynamicRangeDb?: number;
  volumeConsistencyScore?: number;
  pitchMeanHz?: number | null;
  pitchStdHz?: number | null;
  pitchRangeHz?: number | null;
  pitchVariationLabel?: string;
  pitchScore?: number;
  rhythmScore?: number;
  clippedRatio?: number;
  audioQualityLabel?: string;
  waveformBars?: number[];
}

export interface ContentFeedback {
  contentScore?: number;
  mode?: string;
  completeness?: string;
  timingLabel?: string;
  targetDurationSeconds?: number;
  actualDurationSeconds?: number;
  structureChecks?: Record<string, boolean>;
  hasResultMetric?: boolean;
  matchedKeywords?: string[];
  feedback?: string[];
  note?: string;
}

export interface EvaluationMetricsDetail {
  weights?: Record<string, number>;
  insufficientSpeech?: boolean;
  shortRecordingNote?: string | null;
  calculationSummary?: string;
  fluency?: {
    score: number;
    wpm: number;
    paceLabel: string;
    fillerCount: number;
    fillerRatioPercent: number;
    fillerBreakdown: Record<string, number>;
    repeatedWordsCount: number;
    consecutiveRepeats: string[];
    repeatedPhrases: Array<{ phrase: string; count: number }>;
    pauseCount: number;
    longPauseCount: number;
    speechContinuityScore: number | null;
    explanation: string;
  };
  clarity?: {
    score: number;
    sentenceCount: number;
    avgSentenceLength: number;
    avgWordLength: number;
    runOnSentenceCount: number;
    fragmentCount: number;
    readabilityIndex: number;
    sentenceFeedback: Array<{ index: number; sentence: string; wordCount: number; issues: string[] }>;
    explanation: string;
  };
  vocabulary?: {
    score: number;
    totalWords: number;
    uniqueCount: number;
    uniqueRatioPercent: number;
    lexicalDensity: number;
    repeatedVocabulary: Array<{ word: string; count: number }>;
    basicWords: Array<{ word: string; count: number; alternatives: string[] }>;
    advancedWords: string[];
    explanation: string;
  };
  delivery?: {
    score: number | null;
    measured: boolean;
    pitchVariationLabel?: string;
    energyLabel?: string;
    volumeConsistencyScore?: number;
    rhythmScore?: number;
    method?: string;
    explanation: string;
  };
  grammar?: {
    score: number;
    issueCount: number;
    issues: Array<{ matched: string; issue: string; suggestion: string }>;
    method?: string;
    explanation: string;
  };
  pronunciation?: {
    available: boolean;
    score: number | null;
    isPhonemeLevel: boolean;
    method: string;
    complexWordsToVerify?: string[];
    flaggedWords?: string[];
    explanation?: string;
  };
}

export interface EvaluationRecord {
  id: string;
  date: string;
  rawDate: string;
  practiceMode: PracticeMode;
  promptCategory?: string | null;
  promptText?: string | null;
  topic?: string | null;
  targetDurationSeconds?: number | null;
  audioFilename?: string | null;
  audioAvailable?: boolean;
  audioUrl?: string | null;
  duration: number;
  wordCount: number;
  wpm: number;
  fillerCount: number;
  pauseCount: number;
  transcript: string;
  language: string;
  performance_category: string;
  aiSource: 'gemini' | 'fallback';
  ai_notice?: string;
  timings?: {
    decodeMs: number;
    acousticMs: number;
    transcriptionMs: number;
    mediaAndTranscriptionMs: number;
    scoringMs: number;
    coachingMs: number;
    persistenceMs: number;
    totalMs: number;
    whisperEngine: string;
    whisperModel: string;
  };
  scores: EvaluationScores;
  metrics: EvaluationMetricsDetail;
  acoustic: AcousticMetrics;
  weaknesses: string[];
  contentFeedback: ContentFeedback;
  feedback: EvaluationFeedback;
}

export interface PracticeContext {
  mode: PracticeMode;
  category?: string;
  topic?: string;
  topicId?: string;
  promptText?: string;
  targetDurationSeconds?: number;
  expectedKeywords?: string[];
}

export interface InterviewQuestion {
  id: string;
  category: string;
  difficulty: string;
  question: string;
  focus: string;
  suggestedDurationSeconds: number;
  keywords: string[];
}

export interface PresentationTopic {
  id: string;
  category: string;
  title: string;
  prompt: string;
  suggestedDurationSeconds: number;
}

export interface DailyTopic {
  id: string;
  category: string;
  title: string;
  prompt: string;
  targetWeakness?: string;
  practiceDate?: string;
  selectionReason?: string;
}

export interface DailyCompletion {
  id: string;
  practiceDate: string;
  topicId: string;
  topicTitle: string;
  category: string;
  targetDurationSeconds: number;
  actualDurationSeconds: number;
  evaluationId?: string | null;
  overallScore: number;
}

export interface AnalyticsSummary {
  totalEvaluations: number;
  avgOverall: number;
  bestScore: number;
  latestScore: number;
  scoreDelta: number | null;
  totalSpeakingSeconds: number;
  avgFluency: number;
  avgClarity: number;
  avgVocabulary: number;
  avgDelivery: number;
  avgGrammar: number;
  avgWpm: number;
  avgFillers: number;
  modeBreakdown: Array<{ mode: string; label: string; count: number }>;
  trends: Array<{
    id: string;
    label: string;
    fullDate: string;
    mode: string;
    overall: number;
    fluency: number;
    clarity: number;
    vocabulary: number;
    delivery: number;
    grammar: number;
    wpm: number;
    fillers: number;
  }>;
  weaknessDistribution: Array<{ key: string; label: string; count: number; percent: number }>;
  activityHistory: Array<{ date: string; label: string; sessions: number; avgScore: number }>;
  recentEvaluations: EvaluationRecord[];
}

export interface PracticeGoal {
  id: string;
  title: string;
  metric: string;
  targetValue: number;
  baselineValue: number | null;
  currentValue: number | null;
  status: 'active' | 'achieved' | 'dismissed';
  source: 'user' | 'recommended';
  progressPercent?: number;
  achieved?: boolean;
}

export interface LearningProgress {
  totalEvaluations: number;
  currentStreakDays: number;
  dailyCompletedCount: number;
  comparisonLabel?: string;
  hasSufficientHistory: boolean;
  recurringWeaknesses: Array<{ key: string; label: string; occurrences: number; ratePercent: number }>;
  metricComparisons: Array<{
    metric: string;
    label: string;
    recentAvg: number;
    previousAvg: number | null;
    delta: number | null;
  }>;
  recommendedExercises: Array<{
    weaknessKey: string;
    weaknessLabel: string;
    occurrences: number;
    title: string;
    mode: PracticeMode;
    duration: string;
    description: string;
  }>;
  suggestedGoals: Array<{
    title: string;
    metric: string;
    baselineValue: number;
    targetValue: number;
    reason: string;
  }>;
  goals: PracticeGoal[];
  recentDailyCompletions?: DailyCompletion[];
}

export interface UserPreferences {
  displayName: string;
  defaultLanguage: string;
  defaultDailyDurationSeconds: number;
  retainAudio: boolean;
  targetOverallScore: number;
  targetWpmMin: number;
  targetWpmMax: number;
  weeklyPracticeGoal: number;
  updatedAt?: string | null;
}

export interface SystemStatus {
  appName: string;
  version: string;
  environment: string;
  whisperModel: string;
  geminiConfigured: boolean;
  geminiModel: string;
  maxUploadMb: number;
  scoringWeights: Record<string, number>;
  databaseBackend: string;
}

export interface SettingsResponse {
  preferences: UserPreferences;
  system: SystemStatus;
}

export interface HistoryPagedResponse {
  items: EvaluationRecord[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

export interface CompareResponse {
  base: EvaluationRecord;
  target: EvaluationRecord;
  deltas: Record<string, number>;
}
