/**
 * Chapter navigation data for the GUHMM Interactive Evidence System.
 *
 * Each route maps to a chapter in the educational narrative. The reading
 * order follows the paper structure: Architecture -> Dynamics ->
 * Intelligence -> Evidence.
 */

export interface ChapterInfo {
  number: string;
  title: string;
  path: string;
  part: string;
  partNumber: number;
  whatThisShows: string;
  whyItMatters: string;
  economics: string;
  citation: string;
}

const CHAPTERS: ChapterInfo[] = [
  {
    number: "",
    title: "Why GUHMM Exists",
    path: "/",
    part: "Introduction",
    partNumber: 0,
    whatThisShows:
      "An overview of the Global Unified Heterodox Macroeconomic Model — what it models, why it exists, and what you can explore in this interactive evidence system.",
    whyItMatters:
      "No existing macroeconomic model integrates all six institutional pillars simultaneously. DSGE models assume away the features that caused the 2008 crisis.",
    economics:
      "GUHMM formalises the post-Keynesian insight that money is endogenously created as bank debt (McLeay, Radia & Thomas 2014), within an institutional architecture of regulatory privileges, dealer oligopolies, and central bank hierarchies that standard models assume away.",
    citation:
      'McLeay, M., Radia, A. & Thomas, R. (2014), "Money creation in the modern economy", Bank of England Quarterly Bulletin, Q1.',
  },
  {
    number: "1",
    title: "The Institutional Architecture",
    path: "/ontology",
    part: "Part I: The Architecture",
    partNumber: 1,
    whatThisShows:
      "767 financial institutions modelled individually across 17 regulatory tiers — from the Federal Reserve (Tier 1) to production network sectors (Tier 16). Each institution has a defined type, jurisdiction, and regulatory classification that determines its behaviour in the simulation.",
    whyItMatters:
      "Standard macro models use a single 'representative bank' or ignore the financial sector entirely. GUHMM models each G-SIB individually because concentration and interconnection are what create systemic risk.",
    economics:
      "The institutional taxonomy follows Pozsar's (2012) mapping of the shadow banking system, extended to cover the full regulatory hierarchy from central banks through to money market funds and production sectors.",
    citation:
      'Pozsar, Z. (2012), "Institutional Cash Pools and the Triffin Dilemma of the U.S. Banking System", IMF Working Paper 12/190.',
  },
  {
    number: "2",
    title: "Regulatory Parameters That Shape the System",
    path: "/ontology/parameters",
    part: "Part I: The Architecture",
    partNumber: 1,
    whatThisShows:
      "The numerical parameters that govern how agents behave — capital requirements, risk weights, liquidity ratios, and policy rates. Each parameter is traceable to its legal source document.",
    whyItMatters:
      "In DSGE models, parameters are estimated econometrically. In GUHMM, regulatory parameters come directly from legal texts — Basel III, Solvency II, SEC rules — making the model's assumptions transparent and auditable.",
    economics:
      "Basel III's 0% risk weight for sovereign bonds (BCBS d424) creates a regulatory subsidy that concentrates bank holdings in government debt. This is not a market outcome but an institutional construction.",
    citation:
      "Basel Committee on Banking Supervision (2017), Basel III: Finalising post-crisis reforms, BCBS d424.",
  },
  {
    number: "3",
    title: "The Legal Foundations",
    path: "/legal",
    part: "Part I: The Architecture",
    partNumber: 1,
    whatThisShows:
      "The regulatory and legislative documents that underpin every parameter in the model. Each legal basis links to specific parameters, creating a complete provenance chain from law to simulation.",
    whyItMatters:
      "Pistor (2019) argues that capital is 'coded' by law — legal rules determine which assets are safe, liquid, and privileged. GUHMM makes this coding computationally explicit.",
    economics:
      "The legal hierarchy creates a structural demand for sovereign bonds: Basel III mandates them as HQLA, Solvency II exempts them from spread risk charges, and pension regulations require duration matching against long-dated government debt.",
    citation:
      "Pistor, K. (2019), The Code of Capital: How the Law Creates Wealth and Inequality, Princeton University Press.",
  },
  {
    number: "4",
    title: "Who Connects to Whom",
    path: "/network",
    part: "Part I: The Architecture",
    partNumber: 1,
    whatThisShows:
      "An interactive WebGL graph of all 767 institutions and 1,840 relationships between them. Nodes represent institutions; edges represent regulatory, supervisory, and market relationships. You can explore centrality, communities, and contagion paths.",
    whyItMatters:
      "Financial crises propagate through network connections. Battiston et al. (2012) showed that 'too central to fail' may matter more than 'too big to fail'. The network topology determines how shocks spread.",
    economics:
      "DebtRank (Battiston et al. 2012) measures systemic importance by simulating how one institution's distress cascades through the network. GUHMM computes PageRank, betweenness centrality, and community structure to identify systemically important institutions.",
    citation:
      'Battiston, S. et al. (2012), "DebtRank: Too Central to Fail? Financial Networks, the FED and Systemic Risk", Scientific Reports, 2:541.',
  },
  {
    number: "5",
    title: "Running the Model",
    path: "/simulation",
    part: "Part II: The Dynamics",
    partNumber: 2,
    whatThisShows:
      "An interactive simulation laboratory where you can adjust model parameters and run counterfactual scenarios. Change interest rates, capital requirements, or enable Minsky dynamics and see how the model economy responds.",
    whyItMatters:
      "DSGE models predict that removing regulations improves welfare. GUHMM allows you to test this: remove Basel III's sovereign privilege, and watch the cascade. The model captures nonlinear interactions that linear models cannot.",
    economics:
      "The simulation follows Godley and Lavoie's (2007) stock-flow consistent methodology: every financial asset is someone's liability, enforced by construction. Agent behaviour follows post-Keynesian rules — bounded rationality, fundamental uncertainty, and convention-based expectations.",
    citation:
      "Godley, W. & Lavoie, M. (2007), Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth, Palgrave Macmillan.",
  },
  {
    number: "6",
    title: "23 Historical Crises",
    path: "/scenarios",
    part: "Part II: The Dynamics",
    partNumber: 2,
    whatThisShows:
      "A library of 23 historical financial crises from 1973 to 2023, each with a one-click pipeline that fetches real macro data, calibrates the model, runs Monte Carlo simulations, validates against observed outcomes, and stores the results.",
    whyItMatters:
      "Reinhart and Rogoff (2009) documented that financial crises follow recurring patterns. GUHMM tests whether its institutional architecture can reproduce these patterns from first principles, not curve-fitting.",
    economics:
      "Each crisis scenario is validated against a pre-registered set of acceptance criteria — GDP decline within 1 standard deviation, credit contraction timing, bond yield dynamics — following the ODD protocol for agent-based model evaluation.",
    citation:
      "Reinhart, C.M. & Rogoff, K.S. (2009), This Time Is Different: Eight Centuries of Financial Folly, Princeton University Press.",
  },
  {
    number: "7",
    title: "Measuring Systemic Risk",
    path: "/risk",
    part: "Part II: The Dynamics",
    partNumber: 2,
    whatThisShows:
      "FSB systemic risk indicators for 29 Global Systemically Important Banks (G-SIBs): SRISK measures the capital shortfall under stress, CoVaR measures how one bank's distress affects the system, and MES measures each bank's exposure to market crashes.",
    whyItMatters:
      "Standard risk models treat banks independently. GUHMM computes systemic risk from the network structure — capturing the interconnections that regulators identified as missing before 2008.",
    economics:
      "SRISK (Brownlees & Engle 2017) estimates the capital a bank would need to raise in a crisis. CoVaR (Adrian & Brunnermeier 2016) measures the system's Value-at-Risk conditional on one bank being in distress. MES (Acharya et al. 2017) captures each bank's contribution to aggregate risk.",
    citation:
      'Brownlees, C. & Engle, R. (2017), "SRISK: A Conditional Capital Shortfall Measure of Systemic Risk", Review of Financial Studies, 30(1):48-79.',
  },
  {
    number: "8",
    title: "Live Early Warning System",
    path: "/monitoring",
    part: "Part III: The Intelligence",
    partNumber: 3,
    whatThisShows:
      "A traffic light dashboard monitoring 20 countries across 6 early warning indicators: credit gap, debt service ratio, house price deviation, SRISK share, Minsky stage, and VIX. Green means stable, yellow means watch, red means danger.",
    whyItMatters:
      "The BIS credit gap (Drehmann & Tsatsaronis 2014) is the single best early warning indicator, but it misses non-credit crises. GUHMM combines six indicators with historical pattern matching to provide a more comprehensive warning system.",
    economics:
      "Early warning systems face a fundamental tradeoff: sensitivity (catching all crises) vs. specificity (avoiding false alarms). GUHMM uses DTW pattern matching against 13 historical pre-crisis episodes to improve specificity.",
    citation:
      'Drehmann, M. & Tsatsaronis, K. (2014), "The credit-to-GDP gap and countercyclical capital buffers: questions and answers", BIS Quarterly Review, March.',
  },
  {
    number: "9",
    title: "Machine Learning Crisis Prediction",
    path: "/early-warning-ml",
    part: "Part III: The Intelligence",
    partNumber: 3,
    whatThisShows:
      "ML crisis probability estimates for 20 countries at four time horizons (1, 2, 3, and 5 years). Feature importance analysis shows which economic indicators most predict crises. Regime transition analysis maps the most likely paths to instability.",
    whyItMatters:
      "Traditional early warning models use logistic regression. GUHMM's ML meta-layer uses Random Forests and Gradient Boosting to capture nonlinear interactions between indicators that linear models miss.",
    economics:
      "Following Holopainen and Sarlin (2017), the classifier uses 14 features including credit gap, DSR, property prices, and Minsky fragility indicators. Multi-horizon AUROC evaluation at 4/8/12/20 quarters provides time-specific accuracy.",
    citation:
      'Holopainen, M. & Sarlin, P. (2017), "Toward robust early-warning models: a horse race, ensembles and model uncertainty", Quantitative Finance, 17(12):1-23.',
  },
  {
    number: "10",
    title: "Where the Model Disagrees with Markets",
    path: "/opportunities",
    part: "Part III: The Intelligence",
    partNumber: 3,
    whatThisShows:
      "Model-vs-market divergences where GUHMM's predictions differ significantly from current market pricing. Each opportunity shows the gap, conviction level, and a Kelly criterion position size. A backtest equity curve shows historical performance.",
    whyItMatters:
      "If the model is correct and markets are mispricing risk, these divergences represent trading opportunities. If markets are correct and the model is wrong, these are the model's most informative failures.",
    economics:
      "Position sizing follows the half-Kelly criterion (Thorp 2006), which maximises long-run growth while halving the bet size to account for estimation error. The backtest reports the Deflated Sharpe Ratio to control for overfitting.",
    citation:
      'Thorp, E.O. (2006), "The Kelly Criterion in Blackjack, Sports Betting, and the Stock Market", in Zenios, S.A. & Ziemba, W.T. (eds.), Handbook of Asset and Liability Management, Elsevier.',
  },
  {
    number: "11",
    title: "Systematic Validation Campaign",
    path: "/validation",
    part: "Part IV: The Evidence",
    partNumber: 4,
    whatThisShows:
      "A systematic validation campaign testing GUHMM against all 23 historical crises. The batting average shows the fraction of crises where the model passes pre-registered acceptance criteria. The cross-validation matrix tests whether calibrating on one crisis generalises to others.",
    whyItMatters:
      "A model that fits one crisis might just be overfitting. GUHMM validates across 23 crises using leave-one-out cross-validation and expanding window tests — the standard for out-of-sample evaluation in forecasting.",
    economics:
      "Following the ODD protocol (Grimm et al. 2020) for agent-based model documentation, every validation exercise pre-registers hypotheses and acceptance criteria before the first simulation run.",
    citation:
      'Grimm, V. et al. (2020), "The ODD Protocol for Describing Agent-Based and Other Simulation Models: A Second Update to Improve Clarity, Replication, and Structural Realism", Journal of Artificial Societies and Social Simulation, 23(2):7.',
  },
  {
    number: "12",
    title: "Historical Accuracy",
    path: "/accuracy",
    part: "Part IV: The Evidence",
    partNumber: 4,
    whatThisShows:
      "AUROC evaluation of GUHMM's crisis prediction accuracy across 23 historical episodes, compared against BIS credit gap, ECB d-SRI, and naive baselines. Channel ablation shows which contagion mechanisms contribute most. Model evolution tracks how accuracy changes across sprints.",
    whyItMatters:
      "DeLong et al. (1988) provide the statistical test for comparing two AUROC values. GUHMM targets AUROC > 0.80, comparable to the BIS credit gap benchmark of 0.83-0.85.",
    economics:
      "The accuracy engine uses Forbes and Rigobon (2002) heteroscedasticity adjustment to distinguish genuine cross-country contagion from normal co-movement amplified by crisis volatility. This is critical for validating the 4-channel contagion engine.",
    citation:
      'DeLong, E.R., DeLong, D.M. & Clarke-Pearson, D.L. (1988), "Comparing the Areas Under Two or More Correlated Receiver Operating Characteristic Curves: A Nonparametric Approach", Biometrics, 44(3):837-845.',
  },
  {
    number: "A",
    title: "Simulation Run Registry",
    path: "/runs",
    part: "Appendices",
    partNumber: 5,
    whatThisShows:
      "A chronological registry of every simulation run — the Layer 4 evidence spine. Each run has a unique ID, SHA-256 integrity hash, run type, and timestamp. This is the audit trail that makes GUHMM's results reproducible.",
    whyItMatters:
      "Following Good Laboratory Practice (OECD 1998), every simulation is a controlled experiment with a permanent, tamper-evident record. The registry is not a byproduct — it is one of GUHMM's primary deliverables.",
    economics:
      "Computational reproducibility is a foundational requirement for scientific credibility. The AER replication standard requires that any researcher should be able to reproduce results given the same data and code.",
    citation:
      "OECD (1998), OECD Principles on Good Laboratory Practice, ENV/MC/CHEM(98)17.",
  },
];

/**
 * Ordered list of chapter paths for prev/next navigation.
 * Detail pages (with :id params) are excluded — they navigate
 * back to their parent chapter.
 */
const CHAPTER_ORDER = CHAPTERS.map((c) => c.path);

export function getChapter(path: string): ChapterInfo | undefined {
  return CHAPTERS.find((c) => c.path === path);
}

export function getPrevChapter(path: string): ChapterInfo | undefined {
  const idx = CHAPTER_ORDER.indexOf(path);
  if (idx <= 0) return undefined;
  return CHAPTERS[idx - 1];
}

export function getNextChapter(path: string): ChapterInfo | undefined {
  const idx = CHAPTER_ORDER.indexOf(path);
  if (idx < 0 || idx >= CHAPTER_ORDER.length - 1) return undefined;
  return CHAPTERS[idx + 1];
}

export function getAllChapters(): ChapterInfo[] {
  return CHAPTERS;
}
