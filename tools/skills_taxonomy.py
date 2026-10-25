"""
skills_taxonomy.py - tech-skill dictionary (EN + FR aliases) shared by
offer_metrics.py and ats_check.py.

Each canonical skill maps to regex aliases (case-insensitive). Add skills freely:
the more complete this list, the better offers are measured.
"""

from __future__ import annotations

import re
import unicodedata

TAXONOMY: dict[str, list[str]] = {
    # --- programming languages
    "Python": [r"python"],
    "Java": [r"java(?!\s*script)"],
    "JavaScript": [r"javascript"],
    "TypeScript": [r"typescript"],
    "SQL": [r"sql"],
    "C++": [r"c\+\+"],
    "C#": [r"c#"],
    "Rust": [r"rust"],
    "Scala": [r"scala"],
    "MATLAB": [r"matlab"],
    "Bash / Shell": [r"bash", r"shell scripting", r"scripts? shell"],
    "PHP": [r"php"],
    "Kotlin": [r"kotlin"],
    "HTML/CSS": [r"html5?", r"css3?"],
    # --- AI / ML
    "Machine Learning": [r"machine learning", r"apprentissage automatique", r"ml"],
    "Deep Learning": [r"deep learning", r"apprentissage profond"],
    "NLP": [r"nlp", r"natural language processing", r"traitement (automatique )?du langage( naturel)?"],
    "Computer Vision": [r"computer vision", r"vision par ordinateur", r"vision artificielle"],
    "OCR": [r"ocr", r"reconnaissance (optique )?de caract[eè]res"],
    "LLM": [r"llms?", r"large language models?", r"grands? mod[eè]les? de langage", r"mod[eè]les? de langage"],
    "SLM": [r"slms?", r"small language models?"],
    "Generative AI": [r"generative ai", r"gen ?ai", r"ia g[ée]n[ée]rative", r"intelligence artificielle g[ée]n[ée]rative"],
    "RAG": [r"rag", r"retrieval[- ]augmented( generation)?"],
    "AI Agents": [r"agentic", r"agentique", r"multi[- ]agents?", r"syst[eè]mes? d['’]agents", r"ai agents?",
                  r"agents? (ia|ai|llm|intelligents?|autonomes?|conversationnels?)", r"agents? bas[ée]s sur (les )?llms?"],
    "Prompt Engineering": [r"prompt engineering", r"prompting", r"ing[ée]nierie de prompts?"],
    "Fine-tuning": [r"fine[- ]?tun(ing|e|é|er)", r"affinage"],
    "LoRA / PEFT": [r"lora", r"qlora", r"peft"],
    # singular "transformer" is a common French verb: only plural / technical uses count
    "Transformers": [r"transformers", r"transformer[- ](models?|architecture|based|mod[eè]les?)",
                     r"(architecture|mod[eè]les?) transformers?"],
    "Multimodal / VLM": [r"multimoda(l|ux|les?)", r"vlms?", r"vision[- ]lang(age|uage)( models?)?"],
    "Embeddings / Vector search": [r"embeddings?", r"vector (databases?|db|stores?|search)", r"bases? (de donn[ée]es )?vectorielles?",
                                   r"recherche vectorielle", r"semantic search", r"recherche s[ée]mantique"],
    "Reranking": [r"re-?rank(ing|er|ers)?"],
    "Evaluation / Benchmarking": [r"benchmark(ing|s)?", r"[ée]valuation (des|de) (mod[eè]les?|performances?|llms?)",
                                  r"model evaluation", r"cer/wer", r"wer", r"m[ée]triques d['’][ée]valuation",
                                  r"evaluat\w+ (agentic|llm|ai)", r"llm evaluation", r"agent evaluation", r"evals"],
    "Agentic coding": [r"agentic coding", r"coding agents?", r"ai[- ]assisted (coding|development)", r"claude code",
                       r"github copilot"],
    "Self-improving agents": [r"self[- ]improv\w+", r"auto[- ]am[ée]lior\w+"],
    "Agent memory": [r"(agent|agentic|long[- ]term|episodic) memory", r"m[ée]moire (des agents|[àa] long terme)"],
    "Active learning": [r"active learning", r"apprentissage actif"],
    "Black-box optimization": [r"black[- ]box optimi[sz]ation", r"bayesian optimi[sz]ation", r"optuna",
                               r"optimisation (bo[iî]te noire|bay[ée]sienne)"],
    "Hyperparameter optimization": [r"hyperparameter (optimi[sz]ation|search|tuning)", r"gridsearchcv",
                                    r"optimisation des hyperparam[eè]tres"],
    "Program analysis": [r"program analysis", r"static analysis", r"analyse statique", r"symbolic execution", r"fuzzing"],
    "Cybersecurity": [r"cyber ?security", r"cybers[ée]curit[ée]", r"vulnerabilit(y|ies|[ée]s?)", r"penetration test\w*",
                      r"pentest\w*", r"security research", r"s[ée]curit[ée] (informatique|offensive)", r"appsec"],
    "Transfer Learning": [r"transfer learning", r"apprentissage par transfert"],
    "GANs": [r"gans?", r"generative adversarial"],
    "Reinforcement Learning": [r"reinforcement learning", r"apprentissage par renforcement", r"rlhf"],
    "Time Series": [r"time[- ]series", r"s[ée]ries? temporelles?"],
    "Statistics": [r"statisti(cs|ques?|cal)"],
    "Data Science": [r"data science"],
    "Speech / ASR": [r"speech[- ]to[- ]text", r"asr", r"reconnaissance vocale", r"text[- ]to[- ]speech"],
    "Recommender systems": [r"recommend(ation|er) systems?", r"syst[eè]mes? de recommandation"],
    "Forecasting": [r"forecast(ing)?", r"pr[ée]visions?"],
    "Document AI": [r"document (ai|intelligence|understanding)", r"intelligence documentaire", r"ia documentaire",
                    r"traitement (intelligent )?(de|des) documents"],
    "Knowledge graphs": [r"knowledge graphs?", r"graphes? de connaissances?"],
    "Chatbots": [r"chat ?bots?", r"assistants? (conversationnels?|virtuels?)", r"conversational ai"],
    # --- AI frameworks & tools
    "PyTorch": [r"pytorch", r"torch"],
    "TensorFlow / Keras": [r"tensorflow", r"keras"],
    "Scikit-learn": [r"scikit[- ]?learn", r"sklearn"],
    "XGBoost / LightGBM": [r"xgboost", r"lightgbm", r"catboost"],
    "Pandas / NumPy": [r"pandas", r"numpy"],
    "OpenCV": [r"opencv"],
    "spaCy / NLTK": [r"spacy", r"nltk"],
    "YOLO": [r"yolo(v\d+)?"],
    "Hugging Face": [r"hugging ?face"],
    "LangChain": [r"langchain"],
    "LlamaIndex": [r"llama ?index"],
    "LangGraph": [r"langgraph"],
    "CrewAI / AutoGen": [r"crew ?ai", r"autogen"],
    "OpenHands": [r"openhands"],
    "Ollama": [r"ollama"],
    "vLLM": [r"vllm"],
    "OpenAI API": [r"openai", r"chatgpt", r"gpt-?\d(\.\d)?o?"],
    "Azure OpenAI": [r"azure openai"],
    "ChromaDB": [r"chroma(db)?"],
    "FAISS": [r"faiss"],
    "Pinecone / Qdrant / Weaviate / Milvus": [r"pinecone", r"qdrant", r"weaviate", r"milvus", r"pgvector"],
    "Elasticsearch": [r"elastic ?search", r"opensearch"],
    "Streamlit / Gradio": [r"streamlit", r"gradio"],
    # --- MLOps / data engineering
    "MLOps": [r"mlops", r"llmops"],
    "MLflow": [r"mlflow"],
    "Kubeflow": [r"kubeflow"],
    "Airflow": [r"airflow"],
    "DVC": [r"dvc"],
    "Weights & Biases": [r"weights ?& ?biases", r"wandb"],
    "Data Engineering": [r"data engineering", r"ing[ée]nierie des donn[ée]es", r"data pipelines?", r"pipelines? de donn[ée]es"],
    "ETL": [r"etl", r"elt"],
    "Spark": [r"(py)?spark"],
    "Kafka": [r"kafka"],
    "Databricks": [r"databricks"],
    "Snowflake": [r"snowflake"],
    "dbt": [r"dbt"],
    "Hadoop": [r"hadoop"],
    "Power BI": [r"power ?bi"],
    "Data Visualization": [r"data ?vi[sz]uali[sz]ation", r"visualisation (de|des) donn[ée]es", r"dashboards?", r"tableaux? de bord"],
    "Excel": [r"excel"],
    # --- web / backend
    "FastAPI": [r"fast ?api"],
    "Flask": [r"flask"],
    "Django": [r"django"],
    "Node.js": [r"node\.?js"],
    "Express": [r"express\.?js"],
    "React": [r"react(\.?js)?(?! native)"],
    "React Native": [r"react native"],
    "Angular": [r"angular(js)?"],
    "Vue.js": [r"vue\.?js", r"vuejs"],
    "Next.js": [r"next\.?js"],
    "Spring Boot": [r"spring ?boot", r"spring framework"],
    ".NET": [r"\.net", r"asp\.net"],
    "REST API": [r"rest(ful)? ?apis?", r"apis? rest(ful)?"],
    "GraphQL": [r"graphql"],
    "Microservices": [r"micro-?services?"],
    "Mobile development": [r"flutter", r"android", r"ios", r"d[ée]veloppement mobile", r"mobile (app|development)"],
    # --- DevOps / cloud
    "Docker": [r"docker", r"conteneuris\w*", r"containeri[sz]\w*", r"containers?"],
    "Kubernetes": [r"kubernetes", r"k8s", r"openshift"],
    "CI/CD": [r"ci ?/ ?cd", r"continuous (integration|delivery|deployment)", r"int[ée]gration continue", r"d[ée]ploiement continu"],
    "GitHub Actions": [r"github actions"],
    "GitLab CI": [r"gitlab[- ]?ci"],
    "Jenkins": [r"jenkins"],
    "Terraform / IaC": [r"terraform", r"ansible", r"infrastructure as code"],
    "Git": [r"git(?!hub|lab)", r"github", r"gitlab"],
    "Linux": [r"linux", r"red hat", r"rhel", r"ubuntu"],
    "AWS": [r"aws", r"amazon web services", r"sagemaker", r"bedrock"],
    "Azure": [r"azure(?! openai)", r"microsoft azure"],
    "GCP": [r"gcp", r"google cloud", r"vertex ai"],
    "On-premise deployment": [r"on[- ]prem(ise|ises)?", r"hors ligne", r"offline", r"local gpu", r"gpu local"],
    # --- databases
    "PostgreSQL": [r"postgres(ql)?"],
    "MySQL": [r"mysql"],
    "MongoDB": [r"mongo(db)?"],
    "Neo4j": [r"neo4j"],
    "Redis": [r"redis"],
    "SQL Server": [r"sql server", r"mssql"],
    "Oracle": [r"oracle"],
    "NoSQL": [r"nosql"],
    # --- practices / tools
    "Agile / Scrum": [r"agile", r"scrum", r"kanban"],
    "Jira": [r"jira"],
    "Testing": [r"unit tests?", r"tests? unitaires?", r"pytest", r"tests? automatis[ée]s", r"automated tests?",
                r"tests? fonctionnels?", r"functional tests?", r"automating tests", r"automatisant les tests"],
    "Playwright / Selenium": [r"playwright", r"selenium", r"cypress"],
    "Jupyter": [r"jupyter"],
    "VS Code": [r"vs ?code", r"visual studio code"],
    "Visual Studio": [r"visual studio(?! code)"],
    "Windows": [r"windows"],
    # --- domain / compliance
    "ISO/IEC 42001 / AI governance": [r"42001", r"ai act", r"ai governance", r"gouvernance (de l['’])?ia"],
    "GDPR / data privacy": [r"gdpr", r"rgpd", r"data privacy", r"confidentialit[ée] des donn[ée]es", r"confidential",
                            r"confidentiels?"],
    "Manufacturing / PLM": [r"manufactur\w*", r"plm", r"industrie 4\.0", r"industry 4\.0", r"cao", r"cad"],
    "Legal tech": [r"legal ?tech", r"juridiques?", r"legal"],
    "Finance / audit": [r"audit", r"finance", r"banking", r"bancaire"],
}

