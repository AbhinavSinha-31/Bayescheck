import {
  BookOpen,
  ChartNoAxesCombined,
  ClipboardCheck,
  FileText,
  LayoutDashboard,
  Settings,
  Signpost,
  Stethoscope,
  Table2,
  type LucideIcon,
} from "lucide-react";

import type { ModuleStatus } from "@/types/api";

export interface HelpTopic {
  question: string;
  answer: string;
}

export interface PageInfo {
  path: string;
  label: string;
  icon: LucideIcon;
  description: string;
  help: HelpTopic[];
  /** Set for pages that depend on a backend module. Must match an ID the API reports. */
  moduleId?: string;
  /** What the module will do. Set until its page exists. */
  planned?: string[];
  /** Name of the pages one level below this one, such as /datasets/<id>. */
  child?: string;
}

export const PAGES: PageInfo[] = [
  {
    path: "/",
    label: "Overview",
    icon: LayoutDashboard,
    description: "Your statistical analysis environment.",
    help: [
      {
        question: "Where do these numbers come from?",
        answer:
          "Every value is read from the BayesCheck API. If the API cannot be reached, the page says so instead of showing zeros.",
      },
      {
        question: "What is the current dataset?",
        answer: "The most recently uploaded dataset that loaded successfully.",
      },
    ],
  },
  {
    path: "/datasets",
    label: "Dataset Explorer",
    icon: Table2,
    moduleId: "datasets",
    description: "Upload a dataset and inspect its structure and quality.",
    child: "Dataset",
    help: [
      {
        question: "Why look at the data before testing?",
        answer:
          "Data-entry errors, missing values and unexpected categories can change a result more than the choice of test does.",
      },
      {
        question: "Will missing values be filled in?",
        answer:
          "No. BayesCheck will never replace a missing value silently. You will choose how to handle them, and the choice will be recorded with the result.",
      },
      {
        question: "Why was my file rejected?",
        answer:
          "BayesCheck does not repair files, because a repair can move or change values without anyone noticing. The message lists the lines or cells to correct in the original file.",
      },
      {
        question: "What happens to formulas in a workbook?",
        answer:
          "They are never calculated here. BayesCheck reads the result that was saved with each formula, and refuses the worksheet if a result is missing. Opening and saving the workbook in a spreadsheet program adds it.",
      },
      {
        question: "Why is a column of numbers shown as text?",
        answer:
          "At least one value cannot be used as a number without changing it, such as an ID that starts with 0 or a whole number that is too large to be exact. The warnings on the dataset page say which rows.",
      },
      {
        question: "Where are my files stored?",
        answer:
          "On the computer that runs the API, unchanged and not encrypted, until you delete them.",
      },
    ],
  },
  {
    path: "/analysis",
    label: "Statistical Analysis",
    icon: ChartNoAxesCombined,
    moduleId: "analysis",
    description: "Run a statistical method and read the result in context.",
    planned: [
      "Descriptive statistics and probability distributions",
      "t-tests, chi-square, ANOVA and rank-based tests",
      "Correlation, linear regression and logistic regression",
      "Hypotheses, effect size, confidence interval and limitations with each result",
    ],
    help: [
      {
        question: "What does a p-value tell me?",
        answer:
          "How often data at least this extreme would occur if the null hypothesis and the test's assumptions were true. It is not the probability that the null hypothesis is true.",
      },
      {
        question: "Is a significant result an important one?",
        answer:
          "Not necessarily. With a large sample, a trivial difference can be statistically significant. Read the effect size and its confidence interval.",
      },
    ],
  },
  {
    path: "/assumptions",
    label: "Assumption Checks",
    icon: ClipboardCheck,
    moduleId: "assumptions",
    description: "Examine whether a method's assumptions are reasonable for your data.",
    planned: [
      "Normality: Shapiro-Wilk, D'Agostino-Pearson and Anderson-Darling",
      "Equal variances: Levene and Bartlett",
      "Independence: Durbin-Watson, together with questions about how the data were collected",
      "What each check cannot tell you",
    ],
    help: [
      {
        question: "Does passing a normality test prove normality?",
        answer:
          "No. A non-significant result means the test did not detect a departure. With a small sample it can miss a large one.",
      },
      {
        question: "Can independence be tested?",
        answer:
          "Generally not with one test. It depends mostly on how the data were collected. Durbin-Watson detects only one kind of dependence: correlation between neighbouring residuals in a meaningful order.",
      },
    ],
  },
  {
    path: "/recommendations",
    label: "Test Recommendation",
    icon: Signpost,
    moduleId: "recommendations",
    description: "Find suitable tests from your question and study design.",
    planned: [
      "Answer questions about your objective, groups, pairing and variable types",
      "See the candidate tests and the rule that led to each one",
      "Compare alternatives, with their assumptions and limitations",
    ],
    help: [
      {
        question: "How will tests be chosen?",
        answer:
          "By fixed rules that you can read, starting from the research question and study design. A normality p-value alone will never decide the test.",
      },
    ],
  },
  {
    path: "/diagnostics",
    label: "Diagnostics",
    icon: Stethoscope,
    moduleId: "diagnostics",
    description: "Look for outliers, influential points and poor model fit.",
    planned: [
      "Q-Q, residual and scale plots with an explanation of each",
      "Leverage and Cook's distance for influential observations",
      "Outlier flags for review",
    ],
    help: [
      {
        question: "Should outliers be removed?",
        answer:
          "Not automatically. An outlier can be an error or the most informative point you have. BayesCheck will flag outliers and leave the decision to you.",
      },
    ],
  },
  {
    path: "/reports",
    label: "Reports",
    icon: FileText,
    moduleId: "reports",
    description: "Export an analysis that someone else can reproduce.",
    planned: [
      "HTML, PDF and JSON export",
      "Configuration, timestamps and package versions in every report",
      "Results without the underlying rows, so private data stays private",
    ],
    help: [
      {
        question: "What makes a report reproducible?",
        answer:
          "It records the method, parameters, missing-value handling and software versions, so the same data gives the same numbers.",
      },
    ],
  },
  {
    path: "/documentation",
    label: "Documentation",
    icon: BookOpen,
    description: "How BayesCheck works and how to read its results.",
    help: [
      {
        question: "Where is the API reference?",
        answer: "Use the API reference link on this page. It is generated by the running API.",
      },
    ],
  },
  {
    path: "/settings",
    label: "Settings",
    icon: Settings,
    description: "Preferences for this browser, and details of the connected API.",
    help: [
      {
        question: "Where are preferences stored?",
        answer: "In this browser only. They are not sent to the API.",
      },
    ],
  },
];

export function findPage(pathname: string): PageInfo | undefined {
  const normalised = pathname.replace(/\/+$/, "") || "/";
  const parent = normalised.slice(0, normalised.lastIndexOf("/"));
  return PAGES.find(
    (page) => page.path === normalised || (page.child !== undefined && page.path === parent),
  );
}

/** Why a module is unavailable: it is not built yet, or this server has it switched off. */
export function whyUnavailable({ id, phase }: ModuleStatus): string {
  const isBuilt = PAGES.some(({ moduleId, planned }) => moduleId === id && !planned);
  return isBuilt ? "Off" : `Phase ${phase}`;
}
