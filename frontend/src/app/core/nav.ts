import {
  LucideChartNoAxesCombined,
  LucideFileStack,
  LucideFlaskConical,
  LucideGauge,
  LucideGitCompareArrows,
  LucideLayoutDashboard,
  LucideListChecks,
  type LucideIcon,
  LucideMessagesSquare,
  LucideScrollText,
  LucideSettings,
  LucideSigma,
  LucideSquareStack,
} from '@lucide/angular';

export const CURRENT_PHASE = 1;

/** The order here is the order in the sidebar. */
export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  phase: number;
  /** For pages that are not built yet: what they will do and what they teach. */
  plan?: { summary: string; features: string[]; concepts: string[] };
}

export const NAV: NavItem[] = [
  { path: '/', label: 'Dashboard', icon: LucideLayoutDashboard, phase: 1 },
  { path: '/documents', label: 'My Documents', icon: LucideFileStack, phase: 1 },
  {
    path: '/chat',
    label: 'AI Chat',
    icon: LucideMessagesSquare,
    phase: 2,
    plan: {
      summary: 'Ask questions and get answers that cite the page they came from.',
      features: [
        'Answers built from passages found in your documents',
        'Citations with document name and page number',
        'A clear message when your documents do not contain the answer',
      ],
      concepts: ['Chunking', 'Embeddings', 'Vector search', 'RAG', 'Prompt engineering'],
    },
  },
  {
    path: '/summarizer',
    label: 'Summarizer',
    icon: LucideScrollText,
    phase: 3,
    plan: {
      summary: 'Turn a chapter or page range into a summary, key concepts or definitions.',
      features: [
        'Short, detailed and chapter summaries',
        'Key concepts, definitions, formulas and examples',
        'Pick the exact pages to cover',
      ],
      concepts: ['Context windows', 'Map-reduce summarising', 'Structured output'],
    },
  },
  {
    path: '/quiz',
    label: 'Quiz Generator',
    icon: LucideListChecks,
    phase: 3,
    plan: {
      summary: 'Test yourself with questions written from your own material.',
      features: [
        'Multiple choice, true or false, short answer and fill in the blank',
        'Choice of difficulty, chapter and topic',
        'Scores, explanations and weak topics',
      ],
      concepts: ['Structured output', 'Output validation', 'LLM grading'],
    },
  },
  {
    path: '/mathematics',
    label: 'Math Explainer',
    icon: LucideSigma,
    phase: 3,
    plan: {
      summary: 'Take a formula apart symbol by symbol, then work through it with numbers.',
      features: [
        'Formulas found in your documents',
        'Meaning of every symbol',
        'Step-by-step worked examples',
      ],
      concepts: ['Prompt design for reasoning', 'LaTeX and KaTeX', 'Checking model arithmetic'],
    },
  },
  {
    path: '/flashcards',
    label: 'Flashcards',
    icon: LucideSquareStack,
    phase: 3,
    plan: {
      summary: 'Generate question and answer cards, then review them until they stick.',
      features: ['Cards generated from a document', 'Review mode', 'Progress for each card'],
      concepts: ['Structured output', 'Spaced repetition'],
    },
  },
  {
    path: '/compare',
    label: 'Comparison',
    icon: LucideGitCompareArrows,
    phase: 5,
    plan: {
      summary: 'Put two or more documents side by side and see where they agree or conflict.',
      features: [
        'Common concepts and differences',
        'Conflicting statements',
        'Citations for every document',
      ],
      concepts: ['Multi-document retrieval', 'Metadata filtering', 'Semantic similarity'],
    },
  },
  {
    path: '/lab',
    label: 'AI Engineering Lab',
    icon: LucideFlaskConical,
    phase: 4,
    plan: {
      summary: 'Look inside the engine: follow a document and a question through every stage.',
      features: [
        'Tokens, chunks and vectors from your own documents',
        'An interactive map of the embedding space',
        'The exact prompt sent to the model',
      ],
      concepts: ['Tokenization', 'Vector representations', 'Similarity', 'Context construction'],
    },
  },
  {
    path: '/evaluation',
    label: 'Evaluation',
    icon: LucideGauge,
    phase: 5,
    plan: {
      summary: 'Measure whether the system is good, and which settings make it better.',
      features: [
        'Retrieval relevance, faithfulness and citation accuracy',
        'Latency, tokens and cost',
        'Experiments comparing chunk size, overlap, Top-K and prompts',
      ],
      concepts: ['Evaluation sets', 'Hallucination reduction', 'Cost and latency'],
    },
  },
  {
    path: '/analytics',
    label: 'Learning Analytics',
    icon: LucideChartNoAxesCombined,
    phase: 5,
    plan: {
      summary: 'See what you have studied, what you know well and what to review next.',
      features: [
        'Quiz scores over time',
        'Strongest and weakest topics',
        'Recommendations based on your results',
      ],
      concepts: ['Event logging', 'Data aggregation', 'Recommendations'],
    },
  },
  { path: '/settings', label: 'Settings', icon: LucideSettings, phase: 1 },
];