# skills whose alias must keep its exact case to avoid false positives
CASE_SENSITIVE: dict[str, list[str]] = {
    "R": [r"R(?![\w+#&'’.-])"],
    "C": [r"C(?![\w+#&'’./-])"],
    "Go": [r"Golang", r"Go(?= ?(?:lang|,|/|\)))"],
    "Tableau": [r"Tableau(?! de)"],
}

_B = r"(?<![\w+#])"   # left boundary
_E = r"(?![\w+#])"    # right boundary


def _compile() -> dict[str, re.Pattern]:
    out = {}
    for skill, aliases in TAXONOMY.items():
        out[skill] = re.compile("|".join(f"{_B}(?:{a}){_E}" for a in aliases), re.I)
    for skill, aliases in CASE_SENSITIVE.items():
        out[skill] = re.compile("|".join(f"{_B}(?:{a})" for a in aliases))
    return out


PATTERNS = _compile()


def find_skills(text: str) -> dict[str, list[str]]:
    """{canonical skill: [matched snippets]} found in text."""
    found: dict[str, list[str]] = {}
    for skill, rx in PATTERNS.items():
        hits = [m.group(0) for m in rx.finditer(text)]
        if hits:
            found[skill] = sorted(set(h.strip() for h in hits), key=str.lower)
    return found


def normalize(text: str, keep_lines: bool = False) -> str:
    """lowercase, no accents, single spaces, unified quotes - for literal keyword matching."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace(" ", " ").replace("’", "'").lower()
    if keep_lines:
        return "\n".join(re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines())
    return re.sub(r"\s+", " ", text)


def keyword_in(keyword: str, norm_text: str) -> bool:
    """Literal (ATS-style) match, tolerant to accents, case and a plural 's'."""
    kw = normalize(keyword).strip()
    if not kw:
        return False
    stem = kw[:-1] if kw.endswith("s") and len(kw) > 3 else kw
    # an Arabic prefix glued to a Latin keyword ("وdocker", "بpython") does not hide it
    before = r"(?<![\w+#])" if "\u0600" <= kw[0] <= "\u06FF" else r"(?<![^\W\u0600-\u06FF])(?<![+#])"
    rx = rf"{before}{re.escape(stem)}s?(?![\w+#])"
    return re.search(rx, norm_text) is not None
